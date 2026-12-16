"""Collection, persistence and deterministic rankings.

This module never publishes to Qiita. External calls are only made for explicitly
configured feed URLs and verified qiita.com item IDs.
"""
from __future__ import annotations

import hashlib
from html.parser import HTMLParser
import json
import os
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from nyansqlite import Indexed, NyanSQLite
from pydantic import BaseModel, Field

JST = timezone(timedelta(hours=9))
ITEM = re.compile(r"^[0-9a-f]{20}$")
API = "https://qiita.com/api/v2"
RECENT_ARTICLE_LIMIT = 12


class Article(BaseModel):
    id: int
    qiita_id: Indexed[str]
    title: str
    url: str
    author: str
    published: str
    updated: str
    likes: int = Field(ge=0)
    stocks: int = Field(ge=0)
    body_hash: str = ""


class Membership(BaseModel):
    id: int
    article_id: Indexed[int]
    calendar: Indexed[str]


class Snapshot(BaseModel):
    id: int
    article_id: Indexed[int]
    captured: Indexed[str]
    likes: int = Field(ge=0)
    stocks: int = Field(ge=0)


class Introduction(BaseModel):
    id: int
    article_id: Indexed[int]
    summary: str
    highlight: str
    audience: str
    source_hash: str
    locked: bool = False
    status: str = "approved"
    review: str = ""


def stable_id(value: str) -> int:
    # Positive 63-bit key, deterministic across Actions runs.
    return int.from_bytes(hashlib.sha256(value.encode()).digest()[:8], "big") >> 1


def item_id(url: str) -> str | None:
    p = urllib.parse.urlparse(url)
    if p.scheme != "https" or p.hostname != "qiita.com":
        return None
    m = re.fullmatch(r"/[^/]+/items/([0-9a-f]{20})/?", p.path)
    return m.group(1) if m else None


def init_db(path: str) -> NyanSQLite:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = NyanSQLite(path)
    for model in (Article, Membership, Snapshot, Introduction):
        db.register(model)
    return db


def read_manifest(path: str) -> list[dict]:
    obj = json.loads(Path(path).read_text(encoding="utf-8"))
    calendars = obj.get("calendars", [])
    if not isinstance(calendars, list):
        raise ValueError("calendars must be a list")
    seen = set()
    for c in calendars:
        if not c.get("id") or c["id"] in seen:
            raise ValueError("calendar id missing or duplicated")
        seen.add(c["id"])
        if not isinstance(c.get("feeds", []), list) or not isinstance(c.get("items", []), list):
            raise ValueError("feeds and items must be lists")
    return calendars



class _CalendarLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links: set[str] = set()

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        href = dict(attrs).get("href", "")
        absolute = urllib.parse.urljoin("https://qiita.com", href)
        if item_id(absolute):
            self.links.add(absolute)


def calendar_article_urls(client: httpx.Client, url: str) -> set[str]:
    """Extract published Qiita article links from a configured calendar."""
    parsed = urllib.parse.urlparse(url)
    if (parsed.scheme != "https" or parsed.hostname != "qiita.com"
            or not re.fullmatch(r"/advent-calendar/2026/[a-zA-Z0-9_-]+/?", parsed.path)):
        raise ValueError("invalid Qiita calendar URL")
    response = client.get(url)
    response.raise_for_status()
    parser = _CalendarLinks()
    parser.feed(response.text)
    if not parser.links:
        raise RuntimeError("No article anchors found; calendar markup may have changed")
    return parser.links


def feed_urls(client: httpx.Client, url: str) -> set[str]:
    """Only consume explicitly configured Atom/RSS feeds; no guessed endpoints."""
    p = urllib.parse.urlparse(url)
    if p.scheme != "https" or p.hostname not in {"qiita.com", "www.qiita.com"}:
        raise ValueError(f"unapproved feed host: {url}")
    response = client.get(url)
    response.raise_for_status()
    root = ET.fromstring(response.content)
    result = set()
    for element in root.iter():
        if element.tag.endswith("}link") or element.tag == "link":
            href = element.attrib.get("href") or (element.text or "").strip()
            if item_id(href):
                result.add(href)
    return result


def qiita_get(client: httpx.Client, qid: str) -> dict:
    if not ITEM.fullmatch(qid):
        raise ValueError("invalid Qiita id")
    for attempt in range(5):
        response = client.get(f"{API}/items/{qid}")
        if response.status_code in (429, 500, 502, 503, 504):
            wait = min(60, 2**attempt)
            reset = response.headers.get("Retry-After")
            if reset and reset.isdigit():
                wait = min(120, int(reset))
            if attempt == 4:
                response.raise_for_status()
            time.sleep(wait)
            continue
        response.raise_for_status()
        return response.json()
    raise RuntimeError("exhausted retries")


def save_article(db: NyanSQLite, data: dict, calendar: str, captured: str) -> None:
    qid = data["id"]
    if not ITEM.fullmatch(qid):
        raise ValueError("invalid id from API")
    aid = stable_id(qid)
    body = data.get("body") or ""
    article = Article(
        id=aid, qiita_id=qid, title=data["title"],
        url=data["url"], author=(data.get("user") or {}).get("id", "unknown"),
        published=data["created_at"], updated=data["updated_at"],
        likes=data.get("likes_count", 0), stocks=data.get("stocks_count", 0),
        body_hash=hashlib.sha256(body.encode()).hexdigest(),
    )
    if db.get(Article, id=aid):
        db.update(Article, where={"id": aid}, **article.model_dump(exclude={"id"}))
    else:
        db.insert(article)
    mid = stable_id(calendar + ":" + qid)
    if not db.get(Membership, id=mid):
        db.insert(Membership(id=mid, article_id=aid, calendar=calendar))
    sid = stable_id(qid + ":" + captured)
    if not db.get(Snapshot, id=sid):
        db.insert(Snapshot(id=sid, article_id=aid, captured=captured,
                           likes=article.likes, stocks=article.stocks))


def collect(manifest: str, db_path: str, *, token: str = "") -> dict:
    calendars = read_manifest(manifest)
    headers = {"User-Agent": "Qiita-Advent-Insights/0.1"}
    if token:
        headers["Authorization"] = "Bearer " + token
    captured = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0).isoformat()
    result = {"time": captured, "calendars": {}, "articles": 0, "coverage": {}}
    with httpx.Client(headers=headers, timeout=25, follow_redirects=False) as client:
        with init_db(db_path) as db:
            # Discover all IDs first; don't make partial database changes if a feed fails.
            mapping: dict[str, set[str]] = {}
            for cal in calendars:
                urls = set(cal.get("items", []))
                if cal.get("calendar_url"):
                    urls |= calendar_article_urls(client, cal["calendar_url"])
                    result["coverage"][cal["id"]] = {"status": "unverified"}
                for feed in cal.get("feeds", []):
                    urls |= feed_urls(client, feed)
                ids = {item_id(u) for u in urls}
                if None in ids:
                    raise ValueError(f"invalid item URL in {cal['id']}")
                mapping[cal["id"]] = ids
                result["calendars"][cal["id"]] = len(ids)
            unique = sorted(set().union(*mapping.values())) if mapping else []
            if len(unique) > 800:
                raise RuntimeError("over 800 article requests; refusing hourly sweep")
            if not token and len(unique) > 50:
                raise RuntimeError("QIITA_TOKEN is required to collect more than 50 articles hourly")
            actual = 0
            unavailable = []
            for qid in unique:
                try:
                    data = qiita_get(client, qid)
                except httpx.HTTPStatusError as exc:
                    if exc.response.status_code in (403, 404):
                        unavailable.append(qid)
                        continue
                    raise
                for cal, ids in mapping.items():
                    if qid in ids:
                        save_article(db, data, cal, captured)
                actual += 1
            result["articles"] = actual
            result["unavailable"] = unavailable
    Path(db_path).with_name("coverage.json").write_text(json.dumps(result["coverage"], ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    return result


def calendar_article_ids(memberships: list[Membership]) -> dict[str, set[int]]:
    grouped: dict[str, set[int]] = {}
    for membership in memberships:
        grouped.setdefault(membership.calendar, set()).add(membership.article_id)
    return dict(sorted(grouped.items()))


def recent_article_ids(articles: dict[int, Article], ids: set[int]) -> list[int]:
    # Stable tie-break for articles with identical publication timestamps.
    return sorted(ids & articles.keys(),
                  key=lambda aid: (articles[aid].published, aid), reverse=True)


def report(db: NyanSQLite, *, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    cutoff = (now - timedelta(hours=24)).isoformat()
    articles = {x.id: x for x in db.query(Article)}
    memberships = list(db.query(Membership))
    history: dict[int, list[Snapshot]] = {}
    # Model-by-model streaming; a single stream has a consistent read snapshot.
    with db.stream_query(Snapshot, page_size=128) as rows:
        for row in rows:
            history.setdefault(row.article_id, []).append(row)
    cards = {}
    for aid, article in articles.items():
        points = sorted(history.get(aid, []), key=lambda r: r.captured)
        prior = [p for p in points if p.captured <= cutoff]
        current = points[-1] if points else None
        earlier = prior[-1] if prior else None
        cards[aid] = {
            "title": article.title, "url": article.url, "author": article.author,
            "published": article.published, "likes": current.likes if current else article.likes,
            "stocks": current.stocks if current else article.stocks,
            # Null is NOT zero: historic values before first observation are unknown.
            "likes_24h": max(0, current.likes - earlier.likes) if current and earlier else None,
            "stocks_24h": max(0, current.stocks - earlier.stocks) if current and earlier else None,
        }
    out = {}
    for cal, ids in calendar_article_ids(memberships).items():
        items = [cards[i] for i in ids if i in cards]
        out[cal] = {
            "total": len(items),
            "likes": sorted(items, key=lambda x: (-x["likes"], x["url"])),
            "stocks": sorted(items, key=lambda x: (-x["stocks"], x["url"])),
            "trending": sorted((x for x in items if x["likes_24h"] is not None),
                               key=lambda x: (-x["likes_24h"], x["url"])),
            "new": [cards[aid] for aid in recent_article_ids(articles, ids)],
        }
    return {"generated_at": now.isoformat(), "calendars": out,
            "unique_articles": len({m.article_id for m in memberships if m.article_id in cards})}


def article_label(article: dict) -> str:
    title = article["title"].replace("\n", " ").replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")
    author = article.get("author") or ""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", author) or author == "unknown":
        author = urllib.parse.urlparse(article["url"]).path.split("/")[1]
    return f"[{title}]({article['url']})（[@{author}](https://qiita.com/{author})）"


def markdown(result: dict, *, descriptions: dict | None = None, coverage: dict | None = None) -> str:
    descriptions = descriptions or {}
    coverage = coverage or {}
    lines = [
        "# Qiita Advent Calendar 2026 ダイジェスト",
        "",
        f"集計：{datetime.fromisoformat(result['generated_at']).astimezone(JST):%Y/%m/%d %H:%M}（日本時間）",
        "",
        "> 記事紹介には生成AIを利用する場合があります。Jevによる原文との照合も行いますが、誤りが含まれる可能性があります。お気づきの点はコメント欄でお知らせください。確認して修正します。",
        "",
        "> ランキングは取得できたQiitaの数値に基づきます。直近24時間の増分は計測開始後24時間を経過した記事のみ掲載します。AIの判定は順位に影響しません。",
    ]
    manifest = {c["id"]: c for c in read_manifest("calendars.json")}
    total = sum(s["total"] for s in result["calendars"].values())
    unique = result.get("unique_articles", total)
    lines += ["", "## 集計対象", "", f"Qiita記事：延べ **{total}件**（重複除外：{unique}件）。予約枠・外部サイト記事・取得不能記事とは異なります。"]
    for name, section in result["calendars"].items():
        url = manifest.get(name, {}).get("calendar_url")
        lines.append(f"- [{name}]({url})：{section['total']}件" if url else f"- {name}：{section['total']}件")
    for name, section in result["calendars"].items():
        lines += ["", f"## {name}（{section['total']}記事）"]
        url = manifest.get(name, {}).get("calendar_url")
        if url:
            lines += ["", f"[カレンダーを開く]({url})"]
        cov = coverage.get(name, {})
        if "reserved" in cov:
            lines += ["", f"予約済み：{cov['reserved']}/{cov['capacity']}枠 ／ 投稿済み（外部含む）：{cov['published']}件 ／ Qiita：{cov['qiita']}件 ／ 外部：{cov['external']}件 ／ 予約済み未投稿：{cov['unpublished']}枠",
                      "", "### 今日のカレンダー掲載記事", ""]
            for slot in cov["today"]:
                lines.append(f"- シリーズ{slot['series']}：[記事を読む]({slot['url']})" + (f"（@{slot['author']}）" if slot['author'] else ""))
            if not cov["today"]:
                lines.append("公開済み記事はありません。")
            lines += ["", "### 明日の参加予定", ""]
            for slot in cov["tomorrow"]:
                lines.append(f"- シリーズ{slot['series']}：" + (f"[@{slot['author']}](https://qiita.com/{slot['author']})" if slot['author'] else "参加予定"))
            if not cov["tomorrow"]:
                lines.append("確認できた予約はありません。")
        else:
            lines += ["", "ランキングはQiita内の記事のみを対象とし、外部記事・未投稿の予約枠は含みません。"]
        lines += ["", f"いいね合計：{sum(a['likes'] for a in section['likes'])} / ストック合計：{sum(a['stocks'] for a in section['likes'])}"]
        for label, key, metric in (
            ("累計いいね", "likes", "likes"),
            ("累計ストック", "stocks", "stocks"),
            ("急上昇：直近24時間", "trending", "likes_24h"),
        ):
            lines += ["", f"### {label}", ""]
            for n, x in enumerate(section[key][:10], 1):
                lines.append(f"{n}. {article_label(x)} — {x[metric]}")
            if not section[key]:
                lines.append("まだ計測データがありません。")
        lines += ["", "### 最近公開されたQiita記事", ""]
        for x in section["new"][:RECENT_ARTICLE_LIMIT]:
            lines.append(f"- {article_label(x)}")
            desc = descriptions.get(x["url"])
            if desc:
                lines.append("  - " + desc)
    return "\n".join(lines) + "\n"


def write_report(db_path: str, output: str, *, intro_path: str = "") -> bool:
    with init_db(db_path) as db:
        result = report(db)
    desc = json.loads(Path(intro_path).read_text(encoding="utf-8")) if intro_path and Path(intro_path).exists() else {}
    content = markdown(result, descriptions=desc)
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_text(encoding="utf-8") == content:
        return False
    path.write_text(content, encoding="utf-8")
    return True
