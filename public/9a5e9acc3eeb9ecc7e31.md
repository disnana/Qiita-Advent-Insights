---
title: 【GTA5 Enhanced】LSPDFRとMenyooを共存させ、BATで起動を自動化してみた
tags:
  - GTA5
  - PowerShell
  - Windows
  - bat
  - 自動化
private: false
updated_at: '2026-11-28T18:39:17+09:00'
id: 9a5e9acc3eeb9ecc7e31
organization_url_name: null
slide: false
ignorePublish: false
posting_campaign_uuid: null
agreed_posting_campaign_term: false
---
# はじめに

GTA V EnhancedでLSPDFRを遊びながら、Menyooも使いたくなりました。

ところが、LSPDFRのファイルをまとめて導入した後、Menyooが反応しなくなりました。Script Hook Vのログすら更新されていません。

DLLを調べて復旧させたところ、今度はLSPDFRを起動するためにEXEの名前を毎回変更する必要がありました。せっかくなので、Epic Games Launcherからの起動、ゲームのロード状況の監視、RAGE Plugin Hookの起動、終了後のファイル名の復元まで、1つのBATファイルにまとめてみました。

# 検証環境

2026年11月27日に、以下の環境で検証しました。

| 項目 | 内容 |
| --- | --- |
| OS | Windows 11 |
| GTA V | Enhanced / Epic Games版 |
| EXEのファイルバージョン | 1.0.1158.16 |
| Script Hook V | Jul 15 2026, v3889.0/1158.13 |
| Enhanced ASI Loader | Mar 22 2025 |
| RAGE Plugin Hook | 1.131.1424.17745（事前確認時） |
| PowerShell | 7.7.0（手動調査時） |
| インストール先 | `F:\GTAVEnhanced` |

:::note warn
本記事はストーリーモードでのMOD利用を前提としています。GTA Onlineでは使用しないでください。ゲームやMODの更新によって動作しなくなる可能性があるため、ファイルを変更する前にバックアップを取ってください。
:::

# Menyooが動かなくなった

まず、PowerShellでゲームフォルダ内のDLLやログの更新日時を確認しました。

```powershell
cd F:\GTAVEnhanced
Get-ChildItem -File |
    Where-Object { $_.Extension -in '.dll','.asi','.log' } |
    Sort-Object LastWriteTime -Descending |
    Format-Table Name, Length, LastWriteTime -AutoSize
```

出力のうち、気になった部分を抜粋します。

| ファイル | サイズ (B) | 更新日時 |
| --- | ---: | --- |
| RagePluginHook.log | 82,304 | 2026/11/27 19:35:01 |
| ScriptHookV.log | 7,836 | 2026/08/18 11:18:09 |
| asiloader.log | 1,256 | 2026/08/18 10:50:19 |
| ScriptHookV.dll | 1,987,072 | 2026/07/15 06:09:49 |
| XInput1_4.dll | 34,816 | 2021/03/16 23:52:57 |
| dinput8.dll | 131,072 | 2015/05/02 14:59:14 |

RAGE Plugin Hookのログは当日更新されていますが、Script Hook VとASI Loaderのログは8月のままでした。

以前の正常動作時のログを確認してみます。

```powershell
Get-Content .\asiloader.log
Get-Content .\ScriptHookV.log -TotalCount 40
```

```text
// GTA V ENHANCED ASI LOADER (build Mar 22 2025)
//     (C) Alexander Blade 2025
LIB: "C:\WINDOWS\system32\xinput1_4.dll" => ...
LOADER: Loading *.asi plugins
ASI: Loading "F:\GTAVEnhanced\Menyoo.asi"
     "Menyoo.asi" => ...
```

Enhanced用のASI Loaderが動いていたことが分かります。それに対して、現在配置されている `XInput1_4.dll` の更新日時は2021年です。LSPDFRのファイルをまとめて配置した際に、別のDLLで上書きしたのではないかと考えました。

## Enhanced版のASI Loader

Alexander Blade製のScript Hook Vでは、Legacy版とEnhanced版で使用するASI Loaderのファイル名が異なります。

| | Legacy | Enhanced |
| --- | --- | --- |
| ASI Loader | `dinput8.dll` | `xinput1_4.dll` |
| Script Hook V | `ScriptHookV.dll` | `ScriptHookV.dll` |

今回の構成では、ASI LoaderがMenyooなどのASIプラグインを読み込み、そのプラグインがScript Hook Vを利用します。

```mermaid
graph TD
    A[GTA V Enhanced] --> B[xinput1_4.dll]
    B --> C[Menyoo.asi]
    B --> D[NativeTrainer.asi]
    C --> E[ScriptHookV.dll]
    D --> E
```

# DLLを再配置する

[Script Hook Vの公式配布ページ](https://www.dev-c.com/gtav/scripthookv/)からZIPを取得し、ゲームを終了した状態で既存のDLLをバックアップします。

```powershell
Rename-Item .\XInput1_4.dll XInput1_4.dll.lspdfr.bak
Copy-Item .\ScriptHookV.dll .\ScriptHookV.dll.backup
```

まず、Enhanced用の `xinput1_4.dll` をゲームフォルダへ配置して起動しました。

```text
Name            LastWriteTime
----            -------------
asiloader.log   2026/11/27 19:47:58
ScriptHookV.log 2026/11/27 19:47:58
```

ログは更新されるようになりました。しかし、Script Hook Vのログは以下の行で止まっていました。

```text
[19:47:58] INIT: Started
```

ゲームを終了し、同じ公式ZIPから `ScriptHookV.dll` も再配置して再起動したところ、今度はMenyooが正常に動作しました。

```text
[19:54:41] INIT: Started
[19:54:41] INIT: Pool 2 extended
[19:54:41] INIT: Pool 4 extended
[19:54:41] INIT: Success, game version is VER_EN_1_0_1158_13
[19:54:42] INIT: Registering script 'Menyoo.asi' (...)
[19:54:42] INIT: Registering additional script thread 'Menyoo.asi' (...)
[19:54:42] INIT: Registering script 'NativeTrainer.asi' (...)
[19:56:06] CORE: Creating threads
[19:56:06] CORE: Created 4 threads (including control)
```

EXEのファイルバージョンは1158.16でしたが、Script Hook Vのログでは1158.13として認識されています。少なくとも今回の環境では、ゲームのダウングレードは必要ありませんでした。

# SHA256で交換前後のDLLを比較する

ここで気になったのが、ScriptHookV.dllのファイルサイズも更新日時も交換前後で同じだったことです。

```powershell
Get-FileHash .\ScriptHookV.dll,
    .\ScriptHookV.dll.backup,
    .\XInput1_4.dll,
    .\XInput1_4.dll.lspdfr.bak -Algorithm SHA256 |
    Format-List
```

| ファイル | SHA256 |
| --- | --- |
| ScriptHookV.dll（交換前） | `126BE57CA9DCA00E471F9DE611766009C900AAD88F89AE6C2926EC62E5AAEB4F` |
| ScriptHookV.dll（交換後） | `126BE57CA9DCA00E471F9DE611766009C900AAD88F89AE6C2926EC62E5AAEB4F` |
| XInput1_4.dll（交換前） | `BD0BA909DE46470E0DDBF88CD72D7CF6F1EB04B709616366692EAEA87B4C0551` |
| XInput1_4.dll（交換後） | `A1A8BDE409ED75D94A0439C37CF881BC354B13C2F8CD32E4BEF3B10F308F1392` |

`XInput1_4.dll` は交換前後で別のバイナリでした。サイズも34,816バイトから133,632バイトに変わっています。一方、`ScriptHookV.dll` はハッシュまで一致しました。

つまり、Script Hook V本体を交換したことで新しいバージョンになったわけではありません。最初の再起動で初期化が止まった理由は特定できていませんが、ASI Loaderが異なるファイルになっていたことは確認できました。

:::note info
同じ症状が出た場合は、まず公式ZIPに含まれるEnhanced用の `xinput1_4.dll` と `ScriptHookV.dll` を確認してみてください。Menyooやゲーム本体を入れ直さずに復旧できるかもしれません。
:::

# LSPDFRと共存させる

Menyooは復旧しましたが、私の環境ではRAGE Plugin Hookを起動するために、次のような手順が必要でした。

1. `GTA5_Enhanced.exe` のコピーを `GTA5.exe` として配置する。
2. Epic Games LauncherからGTA V Enhancedを起動する。
3. ゲームのロード後、コピーした `GTA5.exe` を `GTA5_.exe` にリネームする。
4. `RAGEPluginHook.exe` を起動し、起動済みのゲームに接続させる。
5. プレイ終了後、`GTA5_.exe` を `GTA5.exe` に戻す。

手動で行う場合のコマンドは以下の通りです。コピー元のEXEは変更しません。

```powershell
# 初回のみ（GTA5.exe が存在しないことを確認してから）
Copy-Item .\GTA5_Enhanced.exe .\GTA5.exe

# ゲームのロード後
Rename-Item .\GTA5.exe GTA5_.exe
Start-Process .\RAGEPluginHook.exe

# ゲーム終了後
Rename-Item .\GTA5_.exe GTA5.exe
```

リネームせずにRAGEを起動すると動作しなかったため、この手順を採用しています。RAGE側の内部処理でなぜこの名前の変更が必要になるのかまでは調べられていません。

# BATで起動を自動化する

毎回リネームするのは面倒ですし、終了後に名前を戻し忘れることもあります。

最初はゲームのプロセスを検知してから90秒待機する方式を考えました。しかし、先ほどのログを見ると初期化開始からスクリプトのスレッド生成まで128秒かかっています。プロセス検知時刻とログの初期化開始時刻は必ずしも同じではありませんが、固定の待機時間ではロード状況に対応しにくいと考えました。

そこで、`ScriptHookV.log` に出力される次の行を利用します。

```text
CORE: Launching main() for 'Menyoo.asi'
```

これはMenyooのスクリプト実行開始を示すログです。ゲーム全体のロード完了を保証するものではありませんが、今回の環境では、この行を検知した直後にRAGE Plugin Hookを起動する方式で動作しました。

```mermaid
graph TD
    A[BAT起動] --> B[EXEの確認・復元・コピー]
    B --> C[以前のログを退避]
    C --> D[Epic経由でゲーム起動]
    D --> E[GTAプロセスを検知]
    E --> F{Menyooのmain起動を検知したか}
    F -->|いいえ| G[500ms待機]
    G --> F
    F -->|はい| H[GTA5.exeをGTA5_.exeに変更]
    H --> I[RAGE Plugin Hook起動]
    I --> J[ゲーム終了を監視]
    J --> K[GTA5.exeに復元]
```

ログは500ms間隔で読み取り、対象の行が出現したら追加の固定待機を挟まずに次へ進みます。以前のログを誤検知しないよう、起動前に古いログを別名で退避しています。

## 完成したBATファイル

以下を `GTA5_MOD_Launcher_v2.bat` として保存します。BAT内にPowerShellのコードを埋め込んでいるので、別途 `.ps1` ファイルを用意する必要はありません。

<details><summary>GTA5_MOD_Launcher_v2.bat（クリックして展開）</summary>

```bat
@echo off
title GTA V ENHANCED // MOD CONTROL CENTER
setlocal
set "GTA_LAUNCHER_SELF=%~f0"
powershell.exe -NoProfile -Command "$s=[IO.File]::ReadAllText($env:GTA_LAUNCHER_SELF); $m='#'+' POWERSHELL PAYLOAD'; Invoke-Expression ($s.Substring($s.IndexOf($m)+$m.Length))"
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" echo Launcher failed. Review the message above.
pause
exit /b %RC%
# POWERSHELL PAYLOAD
$ErrorActionPreference = 'Stop'
$root = 'F:\GTAVEnhanced'
$loadTimeout = 600
$log = Join-Path $root 'ScriptHookV.log'
$clock = [Diagnostics.Stopwatch]::StartNew()
function Step($n,$msg) { Write-Host ("  [{0}] " -f $n) -ForegroundColor Cyan -NoNewline; Write-Host $msg -ForegroundColor White }
function Good($msg) { Write-Host "  [ OK ] $msg" -ForegroundColor Green }
function Banner {
    Clear-Host
    Write-Host "  ============================================================" -ForegroundColor DarkCyan
    Write-Host "       G T A   V   / /   E N H A N C E D" -ForegroundColor Cyan
    Write-Host "       M O D   C O N T R O L   C E N T E R       v2.0" -ForegroundColor White
    Write-Host "  ============================================================" -ForegroundColor DarkCyan
    Write-Host "  EPIC  >  SCRIPT HOOK V  >  MENYOO  >  RAGE / LSPDFR" -ForegroundColor DarkGray
    Write-Host "  ROOT: $root" -ForegroundColor Gray
    Write-Host ""
}
Banner
$startTimeout = 300
$exe = Join-Path $root 'GTA5_Enhanced.exe'
$copy = Join-Path $root 'GTA5.exe'
$temp = Join-Path $root 'GTA5_.exe'
$rage = Join-Path $root 'RAGEPluginHook.exe'
$mutex = New-Object System.Threading.Mutex($false, 'Local\GTA5EnhancedModLauncher')
$locked = $false
$renamed = $false
$game = $null
function Get-Game { Get-Process -Name GTA5_Enhanced -ErrorAction SilentlyContinue | Select-Object -First 1 }
function Same-File($a,$b) { (Get-FileHash -LiteralPath $a).Hash -eq (Get-FileHash -LiteralPath $b).Hash }
try {
    try { $locked = $mutex.WaitOne(0) } catch [System.Threading.AbandonedMutexException] { $locked = $true }
    if (!$locked) { throw 'Another launcher is already running.' }
    foreach ($p in @($exe,$rage)) { if (!(Test-Path -LiteralPath $p -PathType Leaf)) { throw "Missing: $p" } }
    if (Get-Game) { throw 'GTA is already running. Exit it before running this launcher.' }
    Step '01/06' 'Checking executable layout...'
    if ((Test-Path -LiteralPath $copy) -and (Test-Path -LiteralPath $temp)) { throw 'Both GTA5.exe and GTA5_.exe exist. Resolve manually; neither will be overwritten.' }
    if (Test-Path -LiteralPath $temp) {
        if (!(Same-File $exe $temp)) { throw 'Stale GTA5_.exe differs from current Enhanced executable. Inspect manually.' }
        Move-Item -LiteralPath $temp -Destination $copy
        Good 'Restored copy from previous run.'
    }
    if (!(Test-Path -LiteralPath $copy)) { Copy-Item -LiteralPath $exe -Destination $copy; Good 'Created GTA5.exe.' }
    elseif (!(Same-File $exe $copy)) { throw 'GTA5.exe differs from current Enhanced executable. Back up and replace the copy manually.' }
    $manifestDir = Join-Path $env:ProgramData 'Epic\EpicGamesLauncher\Data\Manifests'
    $matches = @(Get-ChildItem -LiteralPath $manifestDir -Filter '*.item' -File | ForEach-Object {
        try { $j = Get-Content -LiteralPath $_.FullName -Raw | ConvertFrom-Json; if ($j.InstallLocation -and ([IO.Path]::GetFullPath($j.InstallLocation).TrimEnd('\') -eq $root.TrimEnd('\')) -and $j.AppName) { $j } } catch { }
    })
    if ($matches.Count -ne 1) { throw "Expected one Epic manifest for $root; found $($matches.Count). Check Epic installation metadata." }
    $m = $matches[0]
    $id = if ($m.CatalogNamespace -and $m.CatalogItemId) { "$($m.CatalogNamespace):$($m.CatalogItemId):$($m.AppName)" } else { $m.AppName }
    $uri = 'com.epicgames.launcher://apps/' + [Uri]::EscapeDataString($id) + '?action=launch&silent=true'
    Good 'Executable layout verified.'
    Step '02/06' 'Preparing fresh log and launching Epic...'
    # Preserve previous log so an old readiness marker cannot trigger RAGE.
    if (Test-Path -LiteralPath $log) {
        $archive = "$log.previous.$([DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss')).$([Guid]::NewGuid().ToString('N')).bak"
        Move-Item -LiteralPath $log -Destination $archive -ErrorAction Stop
    }
    Start-Process $uri
    $deadline = (Get-Date).AddSeconds($startTimeout)
    while (!($game = Get-Game)) {
        if ((Get-Date) -gt $deadline) { throw 'GTA startup timed out.' }
        Write-Progress -Activity 'EPIC / GTA startup' -Status ('Elapsed: {0}s' -f [int]$clock.Elapsed.TotalSeconds)
        Start-Sleep -Milliseconds 750
    }
    Write-Progress -Activity 'EPIC / GTA startup' -Completed
    Good "GTA detected (PID $($game.Id))."
    Step '03/06' 'Watching current ScriptHookV.log for Menyoo readiness...'
    $watch = [Diagnostics.Stopwatch]::StartNew()
    $stage = 'Waiting for new log'
    while ($true) {
        if ($game.HasExited) { throw 'GTA exited during loading.' }
        if ($watch.Elapsed.TotalSeconds -ge $loadTimeout) { throw 'Menyoo readiness timed out. RAGE was not launched.' }
        if (Test-Path -LiteralPath $log) {
            $content = $null
            try { $content = Get-Content -LiteralPath $log -Raw -ErrorAction Stop } catch { }
            if ($content) {
                if ($content -match 'INIT: Started') { $stage = 'Script Hook V initializing' }
                if ($content -match 'INIT: Success') { $stage = 'Script Hook V initialized' }
                if ($content -match 'CORE: Created [0-9]+ threads') { $stage = 'Script threads created' }
                if ($content -match "CORE: Launching main\(\) for 'Menyoo\.asi'") { break }
            }
        }
        Write-Progress -Activity 'SCRIPT HOOK V / readiness' -Status ("$stage | {0}s elapsed" -f [int]$watch.Elapsed.TotalSeconds)
        Start-Sleep -Milliseconds 500
    }
    Write-Progress -Activity 'SCRIPT HOOK V / readiness' -Completed
    Good 'Menyoo main() detected. No fixed load delay.'
    Step '04/06' 'Switching executable alias...'
    if ($game.HasExited) { throw 'GTA exited before alias switch.' }
    if (Test-Path -LiteralPath $temp) { throw 'GTA5_.exe already exists.' }
    Move-Item -LiteralPath $copy -Destination $temp
    $renamed = $true
    Good 'GTA5.exe -> GTA5_.exe'
    Step '05/06' 'Launching RAGE Plugin Hook...'
    if ($game.HasExited) { throw 'GTA exited before RAGE launch.' }
    Start-Process -FilePath $rage -WorkingDirectory $root
    Good 'RAGE started (injection success not verified).'
    Write-Host "" 
    Write-Host '  >>> SESSION ACTIVE / Keep this window open <<<' -ForegroundColor Cyan
    while (!$game.HasExited) {
        Write-Progress -Activity 'GTA session / monitoring' -Status ('Elapsed: {0:hh\:mm\:ss}' -f $clock.Elapsed)
        Start-Sleep -Seconds 2
    }
    Write-Progress -Activity 'GTA session / monitoring' -Completed
    Step '06/06' 'GTA exited. Restoring executable alias...'
} catch {
    Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
    $failed = $true
} finally {
    if ($renamed) {
        try {
            if (Test-Path -LiteralPath $copy) { throw 'GTA5.exe already exists; temporary copy preserved.' }
            Move-Item -LiteralPath $temp -Destination $copy
            Good 'Restored GTA5.exe.'
        } catch { Write-Host "RESTORE ERROR: $($_.Exception.Message)" -ForegroundColor Red; $failed = $true }
    }
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
if ($failed) { exit 1 }
Write-Host "  ============================================================" -ForegroundColor DarkCyan
Good ("SESSION COMPLETE | Total {0:hh\:mm\:ss}" -f $clock.Elapsed)
exit 0
```

</details>

## 使い方

`$root = 'F:\GTAVEnhanced'` を自身のインストール先に変更し、ゲームを終了した状態でBATを実行します。Epicのインストール情報から対象のゲームを検索するため、Epic Games版を前提としています。

起動時のファイル確認は以下のようにしています。

| GTA5.exe | GTA5_.exe | 処理 |
| --- | --- | --- |
| あり | なし | コピー元とのハッシュを比較 |
| なし | あり | ハッシュを確認して名前を復元 |
| なし | なし | EnhancedのEXEをコピー |
| あり | あり | 上書きせず停止 |

ゲーム起動のタイムアウトは300秒、Menyooのログ待機は600秒です。二重起動はMutexで防止し、終了時は `finally` でファイル名を復元します。

:::note warn
BATのウィンドウはプレイ終了まで開いたままにしてください。強制終了などでは `finally` が実行されないことがあります。その場合は次回起動時に残ったコピーの復元を試みます。ゲーム更新後にハッシュが一致しない場合は、自動上書きせず停止する仕様です。また、RAGEのプロセス起動は検知できますが、Inject成功そのものを自動判定するコードではありません。
:::

# 実際に動かしてみた

完成したv2のBATを実行したところ、Epic経由の起動からログ監視、リネーム、RAGE Plugin Hookの起動まで自動化でき、LSPDFRとMenyooを利用できました。

少なくとも今回の実機では、固定秒数で待機する必要はありませんでした。今後、Script Hook Vのログ形式やEpicの起動仕様が変わった場合は、監視する文字列や起動処理を見直す必要がありそうです。

# おわりに

Menyooが反応しないという症状でしたが、ログを遡ってみるとASI Loaderの段階で問題が起きていました。ハッシュを比較したことで、Script Hook V本体には変更がなかったことも分かりました。

手動で行っていたEXEのリネームも、ゲームのログを利用すれば自動化できます。これで次回からはBATを実行するだけで遊べるようになりました。

同じようにEnhanced版でLSPDFRとMenyooを使っている方の参考になれば幸いです。

# 参考リンク

- [Script Hook V](https://www.dev-c.com/gtav/scripthookv/)
- [LSPDFR](https://www.lcpdfr.com/)
- [RAGE Plugin Hook](https://ragepluginhook.net/)
