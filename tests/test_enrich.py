import json

import httpx
from datetime import datetime, timedelta, timezone

from advent_insights import enrich as service
from advent_insights.core import Article, Introduction, Membership, init_db, stable_id
from advent_insights.pipeline import write_draft


def test_enrich_prioritizes_displayed_articles_without_reprocessing(tmp_path, monkeypatch):
    db_path = str(tmp_path / "advent.sqlite3")
    overrides = tmp_path / "overrides.json"
    now = datetime(2026, 12, 16, tzinfo=timezone.utc)

    def article(index, recency):
        slug = f"{index:020x}"
        date = (now + timedelta(hours=recency)).isoformat()
        return Article(
            id=stable_id(slug), qiita_id=slug, title=f"Article {index}",
            url=f"https://qiita.com/user/items/{slug}", author="user",
            published=date, updated=date, likes=0, stocks=0,
        )

    with init_db(db_path) as db:
        def add(item, *calendars):
            db.insert(item)
            for calendar in calendars:
                db.insert(Membership(id=stable_id(f"{calendar}:{item.id}"),
                                     article_id=item.id, calendar=calendar))

        for index in range(1, 14):
            add(article(index, -index), "cal-a")
        manual = article(51, 2)
        existing = article(52, 3)
        shared = article(53, 1)
        b_new = article(54, 4)
        add(manual, "cal-a")
        add(existing, "cal-a")
        add(shared, "cal-a", "cal-b")
        add(b_new, "cal-b")
        add(article(55, 5))  # Orphan articles must not use the AI budget.
        db.insert(Introduction(id=existing.id, article_id=existing.id, summary="既存紹介",
                               highlight="既存のみどころ", audience="", source_hash=""))

    overrides.write_text(json.dumps({manual.url: "手動の紹介文"}), encoding="utf-8")
    calls = []

    def read_body(request):
        assert request.url.host == "qiita.com"
        calls.append(request.url.path.split("/")[-1])
        return httpx.Response(200, json={"body": "Fixture text"})

    client = httpx.Client
    monkeypatch.setattr(service.httpx, "Client", lambda **kwargs: client(
        **kwargs, transport=httpx.MockTransport(read_body), trust_env=False,
    ))

    monkeypatch.setenv("OPENAI_API_KEY", "test-only")
    monkeypatch.setenv("JEV_API_KEY", "test-only")
    monkeypatch.delenv("QIITA_TOKEN", raising=False)
    monkeypatch.setattr(service, "generate", lambda body, title: {
        "summary": f"{title} の紹介", "highlight": "", "audience": "",
    })
    monkeypatch.setattr(service.time, "sleep", lambda _: None)

    result = service.enrich(db_path, overrides_path=str(overrides), max_articles=2)
    assert result == {"processed": 2, "approved": 2, "rejected": 0}
    assert calls == [b_new.qiita_id, shared.qiita_id]

    calls.clear()
    result = service.enrich(db_path, overrides_path=str(overrides), max_articles=20)
    assert result == {"processed": 9, "approved": 9, "rejected": 0}
    assert calls == [article(index, -index).qiita_id for index in range(1, 10)]

    out = tmp_path / "advent.md"
    write_draft(db_path, str(out), str(overrides))
    # Ignore ranking sections: introductions are attached only to the recent lists.
    rendered = "\n".join(chunk.split("\n## ")[0] for chunk in
                         out.read_text("utf-8").split("### 最近公開されたQiita記事")[1:])
    assert "手動の紹介文" in rendered and "既存紹介" in rendered
    assert rendered.count("Article 53 の紹介") == 2
    assert rendered.count(" の紹介") == 12
    assert "Article 10 の紹介" not in rendered


def test_enrich_replaces_only_approved_legacy_auto_intro(tmp_path, monkeypatch):
    db_path = str(tmp_path / "advent.sqlite3")
    overrides = tmp_path / "overrides.json"
    ids = {}
    with init_db(db_path) as db:
        for n, name in enumerate(("旧版", "手動", "固定", "短文", "再審査", "新着", "長いv4"), 1):
            qid = f"{n:020x}"
            key = stable_id(qid)
            ids[name] = key
            date = f"2026-12-{n:02d}T00:00:00Z"
            db.insert(Article(id=key, qiita_id=qid, title=name, author="user",
                              url=f"https://qiita.com/user/items/{qid}",
                              published=date, updated=date, likes=0, stocks=0))
            db.insert(Membership(id=key, article_id=key, calendar="cal"))
            if name != "新着":
                db.insert(Introduction(
                    id=key, article_id=key, summary=("長" * 77 if name == "長いv4" else f"{name}の紹介"),
                    highlight="" if name in ("短文", "長いv4") else "続き", audience="", source_hash="", locked=name == "固定",
                    review=(service.INTRO_REVIEW if name in ("短文", "長いv4") else "Jev Noul checks passed"),
                ))
    overrides.write_text(json.dumps({
        "https://qiita.com/user/items/00000000000000000002": "手動で書いた紹介",
    }))
    for name in ("OPENAI_API_KEY", "JEV_API_KEY"):
        monkeypatch.setenv(name, "test-only")
    monkeypatch.setattr(service, "qiita_get", lambda *_: {"body": "原文"})
    client = httpx.Client
    monkeypatch.setattr(service.httpx, "Client", lambda **kw: client(trust_env=False, **kw))
    monkeypatch.setattr(service.time, "sleep", lambda _: None)
    calls = []

    def generate(_, title):
        calls.append(title)
        return None if title == "再審査" else {
            "summary": f"{title}の見どころ。", "highlight": "", "audience": "",
        }

    monkeypatch.setattr(service, "generate", generate)
    assert service.enrich(db_path, overrides_path=str(overrides)) == {
        "processed": 4, "approved": 3, "rejected": 1,
    }
    assert calls == ["新着", "長いv4", "再審査", "旧版"]
    with init_db(db_path) as db:
        old = db.get(Introduction, id=ids["旧版"])
        assert (old.summary, old.highlight, old.review) == ("旧版の見どころ。", "", service.INTRO_REVIEW)
        failed = db.get(Introduction, id=ids["再審査"])
        assert failed.summary == "再審査の紹介"
    out = tmp_path / "advent.md"
    write_draft(db_path, str(out), str(overrides))
    rendered = out.read_text("utf-8")
    assert "  - 旧版の見どころ。\n" in rendered
    assert "  - 新着の見どころ。\n" in rendered
    assert "手動で書いた紹介" in rendered
    assert "  - 長いv4の見どころ。\n" in rendered
    assert "  - 短文の紹介\n" in rendered
    assert "  - 固定の紹介 続き\n" in rendered
    assert "再審査の紹介" not in rendered
