"""Text-to-speech with word timings, trying free engines in order."""

from __future__ import annotations

import asyncio
import os
import re
import subprocess
import sys
import wave
from dataclasses import dataclass
from pathlib import Path

from .media import probe_duration, run_ffmpeg

CACHE = Path(__file__).resolve().parent.parent / ".cache"
PIPER_DIR = CACHE / "piper"
KOKORO_DIR = CACHE / "kokoro"
KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
KOKORO_FILES = ("kokoro-v1.0.onnx", "voices-v1.0.bin")


@dataclass
class Word:
    text: str
    start: float  # seconds
    end: float
    speaker: str | None = None


@dataclass
class Turn:
    speaker: str
    start: float
    end: float
    text: str = ""


LINE_GAP = 0.18  # seconds of silence between two characters' lines


engines_used: list[str] = []  # every engine that spoke a line in this run, in order (see episode.render)


def synthesize(
    text: str, work_dir: Path, cfg: dict, voice: dict | None = None, name: str = "voice"
) -> tuple[Path, list[Word]]:
    """Speak `text`; return the audio file and when each word is said.

    `voice` overrides the voice settings from config.yaml (used for characters).
    """
    vcfg = {**cfg.get("voice", {}), **(voice or {}), "_name": name}
    errors = []
    engines = vcfg.get("engines", ["edge", "kokoro", "piper"])
    if os.environ.get("SHORTS_VOICES"):  # e.g. SHORTS_VOICES=espeak for offline testing
        engines = os.environ["SHORTS_VOICES"].split(",")
    for engine in engines:
        try:
            fn = {"edge": _edge, "kokoro": _kokoro, "piper": _piper, "espeak": _espeak,
                  "chatterbox": _chatterbox}[engine]
        except KeyError:
            errors.append(f"{engine}: unknown engine")
            continue
        try:
            audio, words = fn(text, work_dir, vcfg)
            if vcfg.get("effect"):
                audio = _effect(audio, vcfg["effect"])
            engines_used.append(engine)
            if name == "voice" or name.endswith("00"):
                print(f"  voice: {engine}")
            return audio, words
        except Exception as e:  # try the next engine
            errors.append(f"{engine}: {e}")
            print(f"  voice engine '{engine}' failed: {e}", file=sys.stderr)
    raise RuntimeError("every voice engine failed:\n  " + "\n  ".join(errors))


# Voice effects (owner, Dec 20: a more medieval wizard). `effect:` in a voice setting.
EFFECTS = {
    "hall": "aresample=44100,aecho=0.8:0.75:55|110:0.22|0.12,bass=g=3:f=120",          # a storyteller in a stone hall
    "deep_hall": "aresample=44100,asetrate=44100*0.94,aresample=44100,atempo=1.0638,"   # a shade deeper, same speed
                 "aecho=0.8:0.75:55|110:0.22|0.12,bass=g=4:f=110",
}


def _effect(audio: Path, name: str) -> Path:
    import subprocess
    out = audio.with_name(audio.stem + f"-{name}.wav")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(audio), "-af", EFFECTS[name],
                    "-ar", "44100", str(out)], check=True)
    return out


_edge_down = False  # set once Edge has failed even after waiting
_edge_waited = 0.0  # seconds spent waiting on Edge in this run
EDGE_RETRY_WAITS = (5, 20, 60, 120)  # Microsoft's server sometimes refuses a voice for a few minutes
EDGE_WAIT_BUDGET = 300  # never spend more than this per run waiting for Edge


def _edge(text: str, work_dir: Path, vcfg: dict) -> tuple[Path, list[Word]]:
    """Edge with patience: retry with growing pauses before giving up on the voice."""
    global _edge_down, _edge_waited
    import time

    if _edge_down:  # stay on the fallback for the rest of this run so one video never mixes voices
        raise RuntimeError("edge unavailable earlier in this run")
    waits = EDGE_RETRY_WAITS
    for attempt in range(len(waits) + 1):
        try:
            return _edge_once(text, work_dir, vcfg)
        except Exception as e:
            if attempt == len(waits) or _edge_waited + waits[attempt] > EDGE_WAIT_BUDGET:
                _edge_down = True
                raise
            print(f"  edge voice busy ({e}); trying again in {waits[attempt]} s", file=sys.stderr)
            time.sleep(waits[attempt])
            _edge_waited += waits[attempt]


def _edge_once(text: str, work_dir: Path, vcfg: dict) -> tuple[Path, list[Word]]:
    import edge_tts

    out = work_dir / f"{vcfg['_name']}.mp3"
    words: list[Word] = []

    async def run():
        comm = edge_tts.Communicate(
            text,
            vcfg.get("edge_voice", "en-US-AndrewNeural"),
            rate=vcfg.get("edge_rate", "+0%"),
            pitch=vcfg.get("edge_pitch", "+0Hz"),
            boundary="WordBoundary",
        )
        with out.open("wb") as f:
            async for chunk in comm.stream():
                if chunk["type"] == "audio":
                    f.write(chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    start = chunk["offset"] / 1e7
                    words.append(Word(chunk["text"], start, start + chunk["duration"] / 1e7))

    asyncio.run(run())
    if not words or out.stat().st_size == 0:
        raise RuntimeError("no audio returned")
    return out, _attach_punctuation(text, words)


_kokoro_model = None


def _kokoro(text: str, work_dir: Path, vcfg: dict) -> tuple[Path, list[Word]]:
    """Kokoro: free open-source neural voice that runs on the machine itself."""
    global _kokoro_model
    if _kokoro_model is None:
        import requests
        from kokoro_onnx import Kokoro

        KOKORO_DIR.mkdir(parents=True, exist_ok=True)
        for name in KOKORO_FILES:
            target = KOKORO_DIR / name
            if not target.exists():
                print(f"  downloading voice model {name}…")
                with requests.get(KOKORO_URL + name, stream=True, timeout=120) as r:
                    r.raise_for_status()
                    tmp = target.with_suffix(".part")
                    with tmp.open("wb") as f:
                        for block in r.iter_content(1 << 20):
                            f.write(block)
                    tmp.rename(target)
        _kokoro_model = Kokoro(str(KOKORO_DIR / KOKORO_FILES[0]), str(KOKORO_DIR / KOKORO_FILES[1]))

    voice = vcfg.get("kokoro_voice", "am_michael")
    lang = "en-gb" if voice.startswith("b") else "en-us"
    samples, rate = _kokoro_model.create(text, voice=voice, speed=vcfg.get("kokoro_speed", 1.0), lang=lang)
    out = work_dir / f"{vcfg['_name']}.wav"
    pcm = (samples.clip(-1, 1) * 32767).astype("<i2").tobytes()
    with wave.open(str(out), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(pcm)
    return out, estimate_word_times(text, len(samples) / rate)


ROOT = Path(__file__).resolve().parent.parent
_chatterbox_proc: dict = {}


def _chatterbox(text: str, work_dir: Path, vcfg: dict) -> tuple[Path, list[Word]]:
    """Chatterbox (open source, MIT): reads in the voice of a reference recording
    (`chatterbox_ref`, e.g. the owner's designed wizard voice). Runs as a separate
    worker in its own Python environment (tools/chatterbox_worker.py)."""
    import json
    kind = vcfg.get("chatterbox_model", "standard")
    proc = _chatterbox_proc.get(kind)
    if proc is None or proc.poll() is not None:
        py = Path(os.environ.get("CHATTERBOX_PYTHON", ROOT / ".venv-chatterbox" / "bin" / "python"))
        if not py.exists():
            raise RuntimeError(f"chatterbox isn't installed ({py} missing)")
        proc = subprocess.Popen([str(py), str(ROOT / "tools" / "chatterbox_worker.py"), kind],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        hello = proc.stdout.readline()
        if not hello:
            raise RuntimeError("chatterbox worker didn't start")
        _chatterbox_proc[kind] = proc
    out = work_dir / f"{vcfg['_name']}.wav"
    req = {"text": text, "out": str(out.resolve()),
           "ref": str((ROOT / vcfg.get("chatterbox_ref", "assets/voices/wizard-designed.mp3")).resolve()),
           "exaggeration": vcfg.get("chatterbox_exaggeration", 0.5), "cfg": vcfg.get("chatterbox_cfg", 0.5),
           "temperature": vcfg.get("chatterbox_temperature", 0.8), "seed": vcfg.get("chatterbox_seed", 1)}
    proc.stdin.write(json.dumps(req) + "\n")
    proc.stdin.flush()
    answer = json.loads(proc.stdout.readline() or '{"ok": false, "error": "worker stopped"}')
    if not answer.get("ok"):
        raise RuntimeError(answer.get("error"))
    print(f"    chatterbox: {answer['dur']:.1f} s of speech in {answer['secs']:.0f} s", file=sys.stderr)
    return out, estimate_word_times(text, answer["dur"])


def _piper(text: str, work_dir: Path, vcfg: dict) -> tuple[Path, list[Word]]:
    voice = vcfg.get("piper_voice", "en_US-ryan-high")
    model = PIPER_DIR / f"{voice}.onnx"
    if not model.exists():
        PIPER_DIR.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [sys.executable, "-m", "piper.download_voices", "--download-dir", str(PIPER_DIR), voice],
            check=True,
        )
    out = work_dir / f"{vcfg['_name']}.wav"
    subprocess.run(
        [sys.executable, "-m", "piper", "-m", str(model), "-f", str(out)],
        input=text.encode(),
        check=True,
        capture_output=True,
    )
    return out, estimate_word_times(text, probe_duration(out))


def _espeak(text: str, work_dir: Path, vcfg: dict) -> tuple[Path, list[Word]]:
    out = work_dir / f"{vcfg['_name']}.wav"
    cmd = ["espeak-ng", "-v", vcfg.get("espeak_voice", "en-us"), "-s", "165"]
    cmd += ["-p", str(vcfg.get("espeak_pitch", 50)), "-w", str(out), text]
    subprocess.run(cmd, check=True)
    return out, estimate_word_times(text, probe_duration(out))


def estimate_word_times(text: str, duration: float) -> list[Word]:
    """Spread words over the audio by length, with extra time at punctuation.

    Used for engines that don't report word timings themselves.
    """
    tokens = text.split()
    weights = []
    for t in tokens:
        w = len(re.sub(r"\W", "", t)) + 1
        if t[-1] in ".!?":
            w += 4
        elif t[-1] in ",;:":
            w += 2
        weights.append(w)
    scale = duration / max(sum(weights), 1)
    words, t = [], 0.0
    for token, w in zip(tokens, weights):
        span = w * scale
        words.append(Word(token, t, t + span * 0.85))
        t += span
    return words


def _attach_punctuation(text: str, words: list[Word]) -> list[Word]:
    """Edge reports bare words; put back the punctuation from the script so
    captions can break at sentence ends ("brain." instead of "brain")."""
    tokens = text.split()
    i = 0
    for w in words:
        for j in range(i, min(i + 4, len(tokens))):
            bare = re.sub(r"[^\w']", "", tokens[j]).lower()
            if bare and bare == re.sub(r"[^\w']", "", w.text).lower():
                w.text = tokens[j]
                i = j + 1
                break
    return words


def synthesize_dialogue(
    lines: list[tuple[str, str]], work_dir: Path, cfg: dict,
    voices: dict | None = None, gap: float = LINE_GAP,
) -> tuple[Path, list[Word], list[Turn]]:
    """Voice a conversation: each (speaker, text) line in that speaker's voice,
    joined into one audio track. Returns the audio, every word's timing (tagged
    with its speaker) and when each speaker is talking.

    Voices come from `voices` ({speaker: voice settings}) or else from the
    characters in config.yaml; `gap` is the pause between lines."""
    voices = voices if voices is not None else cfg.get("characters", {})
    parts, words, turns = [], [], []
    t = 0.0
    for i, (speaker, text) in enumerate(lines):
        voice = {k: v for k, v in voices.get(speaker, {}).items() if k != "name"}
        audio, line_words = synthesize(text, work_dir, cfg, voice=voice, name=f"line{i:02d}")
        length = probe_duration(audio)
        for w in line_words:
            words.append(Word(w.text, w.start + t, w.end + t, speaker))
        turns.append(Turn(speaker, t, t + length, text))
        parts.append(audio)
        t += length + gap

    out = work_dir / "dialogue.wav"
    args, filters = [], []
    for i, part in enumerate(parts):
        args += ["-i", str(part.resolve())]
        filters.append(
            f"[{i}:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=mono,"
            f"apad=pad_dur={gap}[a{i}]"
        )
    filters.append("".join(f"[a{i}]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1[out]")
    run_ffmpeg([*args, "-filter_complex", ";".join(filters), "-map", "[out]", str(out.resolve())])
    return out, words, turns
