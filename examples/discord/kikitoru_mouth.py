"""kikitoru_mouth.py - kikitoru の送り箱(outbox.jsonl)に足された返事を、声にする部品。

  discord_ears.py --speak がこれを読み込んで、同じ通話へ流す。
  Discord なしでも、これだけで試せる:

    python kikitoru_mouth.py --check                   使える声の道具を出す
    python kikitoru_mouth.py --say "こんにちは" a.wav   1つ声にして wav に書く(長さと音の大きさを出す)
    python kikitoru_mouth.py --watch out_dir           送り箱を見張り、増えた行を wav にして out_dir に置く

  声にする道具(KIKITORU_TTS で選ぶ):
    sapi      Windows に入っている声(System.Speech)。何も入れなくてよい。Windows だけ
    voicevox  この PC で動いている VOICEVOX のエンジン(既定 http://127.0.0.1:50021)
    auto      (既定)VOICEVOX が居ればそれ、居なければ sapi
  どちらも、この PC の中だけで声を作る。文も声も外のサービスへは送らない。
  VOICEVOX の住所に、この PC(127.0.0.1・localhost・::1)以外を書くと断る。

環境変数:
  KIKITORU_OUTBOX            送り箱。既定 ~/.kikitoru/outbox.jsonl
  KIKITORU_TTS               auto・sapi・voicevox。既定 auto
  KIKITORU_LANG              sapi で声を選ぶ言語。既定 ja
  KIKITORU_SAPI_VOICE        sapi の声の名前(--check で出る名前)。空なら KIKITORU_LANG に合う最初の声
  KIKITORU_SAPI_RATE         sapi の速さ -10〜10。既定 0
  KIKITORU_VOICEVOX_URL      既定 http://127.0.0.1:50021
  KIKITORU_VOICEVOX_SPEAKER  VOICEVOX の話者の番号。既定 3
  KIKITORU_VOICEVOX_SPEED    VOICEVOX の速さ(speedScale)。既定 1.1

The "mouth" half: reads new lines of the kikitoru outbox and turns them into
speech, locally (Windows System.Speech, or a VOICEVOX engine on this machine).
"""
import audioop  # Python 3.13 以上は audioop-lts が同じ名前で入る
import base64
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import wave

OUTBOX = os.path.expanduser(os.environ.get("KIKITORU_OUTBOX") or os.path.join("~", ".kikitoru", "outbox.jsonl"))
TTS = (os.environ.get("KIKITORU_TTS") or "auto").strip().lower()
LANG = os.environ.get("KIKITORU_LANG") or "ja"
SAPI_VOICE = os.environ.get("KIKITORU_SAPI_VOICE") or ""
SAPI_RATE = int(os.environ.get("KIKITORU_SAPI_RATE") or 0)
VOICEVOX_URL = (os.environ.get("KIKITORU_VOICEVOX_URL") or "http://127.0.0.1:50021").rstrip("/")
VOICEVOX_SPEAKER = int(os.environ.get("KIKITORU_VOICEVOX_SPEAKER") or 3)
VOICEVOX_SPEED = float(os.environ.get("KIKITORU_VOICEVOX_SPEED") or 1.1)

CHUNK = 1048576       # 1回に読む送り箱の量の上限
MAX_TEXT = 2000       # これより長い行は頭だけ声にする(mod 側でもう短くしてある)
LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # ループバックからの転送でも、転送先へは接続しない


# プロキシも HTTP リダイレクトも使わない。
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", file=sys.stderr, flush=True)


# ---- 送り箱を読む ----

class OutboxReader:
    """送り箱の増えた行だけを返す。起こす前から在った行は返さない(末尾から読む)。

    mod は送り箱を丸ごと差し替える。大きくなると末尾を残し、先頭の
    _kikitoru_offset に捨てた本文のバイト数を記す。seen はその分も含む位置なので、
    残った既読行を繰り返さず、残った未読行から続ける。旧形式の送り箱も読める。
    """

    def __init__(self, path=OUTBOX):
        self.path = path
        self.seen = None   # ヘッダーを除く通算バイト位置。None = まだ見ていない

    def poll(self):
        try:
            # ヘッダー・大きさ・本文は同じファイルから読む(途中の差し替えに混ぜない)。
            with open(self.path, "rb") as fh:
                first = fh.readline(128)
                base, header = 0, 0
                try:
                    entry = json.loads(first)
                    offset = entry.get("_kikitoru_offset") if isinstance(entry, dict) else None
                    if type(offset) is int and offset >= 0 and first.endswith(b"\n"):
                        base, header = offset, len(first)
                except ValueError:
                    pass  # 普通の本文行、または旧形式
                fh.seek(0, 2)
                end = base + fh.tell() - header
                if self.seen is None:
                    self.seen = end
                    return []
                if end < self.seen:
                    self.seen = base  # 外部で空にした旧形式も読み直す
                self.seen = max(self.seen, base)  # 保持範囲より古い未読分は復元できない
                if end == self.seen:
                    return []
                fh.seek(header + self.seen - base)
                data = fh.read(min(end - self.seen, CHUNK))
        except OSError:
            if self.seen is None:
                self.seen = 0   # まだ無い: 後で出来たら頭から読む
            return []
        cut = data.rfind(b"\n")
        if cut < 0:
            if len(data) >= CHUNK:
                self.seen += len(data)   # 1行が長すぎる: 捨てる
            return []
        self.seen += cut + 1
        texts = []
        for raw in data[:cut + 1].split(b"\n"):
            line = raw.decode("utf-8", "replace").lstrip("﻿").strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            text = entry.get("text") if isinstance(entry, dict) else None
            if isinstance(text, str) and text.strip():
                texts.append(text.strip()[:MAX_TEXT])
        return texts


# ---- 声にする道具 ----

def _is_local(url):
    try:
        parsed = urllib.parse.urlsplit(url)
        return parsed.scheme.lower() in ("http", "https") and (parsed.hostname or "").lower() in LOCAL_HOSTS
    except ValueError:
        return False


def voicevox_alive(timeout=1.0):
    if not _is_local(VOICEVOX_URL):
        return False
    try:
        with _opener.open(VOICEVOX_URL + "/version", timeout=timeout) as r:
            return r.status == 200
    except OSError:
        return False


def voicevox_wav(text):
    if not _is_local(VOICEVOX_URL):
        raise RuntimeError(f"KIKITORU_VOICEVOX_URL は、http(s) のこの PC の住所だけ使えます ({', '.join(LOCAL_HOSTS)})")
    q = urllib.parse.urlencode({"text": text, "speaker": VOICEVOX_SPEAKER})
    req = urllib.request.Request(f"{VOICEVOX_URL}/audio_query?{q}", data=b"", method="POST")
    with _opener.open(req, timeout=30) as r:
        query = json.loads(r.read().decode("utf-8"))
    query["speedScale"] = VOICEVOX_SPEED
    req = urllib.request.Request(f"{VOICEVOX_URL}/synthesis?speaker={VOICEVOX_SPEAKER}",
                                 data=json.dumps(query).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json"})
    with _opener.open(req, timeout=60) as r:
        return r.read()


# 文と出し先は環境変数で渡す(コマンドの行に文を入れないので、引用符や改行で壊れない)
_SAPI_PS = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
  if ($env:KIKITORU_SAPI_MODE -eq 'list') {
    foreach ($v in $s.GetInstalledVoices()) { if ($v.Enabled) { $i = $v.VoiceInfo; "$($i.Name)`t$($i.Culture.Name)" } }
    return
  }
  if ($env:KIKITORU_SAPI_VOICE) { $s.SelectVoice($env:KIKITORU_SAPI_VOICE) }
  else {
    $want = $env:KIKITORU_LANG
    $hit = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq $want } | Select-Object -First 1
    if ($hit) { $s.SelectVoice($hit.VoiceInfo.Name) }
  }
  $s.Rate = [int]$env:KIKITORU_SAPI_RATE
  $text = [IO.File]::ReadAllText($env:KIKITORU_SAPI_IN, [Text.Encoding]::UTF8)
  $fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(48000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Stereo)
  $s.SetOutputToWaveFile($env:KIKITORU_SAPI_OUT, $fmt)
  $s.Speak($text)
} finally { $s.Dispose() }
"""


def _run_sapi(extra_env):
    if os.name != "nt":
        raise RuntimeError("sapi は Windows だけです。KIKITORU_TTS=voicevox を使ってください")
    env = dict(os.environ, KIKITORU_LANG=LANG, KIKITORU_SAPI_VOICE=SAPI_VOICE,
               KIKITORU_SAPI_RATE=str(SAPI_RATE), **extra_env)
    encoded = base64.b64encode(_SAPI_PS.encode("utf-16-le")).decode("ascii")
    return subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                          env=env, capture_output=True, timeout=120,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def sapi_voices():
    r = _run_sapi({"KIKITORU_SAPI_MODE": "list"})
    return [line.split("\t") for line in r.stdout.decode("utf-8", "replace").splitlines() if "\t" in line]


def sapi_wav(text):
    with tempfile.TemporaryDirectory(prefix="kikitoru_") as tmp:
        src = os.path.join(tmp, "in.txt")
        out = os.path.join(tmp, "out.wav")
        with open(src, "w", encoding="utf-8") as fh:
            fh.write(text)
        r = _run_sapi({"KIKITORU_SAPI_IN": src, "KIKITORU_SAPI_OUT": out})
        if r.returncode != 0 or not os.path.exists(out):
            raise RuntimeError("sapi failed: " + r.stderr.decode("utf-8", "replace").strip()[-300:])
        with open(out, "rb") as fh:
            return fh.read()


def pick_engine():
    """使う道具の名前を返す。何も使えなければ None。"""
    if TTS == "voicevox":
        return "voicevox"
    if TTS == "sapi":
        return "sapi"
    if TTS != "auto":
        log(f"KIKITORU_TTS={TTS} is unknown; using auto")
    if voicevox_alive():
        return "voicevox"
    if os.name == "nt":
        return "sapi"
    return None


def synthesize(text, engine):
    """文を wav(バイト列)にする。auto で VOICEVOX が落ちていたら、その回は sapi に替わる。"""
    if engine == "voicevox":
        try:
            return voicevox_wav(text)
        except OSError as e:
            if TTS == "auto" and os.name == "nt":
                log(f"voicevox unavailable ({e}); this line uses sapi")
                return sapi_wav(text)
            raise
    if engine == "sapi":
        return sapi_wav(text)
    raise RuntimeError("no text-to-speech engine")


# ---- Discord へ流す形に揃える ----

def wav_to_pcm48(wav_bytes):
    """wav を Discord の形(48kHz・ステレオ・16bit の PCM)にする。"""
    with wave.open(io.BytesIO(wav_bytes), "rb") as w:
        ch, width, rate = w.getnchannels(), w.getsampwidth(), w.getframerate()
        pcm = w.readframes(w.getnframes())
    if width != 2:
        pcm = audioop.lin2lin(pcm, width, 2)
    if ch == 2 and rate != 48000:
        pcm = audioop.tomono(pcm, 2, 0.5, 0.5)
        ch = 1
    if ch > 2:
        raise RuntimeError(f"{ch} channels are not supported")
    if rate != 48000:
        pcm, _ = audioop.ratecv(pcm, 2, ch, rate, 48000, None)
    if ch == 1:
        pcm = audioop.tostereo(pcm, 2, 1, 1)
    return pcm


def measure(pcm48):
    """長さ(秒)・RMS・最大の振れ(16bit の数)・無音でない所の割合。"""
    sec = len(pcm48) / 192000
    if not pcm48:
        return sec, 0, 0, 0.0
    mono = audioop.tomono(pcm48, 2, 0.5, 0.5)
    frame = 960 * 2   # 20ms
    loud = sum(1 for i in range(0, len(mono), frame) if audioop.rms(mono[i:i + frame], 2) > 300)
    total = max(1, (len(mono) + frame - 1) // frame)
    return sec, audioop.rms(mono, 2), audioop.max(mono, 2), loud / total


def _write_wav(path, pcm48):
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes(pcm48)


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if argv[0] == "--check":
        print(f"outbox: {OUTBOX}")
        print(f"KIKITORU_TTS: {TTS} -> engine: {pick_engine()}")
        print(f"voicevox at {VOICEVOX_URL}: {'reachable' if voicevox_alive() else 'not reachable'}")
        if os.name == "nt":
            for name, culture in sapi_voices():
                print(f"sapi voice: {name} ({culture})")
        return 0
    if argv[0] == "--say" and len(argv) >= 3:
        engine = pick_engine()
        t0 = time.time()
        pcm = wav_to_pcm48(synthesize(argv[1], engine))
        _write_wav(argv[2], pcm)
        sec, rms, peak, loud = measure(pcm)
        print(f"engine={engine} seconds={sec:.2f} rms={rms} peak={peak} voiced={loud:.0%} took={time.time() - t0:.2f}s -> {argv[2]}")
        return 0
    if argv[0] == "--watch" and len(argv) >= 2:
        os.makedirs(argv[1], exist_ok=True)
        engine = pick_engine()
        reader = OutboxReader()
        log(f"watching {OUTBOX} with {engine} (Ctrl+C to stop)")
        n = 0
        while True:
            for text in reader.poll():
                n += 1
                t0 = time.time()
                try:
                    pcm = wav_to_pcm48(synthesize(text, engine))
                except Exception as e:  # noqa: BLE001
                    log(f"synthesis failed: {e}")
                    continue
                path = os.path.join(argv[1], f"say_{n:03d}.wav")
                _write_wav(path, pcm)
                sec, rms, peak, loud = measure(pcm)
                log(f"{path}: {sec:.2f}s rms={rms} peak={peak} voiced={loud:.0%} ({time.time() - t0:.2f}s)")
            time.sleep(0.3)
    print(__doc__)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        pass
