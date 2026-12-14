from advent_insights.archive import is_public, audit, build
import sqlite3

def test_visibility(tmp_path):
    a={"id":"a"*20,"user":{"id":"alice"},"url":"https://qiita.com/alice/items/"+"a"*20}
    assert not is_public(a,"alice")
    assert not is_public({**a,"private":True},"alice")
    assert not is_public({**a,"private":"false"},"alice")
    assert is_public({**a,"private":False},"alice")
    (tmp_path/"a.md").write_text("---\nprivate: true\n---\nsecret")
    (tmp_path/"b.md").write_text("---\nprivate: false\n---\npublic")
    assert audit(tmp_path)=={"public":1,"excluded":1}

def test_fts(tmp_path):
    build(tmp_path,"alice",[{"id":"a","title":"日本語検索","body":"データベース","url":"https://qiita.com/alice/items/a","created_at":"2026-01-01","updated_at":"2026-01-01","likes_count":1,"tags":["Python"]}])
    with sqlite3.connect(tmp_path/"articles.sqlite3") as conn:
        assert conn.execute("select id from search where search match ?",("データ",)).fetchone()==("a",)
