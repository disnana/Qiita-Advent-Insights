---
title: '9,000万人が毎日使うDiscordは、なぜElixir・Rust・ScyllaDBを選び、Goを手放したのか'
tags:
  - discord
  - Elixir
  - Rust
  - ScyllaDB
  - Elasticsearch
private: false
updated_at: '2026-11-26T17:37:30+09:00'
id: 5f4cbaecccd28fa44c5c
organization_url_name: null
slide: false
ignorePublish: false
posting_campaign_uuid: null
agreed_posting_campaign_term: false
---
## はじめに

Discordの考え抜かれた設計を、いい意味でパクって、自分でもいいものを作りたいと思いました。ただ、真似するにしても「なぜそう作ったのか」が分からないと、形だけになりそうです。そこで公式ブログを古い順にたどってみました。

Elixirは、自分が探した範囲では日本語の情報が少なく、YouTubeでもほとんど見かけません。「Elixir」で検索すると、プログラミング言語より先にゲームのエリクサーが出てくることもあります。知名度も人気も控えめです。それでも、少人数のチームが9,000万人規模のサービスを支える土台になっているところに、ロマンを感じています。

読んでみると、技術を入れ替えた理由がどの記事にも書いてあり、数字もちゃんと残っています。この記事では、Elixir、Rust、データベースまわりの選定と最適化を、公式の一次情報だけでまとめました。最後に、2026年3月の通話障害で見えたElixirの弱点を、手元で再現した結果も載せています。

:::note info
先に流れだけ書いておくと、土台はElixir、足りない部分だけRust、データベースはデータが増えるたびに入れ替え、Goは試して手放した、という順番です。
:::

## 全体像

```mermaid
flowchart LR
    C["クライアント"] -->|WebSocket| G["ゲートウェイ<br/>Elixir"]
    C --> A["API<br/>Python"]
    G --> R["Rust<br/>NIF・Read States"]
    A --> D["データサービス<br/>Rust"]
    D --> S["ScyllaDB<br/>メッセージ・ユーザーデータ"]
    A --> E["Elasticsearch<br/>メッセージ検索"]
    E -.->|本文の取得| S
    A --> P["PostgreSQL"]
    C -->|音声・動画| V["メディア処理<br/>C++"]
    G -.->|制御| V
```

役割分担は、2020年10月8日にElixirチームが公開したケーススタディに書かれています。

| 技術 | 担当 | 一言メモ |
| --- | --- | --- |
| Elixir | ゲートウェイ、リアルタイム同期、音声・動画の制御 | 2015年の創業時から採用 |
| Python | API | 今はモノリスとして残っている |
| Rust | 性能が足りない部分 | ElixirとPythonから呼べる点が評価されている |
| C++ | 音声・動画のメディア処理 | |
| ScyllaDB | メッセージ、チャンネル、サーバー、ユーザーデータの大半 | 数十クラスタ、合計で数百ノード(2026年5月時点) |
| Elasticsearch | メッセージ検索 | 小さなクラスタをアプリ側で分割して運用 |
| PostgreSQL | 詳細は公開記事で未確認 | 2026年5月のScyllaDB運用の記事に、運用対象として名前が出てくる |
| Go | 使っていない | 短期間試して、完全に撤退 |

規模は、同じケーススタディによると、同時接続が1,200万人以上、WebSocketイベントが毎秒2,600万件以上です。Elixirのマシンは400〜500台で、チャットインフラを見ているエンジニアは5人とのことでした。5人というのが、一番びっくりした数字です。

## Elixirを選んだ理由

2015年の創業時、ElixirはVersion 1.0が出たばかりでした。Jake Heinz氏は、リアルタイム通信にはErlang VMがいちばん合っていて、分散システムを作る道具や考え方も揃っていたと話しています。賭けの面もあったものの、今は言語もコミュニティも育ったので満足している、とのことです。

Matt Nowack氏は、入った当初はErlang VMが保証してくれる性質を受け入れるのに時間がかかったと語っています。データ競合や並行処理の問題が、そもそも起きないという前提に慣れる必要があったそうです。

## Elixirの上で積み重ねた最適化

2017年7月6日の記事(Stanislav Vishnevskiy氏)に、500万同時接続のころにぶつかった壁と、その対処が書かれています。

| 壁 | 対処 | 結果 |
| --- | --- | --- |
| Erlangの`send/2`が1回30〜70µsかかり、大きいguildへの配信に900ms〜2.1秒かかった | 宛先をリモートノードごとにまとめて分散配信するManifoldを作った | ノード間の通信量も減った |
| 再接続が集中して、コンシステントハッシュのリング検索が過負荷になった | リングをElixirに移植し、共有データを速く読めるFastGlobalを作った | 検索が17.5秒から750msになった |
| 約500万のセッションがguildレジストリに殺到し、メモリ不足で連鎖障害が起きた | ETSの`update_counter`で未処理件数を制限するSemaphoreを作った | サーキットブレーカーは、タイムアウトが増えると一時的に全リクエストが止まるので見送った |

ほかにも、ケーススタディにはこんな工夫が載っています。分散Erlangは`-connect_all false`の部分メッシュにして、サービスディスカバリと共有設定にはetcdを使っています。バーストへの負荷調整にはGenStageです。Mnesiaは本番投入を2回試したものの、障害時にノードが遅れて追いつけないことがあり、撤退しました。GenServerとETSで作り直した今は、障害から2〜3秒で復旧できるそうです。

## Rustを使う場面

### メンバーリスト(2019年)

2019年5月17日の記事(Matt Nowack氏)では、メンバーリストの更新を「画面に見える範囲だけ」送る方式に変えたことが出発点でした。サーバー側には、数十万件を順序つきで持ち、大量の変更を捌ける入れ物が必要になります。ところがElixirのデータはイミュータブルなので、10万人のギルドに1人入るだけで、10万1人分のリストを作り直すことになり、規模が大きいと間に合いませんでした。

そこでRustで`SortedSet`を書き、NIFとしてElixirから呼んでいます。Rustにした理由は、データを自由に書き換えられることと、ランタイムがなくて抽象化のコストがほぼゼロなことです。Elixirのコアはそのまま残して、速さが要る部分だけRustにする方針でした。

| 実装 | 挿入時間 |
| --- | --- |
| 素朴なリスト(25万要素の末尾挿入) | 約170,000µs |
| Erlangのordsets(25万要素の最悪ケース) | 約27,000µs |
| Rust版の最終版(5,000〜100万要素) | 0.61〜3.68µs |

### GoからRust(Read States、2020年)

Read Statesサービスは、もともとGoで書かれていました。2020年2月4日の記事(Jesse Howarth氏)によると、GoのGCで約2分ごとにレイテンシとCPUのスパイクが出ていたそうです。GC Percentを触っても効かず、キャッシュを小さくするとスパイクは減るものの、キャッシュミスが増えて99パーセンタイルが悪化しました。

Rustで書き直すと、初期版からスパイクがなくなり、最適化後はGoをすべての指標で上回ったと報告されています。GCがないので、キャッシュも800万件のRead Statesまで増やせました。

## データベースの変遷

メッセージの保存先は、データが増えるたびに3回変わっています。

| 時期 | 保存先 | 変えた理由 |
| --- | --- | --- |
| 2015年〜 | MongoDB(単一のレプリカセット) | メッセージが約1億件に達し、データとインデックスがRAMに収まらず、レイテンシが読めなくなった |
| 2017年〜 | Cassandra(12ノード) | 線形スケール、自動フェイルオーバー、低メンテナンスなどの要件を満たす候補がほかになかった |
| 2022年〜 | ScyllaDB | 運用負荷、hot partition、JVMのGC停止 |

### MongoDBからCassandra(2017年)

2017年1月13日の記事(Stanislav Vishnevskiy氏)によると、2015年11月ごろにメッセージが約1億件になり、MongoDBではレイテンシが予測できなくなりました。読み取りはかなりランダムで、読み書きは約50対50だったそうです。

要件は、線形スケール、自動フェイルオーバー、低メンテナンス、実績、予測できる性能、RedisやMemcachedのようなキャッシュ層が要らないこと、オープンソースであること、などでした。これを満たしたのがCassandraです。

データモデルは、主キーを`(channel_id, created_at)`から`((channel_id, bucket), message_id)`に変えました。bucketは約10日分のメッセージで、パーティションが100MB未満に収まる想定です。`message_id`はSnowflakeなので、時系列に並びます。

移行後は、書き込みがミリ秒未満、読み取りが5ミリ秒未満でした。MongoDBは本番稼働から1週間以内に段階的に廃止されています。

ただ、このころからもう最悪値の問題は出ていました。削除済みメッセージの墓石(tombstone)が大量に残ったチャンネルで、約10秒のstop-the-world GCが起きて、読み込みに20秒かかったそうです。tombstoneの保持期間を10日から2日に縮め、空のbucketを覚えておいて以降のクエリで避けるようにして対処しています。

### CassandraからScyllaDB(2022〜2023年)

2023年3月6日に公開された記事によると、Cassandraは運用の負荷が高く、オンコールが頻繁に呼ばれていました。1つのチャンネルのbucketにトラフィックが集中する「hot partition」が、クラスタ全体のレイテンシに響いていたそうです。コンパクションの遅れで読み取りが重くなり、JVMのGC停止への対応にも多くの時間を使っていました。

| 項目 | Cassandra | ScyllaDB |
| --- | --- | --- |
| ノード数 | 177台 | 72台 |
| ノードあたりのディスク | 平均4TB | 9TB |
| 読み取りp99 | 40〜125ms | 15ms |
| 書き込みp99 | 5〜70ms | 5ms |

DBの前にRust製のデータサービスを置いたのも、大きな変更でした。同じ行への同時リクエストを1回のクエリにまとめるrequest coalescingと、チャンネルIDのコンシステントハッシュで、同じチャンネルへのリクエストを同じインスタンスに集めています。移行ツールは、Sparkだと見積もり3か月のところ、Rustで書き直したら9日になる見込みで、2022年5月にメッセージの切り替えを終えました。

### 検索はElasticsearch(2017年)

メッセージ検索は、2017年3月16日の記事(Jake Heinz氏)に設計が詳しく書かれています。専任のDevOpsチームがなく、自己修復性と低コストが条件だったので、マネージドSaaSは予算とプライバシーの面で見送り、ElasticsearchとSolrを比べてElasticsearchにしました。ノード検出にZooKeeperが要らないことと、シャードの自動再配置、構造化クエリのDSLが決め手です。

構成のポイントは次のとおりです。

- 大きな単一クラスタを避けて、小さなクラスタのプールをアプリ側で分割しています。1つ落ちても、影響は一部のサーバーで済みます
- シャードの対応表の正本はCassandraに置き、Redisでキャッシュしています
- Elasticsearchには検索用のフィールドだけ入れて、メッセージ本文はCassandraから取ってきます
- 検索されるまでインデックスを作らない遅延インデックス化で、コストを抑えています

運用では、1,000サーバーを3ノードのクラスタに入れたところ、CPUとディスクが想定を大きく超えました。Elasticsearchの既定のリフレッシュ間隔(1秒)で、小さなセグメントが作られ続けたのが原因です。リフレッシュ間隔を60分に延ばし、検索時に必要なシャードだけをリフレッシュする仕組みをRedisで管理して解決しています。記事の時点では14ノード(2クラスタ)で約260億件、インデックスの最大速度は毎秒約30,000メッセージでした。

### 運用の自動化(2026年5月)

2026年5月8日の記事(Peter French氏)によると、ScyllaDBは数十のクラスタ、合計で数百ノードになっています。運用するPersistence Infrastructureチームは7名で、Elasticsearch、Postgres、ScyllaDBなどを見ています。

以前は手作業のスクリプトで、実行順や対象ノードを間違えやすく、途中で失敗すると最初からやり直しでした。そこで作ったのがScylla Control Plane(SCP)です。タスクはRustのトレイトで、ワークフローはYAMLで定義し、ジョブの状態はSQLiteに保存するので、中断しても再開できます。復旧できないエラーではジョブを止めてWebhookで通知し、同時実行数はゾーン単位で絞ります。

新規クラスタの構築、拡張、Ubuntuのローリングアップグレードなどが自動になり、丸一日以上(36時間規模)かかっていた作業が2時間未満になったそうです。

### 周辺のデータストア

RedisとetcdはElasticsearchまわりで使われています。2026年の音声エッジ移行の記事では、ホストの登録をTTL 10分のValkeyで管理する形に変えたと書かれていました。

## 選んだ技術の弱点: 2026年3月25日の障害

土台のElixirにも、弱点はあります。それが出たのが、2026年3月25日の音声障害です。出典は、Discord公式ブログのポストモーテム(2026年4月29日公開、Bo IngramとStephen Birarda)です。

障害は太平洋夏時間の12:13から15:30まで続き、多くのユーザーが通話を始められず、通話状態には「Awaiting Endpoint」と表示されました。

```mermaid
flowchart TD
    A["Kubernetes移行中の構成変更"] --> B["Podの50%が終了"]
    B --> C["セッションの引き継ぎが猶予時間内に始まらない"]
    C --> D["全セッションの17%が強制停止"]
    D --> E["Elixirのモニターが DOWN メッセージを大量送信"]
    E --> F["切断されたクライアントが一斉に再接続"]
    F --> G["ゲートウェイがメモリ枯渇で再起動"]
    E --> H["ボイス同期のmailboxが肥大"]
    H --> I["Supervisorの子プロセス生成が遅くなる"]
    I --> J["etcdへの登録更新が止まりTTL切れ"]
    J --> K["Awaiting Endpoint"]
```

Elixirの強みであるプロセス監視が、大量のセッションが一度に消えたときは、メッセージの洪水になりました。さらに、Supervisorが子プロセスを作るときのACK待ち(selective receive)は、mailboxを先頭から調べるので、mailboxが長いほど生成が遅くなります。

:::note info
**selective receiveとは**

`receive`に特定のパターンを書くと、mailboxの先頭から順にメッセージを調べて、最初に一致したものを取り出します。一致しないメッセージが大量に溜まっていると、毎回それを飛ばして調べるので、件数に応じて時間がかかります。
:::

### 手元で再現する

Discordの検証では、mailboxが約10万件のとき、生成1回に約1msの遅延が乗っています。この数字を自分の環境で確かめたくて、mailboxに別のメッセージを積んだプロセスで、`:proc_lib.start_link`による子プロセス生成の時間を測りました。

<details><summary>計測スクリプト(mailbox_spawn.exs)</summary>

```elixir:mailbox_spawn.exs
defmodule Child do
  def start_link do
    :proc_lib.start_link(__MODULE__, :init, [self()])
  end

  def init(parent) do
    :proc_lib.init_ack(parent, {:ok, self()})
    receive do :stop -> :ok end
  end
end

defmodule Bench do
  def run(n, reps) do
    parent = self()

    pid =
      spawn(fn ->
        receive do
          :go ->
            times =
              for _ <- 1..reps do
                t0 = System.monotonic_time(:nanosecond)
                {:ok, c} = Child.start_link()
                t1 = System.monotonic_time(:nanosecond)
                send(c, :stop)
                t1 - t0
              end

            send(parent, {:done, times})
        end
      end)

    for i <- 1..n, do: send(pid, {:junk, i})
    send(pid, :go)

    receive do
      {:done, times} -> times
    end
  end
end
```

</details>

環境は、Erlang/OTP 25、Elixir 1.14.0、スケジューラ2つです。

| mailbox件数 | 試行回数 | 中央値(µs) | p99(µs) | 平均(µs) |
| --- | --- | --- | --- | --- |
| 0 | 200 | 1.9 | 23.3 | 4.0 |
| 1,000 | 200 | 6.1 | 25.8 | 9.7 |
| 10,000 | 200 | 34.5 | 65.0 | 36.8 |
| 100,000 | 200 | 414.9 | 877.1 | 438.3 |
| 300,000 | 50 | 1,398.3 | 4,488.0 | 1,773.1 |
| 1,000,000 | 50 | 4,767.3 | 8,542.9 | 5,065.3 |

件数にほぼ比例して遅くなりました。10万件での中央値は約0.41msで、Discordの約1msと同じ桁です。OTPのバージョンやCPUが違うので、数字がぴったり合うとまでは言えません。

:::note warn
毎秒100件の生成要求があるとき、mailboxが100万件まで溜まると、1回の生成が約5msかかって、処理が追いつかなくなります。ポストモーテムにも、同じ条件(mailbox 100万件、毎秒100件)で追いつかなくなると書かれていました。
:::

### 障害後の対応

- Kubernetesのvalidating admission webhookで、Elixirワークロードのpodが引き継ぎを終えるまでスケールダウンを拒否する
- Holster.PoolのSupervisorをPartitionSupervisorに置き換える
- ボイス同期への上流のレート制限を見直し、負荷遮断(load shedding)の仕組みを整える
- HTTP接続プールのmailboxを監視対象に加える

## まとめ

Discordの技術選定を並べてみると、同じ流れが繰り返されていました。

1. 土台のElixirで、少人数でも回せる構成を作る
2. 足りない部分は、Manifold、FastGlobal、SemaphoreといったOSSを自分たちで作って補う
3. それでも間に合わない部分だけを、Rustに置き換える
4. p99やGCスパイクのような、一番遅い瞬間を指標にする
5. データベースは、データ量とレイテンシの問題が出た時点で入れ替え、運用は自動化していく

選んだ技術の弱点も、3月の障害でそのまま公開されていました。自分のシステムにパクるなら、真似したい設計だけでなく、使っている技術の弱点がどの規模で表に出るのかも、手元で測っておくのが良さそうです。

Elixirは地味な存在ですが、こういう使われ方を知ると、やっぱりロマンがあると思います。

## 参考

- [Real time communication at scale with Elixir at Discord](https://elixir-lang.org/blog/2020/10/08/real-time-communication-at-scale-with-elixir-at-discord/)(Elixir公式ブログ、2020-10-08)
- [How Discord Scaled Elixir to 5,000,000 Concurrent Users](https://discord.com/blog/how-discord-scaled-elixir-to-5-000-000-concurrent-users)(Discord公式、2017-07-06)
- [Using Rust to Scale Elixir for 11 Million Concurrent Users](https://discord.com/blog/using-rust-to-scale-elixir-for-11-million-concurrent-users)(Discord公式、2019-05-17)
- [Why Discord is switching from Go to Rust](https://discord.com/blog/why-discord-is-switching-from-go-to-rust)(Discord公式、2020-02-04)
- [How Discord Stores Billions of Messages](https://discord.com/blog/how-discord-stores-billions-of-messages)(Discord公式、2017-01-13)
- [How Discord Indexes Billions of Messages](https://discord.com/blog/how-discord-indexes-billions-of-messages)(Discord公式、2017-03-16)
- [How Discord Stores Trillions of Messages](https://discord.com/blog/how-discord-stores-trillions-of-messages)(Discord公式、2023-03-06)
- [How Discord Automates ScyllaDB Clusters at Scale](https://discord.com/blog/how-discord-automates-scylladb-clusters-at-scale)(Discord公式、2026-05-08)
- [Behind the scenes of the 3/25/26 voice outage](https://discord.com/blog/behind-the-scenes-of-the-3-25-26-voice-outage)(Discord公式、2026-04-29)
