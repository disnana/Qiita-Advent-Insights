"""Command-line entrypoint."""
import argparse
import json
import os
from pathlib import Path
from .core import collect, init_db, report, write_report


def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=("collect", "report", "inspect"))
    p.add_argument("--manifest", default="calendars.json")
    p.add_argument("--db", default="data/advent.sqlite3")
    p.add_argument("--out", default="generated/digest.md")
    args = p.parse_args()
    if args.action == "collect":
        print(json.dumps(collect(args.manifest, args.db, token=os.getenv("QIITA_TOKEN", "")), ensure_ascii=False))
    elif args.action == "report":
        print(json.dumps({"changed": write_report(args.db, args.out, intro_path="data/intros.json")}))
    else:
        with init_db(args.db) as db:
            print(json.dumps(report(db), ensure_ascii=False))


if __name__ == "__main__":
    main()
