from datetime import datetime, timezone, timedelta
from advent_insights.core import Article, Membership, Snapshot, init_db, item_id, report, stable_id
from advent_insights.pipeline import write_draft

def test_url():
    assert item_id("https://qiita.com/user/items/" + "a"*20) == "a"*20
    assert item_id("https://qiita.com.evil.org/user/items/" + "a"*20) is None

def test_rankings(tmp_path):
    db_path = str(tmp_path / "db.sqlite3")
    aid = stable_id("a"*20)
    now = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    with init_db(db_path) as db:
        db.insert(Article(id=aid, qiita_id="a"*20, title="Example", url="https://qiita.com/a/items/"+"a"*20,
                          author="a", published=now, updated=now, likes=12, stocks=5))
        db.insert(Membership(id=stable_id("cal:a"), article_id=aid, calendar="cal"))
        db.insert(Snapshot(id=stable_id("snap:a"), article_id=aid, captured=now, likes=12, stocks=5))
        output = report(db)
    assert output["calendars"]["cal"]["likes"][0]["likes"] == 12
    assert output["calendars"]["cal"]["trending"] == []

def test_frontmatter(tmp_path):
    path = tmp_path / "public" / "advent.md"
    path.parent.mkdir()
    path.write_text("---\nid: abcd\nignorePublish: true\n---\nold")
    assert write_draft(str(tmp_path/"db.sqlite3"), str(path), str(tmp_path/"missing.json"))
    assert "id: abcd" in path.read_text()
