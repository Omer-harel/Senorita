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
# שימוש:
#   python3 tools/meta-organic.py schedule <תיקיית-שבוע>             ← dry-run: טבלה, בדיקות, כפילויות
#   python3 tools/meta-organic.py schedule <תיקיית-שבוע> --confirm   ← מתזמן בפייסבוק + מכניס לתור של אינסטגרם
#   python3 tools/meta-organic.py status                             ← קריאה בלבד: התור והמתוזמנים בפייסבוק
#   python3 tools/meta-organic.py cancel <מפתח-פוסט>                 ← מבטל פוסט אינסטגרם בתור (קובץ בלבד, בלי Meta)
#   python3 tools/meta-organic.py run-due                            ← השעון בענן: מפרסם באינסטגרם מה שהגיע זמנו
#   python3 tools/meta-organic.py check-ig <תמונה> [--confirm]       ← בדיקת הצינור של אינסטגרם בלי לפרסם
#
# מה הכלי אוכף (ולא ניתן לעקוף מבחוץ):
#   - תזמון בלבד: כל פוסט לפחות MIN_LEAD_MINUTES קדימה ועד MAX_AHEAD_DAYS. אין "פרסם עכשיו".
#   - בלי עריכה ובלי מחיקה של פוסטים. תמונות זמניות של אינסטגרם נמחקות לבד ע"י Meta אחרי 24 שעות.
#   - dry-run כברירת מחדל; --confirm מבצע. run-due מפרסם רק פריטים שאושרו ב---confirm.
#   - פוסט שהשעון מאחר אליו יותר מ-MAX_LATE_HOURS - לא מתפרסם (missed), ודף הבית מתריע.
#   - יומן: logs/organic-ledger.jsonl. מפתחות: רק META_ORGANIC_ACCESS_TOKEN (+ META_PAGE_ID), לעולם לא מודפסים.
#
# קודי יציאה: 0 תקין · 1 שגיאה חוסמת · 2 שימוש שגוי

import argparse
import datetime as dt
import json
import os
import re
import struct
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
TZ = ZoneInfo("Asia/Jerusalem")

MIN_LEAD_MINUTES = 60        # תזמון לפחות שעה קדימה (כלל #1)
MAX_AHEAD_DAYS = 30          # לא מתזמנים יותר מחודש קדימה
MAX_POSTS_PER_RUN = 10       # פוסטים בחבילה אחת
MAX_POSTS_PER_DAY = 3        # פוסטים ביום (לכל רשת)
MAX_LATE_HOURS = 3           # השעון באיחור גדול מזה - לא מפרסמים
MAX_CAROUSEL = 10
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_CAPTION = 2200
MAX_IG_HASHTAGS = 30
PLATFORMS = {"facebook", "instagram"}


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


def _open(req):
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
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


def queue_path(client):
    return CLIENTS_DIR / client / "organic" / "queue.json"


def load_queue(client):
    return read_json(queue_path(client), {"_הסבר": "תור הפוסטים לאינסטגרם. נכתב רק ע\"י tools/meta-organic.py.",
                                          "items": []})


def fmt_time(t):
    days = ["שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת", "ראשון"]
    return f"{days[t.weekday()]} {t.day}/{t.month} {t:%H:%M}"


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
    """מחזיר (posts, errors, warnings). כל פוסט מקבל time כ-datetime ותמונות כנתיבים מלאים."""
    errors, warnings, posts = [], [], []
    seen_ids, per_day = set(), {}
    raw = data["posts"]
    if len(raw) > MAX_POSTS_PER_RUN:
        errors.append(f"{len(raw)} פוסטים בחבילה - המקסימום הוא {MAX_POSTS_PER_RUN}.")
    for i, p in enumerate(raw, 1):
        label = f"פוסט {i} ({p.get('name', p.get('id', '?'))})"
        pid = str(p.get("id", "")).strip()
        if not re.match(r"^[a-z0-9][a-z0-9-]*$", pid):
            errors.append(f"{label}: id חסר או לא תקין (אותיות אנגליות קטנות, ספרות ומקף).")
        elif pid in seen_ids:
            errors.append(f"{label}: id כפול.")
        seen_ids.add(pid)
        try:
            t = dt.datetime.fromisoformat(p["time"]).replace(tzinfo=TZ)
        except (KeyError, ValueError, TypeError):
            errors.append(f"{label}: time חסר או לא בפורמט YYYY-MM-DDTHH:MM.")
            continue
        if t < now + dt.timedelta(minutes=MIN_LEAD_MINUTES):
            errors.append(f"{label}: {fmt_time(t)} - פחות משעה קדימה (או שכבר עבר). מתזמנים רק קדימה.")
        if t > now + dt.timedelta(days=MAX_AHEAD_DAYS):
            errors.append(f"{label}: {fmt_time(t)} - יותר מ-{MAX_AHEAD_DAYS} יום קדימה.")
        plats = p.get("platforms") or []
        if not plats or set(plats) - PLATFORMS:
            errors.append(f"{label}: platforms חייב להיות facebook ו/או instagram.")
        for pl in plats:
            per_day.setdefault((pl, t.date()), []).append(label)
        imgs = p.get("images") or []
        if not imgs:
            errors.append(f"{label}: אין תמונות.")
        if len(imgs) > MAX_CAROUSEL:
            errors.append(f"{label}: {len(imgs)} תמונות - המקסימום בקרוסלה הוא {MAX_CAROUSEL}.")
        full = []
        for img in imgs:
            fp = (week_dir / img).resolve()
            full.append(fp)
            if not fp.exists():
                errors.append(f"{label}: התמונה {img} לא נמצאה.")
                continue
            if fp.stat().st_size > MAX_IMAGE_BYTES:
                errors.append(f"{label}: {img} גדולה מ-8MB.")
            size = jpeg_size(fp)
            if not size:
                errors.append(f"{label}: {img} אינה JPEG (אינסטגרם מקבל רק JPEG).")
            elif not 0.8 <= size[0] / size[1] <= 1.91:
                errors.append(f"{label}: {img} ביחס {size[0]}×{size[1]} - אינסטגרם מקבל 4:5 עד 1.91:1.")
        alts = p.get("alt_text")
        if isinstance(alts, list) and len(alts) != len(imgs):
            errors.append(f"{label}: מספר הטקסטים החלופיים לא תואם למספר התמונות.")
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
        if not alts:
            warnings.append(f"{label}: אין טקסט חלופי (נגישות).")
        posts.append(dict(p, id=pid, _time=t, _images=full, platforms=plats))
    for (pl, day), labels in per_day.items():
        if len(labels) > MAX_POSTS_PER_DAY:
            errors.append(f"{pl} {day:%d/%m}: {len(labels)} פוסטים ביום - המקסימום {MAX_POSTS_PER_DAY}.")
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
    data = load_week(week_dir)
    now = dt.datetime.now(TZ)
    posts, errors, warnings = validate(week_dir, data, now)

    queue = load_queue(client)
    queued = {it["key"]: it for it in queue["items"]}
    done_fb = set()
    if LEDGER.exists():
        for line in LEDGER.read_text(encoding="utf-8").splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("action") == "fb_scheduled":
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

    plan = []
    for p in posts:
        key = f"{week_rel}#{p['id']}"
        for pl in p["platforms"]:
            note = ""
            if pl == "facebook":
                if key in done_fb:
                    note = "כבר תוזמן ע\"י הכלי - ידולג"
                elif p["_time"] in fb_times:
                    note = f"⚠️ כבר יש פוסט מתוזמן בשעה הזו: \"{fb_times[p['_time']]}...\""
            if pl == "instagram" and key in queued and queued[key]["status"] != "cancelled":
                note = f"כבר בתור ({queued[key]['status']}) - ידולג"
            plan.append((p, pl, key, note))

    print(f"\n📅 חבילת שבוע: {data.get('title', week_rel)}  ·  לקוח: {client}")
    print(f"{'מתי':<16} {'רשת':<10} {'פוסט':<22} {'תמונות':<20} כיתוב")
    for p, pl, key, note in plan:
        imgs = ", ".join(i.name for i in p["_images"])
        if len(imgs) > 19:
            imgs = f"קרוסלה {len(p['_images'])} תמונות"
        cap = (p.get(f"caption_{pl}", "").strip().splitlines() or ["(אין כיתוב)"])[0][:45]
        print(f"{fmt_time(p['_time']):<16} {pl:<10} {p.get('name', p['id'])[:21]:<22} {imgs:<20} {cap}")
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
    fb_n = sum(1 for x in todo if x[1] == "facebook")
    ig_n = sum(1 for x in todo if x[1] == "instagram")
    if not args.confirm:
        print(f"\n🧪 dry-run - שום דבר לא נשלח. עם --confirm: {fb_n} פוסטים יתוזמנו בפייסבוק (יופיעו ב-Business Suite "
              f"← מתוזמנים), {ig_n} ייכנסו לתור של אינסטגרם (השעון בענן מפרסם בשעה שלהם, אחרי commit ו-push).")
        return 0

    ok = True
    for p, pl, key, _ in todo:
        ts = int(p["_time"].timestamp())
        if pl == "facebook":
            try:
                post_id = schedule_facebook(env, page_token, week_dir, p, ts)
            except MetaError as e:
                print(f"❌ פייסבוק · {p.get('name')}: {e}")
                ledger({"action": "fb_error", "key": key, "error": str(e)})
                ok = False
                continue
            ledger({"action": "fb_scheduled", "key": key, "post_id": post_id, "time": p["time"]})
            print(f"✅ פייסבוק · {fmt_time(p['_time'])} · {p.get('name')} - מתוזמן")
        else:
            item = {"key": key, "week": week_rel, "post": p["id"], "name": p.get("name", p["id"]),
                    "time": p["time"], "images": [i.relative_to(ROOT).as_posix() for i in p["_images"]],
                    "caption": p["caption_instagram"],
                    "alt_text": [alt_for(p, i) for i in range(len(p["_images"]))],
                    "status": "pending", "confirmed_at": dt.datetime.now(TZ).isoformat(timespec="seconds")}
            queue["items"] = [it for it in queue["items"] if it["key"] != key] + [item]
            ledger({"action": "ig_queued", "key": key, "time": p["time"]})
            print(f"✅ אינסטגרם · {fmt_time(p['_time'])} · {p.get('name')} - בתור")
    queue["items"].sort(key=lambda it: it["time"])
    write_json(queue_path(client), queue)
    if ig_n:
        print(f"\n📌 התור עודכן: {queue_path(client).relative_to(ROOT)} - צריך commit ו-push כדי שהשעון בענן יראה אותו.")
    return 0 if ok else 1


def schedule_facebook(env, token, week_dir, p, ts):
    page = env["META_PAGE_ID"]
    msg = p["caption_facebook"]
    imgs = p["_images"]
    if len(imgs) == 1:
        fields = {"message": msg, "published": "false", "scheduled_publish_time": ts}
        if alt_for(p, 0):
            fields["alt_text_custom"] = alt_for(p, 0)
        return graph_post(env, f"{page}/photos", token, fields, file_path=imgs[0]).get("id")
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


# ---------- אינסטגרם: הצינור (משותף ל-run-due ול-check-ig) ----------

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


def ig_wait(env, token, cid):
    for _ in range(20):   # עד 5 דקות
        st = graph_get(env, cid, token, fields="status_code").get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise MetaError(f"אינסטגרם החזיר {st} על התמונה")
        time.sleep(15)
    raise MetaError("אינסטגרם לא סיים לעבד את התמונה תוך 5 דקות")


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


def _norm(s):
    return re.sub(r"\s+", " ", s or "").strip()[:120]


# ---------- run-due (השעון בענן) ----------

def cmd_run_due(args, env):
    require_env(env)
    now = dt.datetime.now(TZ)
    changed = failed = False
    for qfile in sorted(CLIENTS_DIR.glob("*/organic/queue.json")):
        client = qfile.parts[-3]
        queue = load_queue(client)
        before = json.dumps(queue, ensure_ascii=False)
        due = []
        for it in queue["items"]:
            if it.get("status") != "pending" or not it.get("confirmed_at"):
                continue
            t = dt.datetime.fromisoformat(it["time"]).replace(tzinfo=TZ)
            confirmed = dt.datetime.fromisoformat(it["confirmed_at"])
            if t - confirmed < dt.timedelta(minutes=MIN_LEAD_MINUTES):
                it.update(status="blocked", error="אושר פחות משעה לפני מועד הפרסום")
                failed = True
            elif now >= t + dt.timedelta(hours=MAX_LATE_HOURS):
                it.update(status="missed", error=f"השעון לא הגיע בזמן (איחור של יותר מ-{MAX_LATE_HOURS} שעות)")
                ledger({"action": "ig_missed", "key": it["key"]})
                print(f"⏰ {client} · {it['name']} - פוספס")
                failed = True
            elif now >= t:
                due.append(it)
        if due:
            failed |= publish_due(env, client, due)
        if json.dumps(queue, ensure_ascii=False) != before:
            write_json(qfile, queue)
            changed = True
    if not changed:
        print("אין פוסטים שהגיע זמנם.")
    return 1 if failed else 0


def publish_due(env, client, due):
    """מפרסם באינסטגרם את הפריטים שהגיע זמנם ומעדכן אותם במקום. מחזיר True אם משהו נכשל."""
    failed = False
    try:
        token, ig_id = page_context(env)
        recent = graph_get(env, f"{ig_id}/media", token, fields="caption,permalink,timestamp", limit=15).get("data", [])
        quota = graph_get(env, f"{ig_id}/content_publishing_limit", token, fields="quota_usage,config").get("data", [{}])[0]
    except MetaError as e:
        print(f"❌ {client}: {e}")
        for it in due:
            it["error"] = str(e)
        return True
    left = (quota.get("config") or {}).get("quota_total", 100) - quota.get("quota_usage", 0)
    for it in due:
        twin = next((m for m in recent if _norm(m.get("caption")) == _norm(it["caption"])), None)
        if twin:   # כבר עלה (למשל ריצה קודמת שנקטעה) - רק מסמנים
            it.update(status="published", permalink=twin.get("permalink"), published_at=twin.get("timestamp"))
            continue
        if left <= 0:
            it["error"] = "מכסת הפרסום היומית של אינסטגרם נוצלה - ננסה בריצה הבאה"
            failed = True
            continue
        try:
            images = [ROOT / i for i in it["images"]]
            cid = ig_prepare(env, token, ig_id, images, it["caption"], it.get("alt_text"))
            mid = graph_post(env, f"{ig_id}/media_publish", token, {"creation_id": cid})["id"]
            link = graph_get(env, mid, token, fields="permalink").get("permalink")
        except (MetaError, OSError) as e:
            it["attempts"] = it.get("attempts", 0) + 1
            it["error"] = str(e)
            ledger({"action": "ig_error", "key": it["key"], "error": str(e)})
            print(f"❌ {client} · {it['name']}: {e} (ננסה שוב בריצה הבאה, עד {MAX_LATE_HOURS} שעות אחרי המועד)")
            failed = True
            continue
        left -= 1
        it.update(status="published", media_id=mid, permalink=link,
                  published_at=dt.datetime.now(TZ).isoformat(timespec="seconds"))
        it.pop("error", None)
        ledger({"action": "ig_published", "key": it["key"], "media_id": mid})
        print(f"✅ {client} · {it['name']} - פורסם באינסטגרם: {link}")
    return failed


# ---------- status / cancel / check-ig ----------

def cmd_status(args, env):
    labels = {"pending": "⏳ בתור", "published": "✅ פורסם", "missed": "⏰ פוספס",
              "cancelled": "🚫 בוטל", "blocked": "⛔ נחסם"}
    for qfile in sorted(CLIENTS_DIR.glob("*/organic/queue.json")):
        queue = read_json(qfile, {"items": []})
        print(f"\n📸 אינסטגרם · {qfile.parts[-3]}")
        for it in queue["items"]:
            t = dt.datetime.fromisoformat(it["time"])
            extra = it.get("permalink") or it.get("error") or ""
            print(f"  {fmt_time(t):<16} {labels.get(it['status'], it['status']):<10} {it['name']:<24} {it['key']}  {extra}")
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
    return 0


def cmd_cancel(args, env):
    for qfile in CLIENTS_DIR.glob("*/organic/queue.json"):
        queue = read_json(qfile, {"items": []})
        for it in queue["items"]:
            if it["key"] == args.key:
                if it["status"] != "pending":
                    sys.exit(f"❌ הפוסט במצב {it['status']} - אפשר לבטל רק פוסט שמחכה בתור.")
                it["status"] = "cancelled"
                write_json(qfile, queue)
                ledger({"action": "ig_cancelled", "key": it["key"]})
                print(f"🚫 בוטל: {it['name']} (אינסטגרם). צריך commit ו-push כדי שהשעון בענן יידע.")
                return 0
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


def main():
    ap = argparse.ArgumentParser(description="תזמון פוסטים אורגניים (פייסבוק + אינסטגרם)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("schedule")
    s.add_argument("week")
    s.add_argument("--confirm", action="store_true")
    s.add_argument("--allow-duplicate-time", action="store_true")
    sub.add_parser("status")
    sub.add_parser("run-due")
    c = sub.add_parser("cancel")
    c.add_argument("key")
    k = sub.add_parser("check-ig")
    k.add_argument("image")
    k.add_argument("--confirm", action="store_true")
    args = ap.parse_args()
    env = load_env()
    handlers = {"schedule": cmd_schedule, "status": cmd_status, "run-due": cmd_run_due,
                "cancel": cmd_cancel, "check-ig": cmd_check_ig}
    sys.exit(handlers[args.cmd](args, env))


if __name__ == "__main__":
    main()
