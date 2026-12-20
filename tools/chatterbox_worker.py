"""Speaks lines in a reference voice with Chatterbox (Resemble AI, MIT licence).

Runs in its own Python environment (.venv-chatterbox, see the workflows) because its
packages (torch, transformers) don't mix with the main ones. shorts/tts.py starts it
once per run and sends one JSON request per line on stdin:
  {"text": ..., "out": "x.wav", "ref": "assets/voices/wizard-designed.mp3",
   "exaggeration": 0.5, "cfg": 0.5, "temperature": 0.8, "seed": 1}
and reads one JSON answer per line: {"ok": true, "dur": seconds, "secs": compute time}.
python tools/chatterbox_worker.py [standard|turbo]
"""
import json
import os
import sys
import time
import traceback
import wave

proto = os.fdopen(os.dup(1), "w")  # answers go here; anything the libraries print goes to stderr
os.dup2(2, 1)

import numpy as np  # noqa: E402
import torch  # noqa: E402

kind = sys.argv[1] if len(sys.argv) > 1 else "standard"
torch.set_num_threads(os.cpu_count() or 4)
if kind == "turbo":
    from chatterbox.tts_turbo import ChatterboxTurboTTS as Model
else:
    from chatterbox.tts import ChatterboxTTS as Model
t0 = time.time()
model = Model.from_pretrained(device="cpu")
print(f"chatterbox {kind} loaded in {time.time() - t0:.0f} s", file=sys.stderr)
proto.write(json.dumps({"ready": True, "sr": model.sr}) + "\n")
proto.flush()

prepared = None
for line in sys.stdin:
    try:
        req = json.loads(line)
        exa = float(req.get("exaggeration", 0.5))
        key = (req["ref"], exa)
        if key != prepared:
            model.prepare_conditionals(req["ref"], exaggeration=exa)
            prepared = key
        torch.manual_seed(int(req.get("seed", 1)))
        t0 = time.time()
        if kind == "turbo":
            wav = model.generate(req["text"], temperature=float(req.get("temperature", 0.8)))
        else:
            wav = model.generate(req["text"], exaggeration=exa, cfg_weight=float(req.get("cfg", 0.5)),
                                 temperature=float(req.get("temperature", 0.8)))
        x = wav.squeeze(0).detach().cpu().numpy().astype(np.float32)
        # trim silence at both ends (keep a few ms)
        loud = np.where(np.abs(x) > 0.01)[0]
        if len(loud):
            pad = int(0.03 * model.sr)
            x = x[max(0, loud[0] - pad): loud[-1] + pad]
        with wave.open(req["out"], "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(model.sr)
            f.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
        proto.write(json.dumps({"ok": True, "dur": len(x) / model.sr, "secs": time.time() - t0}) + "\n")
    except Exception as e:  # report and keep serving
        traceback.print_exc()
        proto.write(json.dumps({"ok": False, "error": str(e)[:300]}) + "\n")
    proto.flush()
