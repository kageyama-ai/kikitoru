"""discord_ears.py - Discord の通話の声を字に起こして、kikitoru の受け箱へ1行ずつ足す見本。

  1人(KIKITORU_SPEAKER_ID)の声だけを通す。その人が通話に入ると同じ部屋へ入り、出ると出る。
  声を無音で区切り、faster-whisper で字にして、空でなければ受け箱(JSONL)へ {"text": "..."} を足す。
  録音は残さない。止めるのは Ctrl+C。

  --speak を付けると口も動く: kikitoru の送り箱(outbox.jsonl)に足された返事を声にして、
  同じ通話へ流す(声にするのは kikitoru_mouth.py。この PC の中だけで作る)。
  合成待ちを含め、取得済みの返事を流し終えるまでと、その後 KIKITORU_SPEAK_TAIL_S 秒は、聞く相手の声も聞かない(自分の返事を
  拾って、返事が返事を呼ぶ輪にならないように)。付けなければ、今までどおり聞くだけ。

    python discord_ears.py            聞くだけ(0.1 と同じ)
    python discord_ears.py --speak    聞く+話す

環境変数:
  DISCORD_BOT_TOKEN          ボットのトークン(必須。ファイルにも画面にも書かない)
  KIKITORU_SPEAKER_ID        聞く相手の Discord のユーザー ID(必須。この1人だけ)
  KIKITORU_INBOX             受け箱。既定 ~/.kikitoru/inbox.jsonl
  KIKITORU_LANG              言語。既定 ja
  KIKITORU_WHISPER_MODEL     GPU で使う型。既定 large-v3
  KIKITORU_WHISPER_CPU_MODEL GPU が使えない時の型。既定 small
  KIKITORU_WHISPER_DEVICE    cpu と書くと GPU を試さない
  KIKITORU_CUDA_DLL_DIR      (Windows) cuBLAS/cuDNN の DLL が在るフォルダ。要る時だけ
  (--speak の時だけ)
  KIKITORU_SPEAK_VOLUME      流す声の大きさ。既定 1.0
  KIKITORU_SPEAK_TAIL_S      流し終えてから聞き始めるまでの秒。既定 0.8
  KIKITORU_LISTEN_WHILE_SPEAKING  1 と書くと、流している間も聞く(イヤホンの人向け)
  ほか、送り箱と声の道具の設定は kikitoru_mouth.py の頭を見る

A minimal Discord-voice -> text -> kikitoru inbox example; with --speak it also
reads the kikitoru outbox aloud into the same call. See README.md.
"""
import asyncio
import audioop  # Python 3.13 以上は audioop-lts が同じ名前で入る
import io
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

SPEAK = "--speak" in sys.argv[1:]
SPEAK_VOLUME = float(os.environ.get("KIKITORU_SPEAK_VOLUME") or 1.0)
SPEAK_TAIL_S = float(os.environ.get("KIKITORU_SPEAK_TAIL_S") or 0.8)
LISTEN_WHILE_SPEAKING = (os.environ.get("KIKITORU_LISTEN_WHILE_SPEAKING") or "") == "1"
_quiet_until = 0.0   # この時刻までは聞く相手の声も捨てる(口が話している間)
_speech_batch = False  # 取得済みの返事が残る間は、合成待ちでも耳を閉じる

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
        if _speech_batch or time.time() < _quiet_until:
            _diag["muted"] = _diag.get("muted", 0) + 1
            return  # the mouth is speaking: what comes back now may be its own voice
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
        try:
            deliver(text)
        except Exception as e:  # noqa: BLE001
            log(f"inbox delivery failed: {type(e).__name__}")

    def _watch(self):
        while self.alive:
            time.sleep(0.2)
            try:
                if time.time() - getattr(self, "_dt", 0) > 30:  # 30秒ごとに受信の診断
                    self._dt = time.time()
                    log(f"diag packets={_diag} dave_ready={getattr(_VC[0], 'dave_ready', None) if _VC else None}")
                with self.lock:
                    if self.buf and time.time() - self.last > SILENCE_S:
                        self._flush_locked()
            except Exception as e:  # noqa: BLE001
                log(f"listener watch failed: {type(e).__name__}")

    def cleanup(self):
        self.alive = False


def _speech_current(holder, context):
    if context is None or holder["speech"] is not context:
        return False
    _, vc, channel_id = context
    return (vc.is_connected() and getattr(vc.channel, "id", None) == channel_id)


def _discard_speech(holder):
    """イベントループから呼ぶ。合成中・待機中も、古い部屋の返事を無効にする。"""
    holder["speech"] = None
    holder["generation"] = object()
    vc = holder["vc"]
    if vc:
        try:
            vc.stop()
        except Exception as e:  # noqa: BLE001
            log(f"speak: stop failed: {type(e).__name__}")


def _play(loop, holder, context, pcm):
    """48kHz・ステレオの PCM を1つ流し終えるまで待つ。流している間は聞かない。"""
    global _quiet_until
    _, vc, _ = context
    done = threading.Event()
    cancelled = threading.Event()
    result = ["failed"]
    resume_listening = True

    def after(error):
        if error:
            log(f"speak: playback error: {error}")
        result[0] = "spoke" if not error and _speech_current(holder, context) else "failed"
        done.set()

    def begin():
        if cancelled.is_set() or not _speech_current(holder, context):
            done.set()
            return
        try:
            source = discord.PCMVolumeTransformer(discord.PCMAudio(io.BytesIO(pcm)), volume=SPEAK_VOLUME)
            vc.play(source, after=after)
        except Exception as e:  # noqa: BLE001
            log(f"speak: could not play: {e}")
            done.set()

    if not LISTEN_WHILE_SPEAKING:
        _quiet_until = float("inf")
    try:
        loop.call_soon_threadsafe(begin)
        if done.wait(timeout=len(pcm) / 192000 + 10):
            return result[0]
        # 遅れた begin も再生させない。停止が確認できるまでは耳を戻さない。
        resume_listening = False
        cancelled.set()
        stopped = threading.Event()

        def stop():
            try:
                vc.stop()
                if not vc.is_playing() and not vc.is_paused():
                    stopped.set()
            except Exception as e:  # noqa: BLE001
                log(f"speak: failed to stop timed-out playback: {e}")

        loop.call_soon_threadsafe(stop)
        stopped.wait()
        resume_listening = True
        return "timeout"
    finally:
        if resume_listening and not LISTEN_WHILE_SPEAKING:
            _quiet_until = time.time() + SPEAK_TAIL_S


def mouth(loop, holder):
    """送り箱を見張り、増えた返事を1つずつ声にして、今いる通話へ流す(--speak の時だけ動く)。"""
    global _speech_batch, _quiet_until
    try:
        import kikitoru_mouth as km   # 同じフォルダの部品
        engine = km.pick_engine()
        reader = km.OutboxReader()
    except Exception as e:  # noqa: BLE001
        log(f"speak: initialization failed: {type(e).__name__}; not speaking")
        return
    if engine is None:
        log("speak: no text-to-speech engine (set KIKITORU_TTS=voicevox and start VOICEVOX); not speaking")
        return
    log(f"speak: {engine}, outbox {km.OUTBOX}")
    previous_context = None
    while True:
        try:
            context = holder["speech"]
            if context is not previous_context:
                # 部屋・接続が変わったら、未取得の行も含めて末尾から聞き直す。
                reader = km.OutboxReader()
                previous_context = context
            texts = reader.poll()
            _speech_batch = bool(texts) and not LISTEN_WHILE_SPEAKING
            for text in texts:
                if not _speech_current(holder, context):
                    log("speak: not in a voice channel; an answer was not spoken")
                    break   # この回で取得した残りの返事も捨てる
                t0 = time.time()
                try:
                    pcm = km.wav_to_pcm48(km.synthesize(text, engine))
                except Exception as e:  # noqa: BLE001
                    log(f"failed (synthesis): {e}")
                    continue
                if not _speech_current(holder, context):
                    log("failed (voice channel or connection changed during synthesis)")
                    break
                result = _play(loop, holder, context, pcm)
                log(f"{result} ({len(pcm) / 192000:.1f}s audio, {time.time() - t0:.1f}s incl. synthesis)"
                    + (f": {text}" if result == "spoke" else ""))
        except Exception as e:  # noqa: BLE001
            log(f"speak: watch/playback failed: {type(e).__name__}")
        finally:
            if _speech_batch:
                _quiet_until = max(_quiet_until, time.time() + SPEAK_TAIL_S)
                _speech_batch = False
        time.sleep(0.3)


async def main():
    token = (os.environ.get("DISCORD_BOT_TOKEN") or "").strip()
    if not token or not SPEAKER_ID:
        sys.exit("DISCORD_BOT_TOKEN と KIKITORU_SPEAKER_ID を環境変数に入れてください / set both env vars")
    intents = discord.Intents.default()
    intents.voice_states = True
    client = discord.Client(intents=intents)
    holder = {"vc": None, "speech": None, "generation": object()}
    lock = asyncio.Lock()

    async def join(channel):
        generation = holder["generation"]
        async with lock:
            if holder["generation"] is not generation:
                return False  # ロック待ちの間に、さらに移動・退出した
            try:
                vc = holder["vc"]
                if vc and vc.is_connected():
                    if vc.channel.id != channel.id:
                        _discard_speech(holder)
                        generation = holder["generation"]
                        await vc.move_to(channel)
                else:
                    vc = await channel.connect(cls=voice_recv.VoiceRecvClient)
                    holder["vc"] = vc  # listen が失敗しても退出時に切断できるよう保持
                    _VC[:] = [vc]
                if holder["generation"] is not generation:
                    return False
                if not vc.is_listening():
                    vc.listen(Listener())
                if holder["speech"] is None:
                    holder["speech"] = (object(), vc, channel.id)
                log(f"joined {channel.name}")
                return True
            except Exception as e:  # noqa: BLE001
                _discard_speech(holder)
                log(f"voice join/move failed: {type(e).__name__}")
                return False

    async def leave():
        _discard_speech(holder)
        generation = holder["generation"]
        async with lock:
            if holder["generation"] is not generation:
                return
            vc = holder["vc"]
            holder["vc"] = None
            _VC.clear()
            try:
                if vc and vc.is_connected():
                    try:
                        vc.stop_listening()
                    finally:
                        await vc.disconnect()
                    log("left")
            except Exception as e:  # noqa: BLE001
                log(f"voice leave failed: {type(e).__name__}")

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
            try:
                ch = speaker_channel()
                if ch and await join(ch):
                    break
            except Exception as e:  # noqa: BLE001
                log(f"ready: voice lookup failed: {type(e).__name__}")
            await asyncio.sleep(2)
        else:
            log("ready: the speaker is not in any voice channel yet (waiting for them to join)")

    @client.event
    async def on_voice_state_update(member, before, after):
        try:
            if member.id != SPEAKER_ID:
                return
            if before.channel != after.channel:
                _discard_speech(holder)
            if after.channel and (not before.channel or before.channel.id != after.channel.id):
                await join(after.channel)
            elif before.channel and not after.channel:
                await leave()
        except Exception as e:  # noqa: BLE001
            log(f"voice state update failed: {type(e).__name__}")

    if SPEAK:
        threading.Thread(target=mouth, args=(asyncio.get_running_loop(), holder), daemon=True).start()

    try:
        await client.start(token)
    finally:
        try:
            await leave()
        finally:
            await client.close()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")

    def _preload():   # 最初の一言が型の読み込みで遅れないよう、起動時に先に読む
        global _whisper
        try:
            with _whisper_lock:
                if _whisper is None:
                    _whisper = _load_whisper()
        except Exception as e:  # noqa: BLE001
            log(f"whisper preload failed: {type(e).__name__}; will retry on speech")
    threading.Thread(target=_preload, daemon=True).start()
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
