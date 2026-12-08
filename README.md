# kikitoru(聞き取る)

Discord の通話で話した声を、Claude Code に「自分の言葉」として届けます。キーボードの前に居なくても、スマホの Discord から話しかければ、家の Claude Code が動きます。

[English](#english) is at the bottom.

```
あなたの声 ─> Discord の通話 ─> 耳(ボットが聞いて字にする) ─> 受け箱(1行足す) ─> kikitoru(mod) ─> Claude Code の手番
```

入っている物は2つです。

- **kikitoru(本体)**: 受け箱のファイルに足された行を、Claude Code の手番にする mod。ネットワークには出ません
- **耳の見本**([examples/discord](examples/discord)): Discord の通話で、決めた1人の声を字にして、受け箱へ足す Python の台本

返事は、Claude Code の画面に字で出ます。読み上げ(声で返す所)は入っていません。

## 入れ方(Claude Code に任せる)

要る物: Claude Code v2.1.326 以上・Python 3.12・git。確かめたのは Windows 11 です(macOS と Linux は未確認)。

**1. Claude Code に、これを貼ります。**

```
https://github.com/kageyama-ai/kikitoru を clone して、README の「手で入れる」の通りに kikitoru を入れてください。
続けて examples/discord の README の通りに、耳の見本の venv と依存も入れてください。
ボットのトークンと私のユーザー ID は、私が自分で環境変数に入れます。値は聞かないでください。
最後に、受け箱へ試しの1行を足して、このセッションに届く所まで確かめてください。
```

**2. 人の手が要るのは2つだけです。**(押す順は [examples/discord/README.md](examples/discord/README.md))

- Discord の Developer Portal でボットを1つ作って、自分のサーバーへ招く
- ボットのトークンと、自分のユーザー ID を、環境変数に入れる(Claude には見せない)

**3. 話しかけます。**

1. 届けたいセッションで `/reload-plugins`、続けて `/kikitoru here`
2. 耳を起こす(`python discord_ears.py`)。`ready` と出ます
3. Discord の通話に入る。ボットが同じ部屋に入って来ます
4. 話す。Claude Code に手番が始まれば成功です

## 手で入れる

```bash
git clone https://github.com/kageyama-ai/kikitoru
claude plugin marketplace add ./kikitoru
claude plugin marketplace update kikitoru
claude plugin install kikitoru@kikitoru
```

そのあと、開いているセッションの入力欄で `/reload-plugins` を打ちます(または Claude Code を起こし直す)。デスクトップアプリの WSL・SSH のセッションでは mod は動きません。

耳なしで、mod だけを確かめるなら、こうです。

1. 届けたいセッションで `/kikitoru here`(このセッションの ID を札に書きます)
2. 受け箱に1行足す(下の「受け箱に1行足す例」)
3. その文が手番として始まります。手が空いている時で、0.5 秒ほどです。Claude が作業の途中なら、終わるのを待ってから始まります

`/kikitoru status` で、今のファイルの場所と状態が出ます。

つまずいた所を正直に書きます。

- `~/.claude/dev-mods` にフォルダを置いただけでは、手元では読まれませんでした。marketplace として足して install する道は、Windows 11・Claude Code 2.1.335 で通しました
- marketplace を足した後・中身を変えた後は `claude plugin marketplace update` を回さないと、新しい中身が見えませんでした
- シェルから install しただけでは、開いているセッションには入りません。`/reload-plugins` が要ります
- 読まれたかどうかは、ターミナルなら `/plugin` の「mods active」の行で見えます

## 声の他にも使えます

kikitoru が見ているのは、ファイルに足された行だけです。声でなくても、`{"text": "..."}` を1行足せる物なら、何でも繋げます。自分の文字起こし(Whisper・スマホの音声入力など)を持っている人は、耳の見本を使わずに、受け箱へ足すだけで足ります。

## mod の細かい動き

```
あなたの文字起こし ──(1行足す)──> inbox.jsonl ──(0.5秒ごとに見る)──> $.prompt.submit({ text, asUser: true }) ──> 手番
```

- 1行 = `{"text": "届けたい文"}`(UTF-8・行の終わりは改行)。`text` 以外の項目は無視します
- 0.5 秒ごとにファイルの増えた分だけ読みます。同じ回に増えた行は、改行でつないで1つの手番にします
- 受けるセッションは、札のファイル(`session.txt`)に書いた ID の1つだけです。札が無い・空・別の ID の時は何もしません
- セッションが動いている間に届いた文は、手が空くのを待ってから始まります
- 聞き始める前から在った行は出しません(読むのはファイルの末尾から)
- 止める旗が在る間に届いた行は**捨てます**(旗を外しても後から出ません)
- 人が Esc や Stop で止めた直後は、Claude Code が mod からの手番を断ります。その文は持っておき、人が次に何か入力した後に出します
- JSON として読めない行は捨てます

### ファイルの場所

既定では、ホームのフォルダの `.kikitoru` に3つ置きます。

| 役 | 既定の場所 | 設定の名前 |
| :- | :- | :- |
| 受け箱(足していく JSONL) | `~/.kikitoru/inbox.jsonl` | `inbox_file` |
| セッションの札(受ける ID を1行) | `~/.kikitoru/session.txt` | `session_file` |
| 止める旗(在る間は届けない) | `~/.kikitoru/off` | `off_file` |
| 上の3つを置くフォルダ | `~/.kikitoru` | `dir` |

Windows では `~` は `C:\Users\<あなた>` です。場所を変える時は、プラグインの設定(userConfig)で渡します。

- セッションの中で: `/plugin configure kikitoru@kikitoru`
- シェルから入れる時に: `claude plugin install kikitoru@kikitoru --config dir=~/my-inbox`

`inbox_file`・`session_file`・`off_file` は、名前だけならフォルダの中、フルパスならその場所になります。設定を変えると mod は読み込み直されます。

## 受け箱に1行足す例

フォルダは先に作っておきます(`/kikitoru here` を1度打てば出来ます)。

Python:

```python
import json, pathlib; open(pathlib.Path.home() / ".kikitoru" / "inbox.jsonl", "a", encoding="utf-8").write(json.dumps({"text": "こんにちは"}, ensure_ascii=False) + "\n")
```

PowerShell:

```powershell
[IO.File]::AppendAllText("$HOME\.kikitoru\inbox.jsonl", (@{ text = 'こんにちは' } | ConvertTo-Json -Compress) + "`n")
```

bash:

```bash
printf '%s\n' '{"text":"こんにちは"}' >> ~/.kikitoru/inbox.jsonl
```

文の中の `"` や改行は JSON の決まりで逃がしてください(上の Python と PowerShell の例は自動でそうなります)。1行は 1MiB までです。

## 止め方

- 少しの間だけ止める: `/kikitoru off`(止める旗を置く)。戻すのは `/kikitoru on`。手でやるなら `~/.kikitoru/off` という空のファイルを作る/消す
- このセッションで受けるのをやめる: `session.txt` を空にする、または別のセッションで `/kikitoru here`
- mod ごと止める: `/plugin` の Installed から無効にする、または `claude plugin uninstall kikitoru@kikitoru`

## 気を付ける事

- **受け箱に書ける物は、誰でも「あなたの言葉」を出せます。** この mod は書き手を確かめません。受け箱・札・旗のフォルダは、自分だけが書ける場所に置いてください(共有フォルダ・同期フォルダ・ほかの人やほかのプログラムが書ける場所に置かない)
- 繋ぐ書き手は、信用できる物だけにしてください。通話の聞き取りを繋ぐなら、自分の声だけを通す(ほかの人の声・スピーカーから出た音・動画の音を字にして流さない)ようにしてください
- 聞き違いは起きます。「はい」「消して」「送って」のような、取り消せない操作の返事を声で届けるなら、聞き違いでも困らない形にしてください(大事な所は手で打つ、止める旗を使う)
- モデルには、包みなしの本人の言葉として読まれます。Claude Code の中の出どころの印はプラグインのままです(記録にもプラグインの名前が残ります)
- 権限の確認の窓(許可の札)を、この mod が押す事はありません。ただし、Claude がチャットの中で「消していいですか?」と聞いた所へ「はい」が届けば、それは**あなたの返事として通ります**。ここは分けて覚えてください
- `claude -p` のような画面なしのセッションでも、札の ID が合えば届きます
- `@ファイル` の展開や画像の貼り付けは効きません
- mod は、あなたの権限で動くコードです。入れる前に `claude plugin validate <フォルダ>` で、何を呼ぶかを見られます。この mod が呼ぶのは、ファイルの読み書き(上の3つ)・環境変数 `HOME` と `USERPROFILE` の読み取り・タイマー・コマンドの登録・手番の提出だけで、ネットワークには出ません

## ライセンス

MIT(著作者: kageyama-ai)。[LICENSE](LICENSE) を見てください。

## 他の道具との住み分け

作る前に、似た道具を調べました(2026-12-08 の調べ)。先に在る物の方が向く場面が多いです。

| 道具 | 形 | 向く場面 |
| :- | :- | :- |
| Claude Code の `/voice` | 公式の音声入力 | 机の前で、その PC のマイクに話す |
| voicemode | MCP の道具(聞く+読み上げ) | 声で聞いて声で返す会話まで欲しい |
| mcp-voice-hooks | フック(ブラウザのマイク) | 作業の途中に声で割り込みたい |
| openjarvis | Discord の通話 → `claude -p --resume` | Discord から、画面なしで回したい |
| session-bridge など | `asUser: true` で外から手番を入れる mod | 声に限らず、外の入力を届けたい |
| **kikitoru** | 受け箱のファイル → mod → 開いているセッション | 離れた所から、Discord の通話で、今開いているセッションに話す |

うちが負けている所も書きます。

- 読み上げが在りません。返事は画面の字です
- 作業の途中へ割り込めません。手が空くのを待ちます
- 話している人が本人かは、Discord の ID でしか見ていません(声の照らし合わせは無い)
- ボットを作る手間が要ります
- `asUser: true` で手番を入れる mod は、先にいくつも在ります。新しい仕組みではありません

## 確かめた事・確かめていない事

- 確かめた(Windows 11・Claude Code 2.1.335): `claude plugin validate`・marketplace から install・設定なしの既定の場所で、受け箱の1行が手番として届く・`examples/discord/requirements.txt` がまっさらな venv に入る
- 耳の見本も、抜いたこの形のままで Discord に繋いで、声が手番になる所まで1度通しました(Windows 11・GPU)
- 確かめていない: macOS・Linux

---

## English

Talk to Claude Code from a Discord voice channel. kikitoru is a Claude Code mod that delivers lines appended to a local JSONL file (for example your own speech-to-text output) to one open session as your own words. An example "ear" for Discord voice is in [examples/discord](examples/discord). Replies appear as text in Claude Code; text-to-speech is not included.

**Install.** Requires Claude Code v2.1.326 or later. Tested on Windows 11 only (macOS and Linux untested). You can paste this to Claude Code: "Clone https://github.com/kageyama-ai/kikitoru, install it following the README, set up examples/discord, and verify that a test line appended to the inbox reaches this session. I will set the bot token and my user id myself; do not ask for the values." Or by hand:

```bash
git clone https://github.com/kageyama-ai/kikitoru
claude plugin marketplace add ./kikitoru
claude plugin marketplace update kikitoru
claude plugin install kikitoru@kikitoru
```

Then run `/reload-plugins` in the open session. Copying the folder into `~/.claude/dev-mods` alone did not load it for us; adding it as a marketplace and installing did.

**How it works.** Append one line, `{"text": "..."}` (UTF-8, newline-terminated), to `~/.kikitoru/inbox.jsonl`. Every 0.5 seconds the mod reads what was added and starts a turn with `$.prompt.submit({ text, asUser: true })`. If Claude is busy, the turn starts when it becomes idle. Only the session whose id is in `session.txt` receives anything (a headless `claude -p` session too, if its id matches). While the `off` flag file exists, nothing is delivered and lines that arrive meanwhile are discarded. Paths can be changed with the plugin options `dir`, `inbox_file`, `session_file`, `off_file`.

**Use.** Run `/kikitoru here` in the session that should listen, then append a line:

```bash
printf '%s\n' '{"text":"hello"}' >> ~/.kikitoru/inbox.jsonl
```

`/kikitoru off` and `/kikitoru on` pause and resume. `/kikitoru status` shows the paths and the state.

**Be careful.** Anything that can write to the inbox file can speak as you. Keep the folder writable only by you, connect only writers you trust, and remember that transcription mishears. The mod never clicks a permission prompt, but if Claude asks "shall I delete it?" in chat and a "yes" arrives through the inbox, that counts as your answer. Claude Code still records the plugin as the origin of each prompt.

**Where others are better.** The built-in `/voice` (at your desk), voicemode (two-way voice over MCP), mcp-voice-hooks (interrupt mid-task), openjarvis (Discord voice to headless `claude -p`), and several mods that already submit prompts with `asUser: true`. kikitoru has no text-to-speech, cannot interrupt a running turn, and identifies the speaker only by Discord user id.

**License.** MIT, by kageyama-ai.
