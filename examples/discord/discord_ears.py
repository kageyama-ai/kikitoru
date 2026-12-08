"""discord_ears.py - Discord の通話の声を字に起こして、kikitoru の受け箱へ1行ずつ足す見本。

  1人(KIKITORU_SPEAKER_ID)の声だけを通す。その人が通話に入ると同じ部屋へ入り、出ると出る。
  声を無音で区切り、faster-whisper で字にして、空でなければ受け箱(JSONL)へ {"text": "..."} を足す。
  声は出さない。録音は残さない。止めるのは Ctrl+C。

環境変数:
  DISCORD_BOT_TOKEN          ボットのトークン(必須。ファイルにも画面にも書かない)
  KIKITORU_SPEAKER_ID        聞く相手の Discord のユーザー ID(必須。この1人だけ)
  KIKITORU_INBOX             受け箱。既定 ~/.kikitoru/inbox.jsonl
  KIKITORU_LANG              言語。既定 ja
  KIKITORU_WHISPER_MODEL     GPU で使う型。既定 large-v3
  KIKITORU_WHISPER_CPU_MODEL GPU が使えない時の型。既定 small
  KIKITORU_WHISPER_DEVICE    cpu と書くと GPU を試さない
  KIKITORU_CUDA_DLL_DIR      (Windows) cuBLAS/cuDNN の DLL が在るフォルダ。要る時だけ

A minimal Discord-voice -> text -> kikitoru inbox example. See README.md.
"""
import asyncio
import audioop  # Python 3.13 以上は audioop-lts が同じ名前で入る
import json
import os
import sys
import threading
import time

import discord
import numpy as np
from discord.ext import voice_recv

INBOX = os.path.expanduser(os.environ.get("KIKITORU_INBOX") or os.path.join("~", ".kikitoru", "inbox.jsonl"))
LANG = os.environ.get("KIKITORU_LANG") or "ja"
GPU_MODEL = os.environ.get("KIKITORU_WHISPER_MODEL") or "large-v3"
CPU_MODEL = os.environ.get("KIKITORU_WHISPER_CPU_MODEL") or "small"
DEVICE = (os.environ.get("KIKITORU_WHISPER_DEVICE") or "").lower()
GPU_DLLS = os.environ.get("KIKITORU_CUDA_DLL_DIR") or ""
SPEAKER_ID = int(os.environ.get("KIKITORU_SPEAKER_ID") or 0)   # 0 = 誰の声も通さない

SILENCE_S = float(os.environ.get("KIKITORU_SILENCE_S", "2.0"))  # これだけ黙ると1つの発話として区切る(短いと、話の途中の間で割れる)
MIN_UTTER_S = 0.4
MAX_UTTER_S = 25.0
BEAM = 5
# Whisper が無音や短い雑音で作る決まり文句(日本語)。言っていない文を届けないために捨てる
HALLUCINATIONS = ("ご視聴ありがとうございました", "お疲れ様でした", "チャンネル登録", "ありがとうございました",
                  "おやすみなさい", "字幕", "【音楽】", "(音楽)")
ALWAYS_DROP = ("ご視聴", "チャンネル登録", "字幕", "【音楽】", "(音楽)", "ご覧いただき")
SHORT_DROP = ("どうぞ",)


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", file=sys.stderr, flush=True)


_inbox_lock = threading.Lock()


def deliver(text):
    """受け箱へ1行足す。kikitoru が読むのは text だけ。"""
    with _inbox_lock:
        os.makedirs(os.path.dirname(INBOX) or ".", exist_ok=True)
        with open(INBOX, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps({"text": text}, ensure_ascii=False) + "\n")


_whisper = None
_whisper_lock = threading.Lock()


def _load_whisper():
    from faster_whisper import WhisperModel
    if DEVICE != "cpu":
        try:
            if GPU_DLLS and os.path.isdir(GPU_DLLS) and hasattr(os, "add_dll_directory"):
                os.add_dll_directory(GPU_DLLS)
                os.environ["PATH"] = GPU_DLLS.replace("/", "\\") + ";" + os.environ.get("PATH", "")
            m = WhisperModel(GPU_MODEL, device="cuda", compute_type="int8_float16")
            log(f"whisper: {GPU_MODEL} on gpu")
            return m
        except Exception as e:  # noqa: BLE001
            log(f"whisper: {GPU_MODEL} on gpu unavailable ({e}), using {CPU_MODEL} on cpu")
    return WhisperModel(CPU_MODEL, device="cpu", compute_type="int8")


def _run_whisper(x16):
    segs, _ = _whisper.transcribe(
        x16, language=LANG, beam_size=BEAM,
        condition_on_previous_text=False, word_timestamps=True, hallucination_silence_threshold=1.5,
        vad_filter=True, vad_parameters=dict(threshold=0.6, min_silence_duration_ms=500,
                                             min_speech_duration_ms=300, speech_pad_ms=300))
    # 無音らしい・自信が低い・同じ字の繰り返し、のどれか1つで、その区間を捨てる
    return "".join(s.text for s in segs if not (s.no_speech_prob > 0.55 or s.avg_logprob < -0.8
                                                or s.compression_ratio > 2.4)).strip()


def transcribe(pcm48_stereo):
    """Discord の音(48kHz・ステレオ・16bit の PCM)を字にする。"""
    global _whisper
    with _whisper_lock:   # 同時に2件届いても読み込みは1回
        if _whisper is None:
            _whisper = _load_whisper()
    mono = audioop.tomono(pcm48_stereo, 2, 0.5, 0.5)
    x = np.frombuffer(mono, np.int16).astype(np.float32) / 32768.0
    x16 = x[::3]  # 48 kHz -> 16 kHz (Discord audio is already band-limited)
    try:
        return _run_whisper(x16)
    except RuntimeError as e:   # GPU の部品・メモリ不足
        log(f"whisper on gpu failed, falling back to {CPU_MODEL}/cpu: {e}")
        from faster_whisper import WhisperModel
        _whisper = WhisperModel(CPU_MODEL, device="cpu", compute_type="int8")
        return _run_whisper(x16)


_VC = []
_diag = {}  # True = 聞く相手の包みの数、False = ほかの包みの数(中身は見ない)


class Listener(voice_recv.AudioSink):
    """Collects the speaker's PCM; a watcher thread cuts it into utterances."""

    def __init__(self):
        super().__init__()
        self.buf = bytearray()
        self.last = 0.0
        self.lock = threading.Lock()
        self.alive = True
        threading.Thread(target=self._watch, daemon=True).start()

    def wants_opus(self):
        return False

    def write(self, user, data):
        mine = getattr(user, "id", None) == SPEAKER_ID
        _diag[mine] = _diag.get(mine, 0) + 1
        if user is None or user.id != SPEAKER_ID:
            return  # nobody else is buffered, transcribed or stored
        with self.lock:
            self.buf += data.pcm
            self.last = time.time()
            if len(self.buf) > MAX_UTTER_S * 48000 * 4:
                self._flush_locked()

    def _flush_locked(self):
        pcm = bytes(self.buf)
        self.buf = bytearray()
        if len(pcm) < MIN_UTTER_S * 48000 * 4:
            return
        threading.Thread(target=self._handle, args=(pcm,), daemon=True).start()

    def _handle(self, pcm):
        t0 = time.time()
        try:
            text = transcribe(pcm)
        except Exception as e:  # noqa: BLE001
            log(f"transcribe failed: {e}")
            return
        sec = len(pcm) / 192000   # 48000 Hz x 2 ch x 2 bytes
        if not text or len(text) < 2:
            log(f"nothing recognized ({sec:.1f}s audio, {time.time() - t0:.1f}s stt)")  # 無音・雑音・自信の低い区間は捨てている
            return
        bare = "".join(c for c in text if c not in " \u3000\n、。！!？?")
        if any(h in text for h in ALWAYS_DROP) or (sec < 1.6 and any(h in text for h in HALLUCINATIONS)) \
                or (sec < 2.5 and bare in SHORT_DROP):
            log(f"dropped likely hallucination ({sec:.1f}s): {text}")
            return
        log(f"heard ({sec:.1f}s audio, {time.time() - t0:.1f}s stt): {text}")
        deliver(text)

    def _watch(self):
        while self.alive:
            time.sleep(0.2)
            if time.time() - getattr(self, "_dt", 0) > 30:  # 30秒ごとに、受け取りの数と暗号(DAVE)の準備を出す
                self._dt = time.time()
                log(f"diag packets={_diag} dave_ready={getattr(_VC[0], 'dave_ready', None) if _VC else None}")
            with self.lock:
                if self.buf and time.time() - self.last > SILENCE_S:
                    self._flush_locked()

    def cleanup(self):
        self.alive = False


async def main():
    token = (os.environ.get("DISCORD_BOT_TOKEN") or "").strip()
    if not token or not SPEAKER_ID:
        sys.exit("DISCORD_BOT_TOKEN と KIKITORU_SPEAKER_ID を環境変数に入れてください / set both env vars")
    intents = discord.Intents.default()
    intents.voice_states = True
    client = discord.Client(intents=intents)
    holder = {"vc": None}
    lock = asyncio.Lock()

    async def join(channel):
        async with lock:
            vc = holder["vc"]
            if vc and vc.is_connected():
                if vc.channel.id == channel.id:
                    return
                await vc.move_to(channel)
                return
            vc = await channel.connect(cls=voice_recv.VoiceRecvClient)
            _VC[:] = [vc]
            if not vc.is_listening():
                vc.listen(Listener())
            holder["vc"] = vc
            log(f"joined {channel.name}")

    async def leave():
        async with lock:
            vc = holder["vc"]
            holder["vc"] = None
            if vc and vc.is_connected():
                vc.stop_listening()
                await vc.disconnect()
                log("left")

    def speaker_channel():
        # without the members intent get_member() is empty, but voice channels know who is in them
        for g in client.guilds:
            for ch in g.voice_channels:
                if any(m.id == SPEAKER_ID for m in ch.members):
                    return ch
        return None

    @client.event
    async def on_ready():
        log("ready")
        # 相手が先に通話に居ても、起動の直後は members が空で見つからない事がある。30秒まで探し直す
        for _ in range(15):
            ch = speaker_channel()
            if ch:
                await join(ch)
                break
            await asyncio.sleep(2)
        else:
            log("ready: the speaker is not in any voice channel yet (waiting for them to join)")

    @client.event
    async def on_voice_state_update(member, before, after):
        if member.id != SPEAKER_ID:
            return
        if after.channel and (not before.channel or before.channel.id != after.channel.id):
            await join(after.channel)
        elif before.channel and not after.channel:
            await leave()

    try:
        await client.start(token)
    finally:
        await leave()
        await client.close()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")

    def _preload():   # 最初の一言が型の読み込みで遅れないよう、起動時に先に読む
        global _whisper
        with _whisper_lock:
            if _whisper is None:
                _whisper = _load_whisper()
    threading.Thread(target=_preload, daemon=True).start()
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
