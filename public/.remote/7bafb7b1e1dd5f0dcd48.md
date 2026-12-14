---
title: Appleは本当にTaptic Engineの特許を侵害したのか？ 特許と裁判資料を読んでみた
tags:
  - Apple
  - 特許
  - iPhone
  - TapticEngine
  - ハードウェア
private: false
updated_at: '2026-09-29T15:49:23+09:00'
id: 7bafb7b1e1dd5f0dcd48
organization_url_name: null
slide: false
ignorePublish: false
posting_campaign_uuid: null
agreed_posting_campaign_term: false
---
2026年9月、AppleのTaptic Engineをめぐる特許訴訟で、米連邦陪審がAppleによる特許侵害を認定し、**約57.2億ドル**の損害賠償を認めました。

金額だけを見るとかなり大きなニュースです。

一方で、「Appleが他社の振動技術をそのままコピーしたのか？」と考えると、公開されている特許や裁判資料から見える構図はもう少し複雑です。

Apple側にはTaction Technologyの特許より前から関連するアクチュエータ技術があり、一方で訴訟対象となったTaptic Engineには、Tactionの特許クレームと重なる要素があります。

さらに、この訴訟は2023年に一度Apple側が勝訴し、2025年に控訴審で判断が覆り、2026年の陪審審理で再び侵害が認定されるという経緯をたどっています。

この記事では、実際の特許内容とAppleの設計、裁判で争われたポイントを追いながら、

- Tactionの特許は何を保護しているのか
- AppleのTaptic Engineと何が重なるのか
- Appleは本当にTactionの技術を「コピー」したのか
- なぜ一度Appleが勝ったのに判断が覆ったのか
- 57.2億ドルという賠償額はこのまま残るのか

を整理します。

> **注意**
>
> 筆者は法律・特許の専門家ではありません。  
> 本記事は、公開されている特許公報・裁判資料・報道をもとに、技術者目線で内容を整理・比較したものです。
>
> また、一部には筆者個人の判断・考察を含みます。事実関係については可能な限り一次資料を確認していますが、法的な判断や助言を目的とするものではありません。

## 先に結論

この記事を先にまとめると、筆者は次のように見ています。

- **「AppleがTactionの技術を丸ごとコピーした」という説明は単純すぎる**
- AppleにはTactionの今回の特許より前から、関連するアクチュエータ技術の開発実績がある
- その一方で、後のTaptic EngineにはTaction特許のクレームと重なる構成があり、陪審は実際に侵害を認定した
- 陪審は**故意侵害（willful infringement）は認定していない**
- 侵害認定と、**57.2億ドルという賠償額が妥当かどうかは別問題**
- Appleは控訴すると表明しており、最終的な結果はまだ確定していない

つまり、「Appleが悪質にパクった」というよりは、**独自に開発してきたTaptic Engineが、結果としてTactionの特許クレームに入り込んだ可能性がある**、という見方が今のところ一番しっくりきます。

## 何が起きたのか

Taction Technologyは2021年、AppleのTaptic Engineを搭載したiPhoneやApple Watchなどが、自社の触覚アクチュエータ関連特許を侵害しているとしてAppleを提訴しました。

主に問題となっているのは次の2件です。

- **US 10,659,885**
- **US 10,820,117**

どちらも、電磁力によって内部の質量を動かし、振動を発生させる触覚トランスデューサに関する特許です。

2023年、地裁はApple側に有利な非侵害の判断を出しました。

しかし2025年8月、米連邦巡回区控訴裁判所（Federal Circuit）がその判断を一部覆し、事件を地裁へ差し戻します。

その後2026年9月、サンディエゴの連邦陪審はAppleが2件の特許を侵害したと判断し、**5,721,961,750ドル**の損害賠償を認めました。

なお、陪審は**故意侵害は認定していません**。

Appleは判決後、Taptic EngineはTactionの技術とは根本的に異なるとして、控訴する意向を示しています。

## Tactionの特許は何を保護しているのか

ここで最初に押さえておきたいのは、Tactionの特許が単純な

> 磁石とコイルを使って振動させる装置

を独占しているわけではない、ということです。

その程度の仕組みであれば、もちろん以前から存在します。

たとえばUS 10,659,885のクレームでは、ざっくり整理すると次のような構成が含まれています。

- housing（筐体）
- 複数のconductive coils（導電コイル）
- 複数のmagnets（磁石）
- 慣性質量を含むmoving portion（可動部）
- 複数のflexuresによって可動部を平面的に動かすsuspension
- 可動部と物理的に接触するferrofluid（磁性流体）
- ferrofluidによって40～200Hzの範囲にある機械的共振を抑える構成

特に重要なのが、**ferrofluidを使ったダンピング**です。

単なるリニアアクチュエータではなく、可動部をflexureで支持し、磁性流体によって共振特性を制御する、という具体的な組み合わせがクレームされています

## AppleのTaptic Engineと何が似ているのか

AppleのTaptic Engineも、基本的には電磁力を利用して内部の質量を動かすリニアアクチュエータです。

磁石とコイルを使って可動部を動かし、その反作用を振動としてユーザーに伝えます。

今回争われたのは、その基本原理ではなく、より具体的な内部構成です。

Federal Circuitの判決文では、Taction側がApple製品について、

- moving mass
- magnets
- flexures
- coils
- ferrofluid

などが特許クレームを満たすと主張していたことが確認できます。

特にポイントになるのは、やはり**ferrofluidによるダンピング**です。

ここまで見ると、「構成要素がかなり重なっている」というTaction側の主張にも一定の根拠があることが分かります

## でもAppleもかなり前から似た技術を開発している

ここが、この訴訟を単純な「コピー問題」として見にくい理由です。

Appleには、

**Flat Coil Assembly for Lorentz Actuator Mechanism**

という関連特許出願があります。

この出願の優先日は**2014年8月20日**です。

一方、Tactionの今回の特許ファミリーの優先日は**2014年9月24日**です。

つまり、少なくとも時系列だけを見れば、AppleはTactionの今回の特許より前から、Lorentz力を利用した薄型アクチュエータ技術を開発していたことになります。

Apple側の出願には、

- flat coil
- magnet
- mobile component
- static component
- Lorentz forceによる駆動

といった構成が記載されています。

そのため、

> Tactionが発明した仕組みをAppleが見て、Taptic Engineを一からコピーした

という説明は、公開資料からはかなり単純化しすぎているように見えます。

## 「独自開発なら侵害しない」わけではない

ここで特許の少しややこしい部分が出てきます。

仮にAppleがTactionとは無関係に、自力でTaptic Engineを開発していたとしても、それだけで特許侵害を回避できるわけではありません。

問題になるのは、

**最終的な製品が、有効な特許クレームの要件を満たしているか**

です。

Appleが先に関連技術を研究していたことは、「Tactionの技術を盗んだ」という印象を弱める材料にはなります。

しかし、後から完成した製品の具体的な構成がTactionの有効な特許クレームに入っていれば、侵害は成立し得ます。

この点は、

- 「コピーしたか」
- 「特許を侵害したか」

を分けて考えないと分かりにくくなります。

## 実は2023年にはAppleが勝っている

この裁判は、最初からTaction側が優勢だったわけではありません。

2023年、地裁はApple側に有利なsummary judgmentを出しました。

重要だったのが、特許審査の経緯から導かれた

**"highly damped output"**

という限定です。

地裁はこの表現をかなり狭く解釈し、Apple製品の振動特性はその範囲に入らないと判断しました。

その結果、Appleは一度「非侵害」とされています。

## 2025年、控訴審で前提が崩れる

Tactionはこの判断を不服として控訴しました。

2025年8月、Federal Circuitは地裁の判断の一部を覆しました。

ここで重要なのは、地裁が採用した**"highly damped"の解釈が狭すぎる**とされたことです。

地裁では、Apple製品のQ値などをもとに非侵害が判断されていました。

しかしFederal Circuitは、「highly damped」を特定のQ値だけで機械的に判断するような読み方を認めませんでした。

これによって、

> Apple製品のQ値がこの数字だから非侵害

という形で事件を終わらせることができなくなりました。

事件は地裁へ差し戻され、2026年の陪審審理につながります。

## そして2026年、陪審は侵害を認定

差し戻し後の2026年9月、陪審はAppleがTactionの2件の特許を侵害したと判断しました。

一方で、**故意侵害は認定していません**。

この違いは重要です。

陪審は、

> Appleの製品が特許クレームを侵害している

とは判断しましたが、

> AppleがTactionの特許を知りながら、悪意をもって意図的に侵害した

とまでは判断していません。

そのため、この結果をそのまま

**「AppleがTactionの技術を盗んだことが裁判で認定された」**

と表現するのは正確ではありません。

## Appleの反論も完全におかしいわけではない

Appleは評決後、

> Taptic EngineはTactionの技術とは根本的に異なり、Taction自身によるApple製品の試験でもその違いが確認された

という趣旨のコメントを出しています。

これは、単なる「負けた側の強がり」と片付けにくいところがあります。

なぜなら実際に2023年の地裁では、Apple製品の振動特性を根拠にApple側が一度勝っているからです。

Apple側からすれば、

1. 自社では以前から独自にアクチュエータを開発していた
2. 実測した振動特性もTaction側が主張する装置とは異なる
3. それでもクレーム解釈が変わったことで侵害と判断された

という構図になります。

個人的には、この点だけを見るとApple側に少し気の毒さを感じます。

ただし、先ほど触れた通り、**独自開発であること自体は特許侵害の抗弁にはなりません**。

ここは感情と法律上の判断を切り離して見る必要があります。

## 57.2億ドルという金額はどうなのか

そして、個人的には侵害認定以上に気になるのが損害賠償額です。

陪審が認めたのは、

**5,721,961,750ドル**

です。

iPhoneやApple Watchは、Taptic Engineだけで成立している製品ではありません。

SoC、ディスプレイ、カメラ、通信、OS、バッテリーなど、非常に多くのハードウェア・ソフトウェアの集合体です。

そのため特許訴訟では、

**製品価値のうち、その特許技術がどの程度の価値を生んでいるのか**

という切り分け、いわゆるapportionmentが重要になります。

2026年8月の地裁判断でも、TactionとApple双方の専門家証言について、採用・排除をめぐるかなり細かな争いが確認できます。

ここを見ると、

**「侵害が成立するか」と「57.2億ドルを払うべきか」は別の争点**

だと考えた方がよさそうです。

Appleは控訴を表明しているため、今後は侵害認定だけでなく、損害額の算定方法も大きく争われる可能性があります。

## 個人的にはどう見るか

ここからは筆者個人の考察です。

公開資料を読んだ限りでは、

**AppleがTactionの技術をそのままコピーしてTaptic Engineを作った**

という理解は、少し違うように感じます。

AppleにはTactionの今回の特許より前から、関連するLorentz型アクチュエータ技術の開発実績があります。

一方で、後のTaptic Engineに採用された具体的な構造、特にferrofluidを使ったダンピングなどがTactionの特許クレームに入る、という判断には技術的な根拠があります。

そのため、筆者の中では

> Appleは独自にTaptic Engineを開発してきた。  
> しかし、その発展過程で採用した具体的な構成が、結果としてTactionの特許クレームに入った。

という整理が一番しっくりきます。

陪審が故意侵害を認定していないことも、この見方とは矛盾しません。

## 今後どうなりそうか

この裁判は、2026年9月時点ではまだ終わっていません。

Appleは控訴すると表明しています。

個人的には、今後の争点として特に気になるのは次の3つです。

1. **"highly damped"を含むクレーム解釈**
2. **Taction特許の有効性**
3. **57.2億ドルという損害額の算定**

特に3つ目については、侵害認定が維持されたとしても、賠償額までそのまま維持されるとは限りません。

実際、訴訟資金を提供しているBurford Capital自身も、この規模の評決は今後の手続きで減額される可能性があると注意を促しています。

そのため現時点では、

**「Appleが57.2億ドルの支払いを最終的に確定された」**

と見るよりも、

**「陪審が侵害と57.2億ドルの損害を認定し、これからAppleが控訴する段階」**

と理解する方が正確です。

## まとめ

今回の件を調べてみると、見出しだけでは分からない要素がかなり多くありました。

特に印象的だったのは、

**「コピー」と「特許侵害」は同じではない**

という点です。

AppleにはTactionの特許より前から独自の関連技術があります。

そのため、「Appleが他社の発明をそのまま盗んだ」という単純な構図ではありません。

それでも、最終的なTaptic Engineの構成がTactionの有効な特許クレームを満たすのであれば、独自開発であっても侵害は成立し得ます。

現時点の陪審判断はTaction側に有利ですが、57.2億ドルという賠償額を含め、まだ確定した話ではありません。

個人的には、

**侵害認定自体には一定の根拠がある一方、「悪質なコピー」と見るのは違う。そして57.2億ドルという金額は、今後かなり争われそう**

というのが今回資料を読んだ感想です。

Appleの控訴によって、この判断がどこまで維持されるのかは引き続き見ていきたいところです。

## 参考資料

### 一次資料

- Taction Technology, Inc. v. Apple Inc. — U.S. Court of Appeals for the Federal Circuit, 2025-08-13  
  https://www.cafc.uscourts.gov/08-13-2025-23-2349-taction-technology-inc-v-apple-inc-opinion-23-2349-opinion-8-13-2025_2558003/

- Federal Circuit Opinion (PDF)  
  https://www.cafc.uscourts.gov/opinions-orders/23-2349.OPINION.8-13-2025_2558003.pdf

- US Patent No. 10,659,885  
  https://patents.google.com/patent/US10659885B2/en

- US Patent No. 10,820,117  
  https://patents.google.com/patent/US10820117B2/en

- Taction Technology, Inc. v. Apple Inc., Document 545, S.D. California, 2026-08-11  
  https://law.justia.com/cases/federal/district-courts/california/casdce/3%3A2021cv00812/705779/545/

- Apple — Flat Coil Assembly for Lorentz Actuator Mechanism  
  https://patents.justia.com/patent/20160056701

### 報道

- Reuters — US jury says Apple owes record $5.7 billion in haptic technology patent case  
  https://www.reuters.com/legal/litigation/us-jury-says-apple-owes-record-57-billion-haptic-technology-patent-case-2026-09-26/

- GIGAZINE — Appleに約8990億円の支払い命令、Taptic Engineの特許侵害で  
  https://gigazine.net/news/20260928-apple-5-7-billion-patent-infringement-taptic-engine/

- Bloomberg Law — Apple Owes $5.7 Billion for Infringement of Haptics Patents  
  https://news.bloomberglaw.com/california-brief/apple-owes-5-7-billion-to-litigation-funded-firm-in-patent-case

## 更新履歴

- 2026-09-29: 初版
