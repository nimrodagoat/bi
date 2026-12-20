"""Voice samples for choosing the wizard's voice (owner, Dec 20: "more medieval").
python tools/voice_samples.py output/voice-samples"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shorts import store, tts  # noqa: E402

TEXT = ("Gather round, and hear a tale most strange. In the year nineteen twenty five, a cunning rogue "
        "sold the great iron tower of Paris. It was never his to sell.")
SAMPLES = {
    "1-now-ryan": {"engines": ["edge"], "edge_voice": "en-GB-RyanNeural", "edge_rate": "-8%", "edge_pitch": "-12Hz"},
    "2-ryan-old-hall": {"engines": ["edge"], "edge_voice": "en-GB-RyanNeural", "edge_rate": "-14%",
                        "edge_pitch": "-18Hz", "effect": "deep_hall"},
    "3-thomas-hall": {"engines": ["edge"], "edge_voice": "en-GB-ThomasNeural", "edge_rate": "-12%",
                      "edge_pitch": "-10Hz", "effect": "deep_hall"},
    "4-connor-irish-hall": {"engines": ["edge"], "edge_voice": "en-IE-ConnorNeural", "edge_rate": "-12%",
                            "edge_pitch": "-10Hz", "effect": "deep_hall"},
    "5-fable-hall": {"engines": ["kokoro"], "kokoro_voice": "bm_fable", "kokoro_speed": 0.88, "effect": "deep_hall"},
    "6-george-hall": {"engines": ["kokoro"], "kokoro_voice": "bm_george", "kokoro_speed": 0.86, "effect": "deep_hall"},
    "7-lewis-hall": {"engines": ["kokoro"], "kokoro_voice": "bm_lewis", "kokoro_speed": 0.88, "effect": "deep_hall"},
}

out = Path(sys.argv[1] if len(sys.argv) > 1 else "output/voice-samples")
work = Path("output/work/voice-samples")
out.mkdir(parents=True, exist_ok=True)
work.mkdir(parents=True, exist_ok=True)
cfg = store.load_config()
for name, voice in SAMPLES.items():
    try:
        audio, _ = tts.synthesize(TEXT, work, cfg, voice=voice, name=name)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(audio), "-b:a", "128k",
                        str(out / f"{name}.mp3")], check=True)
        print(f"  ok {name}")
    except Exception as e:
        print(f"  failed {name}: {e}", file=sys.stderr)
