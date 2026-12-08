"""Command line entry point.

    python -m shorts run              render + upload the next video(s) in the queue
    python -m shorts run --dry-run    render only, don't upload or change the queue
    python -m shorts preview [ID]     render one video to output/ to look at it
    python -m shorts status           show what's queued and check the queue for mistakes
    python -m shorts voices           save a sample of every candidate voice to output/voice-samples/
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from . import store
from .media import run_ffmpeg
from .render import render

OUTPUT = store.ROOT / "output"
READY = OUTPUT / "ready3d"  # 3D tales rendered ahead of time (downloaded by the workflow)


def _pick(queue: list[dict], wanted_id: str | None) -> dict | None:
    if wanted_id:
        return next((q for q in queue if q.get("id") == wanted_id), None)
    return queue[0] if queue else None


def _render_one(item: dict, cfg: dict) -> Path:
    print(f"▶ {item['id']}: {item['title']}")
    work = OUTPUT / "work" / item["id"]
    if work.exists():
        shutil.rmtree(work)
    out = render(item, OUTPUT / f"{item['id']}.mp4", work, cfg)
    print(f"  rendered {out.relative_to(store.ROOT)}")
    return out


def cmd_status(_args) -> int:
    queue = store.load_queue()
    posted = store.load_posted()
    cfg = store.load_config()
    per_run = cfg.get("schedule", {}).get("uploads_per_run", 1)
    print(f"Default niche : {cfg.get('channel', {}).get('niche')}")
    print(f"Posted so far : {len(posted)}")
    print(f"In queue      : {len(queue)}  (~{len(queue) // max(per_run, 1)} days at {per_run}/day)")
    for q in queue[:5]:
        niche = f"  [{q['niche']}]" if q.get("niche") else ""
        print(f"   • {q.get('id')}: {q.get('title')}{niche}")
    problems = store.validate_queue(queue)
    for p in problems:
        print(f"PROBLEM: {p}")
    return 1 if problems else 0


def cmd_preview(args) -> int:
    queue = store.load_queue()
    item = _pick(queue, args.id)
    if not item:
        print("Nothing to preview: queue is empty or id not found.", file=sys.stderr)
        return 1
    _render_one(item, store.load_config())
    return 0


# Free voices worth trying for the characters (see config.yaml → characters).
SAMPLE_VOICES = {
    "edge": [
        "en-US-AndrewMultilingualNeural", "en-US-BrianMultilingualNeural",
        "en-US-ChristopherNeural", "en-US-EricNeural", "en-US-RogerNeural",
        "en-US-SteffanNeural", "en-GB-RyanNeural", "en-GB-ThomasNeural",
        "en-AU-WilliamMultilingualNeural",
        "en-US-AvaMultilingualNeural", "en-US-EmmaMultilingualNeural",
    ],
    "kokoro": [
        "am_michael", "am_fenrir", "am_puck", "am_echo", "am_eric", "am_liam", "am_onyx",
        "bm_george", "bm_fable", "bm_lewis", "bm_daniel", "af_heart", "af_bella",
    ],
}
SAMPLE_TEXT = "Wait, a penny costs more than a penny to make? That's actually insane. Explain it to me like I'm five."


def cmd_voices(_args) -> int:
    from . import tts

    out = OUTPUT / "voice-samples"
    work = OUTPUT / "work" / "voices"
    out.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    cfg = store.load_config()
    for engine, voices in SAMPLE_VOICES.items():
        for voice in voices:
            setting = {"engines": [engine], f"{engine}_voice": voice}
            try:
                audio, _ = tts.synthesize(SAMPLE_TEXT, work, cfg, voice=setting, name=f"{engine}-{voice}")
                run_ffmpeg(["-i", str(audio), "-b:a", "96k", str(out / f"{engine}--{voice}.mp3")])
                print(f"  ✔ {engine}: {voice}")
            except Exception as e:
                print(f"  ✘ {engine}: {voice} ({e})", file=sys.stderr)
    print(f"Samples saved in {out.relative_to(store.ROOT)}")
    return 0


def cmd_run(args) -> int:
    from . import upload

    cfg = store.load_config()
    queue = store.load_queue()
    problems = store.validate_queue(queue)
    if problems:
        print("The queue has problems, fix them first:\n  " + "\n  ".join(problems), file=sys.stderr)
        return 1
    if not queue:
        print("The queue is empty: there's nothing to post. Ask Claude for a new batch of scripts.", file=sys.stderr)
        return 1
    if not args.dry_run and (missing := upload.missing_secrets()):
        print(f"Missing secrets: {', '.join(missing)}. See SETUP.md.", file=sys.stderr)
        return 1

    per_run = args.count or cfg.get("schedule", {}).get("uploads_per_run", 1)
    done = 0
    for item in queue:
        if done >= per_run:
            break
        if item.get("style") == "wizard3d":  # 3D tales are rendered ahead of time by the "Make 3D" workflow
            video = READY / f"{item['id']}.mp4"
            if not video.exists():
                print(f"  {item['id']}: 3D video not rendered yet, posting the next one instead")
                continue
            from .stick import images
            for spec in images.specs_in(item):  # for the picture credits in the description
                images.ensure(spec)
            print(f"▶ {item['id']}: {item['title']} (rendered in 3D ahead of time)")
        else:
            video = _render_one(item, cfg)
        done += 1
        if args.dry_run:
            continue
        try:
            video_id = upload.upload(video, item, cfg)
        except upload.QuotaExceeded as e:
            print(f"  {e}", file=sys.stderr)
            break
        store.mark_posted(item, video_id)
        print(f"  ✔ posted: https://youtube.com/shorts/{video_id}")
        if item.get("style") == "wizard3d":  # posted: free the space in the release
            import subprocess
            subprocess.run(["gh", "release", "delete-asset", "wizard3d", f"{item['id']}.mp4", "-y"], check=False)

    left = len(store.load_queue())
    warn_at = cfg.get("schedule", {}).get("low_queue_warning", 7)
    if left < warn_at:
        print(f"::warning::Only {left} videos left in the queue. Ask Claude for a new batch.")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(prog="shorts")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--dry-run", action="store_true")
    r.add_argument("--count", type=int)
    r.set_defaults(fn=cmd_run)
    pv = sub.add_parser("preview")
    pv.add_argument("id", nargs="?")
    pv.set_defaults(fn=cmd_preview)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    sub.add_parser("voices").set_defaults(fn=cmd_voices)
    args = p.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
