# examples/discord — Discord の通話の声を kikitoru へ届ける見本(耳と口)

Discord から Claude Code に話しかける。返事は画面で読むか、通話で聞くか選べます。

[English](#english) is at the bottom.

`discord_ears.py` は、Discord の通話に居る**決めた1人**の声を字に起こして、kikitoru の受け箱(`~/.kikitoru/inbox.jsonl`)へ `{"text": "..."}` を1行ずつ足します。あとは kikitoru が、その行を Claude Code の手番にします。

```
あなたの声 ─(Discord の通話)─> ボット ─(無音で区切る)─> faster-whisper ─> inbox.jsonl ─> kikitoru ─> 手番
あなたの耳 <─ Discord の通話 <─ ボット(--speak で読み上げ) <─ outbox.jsonl <─ kikitoru(speak=on で書き出し)
```

- 聞くのは `KIKITORU_SPEAKER_ID` の1人だけです。ほかの人の声は、ためる前に捨てます
- その人が通話に入ると同じ部屋へ入り、出ると出ます
- `--speak` なしでは声を出しません(聞くだけ)。`--speak` を付けると、kikitoru の送り箱の返事を声にして、同じ通話へ流します(下の「口(--speak)」)
- 録音は残しません。字は受け箱と、起こした端末の画面にだけ出ます
- 毎日使っている橋から、聞く所だけを抜いた物です。抜いたこの形のままで、Windows 11 で1度、通しで動かしました(下の「確かめた事・確かめていない事」)

## 用意する物

「書き出すだけ」は、この見本の導入を飛ばせます。Discord・ボット・トークン・Python は要りません。[本体の手で入れる手順](../../README.md#手で入れる)で `claude plugin install kikitoru@kikitoru --config speak=on` を使い、`/reload-plugins`、`/kikitoru here`、`/kikitoru status` の後、キーボードで短い返事を頼み、送り箱に1行増えれば完了です。以下は「聞くだけ」「聞く+しゃべる」の手順です。

- Python 3.12(元の橋が動いているのは 3.12.9・Windows 11)
- git(フォークを pip で入れるのに使います)
- NVIDIA の GPU(無くても動きます。その時は small の型を CPU で回します)
- Discord のボット1つ

### ボットの作り方(要点)

1. [Discord Developer Portal](https://discord.com/developers/applications) で New Application を押し、名前を付ける
2. 左の **Bot** を開き、**Reset Token** でトークンを出して控える(出るのは1度だけ)
3. Privileged Gateway Intents(Presence・Server Members・Message Content)は**どれも要りません**。この見本が使うのは、既定の intent に入っている voice states だけです
4. 左の **OAuth2** → URL Generator で scope は `bot`、権限は **View Channels** と **Connect** を選び、`--speak` を使うなら **Speak** も選んで、出来た URL を開いて自分のサーバーへ招く(元の橋のボットは、もっと広い権限で動いています。この3つだけで足りるかは未確認です)
5. トークンは環境変数 `DISCORD_BOT_TOKEN` へ入れる。ファイル・コード・チャットには書かない

### 自分のユーザー ID の調べ方

Discord の ユーザー設定 → 詳細設定 → **開発者モード** をオンにして、自分の名前を右クリック(スマホは長押し)→ **ユーザー ID をコピー**。数字だけの長い番号です。これを `KIKITORU_SPEAKER_ID` へ入れます。

## 入れ方

先に[本体を clone・導入](../../README.md#手で入れる)します。clone したフォルダの親から、続けて次を実行します。すでに `kikitoru` の中なら `cd examples/discord` です。

```bash
cd kikitoru/examples/discord
python -m venv venv
venv\Scripts\activate          # macOS / Linux: source venv/bin/activate
pip install -r requirements.txt
```

`requirements.txt` の discord.py と discord-ext-voice-recv は、PyPI の本家ではなく**フォーク**です(通話の暗号 DAVE の下で声を受け取るため)。入れる前に、中身を自分で見てください。

## 起こし方

先に kikitoru を入れて、届けたいセッションで `/reload-plugins`、`/kikitoru here` を打っておきます(上の階の README)。「聞くだけ」は既定の `claude plugin install kikitoru@kikitoru`、「聞く+しゃべる」は `claude plugin install kikitoru@kikitoru --config speak=on` です。受け箱へ手で試験文を足す時は here から0.5 秒を過ぎてからにします。直後の文が届かなければ、初回監視が既存行を飛ばすため、0.5 秒を過ぎてからもう1行送ってください。

PowerShell:

```powershell
$env:DISCORD_BOT_TOKEN = "<ボットのトークン>"
$env:KIKITORU_SPEAKER_ID = "<自分のユーザー ID>"
python discord_ears.py
```

bash:

```bash
export DISCORD_BOT_TOKEN='<ボットのトークン>'
export KIKITORU_SPEAKER_ID='<自分のユーザー ID>'
python discord_ears.py
```

`ready` と出たら、自分が通話に入ります(先に入っていても拾います)。`joined <部屋の名前>` と出て、話すと `heard (...)` の行が出ます。

| 環境変数 | 既定 | 中身 |
| :- | :- | :- |
| `DISCORD_BOT_TOKEN` | (必須) | ボットのトークン |
| `KIKITORU_SPEAKER_ID` | (必須) | 聞く相手のユーザー ID(1人) |
| `KIKITORU_INBOX` | `~/.kikitoru/inbox.jsonl` | 受け箱。kikitoru の `inbox_file` を変えた時は合わせる |
| `KIKITORU_LANG` | `ja` | 言語(`en` など) |
| `KIKITORU_SILENCE_S` | `2.0` | 何秒黙ったら1つの発話として区切るか。短くすると返事は早くなりますが、話の途中の間で割れます |
| `KIKITORU_WHISPER_MODEL` | `large-v3` | GPU で使う型 |
| `KIKITORU_WHISPER_CPU_MODEL` | `small` | GPU が使えない時の型 |
| `KIKITORU_WHISPER_DEVICE` | (空) | `cpu` と書くと GPU を試さない |
| `KIKITORU_CUDA_DLL_DIR` | (空) | Windows で cuBLAS/cuDNN の DLL が在るフォルダ |

型は、最初の1回だけ Hugging Face から落ちます(large-v3 は約 3GB)。

## 口(--speak)

`--speak` を付けて起こすと、同じボット・同じプロセスで、聞く+話すをします。

1. 本体を `claude plugin install kikitoru@kikitoru --config speak=on` で入れ、`/reload-plugins`、`/kikitoru here`、`/kikitoru status` で送り箱への書き出しが有効か確かめます
2. このフォルダの venv で `python kikitoru_mouth.py --say "こんにちは" hello.wav` を実行し、WAV ができるか確かめます
3. ボットに **Speak** 権限を付けてから、通話で次を試します

```powershell
python discord_ears.py --speak
```

```
kikitoru(mod)─> ~/.kikitoru/outbox.jsonl ─(0.3秒ごとに見る)─> kikitoru_mouth.py が声にする ─> 48kHz に揃える ─> 通話へ流す
```

- 声にするのは、同じフォルダの `kikitoru_mouth.py` です。新しく pip で入れる物はありません(Discord へ流す所は、耳と同じ discord.py の `PCMAudio` で、ffmpeg は使いません)
- 声の道具は `KIKITORU_TTS` で選びます。`auto`(既定)は、VOICEVOX が居ればそれ、居なければ Windows の声です
- 声は、この PC の中だけで作ります。VOICEVOX の住所は http(s) のループバック(`127.0.0.1`・`localhost`・`::1`)だけ受け付けます。環境変数のプロキシも通さず、HTTP リダイレクトにも従いません
- 合成待ちを含め、取得済みの返事を流し終えるまでと、その後 `KIKITORU_SPEAK_TAIL_S` 秒(既定 0.8)は、聞く相手の声も捨てます。スピーカーから出た読み上げをマイクが拾って、それがまた手番になる輪を防ぐためです。イヤホンで、話しかぶせたい人は `KIKITORU_LISTEN_WHILE_SPEAKING=1`
- ボット自身の声は、元々耳に入りません。耳がためるのは `KIKITORU_SPEAKER_ID` の人の音だけで、ボットの ID ではないからです
- 通話に居ない時に届いた返事は、読まずに捨てます(後で入っても、古い返事は流れません)。送り箱は、起こす前から在った行も読みません
- 返事は1つずつ、前の声が終わってから次を流します
- 話者が移動・退出したら再生を止め、合成中・待機中の古い返事を捨てます。合成後と再生直前にも部屋・接続を確かめます。再生待ちの時間切れでは停止を確認してから耳を戻し、ログは `spoke` / `failed` / `timeout` に分けます

| 環境変数 | 既定 | 中身 |
| :- | :- | :- |
| `KIKITORU_OUTBOX` | `~/.kikitoru/outbox.jsonl` | 送り箱。kikitoru の `outbox_file` を変えた時は合わせる |
| `KIKITORU_TTS` | `auto` | `auto`・`sapi`(Windows の声)・`voicevox` |
| `KIKITORU_SAPI_VOICE` | (空) | Windows の声の名前。空なら `KIKITORU_LANG` に合う最初の声 |
| `KIKITORU_SAPI_RATE` | `0` | Windows の声の速さ(-10〜10) |
| `KIKITORU_VOICEVOX_URL` | `http://127.0.0.1:50021` | VOICEVOX のエンジン(この PC の中だけ) |
| `KIKITORU_VOICEVOX_SPEAKER` | `3` | VOICEVOX の話者の番号 |
| `KIKITORU_VOICEVOX_SPEED` | `1.1` | VOICEVOX の速さ |
| `KIKITORU_SPEAK_VOLUME` | `1.0` | 流す声の大きさ |
| `KIKITORU_SPEAK_TAIL_S` | `0.8` | 流し終えてから聞き始めるまでの秒 |
| `KIKITORU_LISTEN_WHILE_SPEAKING` | (空) | `1` で、流している間も聞く |

Discord なしで、声になるかだけ確かめる:

```powershell
python kikitoru_mouth.py --check                       # 使える声の道具と、Windows の声の名前
python kikitoru_mouth.py --say "こんにちは" hello.wav   # 1つ声にして wav に書く
python kikitoru_mouth.py --watch out                   # 送り箱を見張り、増えた行を out フォルダに wav で置く
```

VOICEVOX の声を配信や動画で流す時は、キャラクターごとの利用規約(「VOICEVOX:キャラクター名」の表記など)に従ってください。Windows の日本語の声(Haruka)は、Windows の設定で日本語の音声を入れてあると使えます。

## 止め方

- 起こした端末で **Ctrl+C**(通話から出て終わります)
- 読み上げだけ止める: `--speak` なしで起こし直す。送り箱へ書くのも止めるなら `/kikitoru off`
- 届けるのと新しい書き出しを止める: kikitoru の `/kikitoru off`(字起こしは続きますが、届いた行は捨てられます)。取得済みの返事は流れます。通話への出力をすぐ止めるには、ボットを **Ctrl+C** で止めてください
- 通話から自分が出ると、ボットも出ます。プログラムは残って、次に入るのを待ちます

## 気を付ける事

- **聞く相手は1人に絞ってあります。** 受け箱に入った文は、Claude Code に「あなたの言葉」として届きます。通話に居るほかの人の声まで字にすると、その人が言った事があなたの指図になります。`KIKITORU_SPEAKER_ID` を外す・全員にする、という直しはしないでください
- 絞っているのは「Discord がその人の声だと言っている音」です。あなたのマイクが拾った音(スピーカーから出た動画の声、隣の人の声)は、あなたの声として届きます。イヤホンを使ってください
- **ボットのトークンを公開しない。** トークンを持った人は、そのボットに成りすませます。コード・設定のファイル・リポジトリ・画面の写しに入れない。漏れたら Developer Portal で Reset Token
- ボットは、あなたと同じサーバーに居る事になります。信用できるサーバー(自分だけのサーバーが一番)で使ってください
- 録音は残しません。ただし字は、受け箱のファイルと端末の画面(`heard` の行)に残ります。受け箱は自分だけが書ける場所に置いてください
- 聞き違いは起きます。取り消せない操作の返事を声で届けない(上の階の README の「気を付ける事」)

### 無音の作り話を捨てる仕掛け

Whisper は、無音や短い雑音から、言っていない文を作ります。元の橋で効いた物をそのまま入れてあります。

- 区間ごとに `no_speech_prob > 0.55`・`avg_logprob < -0.8`・`compression_ratio > 2.4` の**どれか1つ**で捨てる(本家の「両方そろったら」は、自信満々の作り話を通しました)
- VAD(`threshold=0.6`・`min_silence_duration_ms=500`・`min_speech_duration_ms=300`・`speech_pad_ms=300`)と `hallucination_silence_threshold=1.5`
- 決まり文句(「ご視聴ありがとうございました」など)の一覧。日本語向けです。ほかの言語では、自分の記録に出た物へ書き換えてください
- `initial_prompt` と `hotwords` は入れていません。入れると、無音の時にその文や語の並びがそのまま字になって届きました

## GPU と速さの目安

元の橋の記録に在る実測だけ書きます(Windows 11・RTX 3080 と GTX 1660 Ti が載った PC。どちらで回ったかは記録に無い)。

- large-v3・GPU・`int8_float16`: 直近 300 件の発話(平均 4.6 秒)で、字に起こす時間は 平均 1.2 秒・中央 1.1 秒・9割が 1.9 秒以内・最長 4.0 秒。この数字には元の橋だけの処理(`initial_prompt` つき。300 件のうち 12 件は別の認識器も続けて呼んでいる)が入っています
- 型の読み込みは約 8 秒(だから起動の時に先に読みます)
- small・CPU・`int8`: この見本の `transcribe()` を1回だけ回して、6.7 秒の声に 2.0 秒(読み込みは別に約 2.6 秒)。1件だけの数字です
- 黙ってから区切るまでが 2.0 秒(`KIKITORU_SILENCE_S`)、kikitoru が受け箱を見るのが 0.5 秒ごとなので、話し終えてから手番が始まるまでは、上にそれが足されます

## うまく行かない時

元の橋でつまずいた所です。

- **入れたのに何も聞こえない(`heard` が出ない)**: 30 秒ごとに出る `diag packets={True: n, False: m} dave_ready=...` を見ます。`True` が自分の声の包みの数です。数が増えない・`dave_ready` が `False` のままなら、通話の暗号(DAVE)の所です。元の橋は、`requirements.txt` のフォーク2つ(DAVE の下で受け取れる物)と `davey` で動いています。本家の版で受け取れるかは試していません。`pip list` で3つの版を確かめてください
- **先に通話に居たのに入って来ない**: 起動の直後は、部屋に居る人の一覧が空の事があります。30 秒まで探し直します。それでも来なければ、通話に入り直してください
- **GPU で動かない**: `whisper: ... on gpu unavailable (...)` と出て、small の CPU に替わります。元の橋は Windows で、cuBLAS・cuDNN の DLL を別の環境から借りて動かしています。DLL の在るフォルダ(PyTorch を入れた環境の `torch/lib` など)を `KIKITORU_CUDA_DLL_DIR` に入れます
- **途中で GPU のメモリが足りなくなる**: その回から small の CPU に替わって続きます(`whisper on gpu failed`)
- **言っていない文が届く**: 上の「無音の作り話を捨てる仕掛け」。`dropped likely hallucination` の行と、届いた文を見比べて、一覧に足します
- **話の途中で切れて、別々の手番になる**: 既定では 2.0 秒黙ると区切ります。`KIKITORU_SILENCE_S` を 3 などに延ばしてください。元の橋は、文の途中で終わった短い発話を数秒待って次とつなぐ処理を足していますが、この見本には入れていません
- **opus・ffmpeg**: 元の橋の記録に、この2つでつまずいた跡はありません。Windows では discord.py に libopus の DLL が付いて来ます。ffmpeg は使いません(声を出さないので)。macOS・Linux では試していません

## 確かめた事・確かめていない事

- 確かめた(Windows 11・Python 3.12・2026-12-08): `pip install -r requirements.txt` がまっさらな venv に入る/この見本のままで Discord に繋ぐ(通話に入る・DAVE の下で声を受け取る・large-v3 を GPU で回して字にする・受け箱に1行足す・kikitoru が手番にする)/ほかの人の ID の音はためない
- その時に着いた最初の一言は「覚えている 覚えているよ エンジェステ」でした。言ったのは「聞こえている? 聞こえているよ、返事して」です。素の Whisper は、このくらい聞き違えます
- その時に転んだ所: GPU は在るのに cuBLAS の DLL が見つからず、small の CPU に替わって、**全部の声が「字にならず」で捨てられました**。`whisper on gpu failed` と `nothing recognized` の行が出たら、`KIKITORU_CUDA_DLL_DIR` を入れるか、`KIKITORU_WHISPER_CPU_MODEL` を `medium` などに上げてください
- **確かめていない**: 出る・入り直す・Ctrl+C で出る所、Python 3.13、macOS・Linux
- 口(`--speak`・2026-12-11): 確かめたのは、Discord に繋がない所だけです。`kikitoru_mouth.py` で VOICEVOX と Windows の声の両方が wav になる/mod が書いた送り箱の行を拾って声にする/偽の通話相手に流して opus に符号化できる/流している間と 0.8 秒の間は、聞く相手の声も捨てる。**実際の通話に声が流れる所は、まだ確かめていません**

---

## English

Talk to Claude Code from Discord. Choose whether to read replies on screen or hear them in the call.

`discord_ears.py` is a minimal example that joins a Discord voice channel, transcribes **one chosen person's** voice with faster-whisper, and appends `{"text": "..."}` lines to the kikitoru inbox (`~/.kikitoru/inbox.jsonl`). It is cut down from a bridge that is in daily use, and this trimmed file was run end to end once on Windows 11 (join, receive under DAVE, transcribe on GPU, deliver through kikitoru). macOS and Linux are untested.

**Choose a mode.** For listen only, install the mod with `claude plugin install kikitoru@kikitoru` (default). For listen and speak, use `claude plugin install kikitoru@kikitoru --config speak=on` instead. For export only, no Discord, bot, token, Python or example dependencies are needed: follow the [root install instructions](../../README.md#english) with `speak=on`, run `/reload-plugins`, `/kikitoru here`, `/kikitoru status`, request a short reply from the keyboard, and check for a new outbox line. Skip the rest of this setup.

**Setup for Discord.** After cloning and installing the mod as described in the root README, continue from the clone's parent with `cd kikitoru/examples/discord` (or `cd examples/discord` if already inside the clone), create a venv and activate it (`python -m venv venv`, then `source venv/bin/activate` on macOS/Linux or `venv\Scripts\activate` on Windows). Create a bot in the Discord Developer Portal, copy its token, and invite it to your server with the `bot` scope and the View Channels and Connect permissions (no privileged intents are needed). Turn on Developer Mode in Discord and copy your own user ID. In the target Claude Code session run `/reload-plugins` and `/kikitoru here`. Wait more than 0.5 seconds before appending a manual inbox test; if an immediate test is missed, send another after the delay because the first poll skips existing lines.

```bash
pip install -r requirements.txt
export DISCORD_BOT_TOKEN='<bot token>'
export KIKITORU_SPEAKER_ID='<your user id>'
python discord_ears.py
```

The bot follows that user into and out of voice channels. Stop it with Ctrl+C. Options: `KIKITORU_INBOX`, `KIKITORU_LANG` (default `ja`), `KIKITORU_SILENCE_S` (default `2.0`, seconds of quiet that end an utterance), `KIKITORU_WHISPER_MODEL` (default `large-v3` on GPU), `KIKITORU_WHISPER_CPU_MODEL` (default `small`), `KIKITORU_WHISPER_DEVICE=cpu`, `KIKITORU_CUDA_DLL_DIR`.

**Mouth (`--speak`).** `python discord_ears.py --speak` also watches the kikitoru outbox (`~/.kikitoru/outbox.jsonl`, `KIKITORU_OUTBOX`) and speaks each new line into the same call with `discord.PCMAudio` (no ffmpeg, nothing new to install). Speech is made locally by `kikitoru_mouth.py`: `KIKITORU_TTS=auto` (default) uses a VOICEVOX engine at `127.0.0.1:50021` when it answers, else Windows System.Speech (`sapi`). Non-local VOICEVOX URLs are refused and proxies are bypassed. While processing a fetched batch, including synthesis waits, and for `KIKITORU_SPEAK_TAIL_S` (0.8 s) after, the speaker's audio is dropped so the bot cannot answer itself; set `KIKITORU_LISTEN_WHILE_SPEAKING=1` to keep listening. Answers that arrive while the bot is not in a call are dropped. Invite the bot with the Speak permission too. `python kikitoru_mouth.py --check | --say TEXT out.wav | --watch DIR` tests speech without Discord. Only the offline parts were tested so far (Windows 11); playback into a real call is not verified yet.

**DAVE.** Discord voice is end-to-end encrypted. The original bridge receives audio with the two forks listed in `requirements.txt` plus `davey` (upstream releases were not tried); read them before you install. If nothing is heard, watch the `diag packets=... dave_ready=...` line printed every 30 seconds.

**Verify speech in order.** After installing with `--config speak=on`, run `/reload-plugins`, `/kikitoru here`, then `/kikitoru status` to confirm outbox writing is enabled. In this folder's venv, run `python kikitoru_mouth.py --say "hello" hello.wav` and verify the WAV before trying `python discord_ears.py --speak` in a voice channel with the bot's Speak permission. The return path is `speak=on` to write and `--speak` to read aloud. VOICEVOX accepts HTTP(S) loopback URLs only and refuses redirects. Speaker moves and departures stop current playback and discard queued replies; channel and connection are checked after synthesis and immediately before playback. Playback timeouts stop playback before listening resumes, and logs distinguish `spoke`, `failed` and `timeout`.

**Stop.** `/kikitoru off` stops delivery and new outbox writes; replies already fetched can still play. Stop the bot with Ctrl+C to stop call output immediately. Restart without `--speak` for listen only. `/kikitoru on` resumes delivery and writing.

**Be careful.** Whatever lands in the inbox reaches Claude Code as your own words, so the script only buffers audio that Discord attributes to `KIKITORU_SPEAKER_ID`; do not widen it to everyone in the call. Use headphones, since anything your microphone picks up counts as you. Never publish the bot token. No audio is saved; text goes to the inbox file and the terminal. The stock-phrase filter is Japanese; adapt it for other languages.

**Speed (measured on the original bridge).** large-v3 on GPU (`int8_float16`): about 1.2 s mean per utterance over the last 300 utterances (mean length 4.6 s). small on CPU: one run, 2.0 s for a 6.7 s utterance.
