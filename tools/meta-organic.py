#!/usr/bin/env python3
# תזמון פוסטים אורגניים בפייסבוק ובאינסטגרם של הלקוח. הכלי הנעול השני שמותר לו לכתוב ל-Meta
# (כלל בלם #1 ב-CLAUDE.md, נבנה באישור מתן 30/10/2026). לא משנים אותו בלי בקשה מפורשת.
#
# למה הכלי הזה קיים:
#   מאיה (סוכנת הסושיאל) מכינה "חבילת שבוע" עם schedule.json - הגרסאות שמתן בחר, תמונות ושעות.
#   הכלי מתזמן את החבילה: בפייסבוק בתזמון המובנה של Meta (מופיע ב-Business Suite ← "מתוזמנים",
#   ומשם מתן מבטל אם צריך). לאינסטגרם אין תזמון ב-API, ולכן הפוסטים נכנסים לתור
#   clients/<לקוח>/organic/queue.json, והשעון בענן (.github/workflows/organic-instagram.yml)
#   מריץ run-due כל חצי שעה ומפרסם רק מה שאושר ושהגיע זמנו.
#
# סוגי פריטים (שדה kind ב-schedule.json; הורחב באישור מתן 06/11/2026):
#   post  (ברירת מחדל) - תמונה/קרוסלה לפיד. פייסבוק: מתוזמן ב-Meta. אינסטגרם: התור והשעון.
#   story - תמונה 9:16 או וידאו עד 60 שניות. בשתי הרשתות דרך התור והשעון (Meta לא יודעת לתזמן סטורי).
#           בלי סטיקרים ובלי כיתוב - ה-API לא מאפשר; הקריאה לפעולה נצרבת בתמונה.
#   reel  - וידאו 9:16, 3-90 שניות, עד 50MB, עם cover אופציונלי. פייסבוק: מתוזמן ב-Meta (video_reels,
#           נראה ב-Business Suite). אינסטגרם: התור והשעון. קובץ הווידאו חייב להיות בריפו (השעון קורא משם).
#
# שימוש:
#   python3 tools/meta-organic.py schedule <תיקיית-שבוע>             ← dry-run: טבלה, בדיקות, כפילויות
#   python3 tools/meta-organic.py schedule <תיקיית-שבוע> --confirm   ← מתזמן בפייסבוק + מכניס לתור
#   python3 tools/meta-organic.py status                             ← קריאה בלבד: התור והמתוזמנים בפייסבוק
#   python3 tools/meta-organic.py cancel <מפתח> [--platform]         ← מבטל פריט בתור (קובץ בלבד, בלי Meta)
#   python3 tools/meta-organic.py run-due                            ← השעון בענן: מפרסם מה שהגיע זמנו
#   python3 tools/meta-organic.py check-ig <תמונה> [--confirm]       ← בדיקת צינור התמונות של אינסטגרם בלי לפרסם
#   python3 tools/meta-organic.py check-video <mp4> [--confirm]      ← בדיקת צינור הווידאו של אינסטגרם בלי לפרסם
#
# מה הכלי אוכף (ולא ניתן לעקוף מבחוץ):
#   - תזמון: כל פריט לפחות MIN_LEAD_MINUTES קדימה ועד MAX_AHEAD_DAYS - או "עכשיו" מפורש (time: "now", אושר ע"י
#     מתן 06/11/2026): אחרי אותו dry-run ואותו "כן" טרי, --confirm מפרסם אותו מיד מהמחשב הזה, פעם אחת (פייסבוק ישירות,
#     אינסטגרם וסטורי בפייסבוק דרך אותו צינור של השעון, כאן ולא בענן). השעון בענן לעולם לא מפרסם פריט "עכשיו".
#   - בלי עריכה ובלי מחיקה של פוסטים. תמונות זמניות של אינסטגרם נמחקות לבד ע"י Meta אחרי 24 שעות.
#   - dry-run כברירת מחדל; --confirm מבצע. run-due מפרסם רק פריטים שאושרו ב---confirm.
#   - פריט שהשעון מאחר אליו יותר מ-MAX_LATE_HOURS - לא מתפרסם (missed), ודף הבית מתריע.
#   - יומן: logs/organic-ledger.jsonl. מפתחות: רק META_ORGANIC_ACCESS_TOKEN (+ META_PAGE_ID), לעולם לא מודפסים.
#
# קודי יציאה: 0 תקין · 1 שגיאה חוסמת · 2 שימוש שגוי

import argparse
import datetime as dt
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
CLIENTS_DIR = ROOT / "clients"
LEDGER = ROOT / "logs" / "organic-ledger.jsonl"
GRAPH = "https://graph.facebook.com"
RUPLOAD = "https://rupload.facebook.com"
TZ = ZoneInfo("Asia/Jerusalem")

MIN_LEAD_MINUTES = 60        # תזמון לפחות שעה קדימה (כלל #1), אלא אם time: "now" - פרסום מיידי מהמק (06/11/2026)
MAX_AHEAD_DAYS = 30          # לא מתזמנים יותר מחודש קדימה
FB_REEL_MAX_AHEAD_DAYS = 29  # המגבלה של Meta לתזמון ריל בפייסבוק
MAX_POSTS_PER_RUN = 10       # פריטים בחבילה אחת
MAX_POSTS_PER_DAY = 3        # פוסטים ביום (לכל רשת ולכל סוג: פוסטים, סטוריז ורילים נספרים בנפרד)
MAX_LATE_HOURS = 3           # השעון באיחור גדול מזה - לא מפרסמים
MAX_CAROUSEL = 10
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_VIDEO_BYTES = 50 * 1024 * 1024   # ריל/סטורי וידאו - הקובץ יושב בריפו, לכן תקרה נמוכה מזו של Meta
MIN_VIDEO_SECONDS = 3
MAX_STORY_SECONDS = 60
MAX_REEL_SECONDS = 90        # המגבלה של פייסבוק (אינסטגרם מאפשרת יותר)
MAX_CAPTION = 2200
MAX_IG_HASHTAGS = 30
PLATFORMS = {"facebook", "instagram"}
KINDS = {"post", "story", "reel"}
KIND_LABELS = {"post": "פוסט", "story": "סטורי", "reel": "ריל"}
PLATFORM_LABELS = {"facebook": "פייסבוק", "instagram": "אינסטגרם"}
RUN_BUDGET_SECONDS = 12 * 60  # run-due: אחרי זה עוצרים ומשאירים את השאר לריצה הבאה (ה-timeout בענן 30 דקות)
VIDEO_WAIT_ROUNDS = 32        # המתנה לעיבוד וידאו באינסטגרם: 32 × 15 שניות = 8 דקות


# ---------- סביבה ו-Graph API ----------

def load_env():
    """טוען .env מהשורש (אותה שיטה כמו tools/meta-adset-report.py) ומשלים ממשתני סביבה - כך זה רץ גם
    בענן של GitHub, שם הערכים מגיעים מה-Secrets. לא מדפיס ערכים."""
    env = {}
    env_path = ROOT / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$", line)
            if m:
                value = re.sub(r"^[\"']|[\"']$", "", m.group(2))
                if value:
                    env[m.group(1)] = value
    for k in ("META_ORGANIC_ACCESS_TOKEN", "META_PAGE_ID", "META_GRAPH_VERSION"):
        if os.environ.get(k):
            env[k] = os.environ[k]
    return env


def require_env(env):
    missing = [k for k in ("META_ORGANIC_ACCESS_TOKEN", "META_PAGE_ID") if not env.get(k)]
    if missing:
        sys.exit(f"❌ חסרים ערכים: {', '.join(missing)}. מקומית - בקובץ .env; בענן - ב-Secrets של GitHub.")


class MetaError(Exception):
    pass


def _url(env, path):
    return f"{GRAPH}/{env.get('META_GRAPH_VERSION', 'v21.0')}/{path}"


def _open(req, timeout=120):
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode("utf-8")).get("error", {})
        except ValueError:
            err = {}
        msg = err.get("error_user_msg") or err.get("message") or f"HTTP {e.code}"
        raise MetaError(f"{msg} (code {err.get('code')}, subcode {err.get('error_subcode')})")
    except urllib.error.URLError as e:
        raise MetaError(f"אין חיבור ל-Meta: {e.reason}")


def graph_get(env, path, token, **params):
    params["access_token"] = token
    return _open(urllib.request.Request(_url(env, path) + "?" + urllib.parse.urlencode(params)))


def graph_post(env, path, token, fields, file_path=None):
    """POST ל-Graph API. עם file_path - multipart (העלאת תמונה מהדיסק). הטוקן לא מודפס לעולם."""
    fields = dict(fields, access_token=token)
    if file_path is None:
        data = urllib.parse.urlencode(fields).encode("utf-8")
        req = urllib.request.Request(_url(env, path), data=data, method="POST")
        return _open(req)
    boundary = uuid.uuid4().hex
    body = bytearray()
    for k, v in fields.items():
        body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n".encode()
        body += str(v).encode("utf-8") + b"\r\n"
    body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"source\"; "
             f"filename=\"{Path(file_path).name}\"\r\nContent-Type: image/jpeg\r\n\r\n").encode()
    body += Path(file_path).read_bytes() + b"\r\n" + f"--{boundary}--\r\n".encode()
    req = urllib.request.Request(_url(env, path), data=bytes(body), method="POST",
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    return _open(req)


def rupload(url, token, video_path):
    """העלאת קובץ וידאו בבייטים לשרת ההעלאות של Meta (rupload.facebook.com) - אותו פרוטוקול לריל ולסטורי
    בפייסבוק ולקונטיינר resumable באינסטגרם. הטוקן בכותרת בלבד, לא מודפס."""
    data = Path(video_path).read_bytes()
    req = urllib.request.Request(url, data=data, method="POST",
                                 headers={"Authorization": f"OAuth {token}", "offset": "0",
                                          "file_size": str(len(data)), "Content-Type": "application/octet-stream"})
    resp = _open(req, timeout=600)
    if resp.get("success") is False:
        raise MetaError(f"העלאת הווידאו נכשלה: {resp.get('message') or resp}")
    return resp


def page_context(env):
    """מפתח הדף נגזר בכל הרצה ממפתח משתמש המערכת - לא נשמר ולא מודפס. מחזיר (page_token, ig_id)."""
    tok = env["META_ORGANIC_ACCESS_TOKEN"]
    d = graph_get(env, env["META_PAGE_ID"], tok, fields="access_token,instagram_business_account")
    if not d.get("access_token"):
        raise MetaError("לא התקבל מפתח לדף - בדקו שלמשתמש המערכת יש הרשאת 'תוכן' על הדף")
    return d["access_token"], (d.get("instagram_business_account") or {}).get("id")


# ---------- קבצים ----------

def jpeg_size(path):
    """רוחב וגובה של JPEG בלי ספריות חיצוניות (קורא את סמן ה-SOF). None אם זה לא JPEG."""
    with open(path, "rb") as f:
        if f.read(2) != b"\xff\xd8":
            return None
        while True:
            b = f.read(1)
            while b and b != b"\xff":
                b = f.read(1)
            while b == b"\xff":
                b = f.read(1)
            if not b:
                return None
            marker = b[0]
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                continue
            seg_len = struct.unpack(">H", f.read(2))[0]
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                f.read(1)
                h, w = struct.unpack(">HH", f.read(4))
                return w, h
            f.seek(seg_len - 2, 1)


def is_mp4(path):
    with open(path, "rb") as f:
        return f.read(8)[4:8] == b"ftyp"


def video_info(path):
    """משך, רוחב, גובה וקודק עם ffprobe (מותקן במק לצד ffmpeg). None כשאין ffprobe; {} כשהקובץ לא נקרא."""
    if not shutil.which("ffprobe"):
        return None
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "stream=width,height,codec_name:format=duration",
                        "-of", "json", str(path)], capture_output=True, text=True)
    if r.returncode != 0:
        return {}
    try:
        d = json.loads(r.stdout)
        s = (d.get("streams") or [{}])[0]
        return {"w": s.get("width"), "h": s.get("height"), "codec": s.get("codec_name"),
                "sec": float((d.get("format") or {}).get("duration") or 0)}
    except (ValueError, TypeError):
        return {}


def read_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def ledger(entry):
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    entry = dict(entry, at=dt.datetime.now(TZ).isoformat(timespec="seconds"))
    with open(LEDGER, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def week_location(week_dir):
    """מתוך תיקיית שבוע מחזיר (שם הלקוח, הנתיב היחסי לתיקיית הלקוח)."""
    rel = week_dir.resolve().relative_to(CLIENTS_DIR.resolve())
    return rel.parts[0], Path(*rel.parts[1:]).as_posix()


def client_meta(client):
    """חיבור ה-Meta של הלקוח מ-clients/<לקוח>/client.json (רישום הלקוחות, 17/11/2026).
    {"env": "default"} = המפתחות שב-.env. null / אין קובץ = אין חיבור - לא מפרסמים עבורו בכלל,
    כדי שפוסט של לקוח אחד לא יעלה לדף של לקוח אחר."""
    data = read_json(CLIENTS_DIR / client / "client.json", {})
    return data.get("meta") if isinstance(data, dict) else None


def require_client_meta(client):
    meta = client_meta(client)
    if not meta:
        sys.exit(f"❌ ללקוח '{client}' אין חיבור Meta (meta ב-client.json). המכונה לא מתזמנת ולא מפרסמת עבורו - "
                 "רק מכינה תוצרים. חיבור ל-Meta של הלקוח = שלב נפרד באישור מתן.")
    if meta.get("env") != "default":
        sys.exit(f"❌ ללקוח '{client}' מוגדר חיבור Meta שהכלי עוד לא תומך בו ({meta}).")


def queue_path(client):
    return CLIENTS_DIR / client / "organic" / "queue.json"


def load_queue(client):
    return read_json(queue_path(client), {"_הסבר": "התור של השעון בענן: אינסטגרם (הכל) וסטוריז בפייסבוק. "
                                                    "נכתב רק ע\"י tools/meta-organic.py.", "items": []})


def item_platform(it):
    return it.get("platform") or "instagram"      # פריטים ישנים בתור הם תמיד אינסטגרם


def item_kind(it):
    return it.get("kind") or "post"


def fmt_time(t):
    days = ["שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת", "ראשון"]
    return f"{days[t.weekday()]} {t.day}/{t.month} {t:%H:%M}"


def fmt_when(p):
    return "עכשיו" if p.get("_now") else fmt_time(p["_time"])


# ---------- schedule: בדיקות ----------

def load_week(week_dir):
    sched_file = week_dir / "schedule.json"
    if not sched_file.exists():
        sys.exit(f"❌ אין schedule.json ב-{week_dir}. מאיה כותבת אותו אחרי שמתן בוחר גרסאות.")
    data = read_json(sched_file, None)
    if not isinstance(data, dict) or not isinstance(data.get("posts"), list):
        sys.exit("❌ schedule.json לא תקין - חסרה רשימת posts.")
    return data


def validate(week_dir, data, now):
    """מחזיר (posts, errors, warnings). כל פריט מקבל kind, time כ-datetime, ותמונות/וידאו כנתיבים מלאים."""
    errors, warnings, posts = [], [], []
    seen_ids, per_day = set(), {}
    raw = data["posts"]
    if len(raw) > MAX_POSTS_PER_RUN:
        errors.append(f"{len(raw)} פריטים בחבילה - המקסימום הוא {MAX_POSTS_PER_RUN}.")

    def check_image(label, rel, lo, hi, desc):
        fp = (week_dir / rel).resolve()
        if not fp.exists():
            errors.append(f"{label}: התמונה {rel} לא נמצאה.")
            return fp
        if fp.stat().st_size > MAX_IMAGE_BYTES:
            errors.append(f"{label}: {rel} גדולה מ-8MB.")
        size = jpeg_size(fp)
        if not size:
            errors.append(f"{label}: {rel} אינה JPEG (Meta מקבלת רק JPEG).")
        elif not lo <= size[0] / size[1] <= hi:
            errors.append(f"{label}: {rel} ביחס {size[0]}×{size[1]} - נדרש {desc}.")
        return fp

    def check_video(label, rel, max_sec):
        fp = (week_dir / rel).resolve()
        if not fp.exists():
            errors.append(f"{label}: הווידאו {rel} לא נמצא.")
            return fp
        if fp.stat().st_size > MAX_VIDEO_BYTES:
            errors.append(f"{label}: {rel} גדול מ-{MAX_VIDEO_BYTES // (1024 * 1024)}MB - לכווץ דרך הסקיל generate-video.")
        if not is_mp4(fp):
            errors.append(f"{label}: {rel} אינו קובץ MP4.")
            return fp
        info = video_info(fp)
        if info is None:
            warnings.append(f"{label}: אין ffprobe במחשב - משך ויחס הווידאו לא נבדקו.")
        elif not info or not info.get("w"):
            errors.append(f"{label}: לא הצלחתי לקרוא את הווידאו {rel}.")
        else:
            if not MIN_VIDEO_SECONDS <= info["sec"] <= max_sec:
                errors.append(f"{label}: {rel} באורך {info['sec']:.0f} שניות - נדרש {MIN_VIDEO_SECONDS}-{max_sec}.")
            if not 0.5 <= info["w"] / info["h"] <= 0.6:
                errors.append(f"{label}: {rel} ביחס {info['w']}×{info['h']} - נדרש 9:16 (1080×1920).")
            if info.get("codec") not in ("h264", "hevc"):
                warnings.append(f"{label}: קודק {info.get('codec')} - Meta ממליצה על H.264.")
        return fp

    for i, p in enumerate(raw, 1):
        kind = p.get("kind") or "post"
        label = f"{KIND_LABELS.get(kind, 'פריט')} {i} ({p.get('name', p.get('id', '?'))})"
        if kind not in KINDS:
            errors.append(f"{label}: kind חייב להיות post, story או reel.")
            continue
        pid = str(p.get("id", "")).strip()
        if not re.match(r"^[a-z0-9][a-z0-9-]*$", pid):
            errors.append(f"{label}: id חסר או לא תקין (אותיות אנגליות קטנות, ספרות ומקף).")
        elif pid in seen_ids:
            errors.append(f"{label}: id כפול.")
        seen_ids.add(pid)
        is_now = str(p.get("time") or "").strip().lower() == "now"     # "עכשיו": מתפרסם מיד ב---confirm, מהמחשב הזה
        if is_now:
            t = now.replace(second=0, microsecond=0)
        else:
            try:
                t = dt.datetime.fromisoformat(p["time"]).replace(tzinfo=TZ)
            except (KeyError, ValueError, TypeError):
                errors.append(f"{label}: time חסר או לא בפורמט YYYY-MM-DDTHH:MM (או \"now\" לפרסום מיידי).")
                continue
            if t < now + dt.timedelta(minutes=MIN_LEAD_MINUTES):
                errors.append(f"{label}: {fmt_time(t)} - פחות משעה קדימה (או שכבר עבר). מתזמנים קדימה, או time: \"now\" לפרסום מיידי.")
            if t > now + dt.timedelta(days=MAX_AHEAD_DAYS):
                errors.append(f"{label}: {fmt_time(t)} - יותר מ-{MAX_AHEAD_DAYS} יום קדימה.")
        plats = p.get("platforms") or []
        if not plats or set(plats) - PLATFORMS:
            errors.append(f"{label}: platforms חייב להיות facebook ו/או instagram.")
        if kind == "reel" and "facebook" in plats and t > now + dt.timedelta(days=FB_REEL_MAX_AHEAD_DAYS):
            errors.append(f"{label}: Meta מתזמנת ריל בפייסבוק עד {FB_REEL_MAX_AHEAD_DAYS} יום קדימה.")
        for pl in plats:
            per_day.setdefault((pl, kind, t.date()), []).append(label)

        imgs, video, cover = p.get("images") or [], p.get("video"), p.get("cover")
        full, vfull, cfull = [], None, None
        if kind == "post":
            if video:
                errors.append(f"{label}: פוסט לא מקבל video - לווידאו משתמשים ב-kind: reel.")
            if not imgs:
                errors.append(f"{label}: אין תמונות.")
            if len(imgs) > MAX_CAROUSEL:
                errors.append(f"{label}: {len(imgs)} תמונות - המקסימום בקרוסלה הוא {MAX_CAROUSEL}.")
            full = [check_image(label, img, 0.8, 1.91, "4:5 עד 1.91:1") for img in imgs]
        elif kind == "story":
            if bool(imgs) == bool(video):
                errors.append(f"{label}: סטורי מקבל תמונה אחת (images) או וידאו אחד (video) - בדיוק אחד מהם.")
            elif len(imgs) > 1:
                errors.append(f"{label}: סטורי הוא תמונה אחת, לא {len(imgs)}.")
            elif imgs:
                full = [check_image(label, imgs[0], 0.5, 0.6, "9:16 (1080×1920)")]
            if video:
                vfull = check_video(label, video, MAX_STORY_SECONDS)
            if cover:
                warnings.append(f"{label}: cover רלוונטי רק לריל - מתעלמים.")
            if any((p.get(f"caption_{pl}") or "").strip() for pl in plats):
                warnings.append(f"{label}: לסטורי אין כיתוב ב-API - הטקסט לא יוצג. הקריאה לפעולה צריכה להיות בתמונה.")
            if p.get("alt_text"):
                warnings.append(f"{label}: טקסט חלופי לא נתמך בסטורי - מתעלמים.")
        else:   # reel
            if imgs:
                errors.append(f"{label}: ריל מקבל video (ו-cover אופציונלי), לא images.")
            if not video:
                errors.append(f"{label}: חסר video.")
            else:
                vfull = check_video(label, video, MAX_REEL_SECONDS)
            if cover:
                cfull = check_image(label, cover, 0.5, 0.6, "9:16 (תמונת שער)")

        alts = p.get("alt_text")
        if kind == "post":
            if isinstance(alts, list) and len(alts) != len(imgs):
                errors.append(f"{label}: מספר הטקסטים החלופיים לא תואם למספר התמונות.")
            if not alts:
                warnings.append(f"{label}: אין טקסט חלופי (נגישות).")
        if kind != "story":
            for pl in plats:
                cap = p.get(f"caption_{pl}", "")
                if not cap.strip():
                    errors.append(f"{label}: חסר caption_{pl}.")
                elif len(cap) > MAX_CAPTION:
                    errors.append(f"{label}: הכיתוב ל-{pl} ארוך מ-{MAX_CAPTION} תווים.")
            ig_cap = p.get("caption_instagram", "")
            if "instagram" in plats:
                if len(re.findall(r"#\w+", ig_cap)) > MAX_IG_HASHTAGS:
                    errors.append(f"{label}: יותר מ-{MAX_IG_HASHTAGS} האשטגים באינסטגרם.")
                if re.search(r"https?://", ig_cap):
                    warnings.append(f"{label}: יש קישור בכיתוב של אינסטגרם - הוא לא לחיץ שם.")
        posts.append(dict(p, id=pid, kind=kind, _time=t, _now=is_now, _images=full, _video=vfull, _cover=cfull, platforms=plats))
    for (pl, kind, day), labels in per_day.items():
        if len(labels) > MAX_POSTS_PER_DAY:
            errors.append(f"{PLATFORM_LABELS[pl]} {day:%d/%m}: {len(labels)} פריטים מסוג {KIND_LABELS[kind]} ביום - "
                          f"המקסימום {MAX_POSTS_PER_DAY}.")
    return posts, errors, warnings


def alt_for(post, idx):
    a = post.get("alt_text")
    if isinstance(a, list):
        return a[idx] if idx < len(a) else ""
    return a or ""


# ---------- schedule ----------

def cmd_schedule(args, env):
    week_dir = Path(args.week).resolve()
    if not week_dir.is_dir():
        sys.exit(f"❌ התיקייה {args.week} לא קיימת.")
    try:
        client, week_rel = week_location(week_dir)
    except ValueError:
        sys.exit("❌ תיקיית השבוע חייבת להיות בתוך clients/<לקוח>/.")
    require_client_meta(client)
    data = load_week(week_dir)
    now = dt.datetime.now(TZ)
    posts, errors, warnings = validate(week_dir, data, now)

    queue = load_queue(client)
    queued = {(it["key"], item_platform(it)): it for it in queue["items"]}
    done_fb = set()
    if LEDGER.exists():
        for line in LEDGER.read_text(encoding="utf-8").splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("action") == "fb_scheduled" or (e.get("action") == "fb_published" and e.get("now")):
                done_fb.add(e.get("key"))

    require_env(env)
    try:
        page_token, ig_id = page_context(env)
        sched = graph_get(env, f"{env['META_PAGE_ID']}/scheduled_posts", page_token,
                          fields="id,message,scheduled_publish_time", limit=50).get("data", [])
    except MetaError as e:
        sys.exit(f"❌ Meta: {e}")
    if any("instagram" in p["platforms"] for p in posts) and not ig_id:
        errors.append("לדף לא מקושר חשבון אינסטגרם.")
    fb_times = {}
    for s in sched:
        ts = s.get("scheduled_publish_time")
        if isinstance(ts, (int, float)) or str(ts).isdigit():
            t = dt.datetime.fromtimestamp(int(ts), TZ)
        else:
            t = dt.datetime.fromisoformat(str(ts).replace("+0000", "+00:00")).astimezone(TZ)
        fb_times[t.replace(second=0, microsecond=0)] = (s.get("message") or "")[:40]

    # מי מטפל בכל פריט: "meta" = תזמון מובנה של Meta מכאן (פוסט/ריל בפייסבוק), "queue" = התור והשעון בענן
    def route(p, pl):
        return "meta" if pl == "facebook" and p["kind"] in ("post", "reel") else "queue"

    plan = []
    for p in posts:
        key = f"{week_rel}#{p['id']}"
        for pl in p["platforms"]:
            note = ""
            if route(p, pl) == "meta":
                if key in done_fb:
                    note = "כבר תוזמן/פורסם ע\"י הכלי - ידולג"
                elif p["kind"] == "post" and not p["_now"] and p["_time"] in fb_times:
                    note = f"⚠️ כבר יש פוסט מתוזמן בשעה הזו: \"{fb_times[p['_time']]}...\""
            elif (key, pl) in queued and queued[(key, pl)]["status"] != "cancelled":
                note = f"כבר בתור ({queued[(key, pl)]['status']}) - ידולג"
            plan.append((p, pl, key, note))

    print(f"\n📅 חבילת שבוע: {data.get('title', week_rel)}  ·  לקוח: {client}")
    print(f"{'מתי':<16} {'רשת':<10} {'סוג':<6} {'פוסט':<22} {'מדיה':<20} כיתוב")
    for p, pl, key, note in plan:
        if p.get("_video"):
            media = p["_video"].name[:19]
        elif len(p["_images"]) == 1:
            media = p["_images"][0].name[:19]
        else:
            media = ", ".join(i.name for i in p["_images"])
            if len(media) > 19:
                media = f"קרוסלה {len(p['_images'])} תמונות"
        cap = (p.get(f"caption_{pl}", "").strip().splitlines() or ["(אין כיתוב)"])[0][:45]
        if p["kind"] == "story":
            cap = "(סטורי - בלי כיתוב)"
        print(f"{fmt_when(p):<16} {pl:<10} {KIND_LABELS[p['kind']]:<6} {p.get('name', p['id'])[:21]:<22} {media:<20} {cap}")
        if note:
            print(f"{'':<16} ↳ {note}")
    dupes = [n for *_, n in plan if n.startswith("⚠️")]
    for w in warnings:
        print(f"⚠️ {w}")
    for e in errors:
        print(f"❌ {e}")
    if errors:
        print("\nהחבילה לא תוזמנה - מתקנים את schedule.json ומריצים שוב.")
        return 1
    if dupes and not args.allow_duplicate_time:
        print("\n❌ יש פוסט מתוזמן בפייסבוק באותה שעה. אם זה בכוונה - מריצים שוב עם --allow-duplicate-time.")
        return 1

    todo = [x for x in plan if not x[3] or x[3].startswith("⚠️")]
    now_n = sum(1 for x in todo if x[0]["_now"])
    fb_n = sum(1 for x in todo if route(x[0], x[1]) == "meta" and not x[0]["_now"])
    q_n = sum(1 for x in todo if route(x[0], x[1]) == "queue" and not x[0]["_now"])
    if not args.confirm:
        print(f"\n🧪 dry-run - שום דבר לא נשלח. עם --confirm: {fb_n} פריטים יתוזמנו בפייסבוק (יופיעו ב-Business Suite "
              f"← מתוזמנים), {q_n} ייכנסו לתור של השעון בענן (אינסטגרם, וסטוריז בפייסבוק - מתפרסמים בשעה שלהם, "
              "אחרי commit ו-push)" + (f", ו-{now_n} פריטים \"עכשיו\" יתפרסמו מיד מהמחשב הזה, בלי אפשרות לבטל" if now_n else "") + ".")
        return 0

    ok = True
    now_items = []     # פריטי "עכשיו" של התור (אינסטגרם, סטורי בפייסבוק) - מתפרסמים כאן ומיד, אחרי הלולאה
    for p, pl, key, _ in todo:
        ts = int(p["_time"].timestamp())
        if route(p, pl) == "meta" and p["_now"]:
            try:
                if p["kind"] == "reel":
                    post_id = publish_facebook_reel_now(env, page_token, p)
                else:
                    post_id = publish_facebook_now(env, page_token, p)
            except MetaError as e:
                print(f"❌ פייסבוק · {p.get('name')}: {e}")
                ledger({"action": "fb_error", "key": key, "kind": p["kind"], "now": True, "error": str(e)})
                ok = False
                continue
            ledger({"action": "fb_published", "key": key, "kind": p["kind"], "now": True, "post_id": post_id, "time": p["_time"].strftime("%Y-%m-%dT%H:%M")})
            print(f"✅ פייסבוק · עכשיו · {p.get('name')} - פורסם" + (" (ריל)" if p["kind"] == "reel" else ""))
        elif route(p, pl) == "meta":
            try:
                if p["kind"] == "reel":
                    post_id = schedule_facebook_reel(env, page_token, p, ts)
                else:
                    post_id = schedule_facebook(env, page_token, week_dir, p, ts)
            except MetaError as e:
                print(f"❌ פייסבוק · {p.get('name')}: {e}")
                ledger({"action": "fb_error", "key": key, "kind": p["kind"], "error": str(e)})
                ok = False
                continue
            ledger({"action": "fb_scheduled", "key": key, "kind": p["kind"], "post_id": post_id, "time": p["time"]})
            print(f"✅ פייסבוק · {fmt_time(p['_time'])} · {p.get('name')} - מתוזמן"
                  + (" (ריל - ב-Business Suite תחת רילים/מתוזמנים)" if p["kind"] == "reel" else ""))
        else:
            item = {"key": key, "week": week_rel, "post": p["id"], "name": p.get("name", p["id"]),
                    "platform": pl, "kind": p["kind"], "time": p["time"],
                    "images": [i.relative_to(ROOT).as_posix() for i in p["_images"]],
                    "caption": p.get(f"caption_{pl}", "") if p["kind"] != "story" else "",
                    "alt_text": [alt_for(p, i) for i in range(len(p["_images"]))] if p["kind"] == "post" else [],
                    "status": "pending", "confirmed_at": dt.datetime.now(TZ).isoformat(timespec="seconds")}
            if p.get("_video"):
                item["video"] = p["_video"].relative_to(ROOT).as_posix()
            if p.get("_cover"):
                item["cover"] = p["_cover"].relative_to(ROOT).as_posix()
            if p["kind"] == "reel":
                item["share_to_feed"] = bool(p.get("share_to_feed", True))
            if p["_now"]:
                # "עכשיו": נרשם בתור (כדי שדף הבית והסטודיו יראו אותו), אבל השעון בענן לא נוגע בו (now: true) -
                # מתפרסם כאן, מיד, דרך אותו publish_due. נכשל = failed, בלי ניסיון חוזר מהענן (מריצים שוב במק).
                item.update(time=p["_time"].strftime("%Y-%m-%dT%H:%M"), now=True)
                now_items.append(item)
            queue["items"] = [it for it in queue["items"] if (it["key"], item_platform(it)) != (key, pl)] + [item]
            ledger({"action": "ig_queued" if pl == "instagram" else "fb_queued", "key": key, "kind": p["kind"], "time": item["time"], **({"now": True} if p["_now"] else {})})
            if not p["_now"]:
                tail = "" if p["kind"] == "post" else f" ({KIND_LABELS[p['kind']]}, השעון בענן מפרסם בשעה)"
                print(f"✅ {PLATFORM_LABELS[pl]} · {fmt_time(p['_time'])} · {p.get('name')} - בתור{tail}")
    queue["items"].sort(key=lambda it: it["time"])
    write_json(queue_path(client), queue)
    if now_items:
        failed = publish_due(env, client, now_items, queue_path(client), queue, time.monotonic() + RUN_BUDGET_SECONDS)
        for it in now_items:
            if it.get("status") == "pending":
                it["status"] = "failed"
                it.setdefault("error", "הפרסום המיידי לא הצליח")
                print(f"❌ {PLATFORM_LABELS[item_platform(it)]} · {it['name']}: {it['error']}")
        write_json(queue_path(client), queue)
        ok = ok and not failed
    if q_n or now_items:
        print(f"\n📌 התור עודכן: {queue_path(client).relative_to(ROOT)} - צריך commit ו-push (כולל קובצי הווידאו) "
              "כדי שהשעון בענן יראה אותו.")
    return 0 if ok else 1


def schedule_facebook(env, token, week_dir, p, ts):
    """תמונה אחת וקרוסלה באותה דרך: תמונות זמניות ואז פוסט מתוזמן ב-feed. פוסט שמתוזמן ישירות
    דרך /photos לא מופיע בלוח של Business Suite (התגלה 31/10/2026), ופוסט דרך feed כן."""
    page = env["META_PAGE_ID"]
    msg = p["caption_facebook"]
    imgs = p["_images"]
    media = []
    for i, img in enumerate(imgs):
        fields = {"published": "false", "temporary": "true"}
        if alt_for(p, i):
            fields["alt_text_custom"] = alt_for(p, i)
        media.append(graph_post(env, f"{page}/photos", token, fields, file_path=img)["id"])
    fields = {"message": msg, "published": "false", "scheduled_publish_time": ts,
              "unpublished_content_type": "SCHEDULED"}
    for i, mid in enumerate(media):
        fields[f"attached_media[{i}]"] = json.dumps({"media_fbid": mid})
    return graph_post(env, f"{page}/feed", token, fields).get("id")


def publish_facebook_now(env, token, p):
    """פוסט בפייסבוק עכשיו (time: "now") - אותו מבנה כמו המתוזמן, בלי scheduled_publish_time."""
    page = env["META_PAGE_ID"]
    media = []
    for i, img in enumerate(p["_images"]):
        fields = {"published": "false", "temporary": "true"}
        if alt_for(p, i):
            fields["alt_text_custom"] = alt_for(p, i)
        media.append(graph_post(env, f"{page}/photos", token, fields, file_path=img)["id"])
    fields = {"message": p["caption_facebook"]}
    for i, mid in enumerate(media):
        fields[f"attached_media[{i}]"] = json.dumps({"media_fbid": mid})
    return graph_post(env, f"{page}/feed", token, fields).get("id")


# ---------- פייסבוק: וידאו (ריל מתוזמן מהמק, סטורי וידאו מהשעון) ----------

def fb_video_upload(env, token, endpoint, video_path):
    """שלב start ← העלאת הבייטים ל-rupload ← המתנה שההעלאה נקלטה. endpoint: video_reels / video_stories.
    מחזיר video_id; הקורא עושה finish (עם תזמון לריל, מיידי לסטורי)."""
    page = env["META_PAGE_ID"]
    start = graph_post(env, f"{page}/{endpoint}", token, {"upload_phase": "start"})
    vid = start.get("video_id")
    if not vid:
        raise MetaError("Meta לא פתחה העלאת וידאו (חסר video_id)")
    rupload(start.get("upload_url") or f"{RUPLOAD}/video-upload/{env.get('META_GRAPH_VERSION', 'v21.0')}/{vid}",
            token, video_path)
    for _ in range(12):   # עד 3 דקות עד שההעלאה נקלטה
        st = (graph_get(env, vid, token, fields="status").get("status") or {})
        phase = st.get("video_status")
        if phase in ("upload_failed", "error", "expired"):
            raise MetaError(f"פייסבוק החזיר {phase} על הווידאו: {(st.get('processing_phase') or {}).get('error', '')}")
        if phase and phase != "uploading":
            return vid
        time.sleep(15)
    raise MetaError("פייסבוק לא סיים לקלוט את הווידאו תוך 3 דקות")


def schedule_facebook_reel(env, token, p, ts):
    """ריל מתוזמן ב-Meta (video_state=SCHEDULED) - נראה ומתבטל ב-Business Suite. מחזיר את מזהה הווידאו."""
    vid = fb_video_upload(env, token, "video_reels", p["_video"])
    graph_post(env, f"{env['META_PAGE_ID']}/video_reels", token,
               {"upload_phase": "finish", "video_id": vid, "video_state": "SCHEDULED",
                "scheduled_publish_time": ts, "description": p["caption_facebook"]})
    return vid


def publish_facebook_reel_now(env, token, p):
    """ריל בפייסבוק עכשיו (time: "now") - video_state=PUBLISHED."""
    vid = fb_video_upload(env, token, "video_reels", p["_video"])
    graph_post(env, f"{env['META_PAGE_ID']}/video_reels", token,
               {"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED", "description": p["caption_facebook"]})
    return vid


def publish_facebook_story(env, token, it):
    """סטורי בפייסבוק - עכשיו (השעון קורא לזה בשעה). תמונה: photos (לא מפורסמת) ← photo_stories.
    וידאו: video_stories start/בייטים/finish. מחזיר post_id."""
    page = env["META_PAGE_ID"]
    if it.get("video"):
        vid = fb_video_upload(env, token, "video_stories", ROOT / it["video"])
        return graph_post(env, f"{page}/video_stories", token, {"upload_phase": "finish", "video_id": vid}).get("post_id")
    pid = graph_post(env, f"{page}/photos", token, {"published": "false"}, file_path=ROOT / it["images"][0])["id"]
    return graph_post(env, f"{page}/photo_stories", token, {"photo_id": pid}).get("post_id")


# ---------- אינסטגרם: הצינור (משותף ל-run-due ול-check-ig / check-video) ----------

def temp_image_url(env, token, img_path):
    """מעלה את התמונה לדף כתמונה זמנית שלא מתפרסמת (Meta מוחקת אותה לבד אחרי 24 שעות)
    ומחזיר את הכתובת הציבורית שלה בשרתים של Meta - ממנה אינסטגרם מושך את התמונה."""
    pid = graph_post(env, f"{env['META_PAGE_ID']}/photos", token,
                     {"published": "false", "temporary": "true"}, file_path=img_path)["id"]
    images = graph_get(env, pid, token, fields="images").get("images") or []
    if not images:
        raise MetaError("לא התקבלה כתובת לתמונה הזמנית")
    return max(images, key=lambda x: x.get("width", 0))["source"]


def ig_container(env, token, ig_id, fields):
    """יוצר container. אם Meta דוחה את alt_text - מנסה שוב בלעדיו (הטקסט החלופי לא חוסם פרסום)."""
    try:
        return graph_post(env, f"{ig_id}/media", token, fields)["id"]
    except MetaError as e:
        if "alt_text" in fields and "alt_text" in str(e):
            return graph_post(env, f"{ig_id}/media", token, {k: v for k, v in fields.items() if k != "alt_text"})["id"]
        raise


def ig_wait(env, token, cid, rounds=20):
    """ממתין שאינסטגרם יסיים לעבד את ה-container (כל 15 שניות). תמונה: עד 5 דקות; וידאו: VIDEO_WAIT_ROUNDS."""
    for _ in range(rounds):
        st = graph_get(env, cid, token, fields="status_code").get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise MetaError(f"אינסטגרם החזיר {st} על המדיה")
        time.sleep(15)
    raise MetaError(f"אינסטגרם לא סיים לעבד את המדיה תוך {rounds * 15 // 60} דקות")


def ig_video_container(env, token, ig_id, fields, video_path):
    """container של וידאו (REELS / STORIES) בהעלאה ישירה של הבייטים (resumable) - בלי צורך בכתובת ציבורית."""
    c = graph_post(env, f"{ig_id}/media", token, dict(fields, upload_type="resumable"))
    cid, uri = c.get("id"), c.get("uri")
    if not cid or not uri:
        raise MetaError("אינסטגרם לא פתח העלאת וידאו (חסר uri)")
    rupload(uri, token, video_path)
    ig_wait(env, token, cid, rounds=VIDEO_WAIT_ROUNDS)
    return cid


def ig_prepare(env, token, ig_id, images, caption, alts):
    """בונה container מוכן לפרסום (תמונה אחת או קרוסלה). לא מפרסם."""
    if len(images) == 1:
        fields = {"image_url": temp_image_url(env, token, images[0]), "caption": caption}
        if alts and alts[0]:
            fields["alt_text"] = alts[0]
        cid = ig_container(env, token, ig_id, fields)
        ig_wait(env, token, cid)
        return cid
    children = []
    for i, img in enumerate(images):
        fields = {"image_url": temp_image_url(env, token, img), "is_carousel_item": "true"}
        if alts and i < len(alts) and alts[i]:
            fields["alt_text"] = alts[i]
        cid = ig_container(env, token, ig_id, fields)
        ig_wait(env, token, cid)
        children.append(cid)
    cid = graph_post(env, f"{ig_id}/media", token,
                     {"media_type": "CAROUSEL", "children": ",".join(children), "caption": caption})["id"]
    ig_wait(env, token, cid)
    return cid


def ig_prepare_item(env, token, ig_id, it):
    """container לפי סוג הפריט בתור: פוסט (תמונה/קרוסלה), סטורי (תמונה או וידאו) או ריל. לא מפרסם."""
    kind = item_kind(it)
    if kind == "post":
        return ig_prepare(env, token, ig_id, [ROOT / i for i in it["images"]], it["caption"], it.get("alt_text"))
    if kind == "story":
        if it.get("video"):
            return ig_video_container(env, token, ig_id, {"media_type": "STORIES"}, ROOT / it["video"])
        cid = ig_container(env, token, ig_id, {"media_type": "STORIES",
                                               "image_url": temp_image_url(env, token, ROOT / it["images"][0])})
        ig_wait(env, token, cid)
        return cid
    fields = {"media_type": "REELS", "caption": it.get("caption", ""),
              "share_to_feed": "true" if it.get("share_to_feed", True) else "false"}
    if it.get("cover"):
        fields["cover_url"] = temp_image_url(env, token, ROOT / it["cover"])
    return ig_video_container(env, token, ig_id, fields, ROOT / it["video"])


def _norm(s):
    return re.sub(r"\s+", " ", s or "").strip()[:120]


# ---------- run-due (השעון בענן) ----------

def cmd_run_due(args, env):
    require_env(env)
    now = dt.datetime.now(TZ)
    deadline = time.monotonic() + RUN_BUDGET_SECONDS
    changed = failed = False
    for qfile in sorted(CLIENTS_DIR.glob("*/organic/queue.json")):
        client = qfile.parts[-3]
        if (client_meta(client) or {}).get("env") != "default":
            print(f"⏭️ {client}: אין חיבור Meta ב-client.json - התור שלו לא מפורסם")
            continue
        queue = load_queue(client)
        before = json.dumps(queue, ensure_ascii=False)
        due = []
        for it in queue["items"]:
            if it.get("status") != "pending" or not it.get("confirmed_at"):
                continue
            t = dt.datetime.fromisoformat(it["time"]).replace(tzinfo=TZ)
            confirmed = dt.datetime.fromisoformat(it["confirmed_at"])
            if it.get("now"):     # "עכשיו" מתפרסם רק מהמחשב ב---confirm; אם נשאר pending - משהו נקטע שם, לא מפרסמים מכאן
                it.update(status="failed", error="פריט \"עכשיו\" מתפרסם רק מהמחשב שאישר אותו - לא מהשעון")
                failed = True
            elif t - confirmed < dt.timedelta(minutes=MIN_LEAD_MINUTES):
                it.update(status="blocked", error="אושר פחות משעה לפני מועד הפרסום")
                failed = True
            elif now >= t + dt.timedelta(hours=MAX_LATE_HOURS):
                it.update(status="missed", error=f"השעון לא הגיע בזמן (איחור של יותר מ-{MAX_LATE_HOURS} שעות)")
                ledger({"action": "ig_missed" if item_platform(it) == "instagram" else "fb_missed",
                        "key": it["key"], "kind": item_kind(it)})
                print(f"⏰ {client} · {it['name']} ({PLATFORM_LABELS[item_platform(it)]}) - פוספס")
                failed = True
            elif now >= t:
                due.append(it)
        if json.dumps(queue, ensure_ascii=False) != before:
            write_json(qfile, queue)
            changed = True
        if due:
            failed |= publish_due(env, client, due, qfile, queue, deadline)
            changed = True
    if not changed:
        print("אין פריטים שהגיע זמנם.")
    return 1 if failed else 0


def publish_due(env, client, due, qfile, queue, deadline):
    """מפרסם את הפריטים שהגיע זמנם (אינסטגרם: פוסט/סטורי/ריל; פייסבוק: סטורי) ושומר את התור אחרי כל פריט,
    כך שריצה שנקטעת לא מפרסמת פעמיים. מחזיר True אם משהו נכשל."""
    failed = False
    ig_due = [it for it in due if item_platform(it) == "instagram"]
    recent, left = [], 100
    try:
        token, ig_id = page_context(env)
        if ig_due:
            recent = graph_get(env, f"{ig_id}/media", token, fields="caption,permalink,timestamp", limit=15).get("data", [])
            quota = graph_get(env, f"{ig_id}/content_publishing_limit", token, fields="quota_usage,config").get("data", [{}])[0]
            left = (quota.get("config") or {}).get("quota_total", 100) - quota.get("quota_usage", 0)
    except MetaError as e:
        print(f"❌ {client}: {e}")
        for it in due:
            it["error"] = str(e)
        write_json(qfile, queue)
        return True
    for it in due:
        pl, kind = item_platform(it), item_kind(it)
        if time.monotonic() > deadline:
            print(f"⏳ {client} · {it['name']} - תקציב הזמן של הריצה נגמר, יפורסם בריצה הבאה")
            continue
        if kind == "post" and pl == "instagram":
            twin = next((m for m in recent if _norm(m.get("caption")) == _norm(it["caption"])), None)
            if twin:   # כבר עלה (למשל ריצה קודמת שנקטעה) - רק מסמנים
                it.update(status="published", permalink=twin.get("permalink"), published_at=twin.get("timestamp"))
                write_json(qfile, queue)
                continue
        if it.get("media_id") or it.get("post_id"):   # סטורי/ריל שכבר עלה בריצה שנקטעה לפני השמירה
            it.update(status="published", published_at=it.get("published_at") or dt.datetime.now(TZ).isoformat(timespec="seconds"))
            write_json(qfile, queue)
            continue
        if pl == "instagram" and left <= 0:
            it["error"] = "מכסת הפרסום היומית של אינסטגרם נוצלה - ננסה בריצה הבאה"
            failed = True
            write_json(qfile, queue)
            continue
        try:
            if pl == "facebook":
                post_id = publish_facebook_story(env, token, it)
                it.update(status="published", post_id=post_id,
                          published_at=dt.datetime.now(TZ).isoformat(timespec="seconds"))
                link = None
            else:
                cid = ig_prepare_item(env, token, ig_id, it)
                mid = graph_post(env, f"{ig_id}/media_publish", token, {"creation_id": cid})["id"]
                it.update(status="published", media_id=mid,
                          published_at=dt.datetime.now(TZ).isoformat(timespec="seconds"))
                write_json(qfile, queue)   # קודם לשמור שפורסם, רק אז לשאול לקישור
                link = graph_get(env, mid, token, fields="permalink").get("permalink")
                it["permalink"] = link
                left -= 1
        except (MetaError, OSError) as e:
            it["attempts"] = it.get("attempts", 0) + 1
            it["error"] = str(e)
            ledger({"action": "ig_error" if pl == "instagram" else "fb_error", "key": it["key"], "kind": kind, "error": str(e)})
            print(f"❌ {client} · {it['name']} ({PLATFORM_LABELS[pl]}): {e} (ננסה שוב בריצה הבאה, עד {MAX_LATE_HOURS} שעות אחרי המועד)")
            failed = True
            write_json(qfile, queue)
            continue
        it.pop("error", None)
        write_json(qfile, queue)
        ledger({"action": "ig_published" if pl == "instagram" else "fb_published", "key": it["key"], "kind": kind,
                "media_id": it.get("media_id") or it.get("post_id")})
        print(f"✅ {PLATFORM_LABELS[pl]} · {client} · {it['name']} - {KIND_LABELS[kind]} פורסם" + (f": {link}" if link else ""))
    return failed


# ---------- status / cancel / check-ig / check-video ----------

def cmd_status(args, env):
    labels = {"pending": "⏳ בתור", "published": "✅ פורסם", "missed": "⏰ פוספס",
              "cancelled": "🚫 בוטל", "blocked": "⛔ נחסם"}
    for qfile in sorted(CLIENTS_DIR.glob("*/organic/queue.json")):
        queue = read_json(qfile, {"items": []})
        print(f"\n📸 התור של השעון בענן (אינסטגרם, וסטוריז בפייסבוק) · {qfile.parts[-3]}")
        for it in queue["items"]:
            t = dt.datetime.fromisoformat(it["time"])
            extra = it.get("permalink") or it.get("error") or ""
            what = f"{PLATFORM_LABELS[item_platform(it)]} {KIND_LABELS[item_kind(it)]}"
            print(f"  {fmt_time(t):<16} {labels.get(it['status'], it['status']):<10} {what:<16} {it['name']:<24} {it['key']}  {extra}")
    require_env(env)
    try:
        token, _ = page_context(env)
        sched = graph_get(env, f"{env['META_PAGE_ID']}/scheduled_posts", token,
                          fields="message,scheduled_publish_time", limit=50).get("data", [])
    except MetaError as e:
        print(f"❌ Meta: {e}")
        return 1
    print(f"\n📘 פייסבוק - מתוזמנים ב-Business Suite: {len(sched)}")
    for s in sorted(sched, key=lambda s: str(s.get("scheduled_publish_time"))):
        ts = s.get("scheduled_publish_time")
        t = dt.datetime.fromtimestamp(int(ts), TZ) if str(ts).isdigit() else ts
        print(f"  {fmt_time(t) if isinstance(t, dt.datetime) else t:<16} {(s.get('message') or '').splitlines()[0][:50]}")
    try:   # רילים מתוזמנים - רשימה נפרדת ב-Meta. כשל כאן לא מפיל את הפקודה.
        reels = graph_get(env, f"{env['META_PAGE_ID']}/video_reels", token, fields="id,description,status", limit=25).get("data", [])
        for r in reels:
            ph = ((r.get("status") or {}).get("publishing_phase") or {})
            if ph.get("publish_status") == "scheduled":
                ts = ph.get("publish_time")
                t = dt.datetime.fromtimestamp(int(ts), TZ) if str(ts).isdigit() else ts
                print(f"  {fmt_time(t) if isinstance(t, dt.datetime) else str(t):<16} {(r.get('description') or '').splitlines()[0][:50]} (ריל)")
    except MetaError as e:
        print(f"  (רשימת הרילים המתוזמנים לא זמינה: {e})")
    return 0


def cmd_cancel(args, env):
    found = hit = False
    for qfile in CLIENTS_DIR.glob("*/organic/queue.json"):
        queue = read_json(qfile, {"items": []})
        for it in queue["items"]:
            if it["key"] != args.key or (args.platform and item_platform(it) != args.platform):
                continue
            found = True
            if it["status"] != "pending":
                continue
            it["status"] = "cancelled"
            hit = True
            pl = item_platform(it)
            ledger({"action": "ig_cancelled" if pl == "instagram" else "fb_cancelled", "key": it["key"], "kind": item_kind(it)})
            print(f"🚫 בוטל: {it['name']} ({PLATFORM_LABELS[pl]} {KIND_LABELS[item_kind(it)]}).")
        if hit:
            write_json(qfile, queue)
    if hit:
        print("צריך commit ו-push כדי שהשעון בענן יידע.")
        return 0
    if found:
        sys.exit("❌ הפריט כבר לא מחכה בתור (פורסם, בוטל או פוספס) - אפשר לבטל רק פריט שמחכה.")
    sys.exit(f"❌ לא נמצא בתור: {args.key}")


def cmd_check_ig(args, env):
    """בדיקת הצינור של אינסטגרם בלי לפרסם: תמונה זמנית ← container ← FINISHED. בלי media_publish."""
    img = Path(args.image).resolve()
    if not img.exists() or not jpeg_size(img):
        sys.exit("❌ צריך נתיב לתמונת JPEG קיימת.")
    if not args.confirm:
        print(f"🧪 dry-run. עם --confirm: {img.name} תעלה לדף כתמונה זמנית שלא מתפרסמת, וייווצר ממנה container "
              "באינסטגרם - בלי פרסום. שניהם נמחקים לבד ע\"י Meta אחרי 24 שעות.")
        return 0
    require_env(env)
    try:
        token, ig_id = page_context(env)
        cid = ig_prepare(env, token, ig_id, [img], "בדיקה - לא מתפרסם", [])
    except MetaError as e:
        print(f"❌ {e}")
        return 1
    ledger({"action": "ig_check", "image": img.name, "container": cid})
    print("✅ הצינור של אינסטגרם עובד: התמונה עלתה, אינסטגרם עיבד אותה (FINISHED). לא פורסם כלום.")
    return 0


def cmd_check_video(args, env):
    """בדיקת צינור הווידאו של אינסטגרם בלי לפרסם: container של ריל בהעלאה ישירה ← FINISHED. בלי media_publish.
    ה-container פג לבד אחרי 24 שעות."""
    vid = Path(args.video).resolve()
    if not vid.exists() or not is_mp4(vid):
        sys.exit("❌ צריך נתיב לקובץ MP4 קיים.")
    if vid.stat().st_size > MAX_VIDEO_BYTES:
        sys.exit(f"❌ הקובץ גדול מ-{MAX_VIDEO_BYTES // (1024 * 1024)}MB.")
    info = video_info(vid)
    if info:
        print(f"וידאו: {info['w']}×{info['h']}, {info['sec']:.0f} שניות, {info.get('codec')}")
    if not args.confirm:
        print(f"🧪 dry-run. עם --confirm: {vid.name} ({vid.stat().st_size // 1024}KB) יעלה לאינסטגרם כ-container של ריל "
              "שלא מתפרסם, ונחכה שאינסטגרם יעבד אותו. ה-container נמחק לבד אחרי 24 שעות.")
        return 0
    require_env(env)
    try:
        token, ig_id = page_context(env)
        cid = ig_video_container(env, token, ig_id, {"media_type": "REELS", "caption": "בדיקה - לא מתפרסם"}, vid)
    except MetaError as e:
        print(f"❌ {e}")
        return 1
    ledger({"action": "ig_check", "video": vid.name, "container": cid})
    print("✅ צינור הווידאו של אינסטגרם עובד: הקובץ עלה, אינסטגרם עיבד אותו (FINISHED). לא פורסם כלום.")
    return 0


def main():
    ap = argparse.ArgumentParser(description="תזמון פוסטים, סטוריז ורילים אורגניים (פייסבוק + אינסטגרם)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("schedule")
    s.add_argument("week")
    s.add_argument("--confirm", action="store_true")
    s.add_argument("--allow-duplicate-time", action="store_true")
    sub.add_parser("status")
    sub.add_parser("run-due")
    c = sub.add_parser("cancel")
    c.add_argument("key")
    c.add_argument("--platform", choices=sorted(PLATFORMS), help="לבטל רק ברשת אחת (ברירת מחדל: כל הממתינים של המפתח)")
    k = sub.add_parser("check-ig")
    k.add_argument("image")
    k.add_argument("--confirm", action="store_true")
    v = sub.add_parser("check-video")
    v.add_argument("video")
    v.add_argument("--confirm", action="store_true")
    args = ap.parse_args()
    env = load_env()
    handlers = {"schedule": cmd_schedule, "status": cmd_status, "run-due": cmd_run_due,
                "cancel": cmd_cancel, "check-ig": cmd_check_ig, "check-video": cmd_check_video}
    sys.exit(handlers[args.cmd](args, env))


if __name__ == "__main__":
    main()
