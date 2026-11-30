#!/usr/bin/env python3
"""Cut the working clips for the "team t-shirts" reel out of Matan's raw footage.

Local only, $0. The originals in the inbox are read, never moved or changed.
Run once (or again after footage/ was cleaned - footage/*.mp4 is not in git):

    python3 prep.py            # writes footage/*.mp4, footage/still-back-print.jpg, footage/audio/*
    python3 prep.py --inbox "/path/to/01-12 טריקו לצוות"

Every clip comes out 1080x1920, 30 fps, limited-range yuv420p, no audio (the phone sound is muted on purpose).
The phone shot 25 fps. Clips marked 1.2 are conformed 25 -> 30 fps (every source frame shown once, 1.2x faster,
no repeated frames); the carton shot stays real-time because it is short.
Crops keep the garment maker's neck label out of frame (it is readable in IMG_0634 and IMG_0639), and the
boxes with other printed work at the top of IMG_0634.
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

WORK = Path(__file__).resolve().parent
POST = WORK.parent
CLIENT_DIR = POST.parents[1]
ROOT = CLIENT_DIR.parents[1]
INBOX_REL = Path("inbox") / "2026-11" / "01-12 טריקו לצוות"
MUSIC_SRC = CLIENT_DIR / "campaigns" / "winter-bag-umbrella" / "footage" / "audio" / "bag-umbrella-music-20s.mp3"

# name: (source, start, source seconds, speed, crop "w:h:x:y" in source pixels or None)
CLIPS = {
    "film-arrives":  ("IMG_0634.MOV", 2.40, 1.50, 1.2, "1350:2400:595:700"),
    "film-placed":   ("IMG_0634.MOV", 5.70, 3.00, 1.2, "1350:2400:595:700"),
    "press-down":    ("IMG_0635.MOV", 0.00, 3.00, 1.2, None),
    "peel":          ("IMG_0637.MOV", 0.00, 3.00, 1.2, "1620:2880:500:480"),
    "back-wide":     ("IMG_0632.MOV", 0.30, 2.28, 1.2, None),
    "back-close":    ("IMG_0632.MOV", 2.80, 3.64, 1.2, None),
    "carton":        ("IMG_0639.MOV", 1.76, 1.74, 1.0, "750:1334:330:340"),
}
STILL = ("IMG_0632.MOV", 3.40, "still-back-print.jpg")   # cover image


def find_inbox(arg):
    if arg:
        return Path(arg)
    candidates = [CLIENT_DIR / INBOX_REL]
    common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                            cwd=ROOT, capture_output=True, text=True).stdout.strip()
    if common:   # inside a worktree the inbox lives in the main checkout
        candidates.append(Path(common).parent / "clients" / CLIENT_DIR.name / INBOX_REL)
    for c in candidates:
        if c.is_dir():
            return c
    sys.exit("inbox folder not found - pass --inbox")


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr.strip() or "ffmpeg failed")


def main():
    ap = argparse.ArgumentParser(description="Cut the working clips for the t-shirts reel (local, $0)")
    ap.add_argument("--inbox", help="folder with the raw IMG_*.MOV files")
    a = ap.parse_args()
    inbox = find_inbox(a.inbox)
    out = WORK / "footage"
    (out / "audio").mkdir(parents=True, exist_ok=True)

    for name, (src, start, seconds, speed, crop) in CLIPS.items():
        vf = []
        if crop:
            vf.append(f"crop={crop}")
        vf.append("scale=1080:1920:flags=lanczos:out_range=tv")
        vf.append(f"setpts=PTS/{speed},fps=30,format=yuv420p")
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start}", "-t", f"{seconds}", "-i", str(inbox / src),
             "-an", "-vf", ",".join(vf), "-c:v", "libx264", "-crf", "14", "-preset", "medium",
             "-color_range", "tv", "-movflags", "+faststart", str(out / f"{name}.mp4")])
        print(f"footage/{name}.mp4  <- {src} {start:.2f}-{start + seconds:.2f}s x{speed}" + (f" crop {crop}" if crop else ""))

    src, t, name = STILL
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t}", "-i", str(inbox / src), "-frames:v", "1",
         "-vf", "scale=1080:1920:flags=lanczos", "-q:v", "2", str(out / name)])
    print(f"footage/{name}  <- {src} at {t:.2f}s")

    music = out / "audio" / "music-100bpm.mp3"
    shutil.copy2(MUSIC_SRC, music)
    music.with_suffix(".json").write_text(json.dumps({
        "kind": "music",
        "copy_of": str(MUSIC_SRC.relative_to(ROOT)),
        "original": {"tool": "runway generate_music", "model": "eleven-music-v2.5", "saved_at": "2026-11-18"},
        "bpm": 100,
        "beat_grid": "beats every 0.6s from 0.0s; bars every 2.4s; last hit at about 16.8s, rings out by 18.2s",
        "cost_usd": 0,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("footage/audio/music-100bpm.mp3  <- copy, no new generation")


if __name__ == "__main__":
    main()
