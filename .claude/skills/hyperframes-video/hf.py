#!/usr/bin/env python3
"""
hf.py - שומר הבטיחות של HyperFrames במכונת הקמפיינים.

HyperFrames (heygen-com/hyperframes) מרנדר HTML לווידאו, מקומית ובחינם. לכלי יש גם חלקים
שיוצאים החוצה: פרסום לענן, חשבון HeyGen, רינדור בענן, יצירת קול/מוזיקה, ומפתחות API
שהוא לוקח לבד מהסביבה. הסקריפט הזה הוא הדרך היחידה להפעיל אותו (חוק 9 ב-CLAUDE.md):

  * גרסה קבועה (PIN) על Node 22 מ-nvm - בלי לשנות את Node ברירת המחדל (20) של הכלים ב-tools/.
  * בלי טלמטריה, בלי התקנת סקילים אוטומטית.
  * מוחק מהסביבה כל מפתח של ספק מדיה/AI, ומפנה את תיקיית ההרשאות של HeyGen לתיקייה ריקה.
  * מסרב לרוץ אם ב-.env של הפרויקט יש מפתח שהכלי יודע לקחת לבד.
  * רשימה לבנה של פקודות מקומיות. כל השאר חסום.
  * init מוחק את CLAUDE.md / AGENTS.md שהכלי יוצר (הוראות לסוכן להתקין סקילים ולפרסם).
  * render: בלי --confirm זה dry-run. עם --confirm - check חייב לעבור, ואז רינדור ל-creatives/.

שימוש:
  python3 .claude/skills/hyperframes-video/hf.py init   --client Madpesa --campaign hitech-tshirts --name drop [--format reel]
  python3 .claude/skills/hyperframes-video/hf.py run    --client Madpesa --campaign hitech-tshirts --name drop -- check --json
  python3 .claude/skills/hyperframes-video/hf.py run    --client Madpesa --campaign hitech-tshirts --name drop -- snapshot --at 0,2,5
  python3 .claude/skills/hyperframes-video/hf.py render --client Madpesa --campaign hitech-tshirts --name drop [--format reel] [--poster 1.0] [--out drop-v2] [--confirm]
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PIN = "hyperframes@0.8.216"
ROOT = Path(__file__).resolve().parents[3]
CLIENTS = ROOT / "clients"

# פקודות מקומיות שמותרות. כל השאר (publish, auth, cloud, lambda, cloudrun, tts, transcribe, models,
# remove-background, capture, preview, present, open, catch-up, skills, upgrade, clean, feedback,
# beats, audio, normalize-audio, benchmark, browser ...) - חסום.
ALLOWED = {
    "check", "lint", "validate", "snapshot", "timeline", "keyframes", "inspect", "compositions",
    "info", "docs", "doctor", "catalog", "add", "media-treatment", "compare", "grade-compare",
}
# דגלים שאסור להעביר לשום פקודה
BLOCKED_FLAGS = ("--cloud", "--publish", "--upload", "--docker", "--share")
# מפתחות שהכלי לוקח לבד מהסביבה או מ-.env קרוב (קול, מוזיקה, תיאורים, חשבון)
KEY_PATTERN = re.compile(r"^(HEYGEN_|HYPERFRAMES_API|ELEVENLABS_|GEMINI_|GOOGLE_API_KEY|OPENROUTER_|OPENAI_|ANTHROPIC_)")
FORMATS = {
    "reel": ("portrait", 1080, 1920),
    "feed": ("portrait", 1080, 1350),
    "square": ("square", 1080, 1080),
    "landscape": ("landscape", 1920, 1080),
}


def die(msg, code=2):
    print(f"❌ {msg}", file=sys.stderr)
    sys.exit(code)


def node22_bin():
    cands = sorted(glob.glob(str(Path.home() / ".nvm/versions/node/v22.*/bin")))
    if not cands:
        die("לא נמצא Node 22 ב-nvm. התקנה (לא משנה את ברירת המחדל):\n"
            "   source ~/.nvm/nvm.sh && nvm install 22 && nvm alias default 20")
    return cands[-1]


def env_preflight():
    """מסרב לרוץ אם ב-.env של הפרויקט יש מפתח שהכלי יודע לקחת בעצמו. מדפיס שמות בלבד, לא ערכים."""
    env_file = ROOT / ".env"
    risky = []
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            m = re.match(r"^\s*(?:export\s+)?([A-Z0-9_]+)\s*=", line)
            if m and re.match(r"^(HEYGEN_|HYPERFRAMES_API|ELEVENLABS_|GEMINI_|GOOGLE_API_KEY|OPENROUTER_)", m.group(1)):
                risky.append(m.group(1))
    if risky:
        die("ב-.env יש מפתחות ש-HyperFrames לוקח לבד לקריאות בתשלום: " + ", ".join(risky) +
            ".\n   קול ומוזיקה עוברים רק דרך מחברי ElevenLabs/Runway ושער הבטיחות. הוציאו אותם מ-.env.")


def safe_env():
    env = {k: v for k, v in os.environ.items() if not KEY_PATTERN.match(k)}
    env["PATH"] = node22_bin() + os.pathsep + env.get("PATH", "")
    env["DO_NOT_TRACK"] = "1"
    env["HYPERFRAMES_NO_TELEMETRY"] = "1"
    env["HYPERFRAMES_SKIP_SKILLS"] = "1"
    # תיקיית הרשאות ריקה - גם אם אי פעם ייווצר ~/.heygen/credentials, הכלי לא יראה אותו
    env["HEYGEN_CONFIG_DIR"] = tempfile.mkdtemp(prefix="hf-noauth-")
    return env


def hf(args, cwd, capture=False):
    for a in args:
        if any(a == f or a.startswith(f + "=") for f in BLOCKED_FLAGS):
            die(f"הדגל {a} חסום (ענן/פרסום/דוקר).")
    cmd = ["npx", "-y", PIN] + list(args)
    return subprocess.run(cmd, cwd=str(cwd), env=safe_env(), text=True,
                          capture_output=capture)


def campaign_dir(a):
    d = CLIENTS / a.client / "campaigns" / a.campaign
    if not d.is_dir():
        die(f"אין קמפיין: {d.relative_to(ROOT)}")
    return d


def project_dir(a):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", a.name):
        die("--name: אותיות לטיניות קטנות, ספרות, - ו-_ בלבד.")
    return campaign_dir(a) / "video" / f"hf-{a.name}"


def cmd_init(a):
    proj = project_dir(a)
    if proj.exists():
        die(f"הפרויקט כבר קיים: {proj.relative_to(ROOT)}")
    preset, w, h = FORMATS[a.format]
    proj.parent.mkdir(parents=True, exist_ok=True)
    r = hf(["init", proj.name, "--example", "blank", "--resolution", preset,
            "--non-interactive", "--skip-skills"], cwd=proj.parent, capture=True)
    if r.returncode != 0 or not (proj / "index.html").exists():
        print(r.stdout[-2000:], r.stderr[-2000:])
        die("init נכשל.")
    # הוראות לסוכן שהכלי שותל (התקנת סקילים, publish לענן) - לא חלק מהפרויקט שלנו
    for f in ("CLAUDE.md", "AGENTS.md"):
        (proj / f).unlink(missing_ok=True)
    # בלי קיצורי דרך לפרסום ולסטודיו - רק check ו-render נשארים ב-package.json
    pkg = proj / "package.json"
    if pkg.exists():
        data = json.loads(pkg.read_text(encoding="utf-8"))
        for k in ("publish", "dev", "preview"):
            data.get("scripts", {}).pop(k, None)
        pkg.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    idx = proj / "index.html"
    html = idx.read_text(encoding="utf-8")
    html = html.replace('<html lang="en"', '<html lang="he" dir="rtl"', 1)
    if a.format == "feed":
        html = (html.replace("height=1920", f"height={h}").replace("height: 1920px", f"height: {h}px")
                    .replace('data-height="1920"', f'data-height="{h}"'))
    idx.write_text(html, encoding="utf-8")
    # גופן המותג והלוגו - מקומית, כי הכלי מכיר רק את הגופנים שלו
    (proj / "assets" / "fonts").mkdir(parents=True, exist_ok=True)
    brand = CLIENTS / a.client / "assets"
    for src, dst in ((brand / "fonts" / "Heebo.ttf", proj / "assets" / "fonts" / "Heebo.ttf"),
                     (brand / "logo.png", proj / "assets" / "logo.png")):
        if src.exists():
            shutil.copy2(src, dst)
    print(f"✅ נוצר {proj.relative_to(ROOT)}/ ({a.format}, {w}x{h})")
    print("   נוספו: assets/fonts/Heebo.ttf, assets/logo.png. הוסרו: CLAUDE.md, AGENTS.md.")
    print("   הצעד הבא: לכתוב את index.html לפי .claude/skills/hyperframes-video/SKILL.md, ואז run -- check --json")


def cmd_run(a, extra):
    proj = project_dir(a)
    if not (proj / "index.html").exists():
        die(f"אין פרויקט: {proj.relative_to(ROOT)} (קודם init)")
    if not extra:
        die("חסרה פקודה אחרי --. למשל: run ... -- check --json")
    sub = extra[0]
    if sub == "render":
        die("רינדור רק דרך: hf.py render ... (dry-run, ואז --confirm).")
    if sub == "telemetry" and extra[1:2] in (["status"], ["disable"]):
        pass
    elif sub not in ALLOWED:
        die(f"הפקודה '{sub}' חסומה. מותר: {', '.join(sorted(ALLOWED))}.\n"
            "   ענן, פרסום, חשבון, קול/מוזיקה/תמלול ועדכון סקילים - לא דרך HyperFrames.")
    if sub == "catalog" and any(x in extra for x in ("--install", "-i")):
        die("catalog בקריאה בלבד. התקנת רכיב: run ... -- add <name>")
    sys.exit(hf(extra, cwd=proj).returncode)


def root_attrs(proj):
    html = (proj / "index.html").read_text(encoding="utf-8")
    m = re.search(r'<div[^>]*id="root"[^>]*>', html, re.S)
    tag = m.group(0) if m else ""
    get = lambda k: (re.search(k + r'="([^"]+)"', tag) or [None, None])[1]
    return get("data-duration"), get("data-width"), get("data-height")


def cmd_render(a):
    proj = project_dir(a)
    if not (proj / "index.html").exists():
        die(f"אין פרויקט: {proj.relative_to(ROOT)}")
    camp = campaign_dir(a)
    base = a.out or a.name
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", base):
        die("--out: אותיות לטיניות קטנות, ספרות, - ו-_ בלבד.")
    out = camp / "creatives" / f"{base}-{a.format}.mp4"
    poster = out.with_suffix(".jpg")
    meta = out.with_suffix(".json")
    dur, w, h = root_attrs(proj)
    print(f"=== {'רינדור' if a.confirm else 'DRY-RUN (שום דבר לא מרונדר)'} · HyperFrames {PIN.split('@')[1]} ===")
    print(f"  פרויקט:   {proj.relative_to(ROOT)}/")
    print(f"  אורך:     {dur} שניות · {w}x{h} · 30fps · בלי סאונד")
    print(f"  יוצא אל:  {out.relative_to(ROOT)} + פוסטר {poster.name} (שנייה {a.poster})")
    print("  עלות:     $0 (רינדור מקומי)")
    if out.exists():
        die(f"{out.name} כבר קיים - לא דורסים. גרסה חדשה: --out {base}-v2")
    if not a.confirm:
        print("\nזה היה dry-run. אחרי אישור המשתמש - אותה פקודה עם --confirm.")
        return
    r = hf(["check", "--json"], cwd=proj, capture=True)
    try:
        ok = json.loads(r.stdout).get("ok")
    except Exception:
        ok = False
    if not ok:
        print(r.stdout[-3000:])
        die("check לא עבר - מתקנים לפני רינדור.")
    out.parent.mkdir(parents=True, exist_ok=True)
    r = hf(["render", "-o", str(out), "--quality", "looks"], cwd=proj, capture=True)
    if r.returncode != 0 or not out.exists():
        print(r.stdout[-3000:], r.stderr[-3000:])
        die("הרינדור נכשל.")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(a.poster), "-i", str(out),
                    "-frames:v", "1", "-q:v", "3", str(poster)], check=False)
    meta.write_text(json.dumps({
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "client": a.client, "campaign": a.campaign, "name": base, "format": a.format,
        "engine": f"hyperframes {PIN.split('@')[1]} (local)", "project": str(proj.relative_to(ROOT)),
        "duration_sec": float(dur) if dur else None, "resolution": f"{w}x{h}", "audio": None,
        "poster": poster.name, "render_cost_usd": 0,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    size = out.stat().st_size / 1e6
    print(f"✅ {out.relative_to(ROOT)} ({size:.1f}MB) + {poster.name} + {meta.name}")
    print("   סאונד? מכניסים את ה-mp4 כסצנת clip ב-generate-video, עם קריינות/מוזיקה מ-ElevenLabs דרך השער.")


def main():
    argv = sys.argv[1:]
    extra = []
    if "--" in argv:
        i = argv.index("--")
        argv, extra = argv[:i], argv[i + 1:]
    p = argparse.ArgumentParser(description="HyperFrames safety wrapper")
    sp = p.add_subparsers(dest="cmd", required=True)
    for name in ("init", "run", "render"):
        s = sp.add_parser(name)
        s.add_argument("--client", required=True)
        s.add_argument("--campaign", required=True)
        s.add_argument("--name", required=True)
        if name in ("init", "render"):
            s.add_argument("--format", default="reel", choices=sorted(FORMATS))
        if name == "render":
            s.add_argument("--poster", type=float, default=1.0)
            s.add_argument("--out", help="בסיס שם הקובץ ב-creatives (ברירת מחדל: --name). לגרסאות: drop-v2")
            s.add_argument("--confirm", action="store_true")
    a = p.parse_args(argv)
    env_preflight()
    if shutil.which("ffmpeg") is None:
        die("ffmpeg לא מותקן.")
    {"init": lambda: cmd_init(a), "run": lambda: cmd_run(a, extra), "render": lambda: cmd_render(a)}[a.cmd]()


if __name__ == "__main__":
    main()
