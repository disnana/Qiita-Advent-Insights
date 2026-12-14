"""Season schedule, report identity and completion marker."""
from datetime import datetime, date, timezone, timedelta
from pathlib import Path
import argparse
import os
import json
from .core import collect
from .export import export
from .enrich import enrich
from .pipeline import write_draft

JST = timezone(timedelta(hours=9))
WEEK = date(2026,12,21)
FINAL = date(2026,12,26)
DONE = Path("data/final-complete.json")

def choose(day, weekly_done=False):
    if day >= FINAL:
        return "final"
    if day >= WEEK and not weekly_done:
        return "weekly"
    return "daily"

def run(mode):
    if DONE.exists():
        print("Season completed")
        return
    token = os.getenv("QIITA_TOKEN")
    if not token:
        print("QIITA_TOKEN missing; no collection or publication")
        return
    day = datetime.now(JST).date()
    kind = choose(day, Path("data/weekly-complete.json").exists())
    db = "data/advent.sqlite3"
    print(collect("calendars.json",db,token=token))
    export(db,"reports/current")
    if mode == "collect" and kind != "final":
        return
    print(enrich(db,max_articles=10))
    export(db,"reports/current")
    if kind != "daily":
        export(db,"reports/"+kind,kind)
    write_draft(db,"public/advent-insights.md","data/overrides.json")
    if kind != "daily":
        path = Path("public/advent-"+kind+".md")
        if not path.exists():
            title = "Qiita Advent Calendar 2026 " + ("週間まとめ" if kind=="weekly" else "最終まとめ")
            path.write_text("---\ntitle: "+title+"\ntags:\n  - Qiita\n  - AdventCalendar\nprivate: false\nid: null\nupdated_at: ''\norganization_url_name: null\nslide: false\nignorePublish: false\n---\n"+Path("reports/"+kind+"/summary.md").read_text("utf-8"),encoding="utf-8")
    path=Path("public/advent-insights.md")
    path.write_text(path.read_text("utf-8").replace("ignorePublish: true","ignorePublish: false",1),encoding="utf-8")
    Path("data/pending-publication.json").write_text(json.dumps({"kind":kind,"article":"advent-"+kind if kind!="daily" else "advent-insights"})+"\n")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["collect","render"])
    run(p.parse_args().mode)
