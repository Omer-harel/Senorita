#!/usr/bin/env python3
# פרסום פוסטים בדף החברה של הלקוח בלינקדאין. הכלי הנעול השלישי שמותר לו לפרסם (כלל בלם #1 ב-CLAUDE.md).
# נבנה באותה תבנית כמו tools/meta-organic.py. לא משנים אותו בלי בקשה מפורשת של מתן.
#
# למה הכלי הזה קיים:
#   אורי (סוכן הלינקדאין) מכין "חבילת שבוע" עם schedule.json ב-clients/<לקוח>/linkedin/<יום ראשון>/.
#   ל-API של לינקדאין אין תזמון מובנה, ולכן הפוסטים נכנסים לתור clients/<לקוח>/linkedin/queue.json,
#   ו-run-due (שעון במק, כל רבע שעה - docs/linkedin-publishing.md) מפרסם רק מה שאושר ושהגיע זמנו.
#
# שימוש:
#   python3 tools/linkedin-organic.py schedule <תיקיית-שבוע>             ← dry-run: טבלה, בדיקות, כפילויות
#   python3 tools/linkedin-organic.py schedule <תיקיית-שבוע> --confirm   ← מכניס לתור (ופריטי "now" מפרסם מיד)
#   python3 tools/linkedin-organic.py status                             ← קריאה בלבד: התור והפוסטים האחרונים בדף
#   python3 tools/linkedin-organic.py check                              ← קריאה בלבד: מפתח, הרשאות וגישה לדף
#   python3 tools/linkedin-organic.py cancel <מפתח>                      ← מבטל פריט שמחכה בתור (קובץ בלבד)
#   python3 tools/linkedin-organic.py run-due                            ← השעון במק: מפרסם מה שהגיע זמנו
#
# מה הכלי אוכף (ולא ניתן לעקוף מבחוץ):
#   - תזמון לפחות MIN_LEAD_MINUTES קדימה ועד MAX_AHEAD_DAYS, או "עכשיו" מפורש (time: "now") שמתפרסם מיד ב---confirm.
#   - תקרה שבועית: maxLinkedinPostsPerWeek ב-config/safety.json (שבוע = ראשון-שבת). חסר בקובץ = הכלי לא מתזמן.
#   - בלי עריכה ובלי מחיקה של פוסטים. אין בכלי קריאה כזו בכוונה. מחיקה - מתן, ידנית בדף בלינקדאין.
#   - dry-run כברירת מחדל; --confirm מבצע. run-due מפרסם רק פריטים שאושרו ב---confirm.
#   - פריט שהשעון מאחר אליו יותר מ-MAX_LATE_HOURS - לא מתפרסם (missed).
#   - יומן: logs/linkedin-ledger.jsonl. מפתחות: רק LINKEDIN_ACCESS_TOKEN + LINKEDIN_ORG_ID, לעולם לא מודפסים.
#     חידוש המפתח - רק דרך tools/linkedin-auth.py (הכלי הזה לא כותב ל-.env).
#
# קודי יציאה: 0 תקין · 1 שגיאה חוסמת · 2 שימוש שגוי

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
CLIENTS_DIR = ROOT / "clients"
LEDGER = ROOT / "logs" / "linkedin-ledger.jsonl"
SAFETY = ROOT / "config" / "safety.json"
API = "https://api.linkedin.com/rest"
OAUTH = "https://www.linkedin.com/oauth/v2"
DEFAULT_API_VERSION = "202609"   # LinkedIn-Version (YYYYMM). לינקדאין מכבה גרסאות אחרי כשנה - מעדכנים ב-.env: LINKEDIN_API_VERSION
TZ = ZoneInfo("Asia/Jerusalem")

MIN_LEAD_MINUTES = 60        # תזמון לפחות שעה קדימה (כלל #1), אלא אם time: "now"
MAX_AHEAD_DAYS = 30
MAX_POSTS_PER_RUN = 10
MAX_POSTS_PER_DAY = 1        # דף חברה בלינקדאין - פוסט אחד ביום לכל היותר
MAX_LATE_HOURS = 3
MAX_IMAGES = 9
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_TEXT = 3000
REFRESH_BEFORE_DAYS = 3      # run-due: מפתח שפג בעוד פחות מזה - מחדשים דרך linkedin-auth.py refresh
REQUIRED_SCOPES = {"w_organization_social", "r_organization_social"}


# ---------- סביבה ו-API ----------

def load_env():
    """טוען .env מהשורש (אותה שיטה כמו tools/meta-organic.py). לא מדפיס ערכים."""
    env = {}
    env_path = ROOT / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$", line)
            if m:
                value = re.sub(r"^[\"']|[\"']$", "", m.group(2))
                if value:
                    env[m.group(1)] = value
    for k in ("LINKEDIN_ACCESS_TOKEN", "LINKEDIN_ORG_ID", "LINKEDIN_API_VERSION"):
        if os.environ.get(k):
            env[k] = os.environ[k]
    return env


def require_env(env):
    missing = [k for k in ("LINKEDIN_ACCESS_TOKEN", "LINKEDIN_ORG_ID") if not env.get(k)]
    if missing:
        hint = (" קודם מתחברים: python3 tools/linkedin-auth.py" if "LINKEDIN_ACCESS_TOKEN" in missing
                else " מתן מכניס אותו ל-.env (docs/linkedin-publishing.md).")
        sys.exit(f"❌ חסרים ערכים ב-.env: {', '.join(missing)}.{hint}")
    if not re.match(r"^\d+$", env["LINKEDIN_ORG_ID"]):
        sys.exit("❌ LINKEDIN_ORG_ID צריך להיות מספר בלבד (המספר מכתובת דף הניהול בלינקדאין).")
    exp = token_expiry(env)
    if exp and exp < dt.datetime.now(TZ):
        sys.exit("❌ מפתח הגישה של לינקדאין פג. מחדשים: python3 tools/linkedin-auth.py refresh (או התחברות מחדש).")


def token_expiry(env):
    try:
        return dt.datetime.fromisoformat(env["LINKEDIN_TOKEN_EXPIRES_AT"])
    except (KeyError, ValueError):
        return None


def org_urn(env):
    return f"urn:li:organization:{env['LINKEDIN_ORG_ID']}"


class LinkedInError(Exception):
    pass


def _headers(env, extra=None):
    h = {"Authorization": f"Bearer {env['LINKEDIN_ACCESS_TOKEN']}",
         "LinkedIn-Version": env.get("LINKEDIN_API_VERSION", DEFAULT_API_VERSION),
         "X-Restli-Protocol-Version": "2.0.0"}
    return dict(h, **(extra or {}))


def _open(req, timeout=120):
    """מחזיר (גוף JSON או {}, כותרות). הטוקן לא מודפס לעולם."""
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return (json.loads(raw) if raw.strip() else {}), resp.headers
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode("utf-8"))
        except ValueError:
            err = {}
        msg = err.get("message") or f"HTTP {e.code}"
        if e.code == 401:
            msg += " - המפתח לא תקף. מחדשים: python3 tools/linkedin-auth.py refresh"
        elif e.code == 403:
            msg += " - אין הרשאה. בודקים שהמשתמש שהתחבר הוא מנהל של הדף ושה-API אושר (check)"
        elif e.code == 426 or "version" in msg.lower():
            msg += f" - גרסת ה-API לא נתמכת. מעדכנים LINKEDIN_API_VERSION ב-.env לחודש עדכני (YYYYMM)"
        raise LinkedInError(f"{msg} (status {e.code}, code {err.get('serviceErrorCode') or err.get('code')})")
    except urllib.error.URLError as e:
        raise LinkedInError(f"אין חיבור ללינקדאין: {e.reason}")


def api_get(env, path, query=""):
    url = f"{API}/{path}" + (f"?{query}" if query else "")
    return _open(urllib.request.Request(url, headers=_headers(env)))[0]


def api_post(env, path, body, query=""):
    url = f"{API}/{path}" + (f"?{query}" if query else "")
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers=_headers(env, {"Content-Type": "application/json"}))
    return _open(req)


# ---------- קבצים ----------

def image_kind(path):
    with open(path, "rb") as f:
        head = f.read(8)
    if head[:2] == b"\xff\xd8":
        return "jpeg"
    if head == b"\x89PNG\r\n\x1a\n":
        return "png"
    return None


def read_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def ledger(entry):
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    entry = dict(entry, at=dt.datetime.now(TZ).isoformat(timespec="seconds"))
    with open(LEDGER, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def week_location(week_dir):
    rel = week_dir.resolve().relative_to(CLIENTS_DIR.resolve())
    if len(rel.parts) < 3 or rel.parts[1] != "linkedin":
        raise ValueError
    return rel.parts[0], Path(*rel.parts[1:]).as_posix()


def queue_path(client):
    return CLIENTS_DIR / client / "linkedin" / "queue.json"


def load_queue(client):
    return read_json(queue_path(client), {"_הסבר": "התור של לינקדאין. נכתב רק ע\"י tools/linkedin-organic.py; "
                                                    "run-due במק מפרסם את מה שהגיע זמנו.", "items": []})


def weekly_cap():
    cap = read_json(SAFETY, {}).get("maxLinkedinPostsPerWeek")
    if not isinstance(cap, int) or cap < 0:
        sys.exit("❌ חסר maxLinkedinPostsPerWeek ב-config/safety.json - בלי תקרה הכלי לא מתזמן.")
    return cap


def week_start(t):
    """יום ראשון של השבוע (השבוע הישראלי: ראשון-שבת)."""
    return (t - dt.timedelta(days=(t.weekday() + 1) % 7)).date()


def fmt_time(t):
    days = ["שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת", "ראשון"]
    return f"{days[t.weekday()]} {t.day}/{t.month} {t:%H:%M}"


def first_line(text, n=45):
    return ((text or "").strip().splitlines() or ["(אין טקסט)"])[0][:n]


# ---------- טקסט: פורמט "little text" של לינקדאין ----------

RESERVED = set("\\|{}@[]()<>#*_~")
HASHTAG = re.compile(r"(?<![\w#])#([^\W_]+)")


def escape_part(s):
    return "".join("\\" + c if c in RESERVED else c for c in s)


def to_little_text(text):
    """לינקדאין חותך את הפוסט אחרי תו שמור שלא סומן (סוגריים, @ וכו'). מסמנים את כולם, והאשטג #מילה
    הופך לתבנית ההאשטג של לינקדאין."""
    out, pos = [], 0
    for m in HASHTAG.finditer(text):
        out.append(escape_part(text[pos:m.start()]))
        out.append("{hashtag|\\#|" + m.group(1) + "}")
        pos = m.end()
    out.append(escape_part(text[pos:]))
    return "".join(out)


# ---------- schedule: בדיקות ----------

def load_week(week_dir):
    sched_file = week_dir / "schedule.json"
    if not sched_file.exists():
        sys.exit(f"❌ אין schedule.json ב-{week_dir}. אורי כותב אותו אחרי שמתן בוחר גרסאות.")
    data = read_json(sched_file, None)
    if not isinstance(data, dict) or not isinstance(data.get("posts"), list):
        sys.exit("❌ schedule.json לא תקין - חסרה רשימת posts.")
    return data


def validate(week_dir, data, now):
    """מחזיר (posts, errors, warnings). כל פריט מקבל _time (datetime), _now, ו-_images (נתיבים מלאים)."""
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
        is_now = str(p.get("time") or "").strip().lower() == "now"
        if is_now:
            t = now.replace(second=0, microsecond=0)
        else:
            try:
                t = dt.datetime.fromisoformat(p["time"]).replace(tzinfo=TZ)
            except (KeyError, ValueError, TypeError):
                errors.append(f"{label}: time חסר או לא בפורמט YYYY-MM-DDTHH:MM (או \"now\" לפרסום מיידי).")
                continue
            if t < now + dt.timedelta(minutes=MIN_LEAD_MINUTES):
                errors.append(f"{label}: {fmt_time(t)} - פחות משעה קדימה (או שכבר עבר).")
            if t > now + dt.timedelta(days=MAX_AHEAD_DAYS):
                errors.append(f"{label}: {fmt_time(t)} - יותר מ-{MAX_AHEAD_DAYS} יום קדימה.")
        per_day.setdefault(t.date(), []).append(label)
        text = (p.get("text") or "").strip()
        if not text:
            errors.append(f"{label}: אין טקסט (text).")
        elif len(to_little_text(text)) > MAX_TEXT:
            errors.append(f"{label}: הטקסט ארוך מ-{MAX_TEXT} תווים.")
        if re.search(r"[–—]", text):
            errors.append(f"{label}: יש מקף ארוך (– או —) - רק מקף רגיל.")
        if re.search(r"₪|\bש\"ח\b|\d+\s*שקל", text):
            errors.append(f"{label}: נראה שיש מחיר בטקסט - בלי מחירים בתוצרים.")
        imgs = p.get("images") or []
        if not isinstance(imgs, list):
            errors.append(f"{label}: images צריך להיות רשימה.")
            imgs = []
        if len(imgs) > MAX_IMAGES:
            errors.append(f"{label}: {len(imgs)} תמונות - המקסימום הוא {MAX_IMAGES}.")
        full = []
        for rel in imgs:
            fp = (week_dir / rel).resolve()
            full.append(fp)
            if not rel or not fp.is_file():
                errors.append(f"{label}: התמונה {rel} לא נמצאה.")
                continue
            if fp.stat().st_size > MAX_IMAGE_BYTES:
                errors.append(f"{label}: {rel} גדולה מ-8MB.")
            if not image_kind(fp):
                errors.append(f"{label}: {rel} אינה JPEG או PNG.")
        if imgs and not p.get("alt_text"):
            warnings.append(f"{label}: אין alt_text - מומלץ תיאור קצר לכל תמונה (נגישות).")
        if p.get("video"):
            errors.append(f"{label}: וידאו עוד לא נתמך בכלי - רק טקסט ותמונות.")
        posts.append(dict(p, id=pid, _time=t, _now=is_now, _images=full, text=text))
    for day, labels in per_day.items():
        if len(labels) > MAX_POSTS_PER_DAY:
            errors.append(f"{len(labels)} פוסטים ב-{day.day}/{day.month} - המקסימום הוא {MAX_POSTS_PER_DAY} ביום: {', '.join(labels)}.")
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
        sys.exit("❌ תיקיית השבוע חייבת להיות בתוך clients/<לקוח>/linkedin/.")
    data = load_week(week_dir)
    now = dt.datetime.now(TZ)
    cap = weekly_cap()
    posts, errors, warnings = validate(week_dir, data, now)

    queue = load_queue(client)
    queued = {it["key"]: it for it in queue["items"]}
    plan = []
    for p in posts:
        key = f"{week_rel}#{p['id']}"
        note = ""
        if key in queued and queued[key]["status"] != "cancelled":
            note = f"כבר בתור ({queued[key]['status']}) - ידולג"
        plan.append((p, key, note))
    todo = [x for x in plan if not x[2]]

    # תקרה שבועית: מה שכבר בתור (ממתין/פורסם) + החדשים, לפי שבוע ראשון-שבת
    taken = {}
    for it in queue["items"]:
        if it["status"] in ("pending", "published"):
            w = week_start(dt.datetime.fromisoformat(it["time"]))
            taken[w] = taken.get(w, 0) + 1
    for p, _, _ in todo:
        w = week_start(p["_time"])
        taken[w] = taken.get(w, 0) + 1
    for w, n in sorted(taken.items()):
        if n > cap and any(week_start(p["_time"]) == w for p, _, _ in todo):
            errors.append(f"שבוע {w.day}/{w.month}: {n} פוסטים בלינקדאין - התקרה ב-config/safety.json היא {cap} בשבוע.")
    # גם בתור: לא יותר מפוסט אחד ביום
    busy = {dt.datetime.fromisoformat(it["time"]).date(): it["name"] for it in queue["items"]
            if it["status"] in ("pending", "published")}
    for p, key, _ in todo:
        if p["_time"].date() in busy:
            errors.append(f"{p.get('name', p['id'])}: כבר יש פוסט ב-{p['_time'].day}/{p['_time'].month} (\"{busy[p['_time'].date()]}\") - פוסט אחד ביום.")

    print(f"\n💼 חבילת לינקדאין: {data.get('title', week_rel)}  ·  לקוח: {client}  ·  תקרה: {cap} בשבוע")
    print(f"{'מתי':<16} {'פוסט':<24} {'תמונות':<8} טקסט")
    for p, key, note in plan:
        when = "עכשיו" if p["_now"] else fmt_time(p["_time"])
        print(f"{when:<16} {p.get('name', p['id'])[:23]:<24} {len(p['_images']):<8} {first_line(p['text'])}")
        if note:
            print(f"{'':<16} ↳ {note}")
    for w in warnings:
        print(f"⚠️ {w}")
    for e in errors:
        print(f"❌ {e}")
    if errors:
        print("\nהחבילה לא תוזמנה - מתקנים את schedule.json ומריצים שוב.")
        return 1

    now_n = sum(1 for p, _, _ in todo if p["_now"])
    q_n = len(todo) - now_n
    if not args.confirm:
        print(f"\n🧪 dry-run - שום דבר לא נשלח. עם --confirm: {q_n} פוסטים ייכנסו לתור ויתפרסמו בשעה שלהם "
              "(השעון במק)" + (f", ו{'פוסט אחד' if now_n == 1 else f'-{now_n} פוסטים'} \"עכשיו\" יתפרסם מיד בדף החברה, בלי אפשרות לבטל"
                                .replace("יתפרסם", "יתפרסם" if now_n == 1 else "יתפרסמו") if now_n else "") + ".")
        return 0

    require_env(env)
    now_items = []
    for p, key, _ in todo:
        item = {"key": key, "week": week_rel, "post": p["id"], "name": p.get("name", p["id"]),
                "time": p["_time"].strftime("%Y-%m-%dT%H:%M"), "text": p["text"],
                "images": [i.relative_to(ROOT).as_posix() for i in p["_images"]],
                "alt_text": [alt_for(p, i) for i in range(len(p["_images"]))],
                "status": "pending", "confirmed_at": dt.datetime.now(TZ).isoformat(timespec="seconds")}
        if p["_now"]:
            item["now"] = True     # run-due לעולם לא מפרסם פריט "עכשיו" - רק כאן, מיד
            now_items.append(item)
        queue["items"] = [it for it in queue["items"] if it["key"] != key] + [item]
        ledger({"action": "li_queued", "key": key, "time": item["time"], **({"now": True} if p["_now"] else {})})
        if not p["_now"]:
            print(f"✅ לינקדאין · {fmt_time(p['_time'])} · {item['name']} - בתור")
    queue["items"].sort(key=lambda it: it["time"])
    write_json(queue_path(client), queue)
    ok = True
    for it in now_items:
        ok = publish_item(env, it) and ok
        write_json(queue_path(client), queue)
    if q_n:
        print(f"\n📌 התור עודכן: {queue_path(client).relative_to(ROOT)}. השעון במק (run-due) מפרסם בשעה של כל פוסט.")
    return 0 if ok else 1


# ---------- פרסום ----------

def upload_image(env, path):
    """initializeUpload ← PUT של הקובץ ← המתנה ל-AVAILABLE. מחזיר urn:li:image:..."""
    init, _ = api_post(env, "images", {"initializeUploadRequest": {"owner": org_urn(env)}}, "action=initializeUpload")
    v = init.get("value") or {}
    if not v.get("uploadUrl") or not v.get("image"):
        raise LinkedInError("לינקדאין לא החזיר כתובת העלאה לתמונה.")
    req = urllib.request.Request(v["uploadUrl"], data=Path(path).read_bytes(), method="PUT",
                                 headers={"Authorization": f"Bearer {env['LINKEDIN_ACCESS_TOKEN']}",
                                          "Content-Type": "application/octet-stream"})
    _open(req, timeout=300)
    urn = v["image"]
    for _ in range(15):
        st = api_get(env, f"images/{urllib.parse.quote(urn, safe='')}").get("status")
        if st == "AVAILABLE":
            return urn
        if st == "PROCESSING_FAILED":
            raise LinkedInError(f"לינקדאין לא הצליח לעבד את התמונה {Path(path).name}.")
        time.sleep(2)
    return urn   # עדיין בעיבוד - לינקדאין מקבל את הפוסט ומציג את התמונה כשהיא מוכנה


def publish_item(env, it):
    """מפרסם פריט אחד מהתור בדף החברה. מעדכן את הפריט (status, post_urn, permalink או error) ואת היומן."""
    try:
        media = [{"id": upload_image(env, ROOT / img), "altText": (it["alt_text"][i] if i < len(it["alt_text"]) else "")[:4086]}
                 for i, img in enumerate(it["images"])]
        body = {"author": org_urn(env), "commentary": to_little_text(it["text"]), "visibility": "PUBLIC",
                "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
                "lifecycleState": "PUBLISHED", "isReshareDisabledByAuthor": False}
        if len(media) == 1:
            body["content"] = {"media": media[0]}
        elif media:
            body["content"] = {"multiImage": {"images": media}}
        _, headers = api_post(env, "posts", body)
        urn = headers.get("x-restli-id") or headers.get("X-RestLi-Id") or ""
    except LinkedInError as e:
        it["status"] = "failed"
        it["error"] = str(e)
        ledger({"action": "li_error", "key": it["key"], "error": str(e), **({"now": True} if it.get("now") else {})})
        print(f"❌ לינקדאין · {it['name']}: {e}")
        return False
    it["status"] = "published"
    it["published_at"] = dt.datetime.now(TZ).isoformat(timespec="seconds")
    it["post_urn"] = urn
    if urn:
        it["permalink"] = f"https://www.linkedin.com/feed/update/{urn}/"
    it.pop("error", None)
    ledger({"action": "li_published", "key": it["key"], "post_urn": urn, **({"now": True} if it.get("now") else {})})
    print(f"✅ לינקדאין · {it['name']} - פורסם {it.get('permalink', '')}")
    return True


def maybe_refresh(env):
    """מפתח שעומד לפוג - מחדשים דרך linkedin-auth.py (הכלי היחיד שכותב ל-.env) וטוענים מחדש."""
    exp = token_expiry(env)
    if exp and exp < dt.datetime.now(TZ) + dt.timedelta(days=REFRESH_BEFORE_DAYS) and env.get("LINKEDIN_REFRESH_TOKEN"):
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "linkedin-auth.py"), "refresh"], capture_output=True, text=True)
        print("🔄 המפתח חודש." if r.returncode == 0 else f"⚠️ חידוש המפתח נכשל: {(r.stdout + r.stderr).strip()[-200:]}")
        return load_env()
    return env


def cmd_run_due(args, env):
    env = maybe_refresh(env)
    now = dt.datetime.now(TZ)
    failed = False
    for qfile in sorted(CLIENTS_DIR.glob("*/linkedin/queue.json")):
        queue = read_json(qfile, {"items": []})
        due = [it for it in queue["items"] if it["status"] == "pending" and not it.get("now") and it.get("confirmed_at")
               and dt.datetime.fromisoformat(it["time"]).replace(tzinfo=TZ) <= now]
        if not due:
            continue
        require_env(env)
        for it in due:
            late = now - dt.datetime.fromisoformat(it["time"]).replace(tzinfo=TZ)
            if late > dt.timedelta(hours=MAX_LATE_HOURS):
                it["status"] = "missed"
                it["error"] = f"השעון הגיע באיחור של {late.seconds // 3600 + late.days * 24} שעות - לא פורסם"
                ledger({"action": "li_missed", "key": it["key"]})
                print(f"⏰ {it['name']}: פוספס (איחור של יותר מ-{MAX_LATE_HOURS} שעות). מתזמנים מחדש אם צריך.")
            elif not publish_item(env, it):
                failed = True
            write_json(qfile, queue)
    return 1 if failed else 0


# ---------- status / check / cancel ----------

def recent_posts(env, count=5):
    q = f"author={urllib.parse.quote(org_urn(env), safe='')}&q=author&count={count}&sortBy=LAST_MODIFIED"
    return api_get(env, "posts", q).get("elements", [])


def cmd_status(args, env):
    labels = {"pending": "⏳ בתור", "published": "✅ פורסם", "missed": "⏰ פוספס", "cancelled": "🚫 בוטל", "failed": "❌ נכשל"}
    for qfile in sorted(CLIENTS_DIR.glob("*/linkedin/queue.json")):
        queue = read_json(qfile, {"items": []})
        print(f"\n💼 התור של לינקדאין · {qfile.parts[-3]}")
        for it in queue["items"]:
            t = dt.datetime.fromisoformat(it["time"])
            extra = it.get("permalink") or it.get("error") or ""
            print(f"  {fmt_time(t):<16} {labels.get(it['status'], it['status']):<10} {it['name'][:24]:<24} {it['key']}  {extra}")
    require_env(env)
    try:
        posts = recent_posts(env)
    except LinkedInError as e:
        print(f"❌ לינקדאין: {e}")
        return 1
    print(f"\n📘 הפוסטים האחרונים בדף ({len(posts)}):")
    for p in posts:
        ts = p.get("publishedAt") or p.get("createdAt")
        t = dt.datetime.fromtimestamp(int(ts) / 1000, TZ) if ts else None
        print(f"  {fmt_time(t) if t else '?':<16} {p.get('lifecycleState', ''):<10} {first_line(p.get('commentary'), 50)}")
    return 0


def cmd_check(args, env):
    """קריאה בלבד: מה קיים ב-.env, ההרשאות של המפתח, וגישה לדף. לא מפרסם ולא כותב כלום."""
    ok = True
    for k in ("LINKEDIN_CLIENT_ID", "LINKEDIN_CLIENT_SECRET", "LINKEDIN_ORG_ID", "LINKEDIN_ACCESS_TOKEN", "LINKEDIN_REFRESH_TOKEN"):
        print(f"{'✅' if env.get(k) else '❌'} {k}" + ("" if env.get(k) else " - חסר"))
    cap = read_json(SAFETY, {}).get("maxLinkedinPostsPerWeek")
    print(f"{'✅' if isinstance(cap, int) else '❌'} תקרה שבועית ב-config/safety.json: {cap}")
    print(f"   גרסת API: {env.get('LINKEDIN_API_VERSION', DEFAULT_API_VERSION)}")
    require_env(env)
    exp = token_expiry(env)
    if exp:
        print(f"   המפתח בתוקף עד {exp:%d/%m/%Y %H:%M} (עוד {(exp - dt.datetime.now(TZ)).days} ימים)")
    if env.get("LINKEDIN_CLIENT_ID") and env.get("LINKEDIN_CLIENT_SECRET"):
        data = urllib.parse.urlencode({"client_id": env["LINKEDIN_CLIENT_ID"], "client_secret": env["LINKEDIN_CLIENT_SECRET"],
                                       "token": env["LINKEDIN_ACCESS_TOKEN"]}).encode("utf-8")
        try:
            info, _ = _open(urllib.request.Request(f"{OAUTH}/introspectToken", data=data, method="POST",
                                                   headers={"Content-Type": "application/x-www-form-urlencoded"}))
            scopes = set((info.get("scope") or "").replace(",", " ").split())
            if not info.get("active"):
                print("❌ המפתח לא פעיל - מתחברים מחדש: python3 tools/linkedin-auth.py")
                ok = False
            elif REQUIRED_SCOPES <= scopes:
                print(f"✅ הרשאות: {', '.join(sorted(REQUIRED_SCOPES))}")
            else:
                print(f"❌ חסרות הרשאות: {', '.join(sorted(REQUIRED_SCOPES - scopes))} (יש: {', '.join(sorted(scopes)) or 'אין'})")
                ok = False
        except LinkedInError as e:
            print(f"⚠️ בדיקת ההרשאות לא זמינה: {e}")
    try:
        org = api_get(env, f"organizations/{env['LINKEDIN_ORG_ID']}")
        name = org.get("localizedName") or (org.get("name") or {}).get("localized", {})
        print(f"✅ הדף: {name if isinstance(name, str) else env['LINKEDIN_ORG_ID']}")
    except LinkedInError as e:
        print(f"⚠️ פרטי הדף לא זמינים (לא חובה לפרסום): {e}")
    try:
        posts = recent_posts(env, 3)
        print(f"✅ גישה לפוסטים של הדף: {len(posts)} אחרונים נקראו")
    except LinkedInError as e:
        print(f"❌ אין גישה לפוסטים של הדף: {e}")
        ok = False
    ledger({"action": "li_check", "ok": ok})
    print("\n" + ("✅ הכל מוכן לפרסום בדף החברה." if ok else "❌ יש מה לתקן לפני פרסום."))
    return 0 if ok else 1


def cmd_cancel(args, env):
    found = hit = False
    for qfile in CLIENTS_DIR.glob("*/linkedin/queue.json"):
        queue = read_json(qfile, {"items": []})
        for it in queue["items"]:
            if it["key"] != args.key:
                continue
            found = True
            if it["status"] == "pending":
                it["status"] = "cancelled"
                hit = True
                ledger({"action": "li_cancelled", "key": it["key"]})
                print(f"🚫 בוטל: {it['name']}.")
        if hit:
            write_json(qfile, queue)
            return 0
    if found:
        sys.exit("❌ הפריט כבר לא מחכה בתור (פורסם, בוטל או פוספס). פוסט שפורסם - מתן מוחק ידנית בדף בלינקדאין.")
    sys.exit(f"❌ לא נמצא בתור: {args.key}")


def main():
    ap = argparse.ArgumentParser(description="פרסום פוסטים בדף החברה בלינקדאין (טקסט ותמונות)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("schedule")
    s.add_argument("week")
    s.add_argument("--confirm", action="store_true")
    sub.add_parser("status")
    sub.add_parser("check")
    sub.add_parser("run-due")
    c = sub.add_parser("cancel")
    c.add_argument("key")
    args = ap.parse_args()
    env = load_env()
    handlers = {"schedule": cmd_schedule, "status": cmd_status, "check": cmd_check,
                "run-due": cmd_run_due, "cancel": cmd_cancel}
    sys.exit(handlers[args.cmd](args, env))


if __name__ == "__main__":
    main()
