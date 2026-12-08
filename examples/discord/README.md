# examples/discord — Discord の通話の声を kikitoru へ届ける見本

[English](#english) is at the bottom.

`discord_ears.py` は、Discord の通話に居る**決めた1人**の声を字に起こして、kikitoru の受け箱(`~/.kikitoru/inbox.jsonl`)へ `{"text": "..."}` を1行ずつ足します。あとは kikitoru が、その行を Claude Code の手番にします。

```
あなたの声 ─(Discord の通話)─> ボット ─(無音で区切る)─> faster-whisper ─> inbox.jsonl ─> kikitoru ─> 手番
```

- 聞くのは `KIKITORU_SPEAKER_ID` の1人だけです。ほかの人の声は、ためる前に捨てます
- その人が通話に入ると同じ部屋へ入り、出ると出ます
- 声は出しません(聞くだけ)。録音は残しません。字は受け箱と、起こした端末の画面にだけ出ます
- 毎日使っている橋から、聞く所だけを抜いた物です。抜いたこの形のままで、Windows 11 で1度、通しで動かしました(下の「確かめた事・確かめていない事」)

## 用意する物

- Python 3.12(元の橋が動いているのは 3.12.9・Windows 11)
- git(フォークを pip で入れるのに使います)
- NVIDIA の GPU(無くても動きます。その時は small の型を CPU で回します)
- Discord のボット1つ

### ボットの作り方(要点)

1. [Discord Developer Portal](https://discord.com/developers/applications) で New Application を押し、名前を付ける
2. 左の **Bot** を開き、**Reset Token** でトークンを出して控える(出るのは1度だけ)
3. Privileged Gateway Intents(Presence・Server Members・Message Content)は**どれも要りません**。この見本が使うのは、既定の intent に入っている voice states だけです
4. 左の **OAuth2** → URL Generator で scope は `bot`、権限は **View Channels** と **Connect** を選び、出来た URL を開いて自分のサーバーへ招く(元の橋のボットは声も出すので、もっと広い権限で動いています。この2つだけで足りるかは未確認です)
5. トークンは環境変数 `DISCORD_BOT_TOKEN` へ入れる。ファイル・コード・チャットには書かない

### 自分のユーザー ID の調べ方

Discord の ユーザー設定 → 詳細設定 → **開発者モード** をオンにして、自分の名前を右クリック(スマホは長押し)→ **ユーザー ID をコピー**。数字だけの長い番号です。これを `KIKITORU_SPEAKER_ID` へ入れます。

## 入れ方

```bash
cd examples/discord
python -m venv venv
venv\Scripts\activate          # macOS / Linux: source venv/bin/activate
pip install -r requirements.txt
```

`requirements.txt` の discord.py と discord-ext-voice-recv は、PyPI の本家ではなく**フォーク**です(通話の暗号 DAVE の下で声を受け取るため)。入れる前に、中身を自分で見てください。

## 起こし方

先に kikitoru を入れて、届けたいセッションで `/kikitoru here` を打っておきます(上の階の README)。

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

## 止め方

- 起こした端末で **Ctrl+C**(通話から出て終わります)
- 届けるのだけ止める: kikitoru の `/kikitoru off`(字起こしは続きますが、届いた行は捨てられます)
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

---

## English

`discord_ears.py` is a minimal example that joins a Discord voice channel, transcribes **one chosen person's** voice with faster-whisper, and appends `{"text": "..."}` lines to the kikitoru inbox (`~/.kikitoru/inbox.jsonl`). It is cut down from a bridge that is in daily use, and this trimmed file was run end to end once on Windows 11 (join, receive under DAVE, transcribe on GPU, deliver through kikitoru). macOS and Linux are untested.

**Setup.** Create a bot in the Discord Developer Portal, copy its token, and invite it to your server with the `bot` scope and the View Channels and Connect permissions (no privileged intents are needed). Turn on Developer Mode in Discord and copy your own user ID.

```bash
pip install -r requirements.txt
export DISCORD_BOT_TOKEN='<bot token>'
export KIKITORU_SPEAKER_ID='<your user id>'
python discord_ears.py
```

The bot follows that user into and out of voice channels. Stop it with Ctrl+C. Options: `KIKITORU_INBOX`, `KIKITORU_LANG` (default `ja`), `KIKITORU_SILENCE_S` (default `2.0`, seconds of quiet that end an utterance), `KIKITORU_WHISPER_MODEL` (default `large-v3` on GPU), `KIKITORU_WHISPER_CPU_MODEL` (default `small`), `KIKITORU_WHISPER_DEVICE=cpu`, `KIKITORU_CUDA_DLL_DIR`.

**DAVE.** Discord voice is end-to-end encrypted. The original bridge receives audio with the two forks listed in `requirements.txt` plus `davey` (upstream releases were not tried); read them before you install. If nothing is heard, watch the `diag packets=... dave_ready=...` line printed every 30 seconds.

**Be careful.** Whatever lands in the inbox reaches Claude Code as your own words, so the script only buffers audio that Discord attributes to `KIKITORU_SPEAKER_ID`; do not widen it to everyone in the call. Use headphones, since anything your microphone picks up counts as you. Never publish the bot token. No audio is saved; text goes to the inbox file and the terminal. The stock-phrase filter is Japanese; adapt it for other languages.

**Speed (measured on the original bridge).** large-v3 on GPU (`int8_float16`): about 1.2 s mean per utterance over the last 300 utterances (mean length 4.6 s). small on CPU: one run, 2.0 s for a 6.7 s utterance.
