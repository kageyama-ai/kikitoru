# kikitoru(聞き取る)

Discord から Claude Code に話しかける。返事は画面で読むか、通話で聞くか選べます。

Discord の通話で話した声を、Claude Code に「自分の言葉」として届けます。キーボードの前に居なくても、スマホの Discord から話しかければ、家の Claude Code が動きます。0.2.0 から、Claude Code の返事を読み上げて、同じ通話へ返す「口」も入りました。

[English](#english) is at the bottom.

```
あなたの声 ─> Discord の通話 ─> 耳(ボットが聞いて字にする) ─> 受け箱(1行足す) ─> kikitoru(mod) ─> Claude Code の手番
あなたの耳 <─ Discord の通話 <─ 口(ボットが声にして流す) <─ 送り箱(1行足す) <─ kikitoru(mod) <─ Claude Code の返事
                                      --speak で読み上げ       speak=on で書き出し
```

入っている物は2つです。

- **kikitoru(本体)**: 受け箱のファイルに足された行を、Claude Code の手番にする mod。手番の返事は、読み上げ向きに短くして、送り箱のファイルへ1行ずつ足します。ネットワークには出ません
- **耳と口の見本**([examples/discord](examples/discord)): Discord の通話で、決めた1人の声を字にして受け箱へ足す Python の台本。`--speak` を付けると、送り箱の返事を声にして、同じ通話へ流します(声はこの PC の中で作ります)

## 3つの使い方から選べます

入れる時に、どれにするかを選びます。あとから変えられます。

| 使い方 | 向いている人 | mod の設定 `speak` | 見本の起こし方 |
| :- | :- | :- | :- |
| **聞くだけ**(0.1 と同じ・既定) | 返事は画面で読む人 | 空(off) | `python discord_ears.py` |
| **聞く+しゃべる** | 声の仕組みをまだ持っていない人 | `on` | `python discord_ears.py --speak` |
| **書き出すだけ** | もう自分の読み上げを持っている人 | `on` | 起こさない(送り箱を自分の読み上げで読む) |

`speak` が空の間は、mod は返事をどこにも書き出しません。0.1 と同じ「聞くだけ」です。
「書き出すだけ」は、Claude Code の返事が終わるたびに、読み上げ向きに短くした1行を `~/.kikitoru/outbox.jsonl` に足すだけの形です。Discord・ボット・トークン・Python は要りません。ボット作成と Python の手順を飛ばし、下の「手で入れる」で `speak=on` を付けて入れてください。VOICEVOX でも、自分の TTS でも、好きな物でその行を読んでください(`/kikitoru here` で、書き出すセッションを決めます)。

返事は Claude Code の画面に字で出ます。読み上げは返事の頭だけ(既定で 200 字まで)で、コード・表・URL は読みません。運転中に使うなら、画面は車を止めてから見てください。

## 入れ方(Claude Code に任せる)

要る物: Claude Code v2.1.326 以上・git。耳と口の見本を使う時だけ Python 3.12 も要ります。確かめたのは Windows 11 です(macOS と Linux は未確認)。

**1. Claude Code に、これを貼ります。**

```
https://github.com/kageyama-ai/kikitoru を clone して、README の「手で入れる」の通りに kikitoru を入れてください。
入れる前に、使い方を私に聞いてください: 「聞くだけ」「聞く+しゃべる」「書き出すだけ」の3つです。
「聞く+しゃべる」「書き出すだけ」の時は、設定 speak=on を付けて入れてください。
「書き出すだけ」でなければ、続けて examples/discord の README の通りに、耳の見本の venv と依存も入れてください。
ボットのトークンと私のユーザー ID は、私が自分で環境変数に入れます。値は聞かないでください。
最後に /reload-plugins、/kikitoru here の後、「聞くだけ」「聞く+しゃべる」は0.5秒を過ぎてから受け箱へ試しの1行を足して、このセッションに届く所まで確かめてください。
「書き出すだけ」はキーボードで短い返事を頼み、status で書き出しが有効なことと、送り箱に1行増えることを確かめてください。
```

**2. 耳と口の見本を使う時は、人の手が要るのは2つです。**「書き出すだけ」は飛ばします。(押す順は [examples/discord/README.md](examples/discord/README.md))

- Discord の Developer Portal でボットを1つ作って、自分のサーバーへ招く
- ボットのトークンと、自分のユーザー ID を、環境変数に入れる(Claude には見せない)

**3. 話しかけます。**

「書き出すだけ」は、下の「書き出すだけの確認」へ進みます。耳を使う人は `cd kikitoru/examples/discord` へ移動し、[見本の入れ方](examples/discord/README.md#入れ方)で venv と依存を入れてから、次へ進みます。「聞く+しゃべる」は、先に下の「聞く+しゃべるの確認」を通します。

1. 届けたいセッションで `/reload-plugins`、続けて `/kikitoru here`
2. 耳を起こす(`python discord_ears.py`)。返事も声で聞きたい時は `python discord_ears.py --speak`。`ready` と出ます
3. Discord の通話に入る。ボットが同じ部屋に入って来ます
4. 話す。Claude Code に手番が始まれば成功です。`--speak` なら、返事が終わると、ボットがその頭を読み上げます

## 手で入れる

```bash
git clone https://github.com/kageyama-ai/kikitoru
claude plugin marketplace add ./kikitoru
claude plugin marketplace update kikitoru
claude plugin install kikitoru@kikitoru
```

上の最後の行は「聞くだけ」の例です。「聞く+しゃべる」「書き出すだけ」は、代わりに次を使います。

```bash
claude plugin install kikitoru@kikitoru --config speak=on
```

そのあと、開いているセッションの入力欄で `/reload-plugins` を打ちます(または Claude Code を起こし直す)。デスクトップアプリの WSL・SSH のセッションでは mod は動きません。

耳なしで、mod だけを確かめるなら、こうです。

1. 届けたいセッションで `/kikitoru here`(このセッションの ID を札に書きます)
2. 0.5 秒を過ぎてから受け箱に1行足す(下の「受け箱に1行足す例」)。直後の試験文が届かなければ、初回監視が既存行を飛ばした可能性があるので、0.5 秒を過ぎてからもう1行送ります
3. その文が手番として始まります。手が空いている時で、0.5 秒ほどです。Claude が作業の途中なら、終わるのを待ってから始まります

`/kikitoru status` で、今のファイルの場所と状態が出ます。

### 聞く+しゃべるの確認

1. `speak=on` で入れ、`/reload-plugins`、`/kikitoru here`、`/kikitoru status` の順で、送り箱への書き出しが有効か確かめます
2. `cd kikitoru/examples/discord` へ移動し、[見本の入れ方](examples/discord/README.md#入れ方)で venv と依存を入れます。`python kikitoru_mouth.py --say "こんにちは" hello.wav` で WAV ができるか確かめます
3. ボットに **Speak** 権限を付けた通話で、`python discord_ears.py --speak` を試します

### 書き出すだけの確認

ボット作成・トークン・Python・見本の依存導入は要りません。`speak=on` で入れ、`/reload-plugins`、`/kikitoru here`、`/kikitoru status` の後、キーボードで「ひとこと返事して」と頼みます。status に出た送り箱(`outbox.jsonl`)に1行増えれば完了です。

つまずいた所を正直に書きます。

- `~/.claude/dev-mods` にフォルダを置いただけでは、手元では読まれませんでした。marketplace として足して install する道は、Windows 11・Claude Code 2.1.335 で通しました
- marketplace を足した後・中身を変えた後は `claude plugin marketplace update` を回さないと、新しい中身が見えませんでした
- シェルから install しただけでは、開いているセッションには入りません。`/reload-plugins` が要ります
- 読まれたかどうかは、ターミナルなら `/plugin` の「mods active」の行で見えます

## 声の他にも使えます

kikitoru が見ているのは、ファイルに足された行だけです。声でなくても、`{"text": "..."}` を1行足せる物なら、何でも繋げます。自分の文字起こし(Whisper・スマホの音声入力など)を持っている人は、耳の見本を使わずに、受け箱へ足すだけで足ります。

## 口(読み上げ)

0.2.0 で足しました。耳と鏡の形です。

```
手番の終わり ─> kikitoru(mod)が返事を短くする ─> outbox.jsonl に1行 ─> 見本(--speak)が声にする ─> 同じ通話へ流す
```

- 書くのは、札(`session.txt`)のセッションの返事だけです。分身(サブエージェント)の返事・Esc で止めた手番・エラーで終わった手番は書きません
- 書くのは、画面に出る返事の文だけです。道具の出力や、考え中の文は入りません(mod の `turn.complete` の `answer` を使っています)
- 設定 `speak` が `on` の時だけ書きます(既定は書きません)
- 止める旗が在る間は書きません
- 1行 = `{"text": "読み上げる文"}`。受け箱と同じ形です。声にする側は、自分で作っても構いません

### 読み上げ向きに落とす決め

返事は画面向きに書かれているので、そのまま読むと長くて聞きづらいです。送り箱へ書く前に、こう落とします。

| 返事の中の物 | どうするか |
| :- | :- |
| コードのかたまり(```` ``` ```` で囲んだ所) | 読まない |
| 表(`\|` で始まる行) | 読まない |
| URL・画像 | 読まない |
| リンク `[言葉](URL)` | 言葉だけ読む |
| `コード` の印・太字・見出し・箇条書きの印 | 印を外して読む |
| 長い返事 | 頭から `speak_max_chars` 字(既定 200)まで。近くに「。」などの文の終わりが在ればそこで切り、無ければ字数で切って「…」を付ける |
| 落とした後に何も残らない返事(コードだけ、など) | 書かない |

200 字は、ふつうの速さで読んで 30〜40 秒くらいです。変える時は `speak_max_chars` を設定します(上の「ファイルの場所」)。

### 声にする所(見本)

[examples/discord](examples/discord) の `discord_ears.py --speak` が、耳と同じ1つのプロセスで、送り箱を見張って声にします。声の道具は2つから選べて、どちらもこの PC の中だけで声を作ります(文も声も外のサービスへ送りません)。

- **Windows に入っている声**(System.Speech)。何も入れなくても動きます
- **VOICEVOX**。エンジンが `127.0.0.1:50021` で動いていれば、そちらを使います。居なければ Windows の声に替わります

入れ方・設定は [examples/discord/README.md](examples/discord/README.md) の「口」の節です。新しく pip で入れる物はありません。

### 先に言っておく事

- Claude Code で確かめたのは 2.1.335 です。
- 確かめたのは Windows 11 だけです。Windows の声(System.Speech)は Windows にしか無いので、macOS・Linux では VOICEVOX が要ります(macOS・Linux は未確認)
- 読み上げは返事の**頭だけ**です。全部を聞く道具ではありません
- 合成待ちを含め、取得済みの返事を読み上げ終えるまでと、その後 0.8 秒は、耳が聞きません(自分の返事を拾って、返事が返事を呼ぶ輪にならないように)。その間に話した言葉は届きません
- 返事が終わってから声が出るまで、声を作る時間(VOICEVOX で 0.5〜2.5 秒ほど、手元の数)がかかります
- 通話に居ない時に終わった返事は、読みません(後で入っても、古い返事は流れません)
- 送り箱のプロセス間の排他はありません。同じ送り箱へ複数プロセスが同時に書くと、返事を失う可能性があります
- 送り箱が 256 KiB 以上になると、末尾32行(最大64 KiBの範囲)を残して作り直します。それより古い未読分は残りません。先頭の `{"_kikitoru_offset":...}` は削った本文のバイト数です。自作の読み手も、この位置を使って既読分を飛ばす必要があります(見本は対応済み)。`text` の無い行は読み上げません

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

既定では、ホームのフォルダの `.kikitoru` に4つ置きます。

| 役 | 既定の場所 | 設定の名前 |
| :- | :- | :- |
| 受け箱(足していく JSONL) | `~/.kikitoru/inbox.jsonl` | `inbox_file` |
| 送り箱(返事を足していく JSONL) | `~/.kikitoru/outbox.jsonl` | `outbox_file` |
| セッションの札(受ける ID を1行) | `~/.kikitoru/session.txt` | `session_file` |
| 止める旗(在る間は届けない) | `~/.kikitoru/off` | `off_file` |
| 上の4つを置くフォルダ | `~/.kikitoru` | `dir` |

Windows では `~` は `C:\Users\<あなた>` です。場所を変える時は、プラグインの設定(userConfig)で渡します。

- セッションの中で: `/plugin configure kikitoru@kikitoru`
- シェルから入れる時に: `claude plugin install kikitoru@kikitoru --config dir=~/my-inbox`

`inbox_file`・`outbox_file`・`session_file`・`off_file` は、名前だけならフォルダの中、フルパスならその場所になります。設定を変えると mod は読み込み直されます。

これらと送り箱の一時ファイル(`outbox.jsonl.tmp`・`outbox.jsonl.tmp.*` の場所)が重なる設定では、届けるのも書き出すのも止めます。`/kikitoru status` と `/kikitoru here` に重なった設定名を出します。最後の書き出しの失敗も status に出ます(本文は含めません)。

返事の書き出し(送り箱)は、`speak` を `on` にした時だけ動きます。例: `claude plugin install kikitoru@kikitoru --config speak=on`。空なら書き出しません。

読み上げる長さは `speak_max_chars`(既定 200 字・上限 2000 字。超える設定は 2000 に丸める)で変えます。字数で切る時の「…」は別に付きます。例: `claude plugin install kikitoru@kikitoru --config speak_max_chars=80`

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

- 少しの間だけ止める: `/kikitoru off`(止める旗を置く)。届けるのと、新しく送り箱へ書くのを止めます。取得済みの返事は流れます。通話への出力をすぐ止めるには、ボットを **Ctrl+C** で止めてください。戻すのは `/kikitoru on`。手でやるなら `~/.kikitoru/off` という空のファイルを作る/消す
- 読み上げだけ止める: 見本を `--speak` なしで起こし直す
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
- mod は、あなたの権限で動くコードです。入れる前に `claude plugin validate <フォルダ>` で、何を呼ぶかを見られます。この mod が呼ぶのは、ファイルの読み書き(上の4つと、毎回異なる送り箱の書きかけ `outbox.jsonl.tmp.<識別子>`)・環境変数 `HOME` と `USERPROFILE` の読み取り・タイマー・コマンドの登録・手番の提出・本文を含めないデバッグログで、ネットワークには出ません
- **送り箱には、返事の文がそのまま(短くした形で)残ります。** 受け箱と同じく、自分だけが読み書きできる場所に置いてください。読み上げは、通話に居る人みんなに聞こえます。人の居る通話で、見せたくない作業の返事を流さないでください(`/kikitoru off` は新しい書き出しを止めます。取得済みの返事もすぐ止めるにはボットを止めてください)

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

- 読み上げは返事の頭だけです(既定 200 字)。長い説明・コード・表は画面で見てください。voicemode のような、声で行き来する会話向けの作りではありません
- 作業の途中へ割り込めません。手が空くのを待ちます
- 話している人が本人かは、Discord の ID でしか見ていません(声の照らし合わせは無い)
- ボットを作る手間が要ります
- `asUser: true` で手番を入れる mod は、先にいくつも在ります。新しい仕組みではありません

## 確かめた事・確かめていない事

- 確かめた(Windows 11・Claude Code 2.1.335): `claude plugin validate`・marketplace から install・設定なしの既定の場所で、受け箱の1行が手番として届く・`examples/discord/requirements.txt` がまっさらな venv に入る
- 耳の見本も、抜いたこの形のままで Discord に繋いで、声が手番になる所まで1度通しました(Windows 11・GPU)
- 確かめていない: macOS・Linux

0.2.0(口)で確かめた事(Windows 11・Claude Code 2.1.335・2026-12-11):

- 確かめた: `claude plugin validate`(`--strict` も通る)/mod の返事の書き出しを、Claude Code の外で、偽の `$` を作って回した(札のセッションだけ書く・分身と止めた手番は書かない・旗の間は書かない・コードと表と URL を落とす・200 字で切る・送り箱が大きくなったら新しくする)/その mod が書いた送り箱を見本の読み手が拾い、VOICEVOX と Windows の声の両方で wav になる(長さと音の大きさを数で見た)/`--speak` の流す所を、Discord に繋がずに偽の通話で回し、opus に符号化できる事と、流している間は耳が聞かない事を見た
- **確かめていない**: 実際の Claude Code のセッションに入れて、返事が送り箱へ書かれる所/実際の Discord の通話に声が流れる所/macOS・Linux

---

## English

Talk to Claude Code from Discord. Choose whether to read replies on screen or hear them in the call.

Talk to Claude Code from a Discord voice channel. kikitoru is a Claude Code mod that delivers lines appended to a local JSONL file (for example your own speech-to-text output) to one open session as your own words. An example "ear" for Discord voice is in [examples/discord](examples/discord). Since 0.2.0 there is also a "mouth": the listening session's answers are cut down for speech and appended to `~/.kikitoru/outbox.jsonl`, and the Discord example started with `--speak` reads them aloud into the same call, using Windows' built-in voices or a local VOICEVOX engine.

**Install.** Requires Claude Code v2.1.326 or later and git; Python 3.12 is needed only for the Discord example. Tested on Windows 11 only (macOS and Linux untested). You can paste this to Claude Code: "Clone https://github.com/kageyama-ai/kikitoru and ask me to choose listen only, listen and speak, or export only. Install following the README, using speak=on for the last two. For export only, skip Discord, bot, token, Python and example dependencies; reload plugins, select this session with /kikitoru here, check /kikitoru status, ask for a short reply from the keyboard and verify a new outbox line. Otherwise set up examples/discord and, after /kikitoru here and more than 0.5 seconds, verify an inbox test line. I will set the bot token and my user id myself; do not ask for the values." Or by hand:

```bash
git clone https://github.com/kageyama-ai/kikitoru
claude plugin marketplace add ./kikitoru
claude plugin marketplace update kikitoru
claude plugin install kikitoru@kikitoru
```

The last line is for **listen only** (default). For **listen and speak** or **export only**, replace it with:

```bash
claude plugin install kikitoru@kikitoru --config speak=on
```

Then run `/reload-plugins` in the open session. Copying the folder into `~/.claude/dev-mods` alone did not load it for us; adding it as a marketplace and installing did.

**Choose your path.** For listen only, continue from the clone with `cd kikitoru/examples/discord`, follow the [example setup](examples/discord/README.md#english) to create a venv and install its requirements, set the bot token and user ID yourself, then run `python discord_ears.py`. For listen and speak, first select the session with `/kikitoru here` and check `/kikitoru status` says outbox writing is enabled; in the same example folder and venv, run `python kikitoru_mouth.py --say "hello" hello.wav` and verify the WAV before trying `python discord_ears.py --speak` in a channel where the bot has Speak permission. For export only, no Discord, bot, token, Python or example dependencies are needed: install with `speak=on`, run `/reload-plugins`, `/kikitoru here`, `/kikitoru status`, request a short answer from the keyboard and check that one line was added to the outbox.

**How it works.** Append one line, `{"text": "..."}` (UTF-8, newline-terminated), to `~/.kikitoru/inbox.jsonl`. Every 0.5 seconds the mod reads what was added and starts a turn with `$.prompt.submit({ text, asUser: true })`. If Claude is busy, the turn starts when it becomes idle. Only the session whose id is in `session.txt` receives anything (a headless `claude -p` session too, if its id matches). While the `off` flag file exists, nothing is delivered and lines that arrive meanwhile are discarded. Paths can be changed with the plugin options `dir`, `inbox_file`, `outbox_file`, `session_file`, `off_file`.

**Use.** Run `/kikitoru here` in the session that should listen, then append a line:

```bash
printf '%s\n' '{"text":"hello"}' >> ~/.kikitoru/inbox.jsonl
```

Wait more than 0.5 seconds after `here` before the test. If an immediate test line is missed, send another after that delay: the first poll skips existing lines.

`/kikitoru off` and `/kikitoru on` pause and resume delivery and new outbox writes. Replies already fetched can still play; stop the bot with Ctrl+C to stop call output immediately. `/kikitoru status` shows paths, state and the last write failure without reply text. Collisions between the inbox, outbox, session, off flag or reserved outbox `.tmp` / `.tmp.*` paths stop both delivery and writing; `status` and `here` name the conflicting settings.

**Mouth (0.2.0, opt-in).** Nothing is written unless the `speak` option is `on` (`--config speak=on`); left empty, the mod only listens, as 0.1 did. With it on you can run the bundled reader (`discord_ears.py --speak`) or read the outbox with your own text-to-speech. When a turn of the listening session ends with an answer (not a subagent's, not an interrupted or failed turn, not while the off flag exists), the mod takes the answer's visible text (`e.answer` of `turn.complete`; tool output and thinking are not in it), drops code blocks, tables, URLs and images, keeps the words of links and inline code, removes Markdown marks, cuts it to `speak_max_chars` characters (default 200, capped at 2000, plus a possible ellipsis) at a sentence end when one is near, and appends `{"text": "..."}` to the outbox. Since the mods API has no append, the file is rewritten beside itself and moved over in one step; at 256 KiB it retains up to 32 tail lines within 64 KiB and records discarded body bytes in a leading {"_kikitoru_offset":...} line. The bundled reader uses this offset to avoid replaying retained lines; unread lines outside the retained tail are lost. Custom readers must handle the offset and ignore entries without text. Run `python discord_ears.py --speak` to have the same bot speak new lines into the call; it does not listen while processing a fetched batch, including synthesis waits (plus 0.8 s after) so it cannot answer itself. Speech is made on this machine only: Windows System.Speech by default, or VOICEVOX at `127.0.0.1:50021` when it is running (other hosts are refused). Tested on Windows 11 only; the end-to-end path through a real session and a real Discord call is not verified yet in this release.

**Be careful.** Anything that can write to the inbox file can speak as you. Keep the folder writable only by you, connect only writers you trust, and remember that transcription mishears. The mod never clicks a permission prompt, but if Claude asks "shall I delete it?" in chat and a "yes" arrives through the inbox, that counts as your answer. Claude Code still records the plugin as the origin of each prompt.

**Limitations.** Each outbox write uses a different temporary filename, but there is no inter-process lock: concurrent writers to the same outbox can lose replies. On speaker moves or departure, the example stops playback and discards queued replies, checks the original channel and connection again after synthesis and immediately before playback, and stops timed-out playback before resuming listening. VOICEVOX accepts only HTTP(S) loopback URLs, bypasses proxies and refuses redirects. In the diagram above, the return path writes with `speak=on` and reads aloud with `--speak`.

**Where others are better.** The built-in `/voice` (at your desk), voicemode (two-way voice over MCP), mcp-voice-hooks (interrupt mid-task), openjarvis (Discord voice to headless `claude -p`), and several mods that already submit prompts with `asUser: true`. kikitoru speaks only the head of each answer, cannot interrupt a running turn, and identifies the speaker only by Discord user id.

**License.** MIT, by kageyama-ai.
