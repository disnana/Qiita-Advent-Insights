import json
from types import SimpleNamespace

import pytest

from advent_insights import ai


@pytest.mark.parametrize("bad", [
    "本記事では機能を紹介します。", "機能の使い方を紹介します。",
    "項目を変えた。次も変えた。", "途中で\n改行した。",
    "長" * ai.INTRO_MAX_CHARS + "。", "記事タイトル。", ["別形式。"],
    "[リンク](https://example.com)を参照した。",
])
def test_teaser_rejects_bad_shape(bad):
    assert ai._teaser(bad, "記事タイトル") is None


def test_generate_checks_only_final_visible_text(monkeypatch):
    teaser = "2種類の変換結果をハッシュで比べたら、音声データは同じだった。"
    response_texts = iter(["長" * 100, teaser])
    reviews = []

    def complete(**kwargs):
        assert "本文から" in kwargs["messages"][0]["content"]
        value = json.dumps({"teaser": next(response_texts)})
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=value))])

    def review(_client, body, output):
        reviews.append((body, output))
        return True, {}

    monkeypatch.setenv("OPENAI_API_KEY", "test-only")
    monkeypatch.setenv("JEV_API_KEY", "test-only")
    monkeypatch.setattr(ai, "OpenAI", lambda **_: SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=complete)),
    ))
    monkeypatch.setattr(ai, "_review", review)
    client = ai.httpx.Client
    monkeypatch.setattr(ai.httpx, "Client", lambda **kw: client(trust_env=False, **kw))
    assert ai.generate("原文", "記事タイトル", max_attempts=1) == {
        "summary": teaser, "highlight": "", "audience": "",
    }
    assert reviews == [("原文", {"teaser": teaser})]
