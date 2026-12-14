# Qiita Advent Insights

2026年の3つのQiita Advent Calendar向けランキング・新着・紹介文生成の実験。

## 開発状況

Python + NyanSQLite 1.3.0rc2、GitHub Actions、Qiita CLI。公開はデフォルト無効。Qiita CLIのFront Matterのidは維持し、ファイル名と混同しません。

### セットアップ

    pip install -e '.[test]'
    pytest -q
    python -m advent_insights.cli collect
    python -m advent_insights.pipeline

`calendars.json` に3カレンダーを登録済み。ただし正確なカレンダーURL、登録記事の自動発見方法は未検証のため、`items` または検証済みの `feeds` に記事URLやフィードURLを設定するまでは0記事となります。予約枠は公開済み記事ではありません。

`collect.yml` は毎時の記録、`render.yml` はJST 07:00 / 12:10 / 16:30 / 22:00の下書き更新。GitHub Actionsのcronは遅延する場合があります。`publish.yml` は手動起動かつRepository Variable `ENABLE_QIITA_PUBLISH=true` にした場合のみ実行されます。生成記事は初期値 `ignorePublish: true` なので、公開時はレビューして切り替えてください。

OpenAIは文章生成、Jevは整合性チェックの役割。APIの実スキーマが未検証で、AI生成コードはまだ定期ジョブには接続していません。検証に失敗した紹介文は公開しない方針。ランキングはQiita APIの実数値のみ。初回観測以前の24h伸び率は計算しません。

`data/overrides.json` で記事URL→紹介文を手動指定するとAIの文章より優先します。本文が更新されても自動再生成しません。

**公開リポジトリです。秘密鍵や記事全文は保存しないでください。**
