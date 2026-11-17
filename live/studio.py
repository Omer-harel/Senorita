#!/usr/bin/env python3
# הסטודיו - הצד של המק (docs/organic-studio-plan.md). ה-runner (live/runner.py) מריץ:
#   python3 live/studio.py tick    כל דקה: תמונות ← dry-run לטיוטות ← תזמון לפוסטים ש"לתזמון" נלחץ עליהם ← ביטולים ← push
#   python3 live/studio.py sync    פעם בשעה: תמונת המצב של הלוח (הפוסטים של מאיה, מה מתוזמן בפייסבוק) ← studio_sync.board
#   python3 live/studio.py status  קריאה בלבד: מה יש בסטודיו עכשיו
#
# מה קורה לפוסט של מתן (טבלת studio_posts ב-Supabase, שרת ה-hub כותב אותה מהדף):
#   1. התמונות שהעלה מהטלפון יורדות מהדלי, make_post_image.py חותך ל-4:5 עם מגירת הלוגו ($0, מקומי),
#      והגרסה המעובדת עולה חזרה לדלי - הכרטיס בדף מציג אותה.
#   2. לכל טיוטה שלמה נבנית תיקייה clients/<לקוח>/organic/studio/p<id>/ עם schedule.json, ומריצים את הכלי הנעול
#      בלי --confirm. התוצאה (תקין / שגיאות / אזהרות) נשמרת בשורה - מתן רואה אותה לפני שהוא לוחץ "לתזמון".
#   3. פוסט במצב ready ("לתזמון" נלחץ מאחורי הכניסה - זה ה"כן" של מתן, הכרעה מ-04/11/2026): dry-run טרי, ואם תקין -
#      אותה פקודה עם --confirm. פייסבוק מתוזמן ב-Meta, אינסטגרם נכנס ל-queue.json. ואז commit ו-push של התיקייה
#      ושל queue.json (כמו publish_hub.py: על origin/main, בלי לגעת בעבודה פתוחה) - בלי זה השעון בענן לא רואה את התור.
#   4. ביטול: אינסטגרם בתור - meta-organic.py cancel. פייסבוק שכבר ב-Meta - הכלי לא מוחק (בלם #1); מתן ב-Business Suite.
#   5. (מ-06/11/2026) kind: story - תמונה אחת ← 9:16 עם מגירת הלוגו והקריאה לפעולה הצרובה (cta), או סרטון; בלי כיתוב.
#      kind: reel - סרטון עם כיתוב. סרטון מהטלפון (mov/mp4, HEVC, 4K) מומר כאן ב-ffmpeg ל-1080×1920 H.264 עד 50MB
#      (הדרישות של Meta: moov בהתחלה, 9:16, סטורי עד 60 שניות, ריל עד 90), ופריים לכריכה. ההמרה והכריכה עולות לדלי
#      (הכרטיס מציג את הכריכה) ונכנסות לתיקייה שנדחפת ל-git - השעון בענן מעלה מהם. סטורי בשתי הרשתות וריל באינסטגרם
#      הולכים לתור של השעון; ריל בפייסבוק מתוזמן ב-Meta. הביטול של סטורי (גם בפייסבוק) - דרך הכלי.
#   6. (מ-08/11/2026) חבילות השבוע של מאיה - "לתזמון" לכל חבילה מהדף. ראו "חבילות השבוע של מאיה" למטה.
#
# הכלי הנעול לא משתנה. הסקריפט הזה לא מדבר עם Meta בכלל - רק מריץ אותו. --confirm רק לשורות ready של הסטודיו.

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import supa  # noqa: E402
import clients  # noqa: E402  (רישום הלקוחות - client.json)

TOOL = ROOT / "tools" / "meta-organic.py"
MAKE_IMAGE = ROOT / ".claude" / "skills" / "social-post" / "make_post_image.py"
HUB_SKILL = ROOT / ".claude" / "skills" / "campaign-hub"
FIELDS = ("id,created_at,updated_at,title,caption_facebook,caption_instagram,same_caption,platforms,time,alt_text,"
          "images,status,ready_at,cancel_requested,check,result,error,kind,video,cta,publish_now")
NEW_COLS = ("kind", "video", "cta", "publish_now")     # live/schema_studio_v2.sql
FIELDS_V1 = FIELDS.replace(",kind,video,cta,publish_now", "")     # לפני ה-SQL - עובדים כמו קודם (רק פוסטים, רק תזמון)
TZ_IL = ZoneInfo("Asia/Jerusalem")
LEGACY = [False]
NO_CLIENT_COL = [False]    # live/schema_clients.sql עוד לא הורץ - כל השורות של מדפסה
KIND_LABELS = {"post": "פוסט", "story": "סטורי", "reel": "ריל"}
MAX_SECONDS = {"story": 60, "reel": 90}
MIN_SECONDS = 3
MAX_VIDEO_BYTES = 50 * 1024 * 1024
PUSH_MSG = "הסטודיו: פוסט של מתן"
changed = False


def log(msg):
    print(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} סטודיו: {msg}", flush=True)


def iso():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def client_of(row=None):
    """הלקוח של שורה בסטודיו (עמודת client; שורה בלי עמודה - מדפסה). מ-17/11/2026: כמה לקוחות."""
    c = clients.by_slug(clients.slug_of_row(row))
    if c is None:
        raise RuntimeError(f"לקוח לא מוכר בשורה #{(row or {}).get('id')}: {clients.slug_of_row(row)}")
    return c


def client_dir(row=None):
    return client_of(row).dir


def folder_of(row):
    return client_dir(row) / "organic" / "studio" / f"p{row['id']}"


def kind_of(row):
    return row.get("kind") or "post"


def image_fmt(row):
    """איך צריך לעבד את התמונה לפוסט הזה: לסטורי 9:16 עם הקריאה לפעולה, אחרת 4:5. נשמר ב-im["fmt"] - שינוי סוג = עיבוד מחדש."""
    if kind_of(row) == "story":
        return "story:" + (row.get("cta") or "").strip()
    return "post"


def fields():
    f = FIELDS_V1 if LEGACY[0] else FIELDS
    return f if NO_CLIENT_COL[0] else f + ",client"


def rows(method, query, body=None, prefer=None):
    """studio_posts עם העמודות של הסטודיו. אם הטבלה עוד בלי kind/video/cta (schema_studio_v2.sql לא הורץ) - נופלים
    לעמודות הישנות, הכל נחשב פוסט, ומזכירים בלוג פעם בסבב."""
    q = dict(query, select=fields())
    try:
        return supa.rest(method, "studio_posts", q, body, prefer)
    except supa.SupaError as e:
        if not LEGACY[0] and str(e).startswith("400") and any(c in str(e) for c in NEW_COLS):
            LEGACY[0] = True
            log("טבלת הסטודיו בלי העמודות של סטורי/ריל - להריץ live/schema_studio_v2.sql ב-SQL Editor. בינתיים פוסטים בלבד.")
            q["select"] = fields()
            return supa.rest(method, "studio_posts", q, body, prefer)
        if not NO_CLIENT_COL[0] and str(e).startswith("400") and "client" in str(e):
            NO_CLIENT_COL[0] = True
            log("טבלת הסטודיו בלי עמודת client - להריץ live/schema_clients.sql ב-SQL Editor. בינתיים הכל של מדפסה.")
            q["select"] = fields()
            return supa.rest(method, "studio_posts", q, body, prefer)
        raise


def patch(row, body, where=None):
    q = {"id": f"eq.{row['id']}"}
    q.update(where or {})
    if LEGACY[0]:
        body = {k: v for k, v in body.items() if k not in NEW_COLS}
    got = rows("PATCH", q, dict(body, updated_at=iso()), "return=representation")
    return got[0] if got else None


def event(message):
    try:
        supa.add_event({"agent_name": "manager", "event": "Runner", "message": message[:500],
                        "payload": {"studio": True, "runner": True}})
    except supa.SupaError:
        pass


def run(cmd, timeout=900):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout + ("\n" + r.stderr if r.stderr.strip() else "")).strip()


# ---------- תמונות ----------

def local_name(im, processed=True):
    tok = Path(im["processed" if processed else "path"]).stem
    if processed and tok.startswith("p-"):      # בדלי: p-<token>.jpg; במק: post-<token>.jpg (אותו קובץ, שם אחד)
        tok = tok[2:]
    return f"post-{tok}.jpg"


def process_images(row):
    """לכל תמונה בלי גרסה מעובדת: הורדה ← 4:5 עם מגירת הלוגו ← העלאה לדלי. מחזיר את השורה המעודכנת."""
    images = list(row.get("images") or [])
    fmt = image_fmt(row)
    todo = [i for i, im in enumerate(images) if not im.get("processed") or im.get("fmt", "post") != fmt]
    if not todo:
        return row
    folder = folder_of(row)
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        for i in todo:
            im = images[i]
            src = Path(t) / f"src-{i}.{im.get('kind') or 'jpg'}"
            try:
                src.write_bytes(supa.storage("GET", f"studio/{im['path']}"))
            except supa.SupaError as e:
                log(f"#{row['id']}: התמונה {im['path']} לא ירדה ({str(e)[:60]})")
                continue
            if im.get("kind") == "heic" and shutil.which("sips"):     # HEIC מהאייפון - קודם JPEG
                jpg = Path(t) / f"src-{i}.jpg"
                subprocess.run(["sips", "-s", "format", "jpeg", str(src), "--out", str(jpg)], capture_output=True)
                if jpg.exists():
                    src = jpg
            tok = Path(im["path"]).stem
            out = folder / f"post-{tok}.jpg"
            cmd = [sys.executable, str(MAKE_IMAGE), "--src", str(src), "--out", str(out), "--client", client_dir(row).name]
            if fmt != "post":
                cmd += ["--format", "story"]
                if fmt[len("story:"):]:
                    cmd += ["--cta", fmt[len("story:"):]]
            code, text = run(cmd)
            if code != 0 or not out.exists():
                log(f"#{row['id']}: עיבוד התמונה נכשל: {text[-200:]}")
                images[i] = dict(im, error="עיבוד התמונה נכשל במק")
                continue
            ppath = f"{row['id']}/p-{tok}.jpg"
            try:
                supa.storage("POST", f"studio/{ppath}", out.read_bytes(), "image/jpeg")
            except supa.SupaError as e:
                log(f"#{row['id']}: העלאת התמונה המעובדת נכשלה ({str(e)[:60]})")
                continue
            images[i] = {k: v for k, v in dict(im, processed=ppath, fmt=fmt).items() if k != "error"}
    return patch(row, {"images": images}) or dict(row, images=images)


# ---------- וידאו (סטורי / ריל) ----------

def ffprobe(path):
    """(משך בשניות, רוחב, גובה) או None אם ffprobe חסר או הקובץ לא נקרא."""
    if not shutil.which("ffprobe"):
        return None
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration",
                        "-of", "json", str(path)], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    try:
        d = json.loads(r.stdout)
        st = (d.get("streams") or [{}])[0]
        return float(d["format"]["duration"]), int(st.get("width") or 0), int(st.get("height") or 0)
    except (KeyError, ValueError, TypeError):
        return None


def convert_video(src, out, seconds):
    """ffmpeg: 9:16 (1080×1920, חיתוך למרכז), H.264 + AAC, moov בהתחלה, קצב סיביות לפי המשך כדי להישאר מתחת ל-50MB."""
    vb = max(1500, min(8000, int(44 * 8 * 1024 / max(seconds, 1)) - 160))     # קילוביט לשנייה
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(src),
           "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30",
           "-c:v", "libx264", "-preset", "medium", "-profile:v", "high", "-pix_fmt", "yuv420p",
           "-b:v", f"{vb}k", "-maxrate", f"{vb}k", "-bufsize", f"{2 * vb}k", "-g", "60",
           "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-movflags", "+faststart", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    return r.returncode == 0 and out.exists(), (r.stderr or "").strip()[-300:]


def process_video(row):
    """הסרטון מהטלפון: הורדה ← ffprobe ← המרה ל-9:16 H.264 ← כריכה ← העלאה לדלי. השגיאות (ארוך מדי, לא נקרא) נשמרות
    ב-video.error והכרטיס מציג אותן. מחזיר את השורה המעודכנת."""
    vid = row.get("video")
    if not vid or vid.get("processed") or vid.get("error"):
        return row
    kind = kind_of(row)
    folder = folder_of(row)
    folder.mkdir(parents=True, exist_ok=True)
    tok = Path(vid["path"]).stem

    def fail(msg):
        v = dict(vid, error=msg)
        log(f"#{row['id']}: וידאו - {msg}")
        return patch(row, {"video": v}) or dict(row, video=v)

    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        return fail("במק חסר ffmpeg - אי אפשר להמיר את הסרטון")
    with tempfile.TemporaryDirectory() as t:
        src = Path(t) / f"src.{vid.get('kind') or 'mp4'}"
        try:
            src.write_bytes(supa.storage("GET", f"studio/{vid['path']}", timeout=600))
        except supa.SupaError as e:
            log(f"#{row['id']}: הסרטון לא ירד ({str(e)[:60]})")
            return row
        info = ffprobe(src)
        if not info:
            return fail("הסרטון לא נקרא (לא MP4/MOV תקין)")
        seconds, w, h = info
        limit = MAX_SECONDS.get(kind, 90)
        if seconds < MIN_SECONDS:
            return fail(f"הסרטון קצר מ-{MIN_SECONDS} שניות")
        if seconds > limit + 0.5:
            return fail(f"{KIND_LABELS.get(kind, kind)}: עד {limit} שניות (הסרטון {seconds:.0f})")
        if w and h and w > h:
            log(f"#{row['id']}: סרטון רוחבי {w}×{h} - נחתך למרכז ל-9:16")
        out = folder / f"video-{tok}.mp4"
        ok, err = convert_video(src, out, seconds)
        if not ok:
            return fail("ההמרה נכשלה במק" + (f": {err[-120:]}" if err else ""))
        if out.stat().st_size > MAX_VIDEO_BYTES:
            out.unlink(missing_ok=True)
            return fail("גם אחרי המרה הסרטון מעל 50MB - לקצר אותו")
        cover = folder / f"cover-{tok}.jpg"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "1", "-i", str(out), "-frames:v", "1", "-q:v", "3", str(cover)],
                       capture_output=True, text=True, timeout=120)
        if not cover.exists():
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(out), "-frames:v", "1", "-q:v", "3", str(cover)],
                           capture_output=True, text=True, timeout=120)
    ppath, cpath = f"{row['id']}/p-{tok}.mp4", f"{row['id']}/p-{tok}-cover.jpg"
    try:
        supa.storage("POST", f"studio/{ppath}", out.read_bytes(), "video/mp4", timeout=900)
        if cover.exists():
            supa.storage("POST", f"studio/{cpath}", cover.read_bytes(), "image/jpeg")
    except supa.SupaError as e:
        log(f"#{row['id']}: העלאת הסרטון המומר נכשלה ({str(e)[:60]})")
        return row
    v = {k: x for k, x in dict(vid, processed=ppath, cover=cpath if cover.exists() else None, duration=round(seconds, 1),
                                width=1080, height=1920, out_size=out.stat().st_size).items() if k != "error"}
    log(f"#{row['id']}: הסרטון הומר ({seconds:.0f} שניות, {out.stat().st_size // 1024}KB)")
    return patch(row, {"video": v}) or dict(row, video=v)


def video_names(row):
    """(שם הסרטון המומר, שם הכריכה) בתיקייה המקומית - מורידים מהדלי אם חסרים (מק אחר / תיקייה שנמחקה)."""
    vid = row.get("video") or {}
    if not vid.get("processed"):
        return None, None
    folder = folder_of(row)
    folder.mkdir(parents=True, exist_ok=True)
    tok = Path(vid["path"]).stem
    v = folder / f"video-{tok}.mp4"
    if not v.exists():
        v.write_bytes(supa.storage("GET", f"studio/{vid['processed']}", timeout=600))
    c = None
    if vid.get("cover"):
        c = folder / f"cover-{tok}.jpg"
        if not c.exists():
            c.write_bytes(supa.storage("GET", f"studio/{vid['cover']}"))
    return v.name, (c.name if c else None)


def ensure_local_images(row):
    """הקבצים המעובדים בתיקייה המקומית, בסדר של הרשימה (מק אחר / תיקייה שנמחקה - מורידים מהדלי)."""
    folder = folder_of(row)
    folder.mkdir(parents=True, exist_ok=True)
    names = []
    for im in row.get("images") or []:
        if not im.get("processed"):
            continue
        f = folder / local_name(im)
        if not f.exists():
            f.write_bytes(supa.storage("GET", f"studio/{im['processed']}"))
        names.append(f.name)
    return names


# ---------- schedule.json ו-dry-run ----------

def row_hash(row):
    key = {k: row.get(k) for k in ("title", "caption_facebook", "caption_instagram", "same_caption", "platforms", "time", "alt_text",
                                   "kind", "cta", "publish_now")}
    key["images"] = [(im.get("path"), im.get("processed"), im.get("fmt")) for im in row.get("images") or []]
    vid = row.get("video") or {}
    key["video"] = (vid.get("path"), vid.get("processed"), vid.get("error"))
    return hashlib.sha256(json.dumps(key, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def missing(row):
    """מה חסר לפני שבכלל מריצים את הכלי (אותן בדיקות כמו בשרת, פלוס: כל התמונות מעובדות)."""
    errs = []
    plats = row.get("platforms") or []
    if not plats:
        errs.append("לא נבחרה רשת")
    kind = kind_of(row)
    imgs, vid = row.get("images") or [], row.get("video") or {}
    fmt = image_fmt(row)
    unready = [im for im in imgs if not im.get("processed") or im.get("fmt", "post") != fmt]
    if kind == "post":
        if not imgs:
            errs.append("אין תמונה")
        if vid:
            errs.append("לפוסט בפיד מעלים תמונות - להסיר את הסרטון, או להחליף לריל")
    elif kind == "story":
        if not imgs and not vid:
            errs.append("לסטורי צריך תמונה אחת או סרטון")
        if imgs and vid:
            errs.append("סטורי: תמונה או סרטון, לא שניהם")
        if len(imgs) > 1:
            errs.append("סטורי: תמונה אחת בלבד")
    else:
        if not vid:
            errs.append("לריל צריך סרטון")
        if imgs:
            errs.append("ריל: בלי תמונות - הכריכה נלקחת מהסרטון")
    if unready:
        errs.append("המק עוד מעבד את התמונות" if not any(im.get("error") for im in unready) else "תמונה אחת לא עברה עיבוד - להסיר אותה")
    if vid and kind != "post":
        if vid.get("error"):
            errs.append(vid["error"])
        elif not vid.get("processed"):
            errs.append("המק עוד ממיר את הסרטון")
    fb = (row.get("caption_facebook") or "").strip()
    ig = fb if row.get("same_caption", True) else (row.get("caption_instagram") or "").strip()
    if kind != "story":
        if "facebook" in plats and not fb:
            errs.append("חסר כיתוב לפייסבוק")
        if "instagram" in plats and not ig:
            errs.append("חסר כיתוב לאינסטגרם")
    if not row.get("time") and not row.get("publish_now"):
        errs.append("חסרים תאריך ושעה")
    return errs


def write_schedule(row, names, video=None, cover=None):
    folder = folder_of(row)
    kind = kind_of(row)
    fb = (row.get("caption_facebook") or "").strip()
    ig = fb if row.get("same_caption", True) else (row.get("caption_instagram") or "").strip()
    name = (row.get("title") or (fb.splitlines()[0] if fb else "") or f"{KIND_LABELS[kind]} {row['id']}")[:60]
    # "עכשיו" (06/11/2026): time: "now" - הכלי הנעול מפרסם מיד ב---confirm. אחרי הפרסום הקובץ נכתב שוב עם השעה בפועל.
    post = {"id": f"p{row['id']}", "kind": kind, "name": name, "time": "now" if row.get("publish_now") else row["time"],
            "platforms": row.get("platforms") or []}
    if kind == "story":
        if video:
            post["video"] = video
        else:
            post["images"] = names[:1]
    elif kind == "reel":
        post.update(video=video, caption_facebook=fb, caption_instagram=ig)
        if cover:
            post["cover"] = cover
    else:
        post.update(images=names, caption_facebook=fb, caption_instagram=ig)
        if (row.get("alt_text") or "").strip():
            post["alt_text"] = [row["alt_text"].strip()] * len(names)
    data = {"_הסבר": "פוסט של מתן מהסטודיו (hub/studio.html). נכתב ע\"י live/studio.py - לא לערוך ידנית.",
            "title": f"הסטודיו: {name}", "source": "studio", "studio_id": row["id"], "posts": [post]}
    (folder / "schedule.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return f"organic/studio/p{row['id']}#p{row['id']}"


def parse_tool(text):
    errors = [l.lstrip("❌ ").strip() for l in text.splitlines() if l.strip().startswith("❌")]
    warns = [l.lstrip("⚠️ ").strip() for l in text.splitlines() if l.strip().startswith("⚠️") or "↳ ⚠️" in l]
    return errors, warns


def dry_run(row):
    """בונה את התיקייה ומריץ את הכלי הנעול בלי --confirm. מחזיר check (ולא נוגע ב-Meta לכתיבה)."""
    errs = missing(row)
    if errs:
        return {"hash": row_hash(row), "ok": False, "errors": errs, "warnings": [], "at": iso(), "local": True}
    names = ensure_local_images(row)
    video, cover = video_names(row)
    write_schedule(row, names, video, cover)
    code, text = run([sys.executable, str(TOOL), "schedule", str(folder_of(row))], timeout=300)
    errors, warns = parse_tool(text)
    if code != 0 and not errors:
        errors = [text[-300:] or "הכלי נכשל בלי הסבר"]
    return {"hash": row_hash(row), "ok": code == 0, "errors": errors, "warnings": warns, "at": iso(),
            "lines": [l for l in text.splitlines() if l.strip()][-12:]}


# ---------- git: commit ו-push של התיקייה ו-queue.json (כמו publish_hub.py) ----------

def git(*args, env=None, check=True):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, env=env)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args[:2])}: {r.stderr.strip()[:300]}")
    return r.stdout.strip()


def refresh_queue(cdir):
    """queue.json המקומי של הלקוח ← הגרסה ב-GitHub (השעון בענן מעדכן אותו), אבל רק אם אין בו שינוי מקומי שלא נשמר."""
    rel = f"clients/{cdir.name}/organic/queue.json"
    try:
        git("fetch", "-q", "origin", "main")
        if subprocess.run(["git", "-C", str(ROOT), "diff", "--quiet", "HEAD", "--", rel]).returncode != 0:
            log("queue.json שונה מקומית ולא נשמר - לא מרענן מ-GitHub")
            return
        remote = git("show", f"origin/main:{rel}")
        (ROOT / rel).write_text(remote + "\n", encoding="utf-8")
    except RuntimeError as e:
        log(f"רענון queue.json: {e}")


def push(paths, message):
    """commit של הנתיבים האלה בלבד על origin/main (אינדקס זמני) ו-push. מחזיר (הצליח, הודעה)."""
    try:
        git("fetch", "-q", "origin", "main")
        base = git("rev-parse", "origin/main")
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
            git("read-tree", base, env=env)
            git("add", "--", *paths, env=env)
            tree = git("write-tree", env=env)
        if tree == git("rev-parse", f"{base}^{{tree}}"):
            return True, "אין שינוי"
        commit = git("commit-tree", tree, "-p", base, "-m", message)
        r = subprocess.run(["git", "-C", str(ROOT), "push", "-q", "origin", f"{commit}:refs/heads/main"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            return False, f"ה-push נכשל: {r.stderr.strip()[:200]}"
        git("fetch", "-q", "origin", "main")
        git("add", "--", *paths)
        if subprocess.run(["git", "-C", str(ROOT), "merge", "-q", "--ff-only", "origin/main"], capture_output=True).returncode != 0:
            git("reset", "-q", "--", *paths, check=False)
        return True, "נדחף"
    except RuntimeError as e:
        return False, str(e)


def push_paths(row):
    rel = f"clients/{client_dir(row).name}"
    return [f"{rel}/organic/studio/p{row['id']}", f"{rel}/organic/queue.json"]


# ---------- הסבב ----------

def cleanup(keep_ids):
    """תיקיות של פוסטים שנמחקו מהדף ולא נכנסו ל-git (טיוטות) - נמחקות. מה שכבר ב-git נשאר (השעון בענן צריך את התמונות)."""
    for c in clients.all_clients():
        cleanup_dir(c.dir / "organic" / "studio", keep_ids)


def cleanup_dir(base, keep_ids):
    if not base.is_dir():
        return
    for f in base.iterdir():
        m = re.fullmatch(r"p(\d+)", f.name)
        if not m or int(m.group(1)) in keep_ids or not f.is_dir():
            continue
        if git("ls-files", "--", str(f), check=False):
            continue
        shutil.rmtree(f, ignore_errors=True)
        log(f"#{m.group(1)}: התיקייה של הטיוטה שנמחקה הוסרה")


def tick():
    global changed
    all_ids = {r["id"] for r in supa.rest("GET", "studio_posts", {"select": "id", "limit": "1000"})}
    cleanup(all_ids)
    for row in rows("GET", {"status": "in.(draft,ready,scheduled)", "order": "id.asc", "limit": "100"}):
        try:
            if row["status"] == "draft":
                handle_draft(row)
            elif row["status"] == "ready":
                handle_ready(row)
            elif row["status"] == "scheduled":
                handle_scheduled(row)
        except supa.SupaError as e:
            log(f"#{row['id']}: Supabase: {e}")
        except subprocess.TimeoutExpired:
            log(f"#{row['id']}: הכלי לא סיים בזמן")
            if row["status"] == "ready":
                patch(row, {"status": "failed", "error": "הכלי הנעול לא סיים בזמן - לנסות שוב"})
    try:
        handle_weeks()
    except (supa.SupaError, RuntimeError) as e:
        log(f"חבילות: {e}")
    except subprocess.TimeoutExpired:
        log("חבילות: הכלי לא סיים בזמן")
    print("changed" if changed else "quiet")


def handle_draft(row):
    global changed
    row = process_images(row)
    row = process_video(row)
    h = row_hash(row)
    if (row.get("check") or {}).get("hash") == h:
        return
    changed = True
    patch(row, {"check": dry_run(row)}, {"status": "eq.draft"})
    log(f"#{row['id']}: בדיקה עודכנה")


def handle_ready(row):
    global changed
    took = patch(row, {"status": "working"}, {"status": "eq.ready"})     # תפיסה - שה-runner לא ייקח פעמיים
    if not took:
        return
    changed = True
    row = process_images(took)
    row = process_video(row)
    check = dry_run(row)
    if not check["ok"]:
        patch(row, {"status": "failed", "check": check, "error": "; ".join(check["errors"])[:500]})
        log(f"#{row['id']}: dry-run נכשל - {check['errors'][:1]}")
        event(f"הסטודיו: הפוסט \"{row.get('title') or row['id']}\" לא תוזמן - {check['errors'][0] if check['errors'] else '?'}")
        return
    plats = row.get("platforms") or []
    kind = kind_of(row)
    if "instagram" in plats or kind == "story":
        refresh_queue(client_dir(row))
    # ה"כן" של מתן: הלחיצה "לתזמון" / "לפרסם עכשיו" מאחורי הכניסה (הכרעה 04/11/2026, "עכשיו" מ-06/11/2026). רק כאן, ורק לשורה הזו.
    now = bool(row.get("publish_now"))
    code, text = run([sys.executable, str(TOOL), "schedule", str(folder_of(row)), "--confirm"], timeout=900 if now else 600)
    errors, _ = parse_tool(text)
    key = f"organic/studio/p{row['id']}#p{row['id']}"
    fb_ok = "facebook" in plats and "✅ פייסבוק" in text
    # fb = מתוזמן ב-Meta (פוסט/ריל - ביטול ב-Business Suite) · fb_queue = סטורי בפייסבוק בתור של השעון (ביטול דרך הכלי)
    # now = פורסם מיד (כל הרשתות) - אין מה לבטל
    result = {"folder": f"organic/studio/p{row['id']}", "key": key, "kind": kind, "now": now,
              "fb": fb_ok and kind != "story", "fb_queue": fb_ok and kind == "story",
              "ig": "instagram" in plats and "✅ אינסטגרם" in text,
              "confirmed_at": iso(), "lines": [l for l in text.splitlines() if l.strip()][-8:]}
    verb = "פורסם" if now else "תוזמן"
    if code != 0:
        patch(row, {"status": "failed", "check": check, "result": result,
                    "error": ("; ".join(errors) if errors else text[-300:])[:500]})
        log(f"#{row['id']}: --confirm נכשל")
        event(f"הסטודיו: הפוסט \"{row.get('title') or row['id']}\" - {'הפרסום' if now else 'התזמון'} נכשל")
        return
    body = {"status": "scheduled", "check": check, "result": result}
    if now:     # השעה בפועל - לכרטיס, ללוח ולדף הבית (schedule.json נכתב שוב עם השעה במקום "now")
        actual = dt.datetime.now(TZ_IL).strftime("%Y-%m-%dT%H:%M")
        body["time"] = actual
        write_schedule(dict(row, time=actual, publish_now=False), ensure_local_images(row), *video_names(row))
    ok, note = push(push_paths(row), f"{PUSH_MSG}: {row.get('title') or row['id']}")
    result.update(pushed=ok, push_note=note)
    patch(row, dict(body, error=None if ok else f"{verb}, אבל {note}"))
    log(f"#{row['id']}: {verb} ({'נדחף' if ok else note})")
    event(f"הסטודיו: הפוסט \"{row.get('title') or row['id']}\" {verb}" + ("" if now else f" ל-{row.get('time', '')}"))


def handle_scheduled(row):
    global changed
    res = row.get("result") or {}
    if row.get("cancel_requested") and res.get("now"):     # פורסם מיד - אין תור ואין תזמון לבטל; הכלי לא מוחק (בלם #1)
        changed = True
        patch(row, {"cancel_requested": False, "result": dict(res, cancel="כבר פורסם - אין מה לבטל. מחיקה: בפייסבוק ובאינסטגרם עצמם.")})
        log(f"#{row['id']}: בקשת ביטול לפוסט שכבר פורסם - נדחתה")
        return
    if row.get("cancel_requested"):
        changed = True
        note = []
        if res.get("ig") or res.get("fb_queue"):     # cancel בלי --platform = כל הממתינים של המפתח, בשתי הרשתות
            code, text = run([sys.executable, str(TOOL), "cancel", res.get("key", "")], timeout=120)
            what = "התור בוטל" if res.get("fb_queue") else "אינסטגרם בוטל"
            note.append(what if code == 0 else f"הביטול בתור נכשל: {text[-150:]}")
            if code == 0:
                ok, pn = push([push_paths(row)[1]], f"הסטודיו: ביטול - {row.get('title') or row['id']}")
                if not ok:
                    note.append(pn)
        if res.get("fb"):
            note.append("פייסבוק: מבטלים ב-Business Suite (תוכן ← מתוזמנים" + (", רילים" if res.get("kind") == "reel" else "") + ") - הכלי לא מוחק")
        patch(row, {"status": "cancelled", "cancel_requested": False, "result": dict(res, cancel=" · ".join(note))})
        log(f"#{row['id']}: ביטול - {' · '.join(note)}")
        return
    if res and not res.get("pushed") and res.get("confirmed_at"):     # ה-push נכשל בפעם הקודמת - עוד ניסיון
        ok, note = push(push_paths(row), f"{PUSH_MSG}: {row.get('title') or row['id']}")
        if ok:
            changed = True
            patch(row, {"result": dict(res, pushed=True, push_note=note), "error": None})
            log(f"#{row['id']}: ה-push הצליח בניסיון חוזר")


# ---------- חבילות השבוע של מאיה: "לתזמון" מהדף (מתן 08/11/2026) ----------
# מאיה כותבת clients/<לקוח>/organic/<תאריך>/schedule.json אחרי שמתן בוחר גרסאות. sync מריץ עליה את הכלי הנעול בלי
# --confirm ומציג בסטודיו מה יתוזמן (board.weeks). הלחיצה "לתזמון" מאחורי הכניסה היא ה"כן" של מתן לחבילה הזו בדיוק
# (טביעת אצבע של schedule.json והקבצים) - השרת כותב שורה approve:<תיקייה> ב-studio_sync, ו-tick כאן: בודק שהחבילה
# לא השתנתה מאז, dry-run טרי, ורק אז אותה פקודה עם --confirm, ו-commit + push של התיקייה ושל queue.json.
# הכלי מדלג לבד על מה שכבר מתוזמן או בתור. אורגני בלבד ($0) - שום דבר שעולה כסף לא עובר כאן.
WEEK_ROW = "approve:"


def week_key(c, rel):
    """המזהה של חבילה ב-studio_sync: approve:<תיקייה> למדפסה (כמו קודם), approve:<slug>:<תיקייה> לשאר הלקוחות."""
    return rel if c.slug == clients.DEFAULT_SLUG else f"{c.slug}:{rel}"


def split_key(key):
    """approve:<...> ← (לקוח, תיקייה יחסית). מפתח בלי slug מוכר = מדפסה."""
    head, _, rest = key.partition(":")
    c = clients.by_slug(head) if rest else None
    if c is not None and c.slug != clients.DEFAULT_SLUG:
        return c, rest
    return clients.by_slug(clients.DEFAULT_SLUG), key


def publishing_clients():
    """רק לקוחות עם חיבור Meta - לאחרים הכלי הנעול מסרב לתזמן, אז אין חבילות לבדוק או לאשר."""
    return [c for c in clients.all_clients() if c.has_meta]


def week_dirs(cdir):
    out = []
    for f in sorted((cdir / "organic").glob("*/schedule.json")) + sorted((cdir / "campaigns").glob("*/organic/schedule.json")):
        if "/organic/studio/" in f.as_posix():
            continue
        out.append(f.parent)
    return out


def week_rel(d, cdir):
    return d.relative_to(cdir).as_posix()


def week_hash(d):
    """טביעת אצבע של החבילה: schedule.json וכל קובץ מדיה שהוא מפנה אליו (שם, גודל, זמן שינוי)."""
    h = hashlib.sha256((d / "schedule.json").read_bytes())
    try:
        data = json.loads((d / "schedule.json").read_text(encoding="utf-8"))
    except ValueError:
        return h.hexdigest()[:16]
    for p in data.get("posts", []):
        for name in list(p.get("images") or []) + [p.get("video") or "", p.get("cover") or ""]:
            f = d / name if name else None
            if f and f.is_file():
                st = f.stat()
                h.update(f"{name}:{st.st_size}:{int(st.st_mtime)}".encode())
    return h.hexdigest()[:16]


ROW_RE = re.compile(r"^(\S+ \d{1,2}/\d{1,2} \d{2}:\d{2})\s+(facebook|instagram)\s+(\S+)\s+(.+?)\s{2,}")


def week_check(d, cdir):
    """dry-run של החבילה. מחזיר מה יתוזמן (פריטים שלא ידולגו), שגיאות ואזהרות. בלי --confirm."""
    code, text = run([sys.executable, str(TOOL), "schedule", str(d)], timeout=300)
    errors, warns = parse_tool(text)
    if code != 0 and not errors:
        errors = [text[-300:] or "הכלי נכשל בלי הסבר"]
    items, lines = [], text.splitlines()
    for i, l in enumerate(lines):
        m = ROW_RE.match(l)
        if not m:
            continue
        note = lines[i + 1].strip() if i + 1 < len(lines) and lines[i + 1].strip().startswith("↳") else ""
        items.append({"when": m.group(1), "net": m.group(2), "kind": m.group(3), "name": m.group(4).strip(),
                      "skip": "ידולג" in note, "note": note.lstrip("↳ ").strip()[:120]})
    title, preview = "", []
    try:
        data = json.loads((d / "schedule.json").read_text(encoding="utf-8"))
        title = data.get("title") or ""
        rel = week_rel(d, cdir)
        for p in data.get("posts", []):      # התצוגה המקדימה בסטודיו: הכיתובים המלאים, והמדיה מהריפו (השרת מגיש מאחורי הכניסה)
            media = [f"{rel}/{n}" for n in (p.get("images") or []) if (d / n).is_file()]
            preview.append({"id": p.get("id"), "name": p.get("name") or p.get("id"), "kind": p.get("kind") or "post",
                            "time": p.get("time"), "platforms": p.get("platforms") or [],
                            "caption_facebook": p.get("caption_facebook") or "", "caption_instagram": p.get("caption_instagram") or "",
                            "images": media, "video": f"{rel}/{p['video']}" if p.get("video") and (d / p["video"]).is_file() else None,
                            "alt": p.get("alt_text") or []})
    except ValueError:
        pass
    pending = [x for x in items if not x["skip"]]
    return {"week": week_rel(d, cdir), "title": title, "hash": week_hash(d), "ok": code == 0 and not errors,
            "errors": errors[:6], "warnings": warns[:6], "items": items, "pending": len(pending), "at": iso(),
            "preview": preview}


def weeks_board(c):
    """לכל חבילה של הלקוח שיש בה עוד משהו לתזמן (או שאושרה לאחרונה) - תוצאת ה-dry-run, ללוח בסטודיו."""
    if not c.has_meta:
        return []
    cdir = c.dir
    out = []
    now = dt.datetime.now(TZ_IL).strftime("%Y-%m-%dT%H:%M")
    recent = set()
    try:
        cutoff = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=3)).isoformat()
        for r in supa.rest("GET", "studio_sync", {"select": "id,data", "id": f"like.{WEEK_ROW}*"}):
            if str((r.get("data") or {}).get("done_at") or (r.get("data") or {}).get("at") or "") >= cutoff[:19]:
                kc, krel = split_key(r["id"][len(WEEK_ROW):])
                if kc is not None and kc.slug == c.slug:
                    recent.add(krel)
    except supa.SupaError:
        pass
    for d in week_dirs(cdir):
        try:      # רק חבילות שיש בהן עוד משהו קדימה (חבילה שכל התאריכים בה עברו - לא מציגים)
            times = [str(p.get("time") or "") for p in json.loads((d / "schedule.json").read_text(encoding="utf-8")).get("posts", [])]
        except ValueError:
            times = []
        if not any(t == "now" or t[:16] >= now for t in times):
            continue
        try:
            chk = week_check(d, cdir)
        except subprocess.TimeoutExpired:
            chk = {"week": week_rel(d, cdir), "title": "", "hash": week_hash(d), "ok": False, "errors": ["הבדיקה לא סיימה בזמן"],
                   "warnings": [], "items": [], "pending": 0, "at": iso()}
        if chk["pending"] or chk["week"] in recent:
            out.append(chk)
    return out


def handle_weeks():
    """אישורים מהדף (studio_sync, id = approve:<תיקייה>, status ready) ← תזמון אמיתי דרך הכלי הנעול."""
    global changed
    try:
        got = supa.rest("GET", "studio_sync", {"select": "id,data", "id": f"like.{WEEK_ROW}*"})
    except supa.SupaError as e:
        log(f"חבילות: Supabase: {e}")
        return
    for r in got:
        data = r.get("data") or {}
        if data.get("status") != "ready":
            continue
        c, rel = split_key(r["id"][len(WEEK_ROW):])
        if c is None or not c.has_meta:
            continue      # לקוח בלי חיבור Meta - לא תופסים (הכלי הנעול היה מסרב בכל מקרה)
        cdir = c.dir
        took = supa.rest("PATCH", "studio_sync", {"id": f"eq.{r['id']}", "data->>status": "eq.ready", "select": "id,data"},
                         {"data": dict(data, status="working", taken_at=iso()), "updated_at": iso()}, "return=representation")
        if not took:
            continue
        changed = True
        d = (cdir / rel).resolve()

        def done(status, **kw):
            supa.rest("PATCH", "studio_sync", {"id": f"eq.{r['id']}"},
                      {"data": dict(data, status=status, done_at=iso(), **kw), "updated_at": iso()}, "return=minimal")

        if cdir.resolve() not in d.parents or not (d / "schedule.json").is_file() or "/organic/studio/" in d.as_posix():
            done("failed", error="החבילה לא נמצאה במק")
            continue
        if week_hash(d) != data.get("hash"):
            done("failed", error="החבילה השתנתה מאז שאישרת (כיתוב, שעה או תמונה). לבדוק ולאשר שוב.")
            log(f"חבילה {rel}: השתנתה מאז האישור - לא תוזמנה")
            continue
        check = week_check(d, cdir)
        if not check["ok"]:
            done("failed", error="; ".join(check["errors"])[:500] or "הבדיקה נכשלה", check=check)
            event(f"חבילת השבוע {check['title'] or rel} לא תוזמנה: {(check['errors'] or ['?'])[0][:200]}")
            continue
        if not check["pending"]:
            done("scheduled", note="הכול כבר היה מתוזמן או בתור", check=check)
            continue
        if any(x["net"] == "instagram" or x["kind"] == "סטורי" for x in check["items"]):
            refresh_queue(cdir)
        # ה"כן" של מתן לחבילה הזו (הלחיצה "לתזמון" מאחורי הכניסה, מתן 08/11/2026). רק כאן, ורק לתיקייה הזו.
        code, text = run([sys.executable, str(TOOL), "schedule", str(d), "--confirm"], timeout=900)
        errors, warns = parse_tool(text)
        ok, note = push([f"clients/{cdir.name}/{rel}", f"clients/{cdir.name}/organic/queue.json"],
                        f"אורגני: תזמון חבילת השבוע {rel} (אושר מהדף)")
        if code != 0:
            done("failed", error="; ".join(errors)[:500] or text[-300:], pushed=ok, push_note=note)
            event(f"חבילת השבוע {check['title'] or rel}: התזמון נכשל - {(errors or [text[-150:]])[0][:200]}")
            log(f"חבילה {rel}: --confirm נכשל")
            continue
        done("scheduled", pushed=ok, push_note=note, count=check["pending"], warnings=warns[:6],
             lines=[l for l in text.splitlines() if l.strip()][-10:])
        event(f"חבילת השבוע {check['title'] or rel} תוזמנה: {check['pending']} פריטים" + ("" if ok else " (ה-push נכשל - לבדוק במק)"))
        log(f"חבילה {rel}: תוזמנה ({check['pending']} פריטים){'' if ok else ' - push נכשל: ' + note}")


# ---------- sync: הלוח ----------

def board_id(c):
    """הלוח של הלקוח ב-studio_sync: board למדפסה (כמו קודם), board:<slug> לשאר."""
    return "board" if c.slug == clients.DEFAULT_SLUG else f"board:{c.slug}"


def sync():
    for c in clients.all_clients():
        try:
            sync_client(c)
        except (supa.SupaError, RuntimeError, subprocess.TimeoutExpired) as e:
            log(f"הלוח של {c.name}: {e}")


def sync_client(c):
    sys.path.insert(0, str(HUB_SKILL))
    import build_hub
    cdir = c.dir
    posts = []
    for i, p in enumerate(build_hub.collect_organic(cdir, build_hub.collect_campaigns(cdir))):
        if "organic/studio/" in p["dir"].as_posix():
            continue
        # תמונה ממוזערת ב-hub/thumbs (publish_hub דוחף אותה עם הדפים) - הדף מציג יחסית לתיקיית hub
        date = p["date"].isoformat() if p.get("date") else None
        img = build_hub.make_thumb(p["image"], cdir / "hub", f"studio-team-{date or 'x'}-{i}", 480) if p.get("image") else None
        posts.append({"date": date, "time": p.get("time") or "", "kind": "post",
                      "title": p.get("title") or "", "week": p["dir"].relative_to(cdir).as_posix(),
                      "image": img if img and img.startswith("thumbs/") else None, "state": p.get("state") or "",
                      "warn": bool(p.get("state_warn")), "link": p.get("link"), "campaign": p.get("slug")})
    for i, e in enumerate(build_hub.collect_extras(cdir, build_hub.collect_campaigns(cdir))):      # סטוריז ורילים של הצוות
        date = e["date"].isoformat()
        img = build_hub.make_thumb(e["image"], cdir / "hub", f"studio-extra-{date}-{i}", 480) if e.get("image") else None
        posts.append({"date": date, "time": e["time"], "kind": e["kind"], "title": e["title"], "week": e["key"].split("#")[0],
                      "image": img if img and img.startswith("thumbs/") else None, "state": e["state"], "warn": bool(e.get("state_warn")),
                      "link": e.get("link"), "campaign": e.get("slug")})
    fb = []
    if c.has_meta:      # המצב ב-Meta (מה מתוזמן בפייסבוק) - רק ללקוח שהמפתחות שלו ב-.env
        code, text = run([sys.executable, str(TOOL), "status"], timeout=120)
    else:
        code, text = 1, "אין חיבור Meta ללקוח הזה - הוא מפרסם בעצמו, המכונה מכינה תוצרים"
    if code == 0 and "📘" in text:
        for l in text.split("📘", 1)[1].splitlines()[1:]:
            m = re.match(r"\s{2}(\S+ \d{1,2}/\d{1,2} \d{2}:\d{2})\s+(.*)", l)
            if m:
                fb.append({"when": m.group(1), "text": m.group(2).strip()[:60]})
    queue = []
    for it in (json.loads((cdir / "organic" / "queue.json").read_text(encoding="utf-8")) if (cdir / "organic" / "queue.json").exists() else {}).get("items", []):
        queue.append({k: it.get(k) for k in ("key", "name", "time", "status", "permalink", "error")})
    data = {"posts": posts, "facebook_scheduled": fb, "instagram_queue": queue, "at": iso(), "weeks": weeks_board(c), "client": c.slug,
            "meta_ok": code == 0, "meta_note": "" if code == 0 else text[-200:]}
    supa.rest("POST", "studio_sync", {"on_conflict": "id"}, {"id": board_id(c), "data": data, "updated_at": iso()},
              "resolution=merge-duplicates,return=minimal")
    log(f"הלוח של {c.name} עודכן: {len(posts)} פוסטים של הצוות, {len(fb)} מתוזמנים בפייסבוק, {len(queue)} בתור של אינסטגרם")


def status():
    labels = {"draft": "טיוטה", "ready": "מחכה למק", "working": "בעבודה", "scheduled": "תוזמן", "failed": "נכשל", "cancelled": "בוטל"}
    got = rows("GET", {"order": "id.desc", "limit": "30"})
    if not got:
        print("אין פוסטים בסטודיו.")
    for r in got:
        n = len(r.get("images") or [])
        media = f"{n} תמונות" if not r.get("video") else "סרטון" + (" ✓" if (r.get("video") or {}).get("processed") else "")
        print(f"#{r['id']:<4} {labels.get(r['status'], r['status']):<10} {KIND_LABELS.get(kind_of(r), '?'):<6} {r.get('time') or '(בלי שעה)':<17} "
              f"{','.join(r.get('platforms') or []):<20} {media}  {(r.get('title') or '')[:40]}"
              + (f"  ⚠️ {r['error'][:80]}" if r.get("error") else ""))


def main():
    ap = argparse.ArgumentParser(description="הסטודיו - הצד של המק")
    ap.add_argument("cmd", choices=["tick", "sync", "status"])
    a = ap.parse_args()
    if not supa.config():
        sys.exit("Supabase לא מוגדר: חסרים SUPABASE_URL / SUPABASE_SERVICE_KEY ב-.env")
    try:
        {"tick": tick, "sync": sync, "status": status}[a.cmd]()
    except supa.SupaError as e:
        if str(e).startswith("404"):
            sys.exit("טבלאות הסטודיו עוד לא נוצרו - להריץ live/schema_studio.sql ב-SQL Editor של Supabase.")
        sys.exit(f"Supabase: {e}")


if __name__ == "__main__":
    main()
