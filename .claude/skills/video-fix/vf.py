#!/usr/bin/env python3
"""
vf.py - תיקון צילומים גולמיים לפני העריכה, מקומית ובחינם (סקיל video-fix).

עוטף שלושה כלים מתוך ffmpeg-skill (kajisho5, MIT, עותק נעול ב-vendor/ffmpeg-skill/):
  scan       - קריאה בלבד: אילו קליפים בקמפיין צולמו ב-HDR / Dolby Vision, סיבוב, אורך.
  hdr        - המרת וידאו HDR מהאייפון ל-SDR רגיל (אחרת הוא יוצא דהוי ואפור בעריכה).
  stabilize  - ייצוב צילום רועד מהיד.
  speed      - שינוי מהירות בתוך קליפ (רגיל -> הילוך איטי -> מהיר), עם סאונד.

כל השאר מ-ffmpeg-skill חסום כאן: עריכה, כתוביות, טקסט ומיקס נשארים ב-generate-video
ובמושן ב-hyperframes-video. ההכרעות: docs/video-fix.md.

  * בלי --confirm זה dry-run: מה ייכתב ואיפה, בלי לכתוב כלום.
  * קלט רק מתוך תיקיית הקמפיין. פלט רק ל-<קמפיין>/footage/fixed/ - המקור לא נדרס אף פעם.
  * Python 3.12 דרך uv (ה-python3 של המכונה נשאר 3.9), ffmpeg-full רק להרצה הזו.

שימוש:
  python3 .claude/skills/video-fix/vf.py scan      --client liraz-swisa --campaign vitrina-reel
  python3 .claude/skills/video-fix/vf.py hdr       --client liraz-swisa --campaign vitrina-reel --clip footage/IMG_1.mov [--confirm]
  python3 .claude/skills/video-fix/vf.py stabilize --client liraz-swisa --campaign vitrina-reel --clip footage/IMG_1.mov [--zoom 5] [--tripod] [--confirm]
  python3 .claude/skills/video-fix/vf.py speed     --client liraz-swisa --campaign vitrina-reel --clip footage/IMG_1.mov \\
          --segment 0-3:1 --segment 3-5:0.4 --segment 5-8:2 [--confirm]
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
VENDOR = HERE / "vendor" / "ffmpeg-skill" / "scripts"
FFMPEG_FULL = Path("/opt/homebrew/opt/ffmpeg-full/bin")
PYTHON = "3.12"
VIDEO_EXT = {".mov", ".mp4", ".m4v", ".mkv", ".webm"}
HDR_TRANSFERS = {"arib-std-b67": "HLG", "smpte2084": "PQ"}
WARNINGS_HE = {
    "audio_tracks_dropped": "באייפון יש שני ערוצי שמע (רגיל ומרחבי). נשמר הרגיל - זה בסדר",
}
SEGMENT = re.compile(r"^\d+(\.\d+)?-\d+(\.\d+)?:\d+(\.\d+)?$")

sys.path.insert(0, str(ROOT / "live"))
from clients import resolve as resolve_client  # noqa: E402


def die(msg, fix=None):
    print(f"❌ {msg}", file=sys.stderr)
    if fix:
        print(f"   {fix}", file=sys.stderr)
    sys.exit(2)


def campaign_dir(a):
    client = resolve_client(a.client)
    d = ROOT / "clients" / client.dirname / "campaigns" / a.campaign
    if not d.is_dir():
        die(f"לא נמצא קמפיין '{a.campaign}' אצל {client.dirname}")
    return d


def clip_path(camp, rel):
    p = (camp / rel).resolve()
    if camp.resolve() not in p.parents:
        die(f"הקליפ חייב להיות בתוך תיקיית הקמפיין: {rel}")
    if not p.is_file():
        die(f"לא מצאתי את הקליפ: {rel}")
    if p.suffix.lower() not in VIDEO_EXT:
        die(f"זה לא קובץ וידאו: {rel}")
    if "fixed" in p.relative_to(camp.resolve()).parts[:2]:
        print("🟡 הקליפ כבר ב-footage/fixed/ - מתקנים תיקון על תיקון", file=sys.stderr)
    return p


def probe(path):
    res = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,color_transfer:stream_side_data=rotation,dv_profile:format=duration",
                          "-of", "json", str(path)], capture_output=True, text=True)
    try:
        data = json.loads(res.stdout)
    except ValueError:
        return None
    st = (data.get("streams") or [{}])[0]
    side = st.get("side_data_list") or []
    rot = next((s.get("rotation") for s in side if "rotation" in s), 0) or 0
    dovi = any("dv_profile" in s for s in side)
    w, h = st.get("width", 0), st.get("height", 0)
    if abs(int(rot)) in (90, 270):
        w, h = h, w
    return {"w": w, "h": h, "dur": float(data.get("format", {}).get("duration", 0) or 0),
            "hdr": HDR_TRANSFERS.get(st.get("color_transfer", "")), "dovi": dovi}


def cmd_scan(a):
    camp = campaign_dir(a)
    clips = sorted(p for p in camp.rglob("*") if p.suffix.lower() in VIDEO_EXT
                   and "creatives" not in p.relative_to(camp).parts and "landing" not in p.relative_to(camp).parts)
    if not clips:
        print("אין קליפים בקמפיין.")
        return
    need = 0
    for p in clips:
        info = probe(p)
        rel = p.relative_to(camp)
        if not info:
            print(f"   {rel}  (לא נקרא)")
            continue
        tag = ""
        if info["hdr"]:
            need += 1
            tag = f"  ⚠️ HDR ({info['hdr']}{' + Dolby Vision' if info['dovi'] else ''}) - צריך vf.py hdr לפני עריכה"
        print(f"   {rel}  {info['w']}x{info['h']}  {info['dur']:.1f} שנ'{tag}")
    if not need:
        print(f"\nסך הכול {len(clips)} קליפים, אין HDR.")
    else:
        print(f"\nסך הכול {len(clips)} קליפים. " + ("אחד מהם צריך" if need == 1 else f"{need} מהם צריכים")
              + " המרת HDR לפני עריכה.")


def runner():
    uv = shutil.which("uv") or "/opt/homebrew/bin/uv"
    if not Path(uv).exists():
        die("חסר uv (מביא Python 3.12 בלי לגעת ב-python3 של המכונה)", "brew install uv")
    if not (FFMPEG_FULL / "ffmpeg").exists():
        die("חסר ffmpeg-full (ייצוב וטון-מיפינג לא קיימים ב-ffmpeg הרגיל)", "brew install ffmpeg-full")
    env = {k: v for k, v in os.environ.items()
           if not re.match(r"^(ELEVENLABS_|RUNWAY|OPENAI_|ANTHROPIC_|GEMINI_|GOOGLE_API_KEY|META_|HEYGEN_)", k)}
    env["PATH"] = f"{FFMPEG_FULL}:{env.get('PATH', '')}"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return [uv, "run", "--no-project", "--quiet", "--python", PYTHON, "python"], env


def run_tool(a, tool, extra, suffix, src=None):
    camp = campaign_dir(a)
    name_from = clip_path(camp, a.clip)
    src = src or name_from
    out_dir = camp / "footage" / "fixed"
    out = out_dir / f"{name_from.stem}-{suffix}.mp4"
    if out.exists() and not a.replace:
        die(f"כבר קיים {out.relative_to(camp)}", "להחליף אותו: להוסיף --replace")
    prefix, env = runner()
    cmd = prefix + [str(VENDOR / f"{tool}.py"), str(src), "-o", str(out), "--json-brief"] + extra
    if out.exists():
        cmd.append("--overwrite")
    if not a.confirm:
        cmd.append("--dry-run")
    print(f"{'▶️ מריץ' if a.confirm else '🔎 dry-run'}: {tool} על {name_from.relative_to(camp)} -> {out.relative_to(camp)}",
          flush=True)
    out_dir.mkdir(parents=True, exist_ok=True)  # הכלי בודק שהתיקייה קיימת גם ב-dry-run
    res = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=str(camp))
    try:
        doc = json.loads(res.stdout)
    except ValueError:
        tail = (res.stderr or res.stdout).strip().splitlines()[-5:]
        die(f"{tool} נכשל", "\n   ".join(tail))
    if doc.get("status") != "completed":
        err = doc.get("error", {})
        die(f"{tool} נכשל: {err.get('message', 'שגיאה לא ידועה')}", err.get("hint"))
    for w in (doc.get("diagnostics") or {}).get("warnings", []):
        print(f"🟡 {WARNINGS_HE.get(w.get('code'), w.get('message'))}")
    if not a.confirm:
        print("   שום דבר לא נכתב. להריץ באמת: אותה פקודה עם --confirm")
        return
    print(f"✅ {out.relative_to(camp)}: {doc.get('wrote')} (נבדק: {'כן' if doc.get('verified') else 'לא'})")
    after = probe(out)
    if after and after["hdr"]:
        if tool == "color":
            die("הפלט עדיין מסומן HDR - לא להשתמש בו")
        print("🟡 הקליפ עדיין HDR - להריץ עליו גם vf.py hdr לפני העריכה")
    print(f"   בעורך: \"source\": \"footage/fixed/{out.name}\"")


def cmd_hdr(a):
    camp = campaign_dir(a)
    info = probe(clip_path(camp, a.clip))
    if info and not info["hdr"]:
        die("הקליפ הזה כבר SDR רגיל - אין מה להמיר", "vf.py scan מראה אילו קליפים צריכים")
    run_tool(a, "color", ["--to-sdr", "--hw"], "sdr")


def proxy_1080(a, camp, src):
    """עותק שהצד הקצר שלו 1080 (גודל הריל ממילא). ניתוח התנועה ב-4K איטי פי 10 בלי שיפור נראה:
    8 שניות 4K = 4.5 דקות, אותו קליפ ב-1080 = 25 שניות, אותה ירידה ברעידות (נמדד 24/11/2026)."""
    work = camp / "footage" / "fixed" / ".work"
    work.mkdir(parents=True, exist_ok=True)
    proxy = work / f"{src.stem}-1080.mp4"
    print(f"   מכין עותק 1080 לייצוב (--full-res לשמור 4K)", flush=True)
    res = subprocess.run([str(FFMPEG_FULL / "ffmpeg"), "-v", "error", "-y", "-i", str(src), "-map", "0:v:0", "-map", "0:a:0?",
                          "-vf", "scale='if(gt(iw,ih),-2,1080)':'if(gt(iw,ih),1080,-2)'",
                          "-c:v", "h264_videotoolbox", "-b:v", "20M", "-c:a", "copy", str(proxy)],
                         capture_output=True, text=True)
    if res.returncode != 0:
        die("הכנת העותק נכשלה", (res.stderr.strip().splitlines() or [""])[-1])
    return proxy


def cmd_stabilize(a):
    camp = campaign_dir(a)
    src = clip_path(camp, a.clip)
    info = probe(src) or {}
    if info.get("hdr"):
        die("הקליפ ב-HDR - קודם vf.py hdr, ואז לייצב את הקובץ מ-footage/fixed/")
    extra = ["--hw"]
    if a.zoom is not None:
        if not 0 <= a.zoom <= 20:
            die("--zoom בין 0 ל-20 (אחוזי הגדלה להסתרת השוליים)")
        extra += ["--zoom", str(a.zoom)]
    if a.strength is not None:
        if not 1 <= a.strength <= 10:
            die("--strength בין 1 ל-10")
        extra += ["--strength", str(a.strength)]
    if a.tripod:
        extra.append("--tripod")
    proxy = None
    if a.confirm and not a.full_res and min(info.get("w", 0), info.get("h", 0)) > 1080:
        proxy = proxy_1080(a, camp, src)
    try:
        run_tool(a, "stabilize", extra, "stab", src=proxy)
    finally:
        if proxy:
            proxy.unlink(missing_ok=True)


def cmd_speed(a):
    if not a.segment:
        die("צריך לפחות --segment אחד: START-END:FACTOR, למשל 0-3:1 3-5:0.4 5-8:2")
    extra = ["--hw"]
    for s in a.segment:
        if not SEGMENT.match(s):
            die(f"--segment לא תקין: {s}", "הפורמט: התחלה-סוף:מהירות בשניות, למשל 3-5:0.4 (0.4 = הילוך איטי)")
        factor = float(s.split(":")[1])
        if not 0.25 <= factor <= 4:
            die(f"מהירות {factor} מחוץ לטווח 0.25 עד 4")
        extra += ["--segment", s]
    run_tool(a, "speedramp", extra, "speed")


def main():
    ap = argparse.ArgumentParser(description="תיקון צילומים גולמיים: HDR, ייצוב, מהירות")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("scan", "hdr", "stabilize", "speed"):
        p = sub.add_parser(name)
        p.add_argument("--client", required=True)
        p.add_argument("--campaign", required=True)
        if name != "scan":
            p.add_argument("--clip", required=True, help="נתיב יחסית לתיקיית הקמפיין")
            p.add_argument("--confirm", action="store_true", help="בלעדיו dry-run")
            p.add_argument("--replace", action="store_true", help="להחליף פלט קודם ב-footage/fixed/")
        if name == "stabilize":
            p.add_argument("--zoom", type=float)
            p.add_argument("--strength", type=int)
            p.add_argument("--tripod", action="store_true", help="לנעול את הפריים לגמרי (מצלמה שהייתה אמורה לעמוד)")
            p.add_argument("--full-res", action="store_true", help="לייצב ב-4K המקורי (איטי פי 10)")
        if name == "speed":
            p.add_argument("--segment", action="append")
    a = ap.parse_args()
    {"scan": cmd_scan, "hdr": cmd_hdr, "stabilize": cmd_stabilize, "speed": cmd_speed}[a.cmd](a)


if __name__ == "__main__":
    main()
