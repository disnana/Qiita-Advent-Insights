"""Generate persistent JSON, SVG and weekly/final reports from observed snapshots."""
import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from .core import init_db, report, markdown, Article, Membership, Snapshot, article_label
from .live_probe import svg_chart

def export(db_path, output, kind="daily", now=None):
    now = now or datetime.now(timezone.utc)
    target = Path(output)
    target.mkdir(parents=True, exist_ok=True)
    with init_db(db_path) as db:
        data = report(db, now=now)
        members = db.query(Membership)
        articles = {a.id:a for a in db.query(Article)}
        history = {}
        with db.stream_query(Snapshot, page_size=128) as rows:
            for row in rows:
                history.setdefault(row.article_id, []).append(row)
        for name, section in data["calendars"].items():
            ids = {m.article_id for m in members if m.calendar == name}
            series = []
            for aid in ids:
                points = sorted(history.get(aid, []), key=lambda x:x.captured)
                if not points or aid not in articles:
                    continue
                end = points[-1]
                cutoff = datetime.fromisoformat(end.captured) - timedelta(days=7)
                eligible = [p for p in points if datetime.fromisoformat(p.captured) <= cutoff]
                start = eligible[-1] if eligible else (points[0] if kind == "final" else None)
                series.append({"title": articles[aid].title, "url": articles[aid].url, "author": articles[aid].author,
                               "likes": end.likes, "stocks": end.stocks,
                               "observed_from": start.captured if start else None,
                               "observed_to": end.captured,
                               "likes_delta": end.likes-start.likes if start else None,
                               "stocks_delta": end.stocks-start.stocks if start else None})
            section["likes_total"] = sum(a["likes"] for a in section["likes"])
            section["stocks_total"] = sum(a["stocks"] for a in section["likes"])
            section["period_growth"] = sorted(series,key=lambda a:(a["likes_delta"] is None, -(a["likes_delta"] or 0),a["url"]))
            if kind == "final":
                # Final growth is measured from the earliest observation, not a fabricated December 1 baseline.
                for row in section["period_growth"]:
                    aid = next(i for i in ids if articles[i].url == row["url"])
                    points = sorted(history[aid], key=lambda p:p.captured)
                    row.update(observed_from=points[0].captured,likes_delta=points[-1].likes-points[0].likes,stocks_delta=points[-1].stocks-points[0].stocks)
                section["period_growth"].sort(key=lambda a:(-a["likes_delta"],a["url"]))
    if not data["calendars"]:
        raise RuntimeError("No observed articles; refuse empty report")
    data["kind"] = kind
    (target/"report.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    coverage_path = Path(db_path).with_name("coverage.json")
    coverage = json.loads(coverage_path.read_text("utf-8")) if coverage_path.exists() else {}
    data["coverage"] = coverage
    (target/"report.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    body = markdown(data,coverage=coverage)
    for i,(name,section) in enumerate(data["calendars"].items(),1):
        (target/f"calendar-{i}.svg").write_text(svg_chart(section["likes"][:15],name),encoding="utf-8")
        body += f"\n## {name} — 合計\n\nいいね {section['likes_total']} / ストック {section['stocks_total']}\n"
        if kind != "daily":
            body += "\n### 計測期間中の伸び\n\n"
            for a in section["period_growth"][:10]:
                if a["likes_delta"] is not None:
                    body += f"- {article_label(a)}：いいね {a['likes_delta']:+d}、ストック {a['stocks_delta']:+d}（{a['observed_from']}〜{a['observed_to']}）\n"
            body += "\n計測開始前の増分は不明です。\n"
    (target/"summary.md").write_text(body,encoding="utf-8")
    return data

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--db",default="data/advent.sqlite3")
    p.add_argument("--out",default="reports/current")
    p.add_argument("--kind",choices=["daily","weekly","final"],default="daily")
    a=p.parse_args()
    export(a.db,a.out,a.kind)
