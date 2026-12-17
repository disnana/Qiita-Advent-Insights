import json
from types import SimpleNamespace

import pytest

from advent_insights import ai


@pytest.mark.parametrize("bad", [
    "本記事では機能を紹介します。", "機能の使い方を紹介します。",
    "項目を変えた。次も変えた。さらに変えた。", "途中で\n改行した。",
    "長" * ai.INTRO_MAX_CHARS + "。", "記事タイトル。", ["別形式。"],
    "衝撃の結果が待っている。", "記事タイトル。気になる。", "記事タイトル",
    "機能の使い方を紹介する。", "記事タイトル? 別の話。",
    "[リンク](https://example.com)を参照した。",
])
def test_teaser_rejects_bad_shape(bad):
    assert ai._teaser(bad, "記事タイトル") is None


def test_generate_checks_only_final_visible_text(monkeypatch):
    teaser = "pydubを直したあと、次は何が落ちる？ 消えた標準ライブラリを使う依存先まで、スクリプトで洗い出す。"
    response_texts = iter(["長" * 100, teaser])
    reviews = []

    def complete(**kwargs):
        prompt = kwargs["messages"][0]["content"]
        assert "タイトルからもうわかる事柄は言い直さない" in prompt
        assert "読むと何がわかるか" in prompt
        assert "質問形、二文構成、結びの決まり文句を使い回さない" in prompt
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


@pytest.mark.parametrize("copy", [
    "『一万千』と『一万一千』を分ける、桁ごとの「一」の扱い",
    "Python 3.13に上げたら、音声処理の結果まで変わる？ 7通りの処理で出力を比べた。",
])
def test_teaser_accepts_different_editorial_shapes(copy):
    assert ai._teaser(copy, "記事タイトル") == copy
