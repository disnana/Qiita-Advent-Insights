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
        "summary": f"{title} の紹介", "highlight": "検証済み", "audience": "",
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
    assert rendered.count("検証済み") == 12
    assert "Article 10 の紹介" not in rendered
