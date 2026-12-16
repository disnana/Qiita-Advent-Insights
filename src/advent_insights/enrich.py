"""Enrich unreviewed Qiita articles with verified, one-time introductions.

Generation and Jev review happen only after required secrets are available.
A manual override suppresses generation permanently until manually removed.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from itertools import zip_longest
from pathlib import Path

import httpx

from .ai import generate
from .core import (
    RECENT_ARTICLE_LIMIT, Article, Introduction, Membership,
    calendar_article_ids, init_db, qiita_get, recent_article_ids,
)


def enrich(db_path: str, *, overrides_path: str = "data/overrides.json", max_articles: int = 10) -> dict:
    if not os.environ.get("OPENAI_API_KEY") or not os.environ.get("JEV_API_KEY"):
        return {"processed": 0, "approved": 0, "reason": "AI credentials not set"}
    if max_articles < 1 or max_articles > 100:
        raise ValueError("max_articles must be between 1 and 100")
    path = Path(overrides_path)
    manual = json.loads(path.read_text("utf-8")) if path.exists() else {}
    if not isinstance(manual, dict):
        raise ValueError("manual override file must contain an object")
    result = {"processed": 0, "approved": 0, "rejected": 0}
    headers = {"User-Agent": "Qiita-Advent-Insights/0.1"}
    if os.environ.get("QIITA_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["QIITA_TOKEN"]
    with httpx.Client(headers=headers, timeout=35) as client, init_db(db_path) as db:
        articles = {article.id: article for article in db.query(Article)}
        grouped = calendar_article_ids(list(db.query(Membership)))
        displayed = [recent_article_ids(articles, ids)[:RECENT_ARTICLE_LIMIT]
                     for ids in grouped.values()]
        handled = {intro.article_id for intro in db.query(Introduction)}
        # Walk the newest slot in each calendar first. A shared article costs one call.
        queue = dict.fromkeys(aid for row in zip_longest(*displayed)
                              for aid in row if aid is not None)
        for aid in queue:
            article = articles[aid]
            if aid in handled or article.url in manual:
                continue
            if result["processed"] >= max_articles:
                break
            result["processed"] += 1
            try:
                body = qiita_get(client, article.qiita_id).get("body") or ""
                if not body.strip():
                    result["rejected"] += 1
                    continue
                intro = generate(body, article.title)
                if intro is None:
                    result["rejected"] += 1
                    continue
                db.insert(Introduction(id=article.id, article_id=article.id,
                                       summary=intro["summary"], highlight=intro["highlight"],
                                       audience=intro["audience"],
                                       source_hash=article.body_hash, status="approved",
                                       review="Jev Noul checks passed"))
                result["approved"] += 1
            except (ValueError, KeyError, httpx.HTTPError) as exc:
                # Do not persist an unverified result and do not stop the whole queue.
                result["rejected"] += 1
                print(f"Skipping article id={article.qiita_id}: {type(exc).__name__}")
            time.sleep(1)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--db", default="data/advent.sqlite3")
    p.add_argument("--overrides", default="data/overrides.json")
    p.add_argument("--max", type=int, default=10)
    args = p.parse_args()
    print(json.dumps(enrich(args.db, overrides_path=args.overrides, max_articles=args.max),
                     ensure_ascii=False))
