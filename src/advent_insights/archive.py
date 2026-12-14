"""Build a public-only archive using the authenticated owner's current API data.

Never use CLI-synced drafts as an input. No API responses or bodies of excluded
items are written to disk or logs. Rebuild from scratch to drop withdrawn items.
"""
import argparse
import json
import os
import re
import sqlite3
from pathlib import Path
from urllib.parse import urlparse
import httpx
import yaml

API = "https://qiita.com/api/v2"

def is_public(item, owner):
    return (item.get("private") is False
            and (item.get("user") or {}).get("id") == owner
            and isinstance(item.get("id"), str)
            and bool(re.fullmatch(r"[0-9a-f]{20}", item["id"]))
            and item.get("url") == f"https://qiita.com/{owner}/items/{item['id']}")

def audit(root):
    counts = {"public": 0, "private": 0, "unknown": 0, "excluded": 0}
    for path in Path(root).rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        match = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|$)", text, re.S)
        try:
            meta = yaml.safe_load(match.group(1)) if match else None
        except yaml.YAMLError:
            meta = None
        if isinstance(meta, dict) and meta.get("private") is False:
            counts["public"] += 1
        elif isinstance(meta, dict) and meta.get("private") is True:
            counts["private"] += 1
            counts["excluded"] += 1
        else:
            counts["unknown"] += 1
            counts["excluded"] += 1
    return counts

def fetch_public(client):
    response = client.get(API+"/authenticated_user")
    response.raise_for_status()
    owner = response.json()["id"]
    if not re.fullmatch(r"[A-Za-z0-9_-]+",owner):
        raise ValueError("Invalid account ID")
    records = {}
    for page in range(1, 101):
        response = client.get(API+f"/users/{owner}/items",params={"page":page,"per_page":100})
        response.raise_for_status()
        batch = response.json()
        if not isinstance(batch,list):
            raise ValueError("Invalid items response")
        for item in batch:
            if is_public(item,owner):
                records[item["id"]] = {k:item[k] for k in ("id","title","body","url","created_at","updated_at","likes_count")}
                records[item["id"]]["tags"] = [t["name"] for t in item.get("tags",[])]
        if len(batch)<100:
            break
    else:
        raise RuntimeError("Pagination incomplete; refuse partial archive")
    return owner,list(records.values())

def build(output,owner,records):
    target=Path(output)
    target.mkdir(parents=True,exist_ok=True)
    db=target/"articles.sqlite3"
    tmp=target/"articles.tmp"
    tmp.unlink(missing_ok=True)
    with sqlite3.connect(tmp) as conn:
        conn.execute("CREATE TABLE articles(id TEXT PRIMARY KEY,title TEXT NOT NULL,body TEXT NOT NULL,url TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,likes_count INTEGER NOT NULL,tags TEXT NOT NULL)")
        conn.execute("CREATE TABLE metadata(owner TEXT NOT NULL)")
        conn.execute("INSERT INTO metadata VALUES(?)",(owner,))
        conn.execute("CREATE VIRTUAL TABLE search USING fts5(id UNINDEXED,title,body,tags,tokenize='trigram')")
        for r in records:
            tags=json.dumps(r["tags"],ensure_ascii=False)
            conn.execute("INSERT INTO articles VALUES(?,?,?,?,?,?,?,?)",(r["id"],r["title"],r["body"],r["url"],r["created_at"],r["updated_at"],r["likes_count"],tags))
            conn.execute("INSERT INTO search VALUES(?,?,?,?)",(r["id"],r["title"],r["body"],tags))
    tmp.replace(db)
    (target/"articles.json").unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output",default="site")
    p.add_argument("--audit-only",action="store_true")
    args=p.parse_args()
    counts=audit("public")
    print("Local Markdown audit (counts only):",json.dumps(counts))
    if counts["excluded"]:
        print("::warning::Local Markdown contains private or unknown visibility files. They are NOT inputs to the archive. Inspect repository separately.")
    if args.audit_only:
        return
    token=os.environ["QIITA_TOKEN"]
    with httpx.Client(headers={"Authorization":"Bearer "+token},timeout=30,follow_redirects=False) as client:
        owner,records=fetch_public(client)
    if not records:
        raise RuntimeError("No public articles; refuse empty deployment")
    build(args.output,owner,records)
    print("Public articles:",len(records))

if __name__=="__main__":
    main()
