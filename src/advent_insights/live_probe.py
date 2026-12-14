"""One-shot *real-data* probe: discover Qiita articles, fetch API counters,
and produce an inspectable JSON plus SVG chart. Never fabricate data.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import xml.sax.saxutils as xml
from datetime import datetime, timezone
from pathlib import Path

import httpx
from .core import calendar_article_urls, item_id, qiita_get, read_manifest


def svg_chart(articles: list[dict], title: str) -> str:
    width = 980
    h = 110 + max(1, len(articles))*48
    max_likes = max((a["likes"] for a in articles), default=1) or 1
    max_stocks = max((a["stocks"] for a in articles), default=1) or 1
    max_value = max(max_likes, max_stocks)
    left = 380
    span = 470
    rows = []
    for i, a in enumerate(articles):
        y = 74+i*48
        label = a["title"].replace("\n", " ")
        if len(label)>34:
            label=label[:33]+"…"
        lwidth=int(span*a["likes"]/max_value)
        swidth=int(span*a["stocks"]/max_value)
        rows.append(f'<text x="18" y="{y+13}" font-size="13">{xml.escape(label)}</text>')
        rows.append(f'<rect x="{left}" y="{y}" width="{lwidth}" height="15" rx="3" fill="#38a3f5"/>')
        rows.append(f'<rect x="{left}" y="{y+18}" width="{swidth}" height="15" rx="3" fill="#f6aa48"/>')
        rows.append(f'<text x="{left+span+12}" y="{y+13}" font-size="13">{a["likes"]}</text>')
        rows.append(f'<text x="{left+span+12}" y="{y+32}" font-size="13">{a["stocks"]}</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{h}" viewBox="0 0 {width} {h}">'
            '<rect width="100%" height="100%" fill="#fcfcfd"/>'
            f'<text x="18" y="32" font-size="22" font-weight="bold">{xml.escape(title)}</text>'
            '<rect x="18" y="47" width="12" height="12" fill="#38a3f5"/>'
            '<text x="34" y="58" font-size="12">いいね</text>'
            '<rect x="100" y="47" width="12" height="12" fill="#f6aa48"/>'
            '<text x="116" y="58" font-size="12">ストック</text>'
            + "".join(rows) + '</svg>')


def run(manifest: str, out: str, limit: int = 5) -> dict:
    if not 1 <= limit <= 20:
        raise ValueError("limit must be 1..20")
    output = Path(out)
    output.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": "Qiita-Advent-Insights/0.1"}
    if os.getenv("QIITA_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["QIITA_TOKEN"]
    result = {"fetched_at": datetime.now(timezone.utc).isoformat(),
              "mode": "real Qiita API / limited smoke test",
              "sample_limit_per_calendar": limit,
              "calendars": {}, "articles": []}
    unique: dict[str, dict] = {}
    with httpx.Client(timeout=40, headers=headers, follow_redirects=True) as client:
        for cal in read_manifest(manifest):
            url = cal.get("calendar_url")
            if not url:
                result["calendars"][cal["id"]] = {"status": "URL not yet verified", "discovered": None}
                continue
            links = calendar_article_urls(client, url)
            result["calendars"][cal["id"]] = {"status": "ok", "discovered": len(links)}
            fetched_here = 0
            skipped = []
            for link in sorted(links):
                if fetched_here >= limit:
                    break
                qid = item_id(link)
                if qid not in unique:
                    try:
                        data = qiita_get(client, qid)
                    except httpx.HTTPStatusError as exc:
                        if exc.response.status_code in (403, 404):
                            skipped.append({"id": qid, "status": exc.response.status_code})
                            continue
                        raise
                    unique[qid] = {
                        "id": qid, "title": data["title"], "url": data["url"],
                        "author": data.get("user", {}).get("id"),
                        "likes": data.get("likes_count", 0),
                        "stocks": data.get("stocks_count", 0),
                        "published": data.get("created_at"), "calendars": []
                    }
                unique[qid]["calendars"].append(cal["id"])
                fetched_here += 1
            result["calendars"][cal["id"]]["fetched"] = fetched_here
            result["calendars"][cal["id"]]["skipped_unavailable"] = skipped
    result["articles"] = sorted(unique.values(), key=lambda a: (-a["likes"],a["id"]))
    if not result["articles"]:
        raise RuntimeError("zero articles fetched; refusing to produce misleading chart")
    (output/"live.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n", encoding="utf-8")
    (output/"likes-stocks.svg").write_text(svg_chart(result["articles"], "Qiita Advent Calendar 実測データ"), encoding="utf-8")
    print(json.dumps({"articles":len(result["articles"]),
                      "calendars":result["calendars"],
                      "likes_total":sum(a["likes"] for a in result["articles"]),
                      "stocks_total":sum(a["stocks"] for a in result["articles"])},
                      ensure_ascii=False))
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--manifest", default="calendars.json")
    parser.add_argument("--out", default="reports/live")
    parser.add_argument("--limit", type=int, default=5)
    options=parser.parse_args()
    run(options.manifest,options.out,options.limit)
