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

# Round 2 (owner didn't like round 1): ten Microsoft voices also found on Speechma, no echo.
def _edge(v):
    return {"engines": ["edge"], "edge_voice": v, "edge_rate": "-6%"}


SAMPLES = {
    "01-christopher": _edge("en-US-ChristopherNeural"),
    "02-guy": _edge("en-US-GuyNeural"),
    "03-roger": _edge("en-US-RogerNeural"),
    "04-steffan": _edge("en-US-SteffanNeural"),
    "05-brian": _edge("en-US-BrianMultilingualNeural"),
    "06-andrew": _edge("en-US-AndrewMultilingualNeural"),
    "07-william-australia": _edge("en-AU-WilliamMultilingualNeural"),
    "08-florian-german-accent": _edge("de-DE-FlorianMultilingualNeural"),
    "09-remy-french-accent": _edge("fr-FR-RemyMultilingualNeural"),
    "10-connor-irish": _edge("en-IE-ConnorNeural"),
}

# Round 3: the owner asked for "Desmond", "Santa" and "Callum": sample them if Microsoft has them.
# (round 3 found none of them at Microsoft)

# Round 4: the owner's designed wizard voice (assets/voices/wizard-designed.mp3), copied by Chatterbox.
TEXT = ("In nineteen twenty five, a man sold the Eiffel Tower. He didn't own it. Nobody could. "
        "Would you have bought the tower? Follow for another tale from the wizard.")


def _cb(model="standard", exa=0.5, cfg=0.5):
    return {"engines": ["chatterbox"], "chatterbox_model": model, "chatterbox_exaggeration": exa, "chatterbox_cfg": cfg}


SAMPLES = {
    "1-wizard-normal": _cb(),
    "2-wizard-dramatic": _cb(exa=0.7, cfg=0.3),
    "3-wizard-calm": _cb(exa=0.35, cfg=0.5),
    "4-wizard-turbo": _cb("turbo"),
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
