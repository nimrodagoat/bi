"""Make 3D wizard tales ahead of time (they take hours to render), for the
"Make 3D" workflow (.github/workflows/make-3d.yml).

    python tools/wizard3d_make.py pick               which 3D tale to make next ('' if enough are ready)
    python tools/wizard3d_make.py plan ID WORK       voice + timeline + pictures -> WORK/plan.json etc.
    python tools/wizard3d_make.py compose WORK OUT   Blender frames (WORK/frames) + voice + captions -> OUT
    python tools/wizard3d_make.py queued ID          exit 0 if ID is in the queue (a test from drafts is not)

A 3D tale in content/queue.yaml looks like a 2D one but with `style: wizard3d`;
each shot has `scene: footage`, `say`, and either `picture: {search: ...}` or
`big: "WORD"`, plus a wizard `pose` (idle, point, cast, shrug). Finished videos
are stored as assets of the GitHub release "wizard3d" (named ID.mp4); the posting
job downloads them and posts them when their turn comes."""

from __future__ import annotations

import json
import pickle
import shutil
import subprocess
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shorts import store  # noqa: E402

FPS = 24          # Blender frames per second (the video itself is 30 fps)
KEEP_READY = 2    # make a new one when fewer than this many are rendered and waiting
RELEASE = "wizard3d"


def ready_ids() -> set[str]:
    try:
        out = subprocess.run(["gh", "release", "view", RELEASE, "--json", "assets", "-q", ".assets[].name"],
                             capture_output=True, text=True, check=True).stdout
    except subprocess.CalledProcessError:
        return set()
    return {n[:-4] for n in out.split() if n.endswith(".mp4")}


def cmd_pick() -> None:
    queue = [q for q in store.load_queue() if q.get("style") == "wizard3d"]
    ready = ready_ids()
    for old in sorted(ready - {q["id"] for q in store.load_queue()}):  # tests and leftovers: not for posting
        print(f"removing {old}.mp4 from the release (not in the queue)", file=sys.stderr)
        subprocess.run(["gh", "release", "delete-asset", RELEASE, f"{old}.mp4", "-y"], check=False, stdout=sys.stderr)
        ready.discard(old)
    waiting = [q for q in queue if q["id"] in ready]
    todo = [q for q in queue if q["id"] not in ready]
    print(f"3D tales queued: {len(queue)}, rendered and waiting: {len(waiting)}", file=sys.stderr)
    if len(waiting) >= KEEP_READY or not todo:
        print("")
        return
    print(todo[0]["id"])


def _item(item_id: str) -> dict:
    """From the queue, or else from content/drafts/ (tests that won't be posted)."""
    import yaml
    for q in store.load_queue():
        if q.get("id") == item_id:
            return q
    for f in sorted((ROOT / "content" / "drafts").glob("*.yaml")):
        for q in yaml.safe_load(f.read_text()) or []:
            if isinstance(q, dict) and q.get("id") == item_id:
                return q
    raise SystemExit(f"{item_id} is not in the queue or the drafts")


def cmd_plan(item_id: str, work: Path) -> None:
    from shorts.stick import episode, images

    cfg = store.load_config()
    item = _item(item_id)
    (work / "voice").mkdir(parents=True, exist_ok=True)
    shots, mix, total = episode.build_timeline(item, cfg, work / "voice")
    audio = mix.finish(total)
    with wave.open(str(work / "mix.wav"), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(episode.sound.SR)
        f.writeframes((audio * 32767).astype("<i2").tobytes())
    (work / "pics").mkdir(exist_ok=True)
    plan_shots = []
    for sh in shots:
        pic = None
        if sh.get("picture"):
            path = images.ensure(sh.get("picture"))
            if path:
                pic = f"pics/{path.name}"
                shutil.copy(path, work / pic)
        big = sh.get("big") if not pic else None
        if not pic and not big:  # no picture found: show the series name rather than an empty frame
            big = "?"
        plan_shots.append({"start": round(sh.start, 3), "end": round(sh.end, 3), "picture": pic,
                           "big": big, "pose": sh.get("pose", "idle")})
    if plan_shots:  # the first picture is up from the very first frame
        plan_shots[0]["start"] = 0.0
    talk = []
    for sh in shots:
        for w in sh.words:
            if talk and w.start - talk[-1][1] < 0.12:
                talk[-1][1] = round(w.end, 3)
            else:
                talk.append([round(w.start, 3), round(w.end, 3)])
    frames = int(total * FPS) + 2
    (work / "plan.json").write_text(json.dumps({"id": item_id, "fps": FPS, "frames": frames, "total": total,
                                                "talk": talk, "shots": plan_shots}, indent=1))
    with open(work / "timeline.pkl", "wb") as f:
        pickle.dump({"item": item, "shots": shots, "total": total}, f)
    print(f"{item_id}: {len(shots)} shots, {total:.1f} s, {frames} frames at {FPS} fps")


def cmd_compose(work: Path, out: Path) -> None:
    from shorts.media import run_ffmpeg
    from shorts.stick import episode

    with open(work / "timeline.pkl", "rb") as f:
        data = pickle.load(f)
    item, shots, total = data["item"], data["shots"], data["total"]
    frames = work / "frames"
    n = len(list(frames.glob("*.png")))
    print(f"composing {item['id']}: {n} frames")
    for sh in shots:  # every shot plays the Blender frames from its own start time
        sh.spec.update({"scene": "footage", "frames": str(frames), "fps": FPS, "offset": sh.start,
                        "camera": {"zoom": [1.0, 1.0], "steady": True}})
    cv = episode.Canvas(item, shots, total)
    video = work / "frames.mp4"
    episode.render_frames(cv, video)
    out.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg([
        "-i", str(video), "-i", str(work / "mix.wav"),
        "-filter_complex",
        "[1:a]acompressor=threshold=-20dB:ratio=2.5:attack=8:release=150:makeup=2,"
        "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]",
        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart", str(out),
    ])
    print(f"wrote {out}")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "pick":
        cmd_pick()
    elif cmd == "plan":
        cmd_plan(sys.argv[2], Path(sys.argv[3]))
    elif cmd == "queued":
        sys.exit(0 if any(q.get("id") == sys.argv[2] for q in store.load_queue()) else 1)
    elif cmd == "compose":
        cmd_compose(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        raise SystemExit(__doc__)
