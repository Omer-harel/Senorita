#!/usr/bin/env python3
"""Rebuild the "team t-shirts" organic reel and its cover with new on-screen text.

Local only, $0: this just wraps the generate-video skill. Nothing is uploaded or scheduled.

    python3 build.py --title "..." --end "..." --out reel-tshirts-v2            # dry-run
    python3 build.py --title "..." --end "..." --out reel-tshirts-v2 --confirm  # render

--title  opening headline (also printed on the cover); "|" = line break
--end    end-card line; "|" = line break
--out    base name of the new files; existing files are never overwritten

Without --title / --end the text already in the spec is used.
footage/ missing (it is not in git)? Run prep.py first.
Outputs land next to the spec: <out>.mp4, <out>-cover.jpg and <out>-poster.jpg (first-frame alternative).
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

WORK = Path(__file__).resolve().parent           # .../organic/<post>/reel-tshirts
POST = WORK.parent                               # .../organic/<post>
CLIENT_DIR = POST.parents[1]                     # clients/Madpesa
ROOT = CLIENT_DIR.parents[1]
SPEC = POST / "reel-tshirts.json"
COVER_SPEC = WORK / "video" / "cover.json"
RENDER = ROOT / ".claude" / "skills" / "generate-video" / "generate_video.py"
CAMPAIGN = "_organic-tshirts"                 # temporary link, the renderer needs a campaign folder
LINK = CLIENT_DIR / "campaigns" / CAMPAIGN


def set_slots(spec_path, texts):
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    changed = False
    for scene in spec["scenes"]:
        for ov in scene.get("overlays", []):
            new = texts.get(ov.get("_slot"))
            if new and ov.get("text") != new:
                ov["text"] = new
                changed = True
    if changed:
        spec_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return spec


def render(spec_path, name, confirm):
    cmd = [sys.executable, str(RENDER), "--client", CLIENT_DIR.name, "--campaign", CAMPAIGN,
           "--spec", str(spec_path.relative_to(ROOT)), "--name", name]
    if confirm:
        cmd.append("--confirm")
    return subprocess.run(cmd, cwd=ROOT).returncode


def main():
    ap = argparse.ArgumentParser(description="Rebuild the t-shirts reel with new on-screen text (local, $0)")
    ap.add_argument("--title", help="opening headline (also on the cover)")
    ap.add_argument("--end", help="end-card line")
    ap.add_argument("--out", default="reel-tshirts", help="base name for the new files")
    ap.add_argument("--confirm", action="store_true", help="without it: dry-run only")
    a = ap.parse_args()

    if not re.fullmatch(r"[A-Za-z0-9_-]+", a.out):
        sys.exit("--out: letters, digits, - and _ only")
    targets = [POST / f"{a.out}.mp4", POST / f"{a.out}-cover.jpg", POST / f"{a.out}-poster.jpg"]
    if a.confirm and any(t.exists() for t in targets):
        sys.exit(f"{a.out} already exists in {POST.name}/ - pick a new --out (for example {a.out}-v2). Nothing is overwritten.")

    texts = {"title": a.title and a.title.replace("|", "\n"), "end": a.end and a.end.replace("|", "\n")}
    if a.confirm:
        set_slots(SPEC, texts)
        set_slots(COVER_SPEC, texts)
    elif a.title or a.end:
        print(f"dry-run: the text will be replaced only with --confirm (title: {a.title or 'unchanged'} | end: {a.end or 'unchanged'})")

    made_link = False
    if not LINK.exists():
        LINK.symlink_to(Path("..") / "organic" / POST.name / WORK.name)
        made_link = True
    try:
        for spec_path, name in ((SPEC, a.out), (COVER_SPEC, f"{a.out}-cover")):
            code = render(spec_path, name, a.confirm)
            if code:
                sys.exit(code)
        if not a.confirm:
            print("\ndry-run only. Add --confirm to render.")
            return
        made = WORK / "creatives"
        shutil.copy2(made / f"{a.out}-reel.mp4", targets[0])
        shutil.copy2(made / f"{a.out}-cover-reel.jpg", targets[1])
        shutil.copy2(made / f"{a.out}-reel.jpg", targets[2])
    finally:
        if made_link and LINK.is_symlink():
            LINK.unlink()

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_name,profile,pix_fmt,color_range,width,height,r_frame_rate,sample_rate,channels:format=duration,size",
         "-of", "default=nw=1", str(targets[0])], capture_output=True, text=True).stdout
    print("\n" + probe.strip().replace("\n", " | "))
    for t in targets:
        print("->", t.relative_to(ROOT))


if __name__ == "__main__":
    main()
