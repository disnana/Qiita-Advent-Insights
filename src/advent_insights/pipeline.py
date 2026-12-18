"""Generate a safe Qiita CLI draft, retaining its existing article identity."""
from __future__ import annotations
import json
import re
from pathlib import Path
from .ai import auto_teaser_needs_refresh
from .core import Article, Introduction, init_db, report, markdown

def write_draft(db_path: str, output: str, overrides_path: str) -> bool:
    manual_path = Path(overrides_path)
    manual = json.loads(manual_path.read_text("utf-8")) if manual_path.exists() else {}
    if not isinstance(manual, dict):
        raise ValueError("overrides must be an object")
    with init_db(db_path) as db:
        articles = {a.id: a for a in db.query(Article)}
        descriptions = {
            articles[x.article_id].url: " ".join(part for part in (x.summary, x.highlight) if part)
            for x in db.query(Introduction)
            if x.status == "approved" and x.article_id in articles
            and (x.locked or not auto_teaser_needs_refresh(
                x.review, x.summary, x.highlight, articles[x.article_id].title
            ))
        }
        descriptions.update(manual)
        coverage_path = Path(db_path).with_name("coverage.json")
        coverage = json.loads(coverage_path.read_text("utf-8")) if coverage_path.exists() else {}
        result = report(db)
        body = markdown(result, descriptions=descriptions, coverage=coverage)
        body += "\n## グラフ\n\n"
        for i, name in enumerate(result["calendars"], 1):
            body += f"\n### {name}\n\n![{name}のランキング](https://raw.githubusercontent.com/disnana/Qiita-Advent-Insights/main/reports/current/calendar-{i}.svg)\n\n[グラフを別ページで見る](https://github.com/disnana/Qiita-Advent-Insights/blob/main/reports/current/calendar-{i}.svg)\n"
    path = Path(output)
    header = "---\ntitle: Qiita Advent Calendar 2026｜ランキングと注目記事\ntags:\n  - Qiita\n  - AdventCalendar\nprivate: false\nupdated_at: \"\"\nid: null\norganization_url_name: null\nslide: false\nignorePublish: true\n---\n"
    if path.exists():
        existing = path.read_text("utf-8")
        match = re.match(r"\A---\n.*?\n---\n", existing, flags=re.S)
        if match:
            header = match.group(0)
    content = header + "\n" + body
    if path.exists() and path.read_text("utf-8") == content:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return True

if __name__ == "__main__":
    write_draft("data/advent.sqlite3", "public/advent-insights.md", "data/overrides.json")
