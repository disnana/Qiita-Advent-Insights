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
    (tmp_path/"c.md").write_text("no front matter")
    assert audit(tmp_path)=={"public":1,"private":1,"unknown":1,"excluded":2}

def test_fts(tmp_path):
    build(tmp_path,"alice",[{"id":"a","title":"日本語検索","body":"データベース","url":"https://qiita.com/alice/items/a","created_at":"2026-01-01","updated_at":"2026-01-01","likes_count":1,"tags":["Python"]}])
    with sqlite3.connect(tmp_path/"articles.sqlite3") as conn:
        assert conn.execute("select id from search where search match ?",("データ",)).fetchone()==("a",)

def test_fetch_public_uses_public_endpoint_and_filters():
    import httpx
    from advent_insights.archive import fetch_public
    def handler(req):
        if req.url.path.endswith("/authenticated_user"):
            return httpx.Response(200,json={"id":"alice"})
        assert req.url.path=="/api/v2/users/alice/items"
        def article(id,private):
            return {"id":id,"private":private,"user":{"id":"alice"},"url":"https://qiita.com/alice/items/"+id,"title":"Example","body":"text","created_at":"2026-01-01","updated_at":"2026-01-01","likes_count":0,"tags":[]}
        return httpx.Response(200,json=[article("a"*20,False),article("b"*20,True),article("c"*20,None)])
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        owner,records=fetch_public(client)
    assert owner=="alice" and [r["id"] for r in records]==["a"*20]
