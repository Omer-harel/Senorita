#!/usr/bin/env python3
# השרת של hub.madpesa.co.il - דף הבית וחדר הצוות של מכונת הקמפיינים, מאחורי הכניסה של מערכת מדפסה.
#
# מה הוא עושה:
#   - כמה לקוחות (17/11/2026): /c/<slug>/... מגיש מתוך clients/<תיקיית הלקוח>/ (לפי client.json), ו-/machine/... מתוך
#     machine/hub/ (חדר הצוות, מרכז הבקרה, המנויים). הקישורים היחסיים בדפים (../reports/, ../campaigns/...) עובדים
#     כמו במק. "/" = שער המכונה, /c/<slug>/ = השער של הלקוח (שניהם ציבוריים, בלי נתונים). /hub/... הישן מפנה למדפסה.
#   - כל API מקבל לקוח (?client=<slug>, או לפי הדף ששלח את הבקשה) ומחזיר רק את השורות שלו (עמודת client, schema_clients.sql).
#   - כל בקשה עוברת שער, עם שתי דרכים להיכנס:
#     א. שם משתמש וסיסמה (HUB_USER / HUB_PASSWORD) בדף /login. עובד בכל כתובת, גם בזמנית של DO.
#        אחרי כניסה - עוגייה חתומה (HMAC) ל-30 יום. 5 ניסיונות שגויים ← נעילה של 15 דקות לאותה כתובת IP.
#        החלפת הסיסמה בדשבורד מנתקת את כל הכניסות הקודמות.
#     ב. הכניסה של מערכת מדפסה (רק ב-hub.madpesa.co.il): עוגיית NextAuth (.madpesa.co.il) נשלחת מהשרת
#        ל-app.madpesa.co.il/api/auth/me, ורק מייל שב-HUB_ALLOWED_EMAILS נכנס. כל חשבון Google יכול
#        להיכנס למערכת מדפסה (כלקוח) - לכן בודקים מייל, לא רק שיש session.
#   - POST /api/tasks: משימה או שאלה ממתן ← issue בריפו הפרטי עם התווית "משימה-מהדף". איתן אוסף
#     אותם עם team.py tasks. משימה היא בקשה, לא אישור לשום הוצאה.
#   - חדר הצוות החי (live/): GET /api/live - מצב הסוכנים, אירועים ומשימות מ-Supabase;
#     POST /api/commands - משימה לביצוע ← טבלת commands, וה-runner במק מריץ את הסוכן (בלי פעולות בתשלום).
#     ה-service key נשאר כאן בשרת - הדפדפן לא מדבר עם Supabase בכלל.
#   - לידים (docs/leads.md): POST /api/lead - הנתיב הציבורי היחיד. דפי הנחיתה (go.madpesa.co.il) שולחים אליו
#     כל פנייה (טופס / וואטסאפ / טלפון) עם מקור הקמפיין ← טבלת leads. מוגן ב-Origin מורשה בלבד, 4KB, רשימת שדות
#     סגורה, honeypot והגבלת קצב לפי IP (נשמר רק hash יומי). לא מחזיר שום דבר מהקלט.
#     מאחורי הכניסה: GET /api/leads (רשימה), POST /api/leads/update (מצב/שם/טלפון/הערה/סכום), POST /api/leads/add (ליד ידני).
#   - הסטודיו (docs/organic-studio-plan.md, hub/studio.html): הפוסטים של מתן עצמו לפייסבוק ולאינסטגרם, מהטלפון.
#     GET /api/studio (הלוח: הפוסטים שלו + תמונת המצב של הפוסטים של מאיה מהמק), POST /api/studio/post (שמירה /
#     "לתזמון" / ביטול / מחיקה), GET /api/approvals (מרכז האישורים), POST /api/studio/week ("לתזמון" לחבילת שבוע של מאיה, 08/11/2026), POST /api/studio/upload (תמונה אחת עד 10MB, או סרטון עד 50MB לסטורי/ריל - גוף גולמי
#     ← דלי Storage פרטי), POST /api/studio/image/remove (תמונה או סרטון), GET /api/studio/file?p= (מהדלי, רק אחרי כניסה).
#     מ-06/11/2026 לפוסט יש kind: post (פיד) · story (9:16, בלי כיתוב, קריאה לפעולה צרובה) · reel (וידאו עם כיתוב).
#     השרת לא מדבר עם Meta בכלל: הוא רק שומר את הפוסט ב-studio_posts. ה-runner במק (live/studio.py) לוקח שורה
#     ש"לתזמון" נלחץ עליה ומריץ את הכלי הנעול tools/meta-organic.py. הלחיצה של מתן מאחורי הכניסה היא ה"כן" שלו.
#   - כפתורי הקמפיינים (docs/ads-control.md, מ-18/11/2026, שלב 1): GET /api/ads (המצב ב-Meta שהמק מסנכרן + הלחיצות
#     האחרונות), POST /api/ads/request ("להשהות" / "תאריך סיום" ← טבלת ads_actions). גם כאן השרת לא מדבר עם Meta ואין לו
#     מפתח שלה: ה-runner במק (live/ads.py) מריץ את הכלי הנעול tools/meta-ads-control.py רק לשורות האלה. הפעלה - לא מכאן.
#   - הזמנות אונליין (docs/orders.md, hub_server/orders.py): הקיוסק של לקוח (דף סטטי ב-go.madpesa.co.il) שולח הזמנות
#     ל-/api/order (ציבורי, מוגן כמו /api/lead), ומסך המטבח נפתח בקישור סודי /k/<kitchen_token> - בלי כניסה, כמו /s/<token>.
#     המחיר מחושב בשרת מתוך clients/<לקוח>/order/menu.json. השרת לא רואה פרטי אשראי.
#   - פעולות של איתן (docs/eitan-actions.md, מ-18/11/2026): /api/approvals מחזיר גם את בקשות הפעולה (טבלת actions), ו-
#     POST /api/actions ("לאשר ולבצע" / "לא עכשיו") רושם את האישור - רק בכניסה עם מייל מורשה (לא עם סיסמה), רק לכרטיס
#     במצב ready, ורק בטביעת האצבע שמתן ראה. השרת לא מריץ כלום: ה-runner במק (live/actions.py) מבצע דרך הכלי הנעול.
#
# משתני סביבה (ב-DigitalOcean; מתן מזין בעצמו, לעולם לא בקובץ):
#   HUB_USER            שם המשתמש לכניסה עם סיסמה
#   HUB_PASSWORD        הסיסמה (Encrypt בדשבורד). בלי שניהם - אין כניסה עם סיסמה
#   HUB_ALLOWED_EMAILS  מיילים מורשים לכניסה דרך מערכת מדפסה, מופרדים בפסיק
#   GITHUB_TOKEN        טוקן fine-grained: הריפו הזה בלבד, Issues קריאה וכתיבה (רק לתיבה)
#   GITHUB_REPO         ברירת מחדל MatanNavon2024/Marketing-For-Madpesa
#   SUPABASE_URL, SUPABASE_SERVICE_KEY  חדר הצוות החי (SECRET). בלי שניהם - /api/live מחזיר 503 והדף נשאר סטטי
#   LEAD_ALLOWED_ORIGINS  מי רשאי לשלוח לידים, מופרד בפסיק (לא סודי). ברירת מחדל: go.madpesa.co.il + הכתובת הזמנית של madpesa-go
#   HUB_PUBLIC_URL      ברירת מחדל https://hub.madpesa.co.il
#   MADPESA_APP_URL     ברירת מחדל https://app.madpesa.co.il
#   PORT                ברירת מחדל 8080
# בדיקה מקומית בלבד: HUB_DEV_USER=<מייל> עוקף את בדיקת הכניסה - ורק כשהשרת מאזין ל-127.0.0.1.
#
# ספריית התקן בלבד. לא כותב ללוג עוגיות, טוקנים או גוף בקשות.

import base64
import calendar
import datetime as dt
import hashlib
import hmac
import html
import json
import mimetypes
import os
import re
import secrets
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "live"))
import supa  # noqa: E402

import clients as reg  # noqa: E402  (רישום הלקוחות - clients/<לקוח>/client.json)

import orders  # noqa: E402  (הזמנות אונליין - הקיוסק ומסך המטבח, docs/orders.md)

# מ-17/11/2026 כמה לקוחות: /c/<slug>/... = clients/<תיקייה>/...; /machine/... = machine/hub/... (הדפים המשותפים);
# / = שער המכונה (machine/hub/portal.html). /hub/... הישן מפנה ל-/c/madpesa/hub/... (קישורים שמורים).
DEFAULT_CLIENT = reg.DEFAULT_SLUG
ROOT = reg.by_slug(DEFAULT_CLIENT).dir.resolve()      # מדפסה - הלוגו של דף הכניסה
MACHINE_HUB = (REPO_ROOT / "machine" / "hub").resolve()
SHARED_PAGES = ("team.html", "control.html", "subscriptions.html")   # עברו מ-clients/Madpesa/hub ל-machine/hub
AGENT_IDS = {p.stem for p in (REPO_ROOT / ".claude" / "agents").glob("*.md")}
ALLOWED = {e.strip().lower() for e in os.environ.get("HUB_ALLOWED_EMAILS", "").split(",") if e.strip()}
PUBLIC_URL = os.environ.get("HUB_PUBLIC_URL", "https://hub.madpesa.co.il").rstrip("/")
APP_URL = os.environ.get("MADPESA_APP_URL", "https://app.madpesa.co.il").rstrip("/")
REPO = os.environ.get("GITHUB_REPO", "MatanNavon2024/Marketing-For-Madpesa")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
BIND = os.environ.get("HUB_BIND", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8080"))
DEV_USER = os.environ.get("HUB_DEV_USER", "").strip().lower()
LABEL = "משימה-מהדף"
SESSION_COOKIE = re.compile(r"^(__Secure-)?next-auth\.session-token(\.\d+)?$")
BLOCKED_TOP = {"inbox"}          # התיבה של מתן (iCloud) - לא אונליין, גם אם תגיע לריפו
CACHE_SECONDS = 60
MAX_BODY = 32 * 1024          # משימה של 4000 תווים בעברית ≈ 8KB; פוסט בסטודיו עם שני כיתובים של 2200 תווים ≈ 18KB
TASK_TEXT_MAX = 2000
COMMAND_MAX = 4000
RUNNER_ONLINE_SECONDS = 60

# לידים מדפי הנחיתה (docs/leads.md)
LEAD_ORIGINS = {o.strip().rstrip("/").lower() for o in os.environ.get(
    "LEAD_ALLOWED_ORIGINS", "https://go.madpesa.co.il,https://madpesa-go-8mwnt.ondigitalocean.app").split(",") if o.strip()}
LEAD_MAX_BODY = 4 * 1024
LEAD_KINDS = ("form", "whatsapp", "phone")
LEAD_STATUSES = ("new", "replied", "quote", "won", "lost")
LEAD_FIELDS = {"code": 8, "slug": 60, "campaign": 200, "utm_source": 200, "utm_medium": 200, "utm_content": 200,
               "utm_term": 200, "fbclid": 300, "referrer": 500, "name": 120, "phone": 40, "email": 120, "message": 1000}
LEAD_RATE_MAX, LEAD_RATE_WINDOW = 10, 600          # עד 10 לידים לכתובת IP ב-10 דקות
# סורק אוטומטי (למשל הבדיקה של Meta למודעה חדשה) לוחץ על וואטסאפ וגם על טלפון באותו רגע. בן אדם לא.
# לכן לחיצה מחכה LEAD_BURST_SEC לפני הרישום; הגיעה בזמן הזה לחיצה מסוג אחר מאותה כתובת - שתיהן לא נרשמות,
# והכתובת מושתקת ל-LEAD_BOT_HOLD שניות. טפסים נרשמים מיד, כרגיל.
LEAD_CLICK_KINDS = ("whatsapp", "phone")
LEAD_BURST_SEC, LEAD_BOT_HOLD = 2.0, 600
LEAD_CODE_RE = re.compile(r"[A-Z0-9]{4,8}")
LEAD_SLUG_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,60}")
LEAD_FILTER_RE = re.compile(r"[\w.-]{1,200}")
LEAD_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"      # בלי 0/O ו-1/I/L - קוד שקוראים בקול בטלפון
LEAD_PUBLIC = ("id,code,created_at,kind,slug,campaign,utm_source,utm_medium,utm_content,utm_term,fbclid,referrer,"
               "name,phone,email,message,status,note,deal_value_ils,status_changed_at,updated_at")

# הסטודיו (docs/organic-studio-plan.md). המגבלות זהות לאלה של tools/meta-organic.py - הכלי הנעול בודק שוב במק.
STUDIO_STATUSES = ("draft", "ready", "working", "scheduled", "failed", "cancelled")
STUDIO_PLATFORMS = ("facebook", "instagram")
STUDIO_MAX_IMAGE = 10 * 1024 * 1024
STUDIO_MAX_VIDEO = 50 * 1024 * 1024     # גם תקרת הדלי (Supabase בלי תשלום) וגם תקרת הריל בריפו (tools/meta-organic.py)
STUDIO_MAX_IMAGES = 10
STUDIO_KINDS = ("post", "story", "reel")
STUDIO_CTA_MAX = 40
STUDIO_CAPTION_MAX = 2200
STUDIO_MIN_LEAD_MIN, STUDIO_MAX_AHEAD_DAYS = 60, 30
STUDIO_TIME_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")
STUDIO_PATH_RE = re.compile(r"\d{1,12}/[a-z0-9-]{1,40}\.(jpg|png|webp|heic|mp4|mov)")
STUDIO_FIELDS = ("id,created_at,updated_at,title,caption_facebook,caption_instagram,same_caption,platforms,time,alt_text,"
                 "images,status,ready_at,cancel_requested,check,result,error,kind,video,cta,publish_now")
STUDIO_NEW_COLS = ("kind", "video", "cta", "publish_now")     # live/schema_studio_v2.sql
STUDIO_FIELDS_V1 = STUDIO_FIELDS.replace(",kind,video,cta,publish_now", "")
STUDIO_EDITABLE = ("draft", "failed")
_studio_probe = {"legacy": False, "at": 0.0}

# כפתורי הקמפיינים (docs/ads-control.md). הכלי הנעול במק בודק הכל שוב - כאן רק סינון ראשון.
ADS_ACTIONS = ("pause", "set_end")       # שלב 1. activate - שלב 2, באישור נפרד של מתן
ADS_ID_RE = re.compile(r"\d{6,25}")
ADS_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
ADS_OPEN = ("requested", "working")
ACTION_DECISIONS = ("approve", "decline")
ACTION_LIVE = ("pending", "working", "ready", "approved")             # בדרך - תמיד בדף
ACTION_HASH_RE = re.compile(r"^[0-9a-f]{8,64}$")


def ads_registry(client):
    """הקמפיינים של המכונה אצל הלקוח: meta_campaigns בכל campaign.json. {id: {label, folder, plan}}."""
    out = {}
    for f in sorted((client.dir / "campaigns").glob("*/campaign.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for mc in data.get("meta_campaigns") or []:
            cid = str(mc.get("id") or "")
            if ADS_ID_RE.fullmatch(cid):
                out[cid] = {"id": cid, "label": str(mc.get("label") or cid)[:120], "folder": f.parent.name}
    return out


def studio_fields():
    """העמודות של studio_posts. לפני live/schema_studio_v2.sql (06/11/2026) אין kind/video/cta - בודקים פעם ב-5 דקות
    ועובדים בינתיים כמו קודם (פוסטים בלבד), במקום להפיל את כל הסטודיו."""
    now = time.time()
    if now - _studio_probe["at"] > 300:
        _studio_probe["at"] = now
        try:
            supa.rest("GET", "studio_posts", {"select": ",".join(STUDIO_NEW_COLS), "limit": "1"})
            _studio_probe["legacy"] = False
        except supa.SupaError as e:
            if str(e).startswith("400"):
                _studio_probe["legacy"] = True
    f = STUDIO_FIELDS_V1 if _studio_probe["legacy"] else STUDIO_FIELDS
    return f + ",client" if client_col() else f


def studio_body(body):
    return {k: v for k, v in body.items() if k not in STUDIO_NEW_COLS} if _studio_probe["legacy"] else body


_client_probe = {"ok": False, "at": 0.0}


def client_col():
    """האם live/schema_clients.sql כבר הורץ (עמודת client בטבלאות). בודקים פעם ב-5 דקות. בלי העמודה - הכל של מדפסה."""
    now = time.time()
    if now - _client_probe["at"] > 300 and supa.config():
        _client_probe["at"] = now
        try:
            supa.rest("GET", "leads", {"select": "client", "limit": "1"})
            _client_probe["ok"] = True
        except supa.SupaError as e:
            if str(e).startswith("400"):
                _client_probe["ok"] = False
    return _client_probe["ok"]


def scope(query, client):
    """מסנן לפי הלקוח. מחזיר None כשאי אפשר להפריד (אין עמודה ולקוח שאינו מדפסה) - ואז מחזירים רשימה ריקה."""
    if client_col():
        return dict(query, client=f"eq.{client.slug}")
    return dict(query) if client.slug == DEFAULT_CLIENT else None


def with_client(row, client):
    """שורה חדשה (ליד ידני, פוסט בסטודיו, משימה) - עם הלקוח, אם העמודה קיימת."""
    return dict(row, client=client.slug) if client_col() else row


def board_id(client):
    return "board" if client.slug == DEFAULT_CLIENT else f"board:{client.slug}"


def week_prefix(client):
    """approve:<תיקייה> למדפסה, approve:<slug>:<תיקייה> לשאר (live/studio.py, week_key)."""
    return WEEK_ROW if client.slug == DEFAULT_CLIENT else f"{WEEK_ROW}{client.slug}:"


def week_approvals(client):
    """האישורים של חבילות השבוע של הלקוח: {תיקייה: data}."""
    out = {}
    for r in supa.rest("GET", "studio_sync", {"select": "id,data", "id": f"like.{WEEK_ROW}*"}):
        key = r["id"][len(WEEK_ROW):]
        head, sep, tail = key.partition(":")
        other = reg.by_slug(head) if sep else None
        if other is not None and other.slug != DEFAULT_CLIENT:
            if other.slug == client.slug:
                out[tail] = r.get("data") or {}
        elif client.slug == DEFAULT_CLIENT:
            out[key] = r.get("data") or {}
    return out


_landing_map = {"at": 0.0, "map": {}}


def landing_client(slug):
    """ליד מדף נחיתה: הלקוח לפי landing_slug ב-clients/*/campaigns/*/campaign.json. דף לא מוכר - מדפסה."""
    if time.time() - _landing_map["at"] > 300:
        m = {}
        for c in reg.all_clients():
            for f in c.dir.glob("campaigns/*/campaign.json"):
                try:
                    ls = json.loads(f.read_text(encoding="utf-8")).get("landing_slug")
                except (OSError, ValueError):
                    continue
                if ls:
                    m.setdefault(ls, c.slug)
        _landing_map.update(at=time.time(), map=m)
    return reg.by_slug(_landing_map["map"].get(slug) or DEFAULT_CLIENT)
try:
    from zoneinfo import ZoneInfo
    TZ_IL = ZoneInfo("Asia/Jerusalem")
except Exception:   # בלי מסד אזורי זמן - חורף ישראל (+2); הכלי הנעול במק בודק שוב עם השעון הנכון
    TZ_IL = dt.timezone(dt.timedelta(hours=2))

LOGIN_USER = os.environ.get("HUB_USER", "").strip()
LOGIN_PASS = os.environ.get("HUB_PASSWORD", "")
HUB_COOKIE = "hub_session"
HUB_DAYS = 30
MAX_FAILS, LOCK_SECONDS = 5, 15 * 60

if DEV_USER and BIND != "127.0.0.1":
    sys.exit("HUB_DEV_USER מותר רק עם HUB_BIND=127.0.0.1 (בדיקה מקומית)")

_cache = {}
_cache_lock = threading.Lock()
_fails = {}          # ip -> [ניסיונות, זמן תחילת הנעילה]
_fails_lock = threading.Lock()
_live = {"at": 0.0, "data": None}
_live_lock = threading.Lock()
_lead_hits = {}      # ip_hash -> [זמני שליחה בחלון האחרון]
_lead_lock = threading.Lock()
_lead_clicks = {}    # ip_hash -> {"clicks": [(זמן, סוג, קוד)] שעוד מחכות לרישום, "bot_until": עד מתי הכתובת חסומה}


def github_issue(kind, to, text, email):
    """issue בתיבה של איתן (team.py tasks אוסף). מחזיר (True, מספר) או (False, שגיאה בעברית)."""
    task = {"kind": kind, "to": to, "text": text, "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "from": email}
    title = ("שאלה" if kind == "question" else "משימה") + ": " + re.sub(r"\s+", " ", text)[:70]
    body = ("נשלח מחדר הצוות (hub.madpesa.co.il). איתן אוסף עם `team.py tasks`. זו בקשה - לא אישור לשום הוצאה.\n\n"
            "```json\n" + json.dumps(task, ensure_ascii=False, indent=2) + "\n```\n")
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/issues", method="POST",
                                 data=json.dumps({"title": title, "body": body, "labels": [LABEL]}).encode("utf-8"),
                                 headers={"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json",
                                          "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "madpesa-hub",
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return True, json.loads(r.read().decode("utf-8")).get("number")
    except urllib.error.HTTPError as e:
        sys.stderr.write(f"github issue create failed: {e.code}\n")
        return False, f"GitHub החזיר {e.code}"
    except (urllib.error.URLError, OSError, ValueError):
        return False, "אין חיבור ל-GitHub"


def ask_prompt(ask, decision, note, answers):
    """התשובה של מתן, כמשימה לסוכן. כל ההקשר בפנים - כי הבקשה אולי נוצרה בסשן אחר."""
    src = f" (קובץ: {ask['source']})" if ask.get("source") else ""
    head = f"תשובה ממתן על הבקשה שלך \"{ask['title']}\"{src}."
    note = f"\nהערה של מתן: {note}" if note else ""
    if ask["kind"] == "approve":
        verdict = "מתן אישר." if decision == "approve" else "מתן לא אישר - לא לבצע."
        return f"{head}\n{verdict}{note}\nלהמשיך לפי זה. מהממשק - בלי שום פעולה בתשלום או בפרסום."
    if ask["kind"] == "reply":
        return f"{head}\n{note.strip() or '(בלי טקסט)'}\nלהמשיך לפי זה. מהממשק - בלי שום פעולה בתשלום או בפרסום."
    lines, left = [], []
    for it in ask.get("items") or []:
        a = answers.get(it["id"]) or {}
        val = " - ".join(x for x in (a.get("choice"), a.get("text")) if x)
        if val:
            lines.append(f"{it['id']}. {it['title']}: {val}")
        else:
            left.append(it["id"])
    rest = f"\nסעיפים שעוד לא נענו ({', '.join(left)}) - נשארים פתוחים, לא להחליט עליהם לבד." if left else ""
    return (f"{head}\n" + "\n".join(lines) + note + rest +
            "\nלעדכן את הקובץ לפי התשובות ולהמשיך. מהממשק - בלי שום פעולה בתשלום או בפרסום.")


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# ---------- לידים ----------

def lead_origin_ok(origin):
    """רק דפי הנחיתה שלנו. בבדיקה מקומית (HUB_DEV_USER) גם localhost."""
    o = (origin or "").strip().rstrip("/").lower()
    if not o:
        return False
    if o in LEAD_ORIGINS:
        return True
    if DEV_USER:
        return urllib.parse.urlsplit(o).hostname in ("127.0.0.1", "localhost")
    return False


def lead_ip_hash(ip):
    """hash יומי של ה-IP, עם מלח שנגזר ממפתח ה-service ולא יוצא מהשרת. ה-IP עצמו לא נשמר."""
    cfg = supa.config()
    salt = hashlib.sha256(("madpesa-lead|" + (cfg[1] if cfg else "")).encode("utf-8")).hexdigest()
    day = time.strftime("%Y-%m-%d", time.gmtime())
    return hashlib.sha256(f"{day}|{ip}|{salt}".encode("utf-8")).hexdigest()[:32]


def lead_rate_ok(h):
    now = time.time()
    with _lead_lock:
        if len(_lead_hits) > 2000:
            for k in [k for k, v in _lead_hits.items() if not v or v[-1] < now - LEAD_RATE_WINDOW]:
                _lead_hits.pop(k, None)
        hits = [t for t in _lead_hits.get(h, []) if t > now - LEAD_RATE_WINDOW]
        ok = len(hits) < LEAD_RATE_MAX
        if ok:
            hits.append(now)
        _lead_hits[h] = hits
        return ok


def clean_lead(d):
    """רק השדות המוכרים, קצוצים. מחזיר None כשהקלט לא תקין או שה-honeypot מלא (בוט) - ואז שותקים."""
    if not isinstance(d, dict) or str(d.get("website") or "").strip():
        return None
    kind = str(d.get("kind") or "")
    if kind not in LEAD_KINDS:
        return None
    row = {}
    for k, n in LEAD_FIELDS.items():
        v = d.get(k)
        if v is None or isinstance(v, (dict, list)):
            continue
        v = str(v).strip()[:n]
        if v:
            row[k] = v
    code = (row.get("code") or "").upper()
    if not LEAD_CODE_RE.fullmatch(code) or not LEAD_SLUG_RE.fullmatch(row.get("slug") or ""):
        return None
    row.update(kind=kind, code=code)
    return row


def insert_lead(row, prefer="return=minimal"):
    """הכנסה ל-leads. הקוד ייחודי - בהתנגשות (1 ל-28 מיליון) ניסיון שני עם ספרה נוספת."""
    try:
        return supa.rest("POST", "leads", None, row, prefer)
    except supa.SupaError as e:
        if not str(e).startswith("409"):
            raise
        sys.stderr.write("lead code collision\n")
        return supa.rest("POST", "leads", None, dict(row, code=(row["code"] + "2")[:8]), prefer)


def store_lead(row):
    insert_lead(row)
    with _live_lock:
        _live["data"] = None


def lead_click(h, row):
    """לחיצה (וואטסאפ/טלפון): נרשמת אחרי LEAD_BURST_SEC, אלא אם בינתיים התברר שזה סורק. מחזיר False כשנזרקה."""
    now = time.time()
    with _lead_lock:
        if len(_lead_clicks) > 2000:
            for k in [k for k, v in _lead_clicks.items() if not v["clicks"] and v["bot_until"] < now]:
                _lead_clicks.pop(k, None)
        p = _lead_clicks.setdefault(h, {"clicks": [], "bot_until": 0.0})
        if p["bot_until"] > now:
            return False
        if any(k != row["kind"] for t, k, _ in p["clicks"] if t > now - LEAD_BURST_SEC):
            p["clicks"] = []                       # הלחיצות שחיכו לא יירשמו
            p["bot_until"] = now + LEAD_BOT_HOLD
            sys.stderr.write("lead burst dropped (scanner)\n")
            return False
        p["clicks"].append((now, row["kind"], row["code"]))
    t = threading.Timer(LEAD_BURST_SEC, lead_click_flush, (h, row))
    t.daemon = True
    t.start()
    return True


def lead_click_flush(h, row):
    with _lead_lock:
        p = _lead_clicks.get(h)
        mine = [c for c in (p["clicks"] if p else []) if c[2] == row["code"]]
        if not mine:                               # נזרקה כחלק מפרץ של סורק
            return
        p["clicks"].remove(mine[0])
        if not p["clicks"] and p["bot_until"] < time.time():
            _lead_clicks.pop(h, None)
    try:
        store_lead(row)
    except supa.SupaError:
        sys.stderr.write("lead insert failed\n")


def new_lead_code():
    return "".join(secrets.choice(LEAD_ALPHABET) for _ in range(5))


def lead_public(row):
    return {k: v for k, v in row.items() if k not in ("ip_hash", "user_agent")}


# ---------- הסטודיו ----------

def il_now():
    return dt.datetime.now(TZ_IL).replace(tzinfo=None)


def image_kind(b):
    """סוג התמונה לפי הבייטים הראשונים - לא סומכים על Content-Type מהדפדפן."""
    if b[:3] == b"\xff\xd8\xff":
        return "jpg"
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "webp"
    if b[4:8] == b"ftyp" and b[8:12] in (b"heic", b"heix", b"mif1", b"heif", b"msf1", b"hevc"):
        return "heic"
    return None


def video_kind(b):
    """mp4 / mov לפי קופסת ftyp (אייפון שולח mov עם מותג qt, אנדרואיד mp4). HEIC נבדק קודם ב-image_kind."""
    if b[4:8] != b"ftyp":
        return None
    brand = b[8:12]
    if brand == b"qt  ":
        return "mov"
    if brand in (b"isom", b"iso2", b"iso4", b"iso5", b"iso6", b"mp41", b"mp42", b"avc1", b"M4V ", b"MSNV", b"dash", b"hvc1", b"hev1"):
        return "mp4"
    return None


def studio_clean(d):
    """השדות שמתן עורך בדף, קצוצים ומאומתים. מחזיר (שדות, שגיאה בעברית)."""
    out = {}
    if "title" in d:
        out["title"] = str(d.get("title") or "").strip()[:120] or None
    for k in ("caption_facebook", "caption_instagram", "alt_text"):
        if k in d:
            v = str(d.get(k) or "").strip()
            if len(v) > (STUDIO_CAPTION_MAX if k != "alt_text" else 300):
                return None, f"{'הכיתוב' if k != 'alt_text' else 'הטקסט החלופי'} ארוך מדי"
            out[k] = v or None
    if "same_caption" in d:
        out["same_caption"] = d.get("same_caption") is not False
    if "kind" in d:
        k = str(d.get("kind") or "post")
        if k not in STUDIO_KINDS:
            return None, "סוג לא מוכר (פוסט, סטורי או ריל)"
        out["kind"] = k
    if "cta" in d:
        c = str(d.get("cta") or "").strip()
        if len(c) > STUDIO_CTA_MAX:
            return None, "הקריאה לפעולה ארוכה מדי"
        out["cta"] = c or None
    if "platforms" in d:
        p = d.get("platforms")
        if not isinstance(p, list) or any(x not in STUDIO_PLATFORMS for x in p):
            return None, "רשתות לא מוכרות"
        out["platforms"] = [x for x in STUDIO_PLATFORMS if x in p]
    if "publish_now" in d:
        out["publish_now"] = bool(d.get("publish_now"))     # "עכשיו" (06/11/2026): המק מפרסם מיד, בלי שעה
    if "time" in d:
        t = str(d.get("time") or "").strip()[:16] or None
        if t and not STUDIO_TIME_RE.fullmatch(t):
            return None, "תאריך ושעה לא תקינים"
        if t:
            try:
                dt.datetime.strptime(t, "%Y-%m-%dT%H:%M")
            except ValueError:
                return None, "תאריך ושעה לא תקינים"
        out["time"] = t
    return out, None


def studio_ready_errors(row):
    """מה חסר כדי שהפוסט ייצא לדרך - אותן בדיקות שהכלי הנעול יעשה שוב במק (בלי Meta)."""
    errs = []
    plats = row.get("platforms") or []
    if not plats:
        errs.append("לא נבחרה רשת")
    kind = row.get("kind") or "post"
    imgs, vid = row.get("images") or [], row.get("video")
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
        if vid and vid.get("error"):
            errs.append(vid["error"])
    else:   # reel
        if not vid:
            errs.append("לריל צריך סרטון")
        elif vid.get("error"):
            errs.append(vid["error"])
        if imgs:
            errs.append("ריל: בלי תמונות - הכריכה נלקחת מהסרטון")
    fb, ig = (row.get("caption_facebook") or "").strip(), (row.get("caption_instagram") or "").strip()
    if kind != "story":     # לסטורי אין כיתוב ב-API של Meta
        if "facebook" in plats and not fb:
            errs.append("חסר כיתוב לפייסבוק")
        if "instagram" in plats and not (fb if row.get("same_caption", True) else ig):
            errs.append("חסר כיתוב לאינסטגרם")
    t = row.get("time")
    if row.get("publish_now"):
        pass    # "עכשיו": הזמן לא נבדק - המק מפרסם מיד אחרי הלחיצה (time: "now" בכלי הנעול)
    elif not t:
        errs.append("חסרים תאריך ושעה")
    else:
        when = dt.datetime.strptime(t, "%Y-%m-%dT%H:%M")
        now = il_now()
        if when < now + dt.timedelta(minutes=STUDIO_MIN_LEAD_MIN):
            errs.append("השעה צריכה להיות לפחות שעה קדימה (שעון ישראל)")
        if when > now + dt.timedelta(days=STUDIO_MAX_AHEAD_DAYS):
            errs.append(f"עד {STUDIO_MAX_AHEAD_DAYS} יום קדימה")
    return errs


def studio_get(pid, cfg=None):
    rows = supa.rest("GET", "studio_posts", {"select": studio_fields(), "id": f"eq.{pid}"}, cfg=cfg)
    return rows[0] if rows else None


def studio_delete_files(row):
    """מוחק מהדלי את כל התמונות והסרטון של הפוסט (מקור ומעובד). כשל לא עוצר - הדלי קטן והניקוי אפשרי ידנית."""
    files = [(im.get("path"), im.get("processed")) for im in row.get("images") or []]
    vid = row.get("video") or {}
    files.append((vid.get("path"), vid.get("processed"), vid.get("cover")))
    for group in files:
        for p in group:
            if p and STUDIO_PATH_RE.fullmatch(p):
                try:
                    supa.storage("DELETE", f"studio/{p}")
                except supa.SupaError:
                    pass


def live_snapshot():
    """מצב חדר הצוות החי מ-Supabase. cache של שנייה - כמה טאבים פתוחים לא מכפילים קריאות."""
    with _live_lock:
        if _live["data"] is not None and time.time() - _live["at"] < 1:
            return _live["data"]
    agents = supa.rest("GET", "agents", {"select": "*"})
    # בלי כל כלי וכלי (PreToolUse) - רק מה שמעניין את מתן: משימות, סיומים, בקשות אישור והודעות ה-runner
    events = supa.rest("GET", "agent_events", {"select": "agent_name,event,tool_name,message,created_at",
                                               "or": "(event.in.(Runner,SubagentStop,Notification,UserPromptSubmit),"
                                                     "and(event.eq.PreToolUse,tool_name.eq.Agent))",
                                               "order": "created_at.desc", "limit": "40"})
    commands = supa.rest("GET", "commands", {"select": "id,agent_name,prompt,status,result,created_at,finished_at",
                                             "order": "id.desc", "limit": "10"})
    try:
        asks = supa.rest("GET", "asks", {"select": "*", "or": "(status.eq.open,answered_at.gt."
                                         + time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 86400)) + ")",
                                         "order": "created_at.desc", "limit": "20"})
    except supa.SupaError:
        asks = []          # הטבלה עוד לא נוצרה - שאר הדף ממשיך לעבוד
    try:
        leads_new = len(supa.rest("GET", "leads", {"select": "id", "status": "eq.new", "limit": "500"}))
    except supa.SupaError:
        leads_new = None   # טבלת הלידים עוד לא נוצרה - התג לא מוצג
    runner = next((a for a in agents if a["name"] == "runner"), None)
    online = False
    if runner and runner.get("status") != "offline":
        try:
            t = calendar.timegm(time.strptime(runner["updated_at"][:19], "%Y-%m-%dT%H:%M:%S"))   # Supabase מחזיר UTC
            online = time.time() - t < RUNNER_ONLINE_SECONDS
        except (ValueError, TypeError):
            pass
    for c in commands:
        c["result"] = (c.get("result") or "")[:1500]
    data = {"agents": [a for a in agents if a["name"] != "runner"], "events": events, "commands": commands, "asks": asks,
            "leads_new": leads_new,
            "runner": {"online": online, "updated_at": runner and runner.get("updated_at"),
                       "busy": runner and runner.get("current_task")},
            "now": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    with _live_lock:
        _live.update(at=time.time(), data=data)
    return data


# ---------- כניסה עם סיסמה ----------

def _key():
    # המפתח נגזר מהסיסמה: החלפת הסיסמה מבטלת את כל העוגיות הישנות.
    return hashlib.sha256(b"madpesa-hub-session|" + LOGIN_PASS.encode("utf-8")).digest()


def make_session(user):
    exp = int(time.time()) + HUB_DAYS * 86400
    payload = f"{user}|{exp}"
    sig = hmac.new(_key(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{payload}|{sig}".encode("utf-8")).decode("ascii")


def read_session(cookie_header):
    if not (LOGIN_USER and LOGIN_PASS):
        return None
    for part in (cookie_header or "").split(";"):
        name, _, value = part.strip().partition("=")
        if name != HUB_COOKIE or not value:
            continue
        try:
            user, exp, sig = base64.urlsafe_b64decode(value.encode("ascii")).decode("utf-8").rsplit("|", 2)
        except (ValueError, UnicodeDecodeError):
            return None
        good = hmac.new(_key(), f"{user}|{exp}".encode("utf-8"), hashlib.sha256).hexdigest()
        if hmac.compare_digest(sig, good) and exp.isdigit() and int(exp) > time.time() and user == LOGIN_USER:
            return user
    return None


def locked(ip):
    with _fails_lock:
        n, since = _fails.get(ip, (0, 0))
        if n >= MAX_FAILS and time.time() - since < LOCK_SECONDS:
            return True
        if n >= MAX_FAILS:
            _fails.pop(ip, None)
        return False


def note_fail(ip):
    with _fails_lock:
        n, since = _fails.get(ip, (0, 0))
        _fails[ip] = (n + 1, time.time())
        if len(_fails) > 2000:
            _fails.clear()


def password_ok(user, password):
    if not (LOGIN_USER and LOGIN_PASS):
        return False
    u = hmac.compare_digest(user.strip().encode("utf-8"), LOGIN_USER.encode("utf-8"))
    p = hmac.compare_digest(password.encode("utf-8"), LOGIN_PASS.encode("utf-8"))
    return u and p


# ---------- כניסה דרך מערכת מדפסה ----------

def session_cookies(header):
    """רק עוגיות ה-session של NextAuth (כולל חלקים .0/.1). שאר העוגיות לא נשלחות הלאה."""
    out = []
    for part in (header or "").split(";"):
        name, _, value = part.strip().partition("=")
        if SESSION_COOKIE.match(name) and value:
            out.append(f"{name}={value}")
    return "; ".join(sorted(out))


def check_user(cookie_header, email_only=False):
    """('ok', מי) / ('signin', None) / ('denied', מייל) / ('error', None).
    email_only - רק הכניסה דרך מערכת מדפסה, גם כשיש בדפדפן גם עוגיית סיסמה (לאישור פעולות - approver_ok)."""
    if DEV_USER:
        return ("ok", DEV_USER) if DEV_USER in ALLOWED else ("denied", DEV_USER)
    user = None if email_only else read_session(cookie_header)
    if user:
        return ("ok", f"סיסמה:{user}")
    cookies = session_cookies(cookie_header)
    if not cookies:
        return ("signin", None)
    key = hashlib.sha256(cookies.encode()).hexdigest()
    now = time.time()
    with _cache_lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < CACHE_SECONDS:
            return hit[1]
    req = urllib.request.Request(f"{APP_URL}/api/auth/me", headers={"Cookie": cookies, "Accept": "application/json",
                                                                   "User-Agent": "madpesa-hub"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        result = ("signin", None) if e.code in (401, 403) else ("error", None)
        if result[0] == "signin":
            with _cache_lock:
                _cache[key] = (now, result)
        return result
    except (urllib.error.URLError, OSError, ValueError):
        return ("error", None)
    user = data.get("user") if isinstance(data.get("user"), dict) else data
    # מערכת מדפסה עוטפת את התשובה: {"success": true, "data": {email, isActive, ...}} (ApiResponse). בלי זה המייל
    # תמיד ריק, וכל כניסת Google נראתה כ"לא מחובר" (נמצא 19/11/2026).
    if isinstance(user.get("data"), dict):
        user = user["data"]
        if isinstance(user.get("user"), dict):
            user = user["user"]
    email = str(user.get("email") or "").strip().lower()
    if not email:
        result = ("signin", None)
    elif email in ALLOWED and user.get("isActive", user.get("is_active", True)) is not False:
        result = ("ok", email)
    else:
        result = ("denied", email)
    with _cache_lock:
        if len(_cache) > 500:
            _cache.clear()
        _cache[key] = (now, result)
    return result


def approver_ok(user):
    """מי רשאי לאשר פעולות (מתן 18/11/2026): רק מייל מורשה שנכנס דרך מערכת מדפסה. כניסה עם שם משתמש וסיסמה
    ("סיסמה:<שם>") רואה את הכרטיסים אבל לא מאשרת."""
    u = str(user or "").strip().lower()
    return bool(u) and not u.startswith("סיסמה:") and u in ALLOWED


# ---------- עמודים קטנים ----------

PAGE = """<!DOCTYPE html><html lang="he" dir="rtl"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0"><meta name="robots" content="noindex, nofollow">
<title>{title} - מכונת הקמפיינים</title>
<style>html{{color-scheme:dark}}body{{font-family:Heebo,-apple-system,"Segoe UI",Arial,sans-serif;color:#EEF4F5;background:#0B1418;margin:0;
background-image:radial-gradient(60% 50% at 85% 0%,rgba(46,196,201,.18),transparent 62%),radial-gradient(50% 45% at 8% 100%,rgba(255,159,28,.14),transparent 62%);
display:grid;place-items:center;min-height:100vh;padding:24px;box-sizing:border-box}}main{{background:rgba(17,30,35,.85);border:1px solid rgba(255,255,255,.12);border-radius:20px;
padding:32px;max-width:440px;box-shadow:inset 0 1px 0 rgba(255,255,255,.08),0 14px 40px rgba(0,0,0,.35)}}h1{{font-size:24px;margin:0 0 8px}}p{{line-height:1.6;color:#C9D1D6}}
a{{color:#2EC4C9;font-weight:700}}b{{color:#EEF4F5}}</style></head><body><main><h1>{title}</h1>{body}</main></body></html>"""


def page(title, body):
    return PAGE.format(title=html.escape(title), body=body).encode("utf-8")


# ---------- דף הכניסה: סקיצה ג׳ "הצוות מחכה" (מתן בחר 03/11/2026, hub/sketches/login-c.html) ----------
# הלוגו מוטבע (17KB) והדמויות מ-team_art.py - הדף לא טוען שום קובץ לפני הכניסה, כך שלא נחשף כלום מהתיקייה.

def _build_login_page():
    repo = Path(__file__).resolve().parent.parent
    try:
        logo = "data:image/png;base64," + base64.b64encode((ROOT / "assets" / "logo.png").read_bytes()).decode("ascii")
        logo_html = f'<img class="logo" src="{logo}" alt="מדפסה - סדנת דפוס" width="1461" height="430">'
    except OSError:
        logo_html = '<p class="logo-text">מדפסה</p>'
    team = sprite = ""
    try:
        sys.path.insert(0, str(repo / ".claude" / "skills" / "campaign-hub"))
        import team_art
        agents = ["manager", "social", "copywriter", "creative", "video", "landing-builder", "campaigner", "analyst"]
        sprite = team_art.sprite(agents)
        team = '<div class="team" aria-hidden="true">' + "".join(f'<svg><use href="#av-{a}"/></svg>' for a in agents) + "</div>"
    except Exception:   # בלי הדמויות הדף עדיין עובד
        pass
    # כהה כמו דף השער (הכרעת מתן 05/11/2026), ומ-06/11 באותה שפה כמו כל ההאב (hub_theme.py): טורקיז #2EC4C9, כתום #FF9F1C,
    # רקע #0B1418, כרטיס זכוכית. בלי תמונה - הדף לא טוען קבצים לפני הכניסה.
    css = """*{box-sizing:border-box;margin:0;padding:0}html{color-scheme:dark}
body{font-family:"Heebo",-apple-system,"Segoe UI",Arial,sans-serif;font-size:16px;line-height:1.55;color:#EEF4F5;background:#0B1418;
background-image:radial-gradient(60% 50% at 85% 0%,rgba(46,196,201,.2),transparent 62%),radial-gradient(50% 45% at 8% 100%,rgba(255,159,28,.16),transparent 62%);
-webkit-font-smoothing:antialiased;min-height:100dvh;display:grid;place-items:center;padding:28px 16px}
main{inline-size:100%;max-inline-size:420px}
.logo{display:block;inline-size:44%;block-size:auto;margin:0 auto 26px}.logo-text{text-align:center;font-weight:900;font-size:28px;color:#2EC4C9;margin-bottom:26px}
.team{display:flex;justify-content:center;margin-block-end:-23px;position:relative;z-index:1}
.team svg{inline-size:46px;block-size:46px;border-radius:50%;background:rgba(255,255,255,.92);box-shadow:0 0 0 3px #0B1418;margin-inline-start:-9px;flex:none}
.team svg:first-child{margin-inline-start:0}
.card{background:rgba(17,30,35,.85);border:1px solid rgba(46,196,201,.4);border-radius:24px;padding:44px 24px 26px;box-shadow:inset 0 1px 0 rgba(255,255,255,.08),0 24px 60px rgba(0,0,0,.45);-webkit-backdrop-filter:blur(18px);backdrop-filter:blur(18px)}
h1{font-size:24px;font-weight:900;text-align:center;letter-spacing:-.01em}
.sub{text-align:center;color:#C9D1D6;font-size:15px;margin-block-start:4px}
label{display:block;font-size:15px;font-weight:700;margin:16px 0 6px}
input{inline-size:100%;min-block-size:48px;padding:0 14px;font:inherit;font-size:17px;border-radius:12px;background:rgba(11,20,24,.7);border:1.5px solid rgba(255,255,255,.2);color:#EEF4F5}
input:focus{outline:none;border-color:#2EC4C9;box-shadow:0 0 0 3px rgba(46,196,201,.25)}
.go{margin-block-start:20px;inline-size:100%;min-block-size:52px;border:0;border-radius:999px;font:inherit;font-size:17px;font-weight:800;
cursor:pointer;background:#FF9F1C;color:#1B1206;box-shadow:0 10px 36px rgba(255,159,28,.3);transition:box-shadow .15s}.go:hover{box-shadow:0 10px 40px rgba(255,159,28,.5)}
.or{display:flex;align-items:center;gap:12px;margin:22px 0 14px;font-size:14px;color:#8B959C}
.or::before,.or::after{content:"";flex:1;border-block-start:1px solid rgba(255,255,255,.14)}
.google{display:flex;align-items:center;justify-content:center;gap:10px;min-block-size:50px;border-radius:12px;font-weight:700;
text-decoration:none;font-size:15px;border:1.5px solid rgba(46,196,201,.45);color:#EEF4F5;background:rgba(11,20,24,.5);transition:box-shadow .15s}.google:hover{box-shadow:0 0 18px rgba(46,196,201,.35)}
.google svg{inline-size:20px;block-size:20px}
.err{margin-block-start:18px;padding:10px 14px;border-radius:12px;background:rgba(255,159,28,.12);color:#FFC170;font-weight:700;font-size:15px;border:1px solid rgba(255,159,28,.45)}
.note{margin-block-start:18px;color:#C9D1D6;font-size:15px}
.foot{text-align:center;color:#8B959C;font-size:13px;margin-block-start:16px}.foot a{color:#C9D1D6}
:focus-visible{outline:3px solid #FF9F1C;outline-offset:2px}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}"""
    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow"><title>כניסה - סטודיו השיווק של מדפסה</title>
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700;800;900&display=swap" rel="stylesheet">
<style>{css}</style></head><body>{sprite}
<main>{logo_html}{team}<div class="card"><h1>הצוות מחכה לך</h1><p class="sub">כניסה לסטודיו השיווק של מדפסה</p>
__FORM__</div><p class="foot">למורשים בלבד · <a href="/">לדף השער</a></p></main></body></html>"""


GOOGLE_G = ('<svg viewBox="0 0 48 48" aria-hidden="true"><path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z"/>'
            '<path fill="#FF3D00" d="m6.3 14.7 6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/>'
            '<path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z"/>'
            '<path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z"/></svg>')
LOGIN_PAGE = _build_login_page()


# ---------- השרת ----------

# "לתזמון" לחבילות השבוע של מאיה (מתן 08/11/2026): שורה approve:<תיקייה> ב-studio_sync. המק (live/studio.py) מבצע.
WEEK_ROW = "approve:"
WEEK_RE = re.compile(r"^(organic/\d{4}-\d{2}-\d{2}[\w-]*|campaigns/[\w-]+/organic)$")

orders.setup(origin_ok=lead_origin_ok, ip_hash=lead_ip_hash, dev=DEV_USER, tz=TZ_IL, reg=reg)
KITCHEN_PAGE = Path(__file__).resolve().parent / "kitchen.html"


class Hub(BaseHTTPRequestHandler):
    server_version = "madpesa-hub"
    sys_version = ""

    def log_message(self, fmt, *args):
        # רק שיטה, נתיב בלי פרמטרים וסטטוס. בלי עוגיות ובלי גוף.
        path = urllib.parse.urlsplit(self.path).path
        sys.stderr.write(f"{self.log_date_time_string()} {self.command} {path} {args[1] if len(args) > 1 else ''}\n")

    def send(self, code, body=b"", ctype="text/html; charset=utf-8", headers=None, cache="private, no-store"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Robots-Tag", "noindex, nofollow")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def redirect(self, location):
        self.send(302, b"", headers={"Location": location})

    def host(self):
        return (self.headers.get("Host") or "").split(":")[0].lower()

    def on_madpesa_domain(self):
        return self.host().endswith(".madpesa.co.il")

    def client_ip(self):
        return (self.headers.get("do-connecting-ip") or (self.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
                or self.client_address[0])

    def is_https(self):
        return self.headers.get("X-Forwarded-Proto", "").lower() == "https" or self.host() not in ("127.0.0.1", "localhost")

    def login_page(self, nxt, error="", code=200, user=""):
        google = ""
        if self.on_madpesa_domain():
            back = urllib.parse.quote(PUBLIC_URL + nxt, safe="")
            google = (f'<p class="or"><span>או</span></p><a class="google" href="{APP_URL}/auth/signin?callbackUrl={back}">'
                      f'{GOOGLE_G}כניסה עם Google של מערכת מדפסה</a>')
        if not (LOGIN_USER and LOGIN_PASS):
            form = ('<p class="note">הכניסה עם סיסמה עוד לא הוגדרה. צריך להזין <b dir="ltr">HUB_USER</b> ו-'
                    '<b dir="ltr">HUB_PASSWORD</b> בדשבורד של DigitalOcean.</p>')
        else:
            err = f'<p class="err" role="alert">{html.escape(error)}</p>' if error else ""
            form = (f'{err}<form method="post" action="/login"><input type="hidden" name="next" value="{html.escape(nxt)}">'
                    f'<label for="u">שם משתמש</label><input id="u" name="user" value="{html.escape(user[:80])}" autocomplete="username" autocapitalize="none" '
                    f'spellcheck="false" required dir="ltr"{" autofocus" if not error else ""}>'
                    f'<label for="p">סיסמה</label><input id="p" name="password" type="password" autocomplete="current-password" '
                    f'required dir="ltr"{" autofocus" if error else ""}>'
                    f'<button type="submit" class="go">כניסה</button></form>')
        self.send(code, LOGIN_PAGE.replace("__FORM__", form + google).encode("utf-8"))

    def safe_next(self, nxt):
        nxt = nxt or "/"
        return nxt if nxt.startswith("/") and not nxt.startswith("//") and "\\" not in nxt else "/"

    def gate(self):
        """מחזיר מי נכנס אם מותר; אחרת כבר ענה ומחזיר None."""
        status, email = check_user(self.headers.get("Cookie"))
        if status == "ok":
            return email
        if status == "signin":
            self.redirect("/login?next=" + urllib.parse.quote(self.path, safe=""))
        elif status == "denied":
            self.send(403, page("אין גישה",
                                f"<p>החשבון <b dir=\"ltr\">{html.escape(email or '')}</b> לא מורשה לראות את הדפים האלה.</p>"
                                f"<p><a href=\"/login\">כניסה עם שם משתמש וסיסמה</a></p>"
                                f"<p><a href=\"{APP_URL}/api/auth/logout\">יציאה מהחשבון במערכת מדפסה</a></p>"))
        else:
            self.send(502, page("לא הצלחתי לבדוק כניסה",
                                "<p>מערכת מדפסה לא ענתה. נסו שוב בעוד דקה.</p>"))
        return None

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        if path == "/healthz":
            return self.send(200, b"ok", "text/plain; charset=utf-8")
        if path in ("", "/"):
            # שער המכונה (machine/hub/portal.html) - ציבורי: מעטפת בלי נתונים, הכרטיסים נעולים עד הכניסה.
            return self.serve_file("/machine/portal.html")
        if path == "/hub" or path.startswith("/hub/"):
            # הכתובות הישנות (לפני 17/11/2026): הדפים המשותפים ← /machine/, כל השאר ← מדפסה
            rest = path[len("/hub/"):] if path.startswith("/hub/") else ""
            if rest == "portal.html":
                return self.redirect("/")
            target = f"/machine/{rest}" if rest in SHARED_PAGES else f"/c/{DEFAULT_CLIENT}/hub/{rest}"
            query = urllib.parse.urlsplit(self.path).query
            return self.redirect(urllib.parse.quote(target) + (f"?{query}" if query else ""))
        m = re.fullmatch(r"/c/([a-z0-9-]+)/?", path)
        if m:
            # השער של לקוח (clients/<לקוח>/hub/portal.html) - ציבורי כמו שער המכונה
            if reg.by_slug(m.group(1)) is None:
                return self.serve_file("/__missing__")
            if not path.endswith("/"):
                return self.redirect(path + "/")
            return self.serve_file(f"/c/{m.group(1)}/hub/portal.html")
        m = re.fullmatch(r"/s/([A-Za-z0-9_-]{20,64})/?", path)
        if m:
            # הדף של לקוח עם קישור סודי (share_page.py) - בלי כניסה, רק clients/<לקוח>/hub/share.html
            return self.serve_share(m.group(1))
        m = re.fullmatch(r"/k/([A-Za-z0-9_-]{20,64})/?", path)
        if m:
            # מסך המטבח של לקוח עם קישור סודי (orders.kitchen_token ב-client.json) - בלי כניסה. הנתונים רק דרך /api/kitchen.
            if orders.kitchen_client(m.group(1)) is None or not KITCHEN_PAGE.is_file():
                return self.send(404, page("לא נמצא", "<p>הקישור הזה לא פעיל.</p>"))
            return self.send(200, KITCHEN_PAGE.read_bytes())
        if orders.get(self, path, urllib.parse.urlsplit(self.path).query):
            return
        if path == "/login":
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            nxt = self.safe_next((q.get("next") or [""])[0])
            if check_user(self.headers.get("Cookie"))[0] == "ok":
                return self.redirect(nxt)
            return self.login_page(nxt)
        if path == "/logout":
            return self.send(302, b"", headers={"Location": "/",
                                                "Set-Cookie": f"{HUB_COOKIE}=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"
                                                              + ("; Secure" if self.is_https() else "")})
        if path == "/api/live":
            return self.api_live()
        if path == "/api/thread":
            return self.api_thread()
        if path == "/api/leads":
            return self.api_leads()
        if path == "/api/lead":
            return self.send(405, b'{"error":"method"}', "application/json")
        if path == "/api/studio":
            return self.api_studio()
        if path == "/api/approvals":
            return self.api_approvals()
        if path == "/api/ads":
            return self.api_ads()
        if path == "/api/studio/file":
            return self.api_studio_file()
        if path == "/api/me":
            # דף השער שואל "מחובר?" - 200 פותח את הכרטיסים, 401 משאיר אותם נעולים. בלי שום נתון מעבר לזה.
            if self.api_user() is not None:
                self.send_json(200, {"ok": True})
            return
        if path.startswith("/machine/assets/portal-"):
            return self.serve_file(path)   # תמונות הרקע של השערים - ציבוריות (בלי נתונים)
        if self.gate() is None:
            return
        if not path.endswith("/") and self.is_folder(path):
            return self.redirect(urllib.parse.quote(path) + "/")
        self.serve_file(path)

    def serve_share(self, token):
        """הקישור הסודי של לקוח: share_token ב-client.json. משווים לכל הלקוחות בזמן קבוע; לא נמצא = 404 כמו כל דף."""
        hit = None
        for c in reg.all_clients():
            try:
                t = (json.loads((c.dir / "client.json").read_text(encoding="utf-8")).get("share_token") or "").strip()
            except (OSError, ValueError):
                continue
            if len(t) >= 20 and hmac.compare_digest(t.encode(), token.encode()):
                hit = c
        f = hit.dir / "hub" / "share.html" if hit else None
        if f is None or not f.is_file():
            return self.send(404, page("לא נמצא", "<p>הקישור הזה לא פעיל.</p>"))
        self.send(200, f.read_bytes())

    def serve_file(self, path):
        target = self.resolve(path)
        if target is None:
            return self.send(404, page("לא נמצא", "<p>הקובץ הזה לא נמצא אונליין. תמונות מלאות והתיבה נשארות רק במק.</p>"
                                                   "<p><a href=\"/\">לדף הבית</a></p>"))
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if target.suffix.lower() in (".md", ".txt", ".json", ".jsonl"):
            ctype = "text/plain"
        if ctype.startswith("text/") or ctype in ("application/javascript", "image/svg+xml"):
            ctype += "; charset=utf-8"
        cache = "private, no-store" if target.suffix.lower() in (".html", ".md", ".json") else "private, max-age=300"
        self.send(200, target.read_bytes(), ctype, cache=cache)

    def is_folder(self, path):
        """תיקייה עם index.html (למשל /hub) - כדי להפנות ל-/hub/ ולא להחזיר "לא נמצא"."""
        index = self.resolve(path.rstrip("/") + "/")
        return index is not None and index.name == "index.html" and index.parent.name == path.rstrip("/").split("/")[-1]

    def resolve(self, path):
        """/c/<slug>/... ← clients/<תיקייה>/...; /machine/... ← machine/hub/...; כל השאר - לא נמצא.
        חסום: קבצים ותיקיות שמתחילים בנקודה, .., inbox (התיבה של מתן) ומה שמחוץ לשורש."""
        parts = [p for p in path.split("/") if p]
        if len(parts) < 2 or any(p.startswith(".") or p in ("..",) for p in parts):
            return None
        if parts[0] == "c":
            client = reg.by_slug(parts[1])
            if client is None:
                return None
            base, parts = client.dir.resolve(), parts[2:]
        elif parts[0] == "machine":
            base, parts = MACHINE_HUB, parts[1:]
        else:
            return None
        if not parts or parts[0] in BLOCKED_TOP:
            return None
        target = (base.joinpath(*parts)).resolve()
        try:
            target.relative_to(base)
        except ValueError:
            return None
        if target.is_dir():
            if not path.endswith("/"):
                return None
            target = target / "index.html"
        elif path.endswith("/"):
            return None   # team.html/ - היה שובר את הקישורים היחסיים
        return target if target.is_file() else None

    def req_client(self):
        """הלקוח של בקשת API: ?client=<slug>, אחרת לפי הדף ששלח אותה (Referer /c/<slug>/...), אחרת מדפסה.
        slug לא מוכר - עונה 404 ומחזיר None."""
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        slug = (q.get("client") or [""])[0].strip()
        if not slug:
            ref = urllib.parse.urlsplit(self.headers.get("Referer") or "").path
            m = re.match(r"/c/([a-z0-9-]+)/", ref)
            slug = m.group(1) if m else DEFAULT_CLIENT
        c = reg.by_slug(slug)
        if c is None:
            self.send_json(404, {"error": "לקוח לא מוכר"})
        return c

    def send_json(self, code, obj):
        self.send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def api_user(self):
        """שער ל-API: מחזיר את המשתמש, או עונה 401/403 ב-JSON (בלי הפניה לדף כניסה)."""
        status, email = check_user(self.headers.get("Cookie"))
        if status == "ok":
            return email
        self.send_json(401 if status == "signin" else 403, {"error": status})
        return None

    def api_live(self):
        if self.api_user() is None:
            return
        if not supa.config():
            return self.send_json(503, {"error": "חדר הצוות החי עוד לא מחובר (חסרים SUPABASE_URL / SUPABASE_SERVICE_KEY)"})
        try:
            self.send_json(200, live_snapshot())
        except supa.SupaError:
            sys.stderr.write("supabase live read failed\n")
            self.send_json(502, {"error": "אין חיבור ל-Supabase"})

    def api_thread(self):
        """השיחה עם סוכן אחד, לחלון השיחה: 30 המשימות האחרונות אליו, עם התשובות המלאות."""
        if self.api_user() is None:
            return
        agent = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("agent") or [""])[0]
        if agent not in AGENT_IDS:
            return self.send_json(400, {"error": "אין סוכן כזה"})
        if not supa.config():
            return self.send_json(503, {"error": "חדר הצוות החי עוד לא מחובר"})
        try:
            rows = supa.rest("GET", "commands", {"select": "id,prompt,status,result,created_at,finished_at",
                                                 "agent_name": f"eq.{agent}", "order": "id.desc", "limit": "30"})
        except supa.SupaError:
            return self.send_json(502, {"error": "אין חיבור ל-Supabase"})
        self.send_json(200, {"agent": agent, "items": list(reversed(rows))})

    def read_json_body(self):
        """בדיקות משותפות ל-POST של ה-API. מחזיר (משתמש, גוף) או None אחרי שכבר ענה."""
        origin = self.headers.get("Origin", "")
        if origin and urllib.parse.urlsplit(origin).hostname != self.host() and not DEV_USER:
            self.send(403, b'{"error":"origin"}', "application/json")
            return None
        email = self.api_user()
        if email is None:
            return None
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        if not 0 < n <= MAX_BODY or "application/json" not in self.headers.get("Content-Type", ""):
            self.send(400, b'{"error":"bad request"}', "application/json")
            return None
        try:
            return email, json.loads(self.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self.send(400, b'{"error":"bad json"}', "application/json")
            return None

    def api_commands(self):
        got = self.read_json_body()
        if got is None:
            return
        _, d = got
        agent = str(d.get("agent") or "")
        prompt = str(d.get("prompt") or "").strip()
        if agent not in AGENT_IDS:
            return self.send_json(400, {"error": "אין סוכן כזה"})
        if not prompt or len(prompt) > COMMAND_MAX:
            return self.send_json(400, {"error": "הטקסט ריק או ארוך מדי"})
        if not supa.config():
            return self.send_json(503, {"error": "חדר הצוות החי עוד לא מחובר"})
        client = reg.by_slug(str(d.get("client") or DEFAULT_CLIENT))     # בורר הלקוח בחדר הצוות
        if client is None:
            return self.send_json(400, {"error": "לקוח לא מוכר"})
        try:
            row = supa.rest("POST", "commands", None, with_client({"agent_name": agent, "prompt": prompt,
                                                                   "resume": d.get("resume") is True}, client), "return=representation")
        except supa.SupaError:
            sys.stderr.write("supabase command insert failed\n")
            return self.send_json(502, {"error": "אין חיבור ל-Supabase"})
        with _live_lock:
            _live["data"] = None
        self.send_json(201, {"ok": True, "id": row[0]["id"]})

    def api_asks(self):
        """תשובה של מתן לבקשה. approve/reject/reply/multi ← משימה לסוכן (resume). paid: forward ← התיבה של איתן, later ← סגירה."""
        got = self.read_json_body()
        if got is None:
            return
        email, d = got
        if not supa.config():
            return self.send_json(503, {"error": "חדר הצוות החי עוד לא מחובר"})
        try:
            aid = int(d.get("id"))
        except (TypeError, ValueError):
            return self.send_json(400, {"error": "בקשה לא תקינה"})
        decision = str(d.get("decision") or "")
        note = str(d.get("note") or "").strip()[:2000]
        answers = d.get("answers") if isinstance(d.get("answers"), dict) else {}
        answers = {str(k)[:10]: {"choice": str((v or {}).get("choice") or "")[:200], "text": str((v or {}).get("text") or "").strip()[:2000]}
                   for k, v in list(answers.items())[:30] if isinstance(v, dict)}
        try:
            rows = supa.rest("GET", "asks", {"select": "*", "id": f"eq.{aid}", "status": "eq.open"})
            if not rows:
                return self.send_json(409, {"error": "הבקשה כבר נענתה או לא קיימת"})
            ask = rows[0]
            now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            if ask["kind"] == "paid":
                if decision not in ("forward", "later"):
                    return self.send_json(400, {"error": "בקשה בתשלום - רק להעביר לאיתן במק או לא עכשיו"})
                if decision == "forward" and TOKEN:   # גם לתיבת GitHub, אם יש טוקן. בלעדיו - איתן רואה ב-ask.py inbox
                    github_issue("task", ask["agent_name"],
                                 f"לאשר בסשן במק: {ask['title']}. {ask.get('body') or ''} {('הערה: ' + note) if note else ''}".strip(), email)
                status = "forwarded" if decision == "forward" else "declined"
                supa.rest("PATCH", "asks", {"id": f"eq.{aid}", "status": "eq.open"},
                          {"status": status, "answer": {"decision": decision, "note": note}, "answered_at": now_iso}, "return=minimal")
                return self.send_json(200, {"ok": True, "status": status})
            if ask["kind"] == "approve" and decision not in ("approve", "reject"):
                return self.send_json(400, {"error": "צריך לבחור מאשר או לא מאשר"})
            if ask["kind"] == "reply" and not note:
                return self.send_json(400, {"error": "התשובה ריקה"})
            merged = dict((ask.get("answer") or {}).get("items") or {})
            if ask["kind"] == "multi":
                fresh = {k: v for k, v in answers.items() if v["choice"] or v["text"]}
                if not fresh and not note:
                    return self.send_json(400, {"error": "לא נבחרה אף תשובה"})
                merged.update(fresh)
                todo = [it["id"] for it in ask.get("items") or [] if it["id"] not in merged]
            else:
                fresh, todo = {}, []
            prompt = ask_prompt(ask, decision, note, fresh)
            cmd = {"agent_name": ask["agent_name"], "prompt": prompt[:4000], "resume": True}
            if ask.get("client") and client_col():
                cmd["client"] = ask["client"]          # התשובה חוזרת לסוכן על אותו לקוח
            supa.rest("POST", "commands", None, cmd, "return=minimal")
            body = {"answer": {"decision": decision, "note": note, "items": merged}}
            if not todo:
                body.update(status="answered", answered_at=now_iso)
            supa.rest("PATCH", "asks", {"id": f"eq.{aid}", "status": "eq.open"}, body, "return=minimal")
        except supa.SupaError:
            sys.stderr.write("supabase ask answer failed\n")
            return self.send_json(502, {"error": "אין חיבור ל-Supabase"})
        with _live_lock:
            _live["data"] = None
        self.send_json(200, {"ok": True, "open_left": len(todo)})

    # ---------- לידים ----------

    def cors_headers(self, origin):
        return {"Access-Control-Allow-Origin": origin, "Access-Control-Allow-Methods": "POST, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type", "Access-Control-Max-Age": "86400", "Vary": "Origin"}

    def do_OPTIONS(self):
        path = urllib.parse.urlsplit(self.path).path
        origin = self.headers.get("Origin", "")
        if orders.handles(path):
            return orders.options(self, path)
        if path != "/api/lead":
            return self.send(404, b'{"error":"not found"}', "application/json")
        if not lead_origin_ok(origin):
            return self.send(403, b'{"error":"origin"}', "application/json")
        self.send(204, headers=self.cors_headers(origin))

    def api_lead(self):
        """ציבורי: פנייה מדף נחיתה. בלי כניסה, בלי read_json_body (הוא דורש Origin=Host). לא מחזיר כלום מהקלט."""
        origin = self.headers.get("Origin", "")
        if not lead_origin_ok(origin):
            return self.send(403, b'{"error":"origin"}', "application/json")
        cors = self.cors_headers(origin)
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        if not 0 < n <= LEAD_MAX_BODY:
            return self.send(413, b'{"error":"too big"}', "application/json", cors)
        ctype = self.headers.get("Content-Type", "")
        if "text/plain" not in ctype and "application/json" not in ctype:   # sendBeacon שולח text/plain (בלי preflight)
            return self.send(415, b'{"error":"type"}', "application/json", cors)
        try:
            d = json.loads(self.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return self.send(400, b'{"error":"bad json"}', "application/json", cors)
        h = lead_ip_hash(self.client_ip())
        if not lead_rate_ok(h):
            return self.send(429, b'{"error":"slow down"}', "application/json", cors)
        row = clean_lead(d)
        if row is None:
            return self.send(204, headers=cors)      # בוט או קלט פסול - שותקים
        row.update(ip_hash=h, user_agent=(self.headers.get("User-Agent") or "")[:300])
        row = with_client(row, landing_client(row["slug"]))     # הלקוח לפי הדף (campaign.json -> landing_slug)
        if not supa.config():
            return self.send(503, b'{"error":"not connected"}', "application/json", cors)
        if row["kind"] in LEAD_CLICK_KINDS:
            lead_click(h, row)                       # נרשמת בעוד LEAD_BURST_SEC, אם לא התברר שזה סורק
            return self.send(204, headers=cors)
        try:
            store_lead(row)
        except supa.SupaError:
            sys.stderr.write("lead insert failed\n")
            return self.send(502, b'{"error":"storage"}', "application/json", cors)
        self.send(204, headers=cors)

    def api_leads(self):
        """רשימת הלידים לטאב בחדר הצוות. מאחורי כניסה. בלי ip_hash ו-user_agent."""
        if self.api_user() is None:
            return
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        g = lambda k: (q.get(k) or [""])[0].strip()
        status, campaign, slug = g("status"), g("campaign"), g("slug")
        if status and status not in LEAD_STATUSES:
            return self.send_json(400, {"error": "מצב לא מוכר"})
        if (campaign and not LEAD_FILTER_RE.fullmatch(campaign)) or (slug and not LEAD_SLUG_RE.fullmatch(slug)):
            return self.send_json(400, {"error": "סינון לא תקין"})
        try:
            since = max(1, min(365, int(g("since") or 90)))
            limit = max(1, min(300, int(g("limit") or 150)))
        except ValueError:
            return self.send_json(400, {"error": "פרמטר לא תקין"})
        query = {"select": LEAD_PUBLIC, "order": "created_at.desc", "limit": str(limit),
                 "created_at": "gte." + time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - since * 86400))}
        if status:
            query["status"] = f"eq.{status}"
        if campaign:
            query["campaign"] = f"eq.{campaign}"
        if slug:
            query["slug"] = f"eq.{slug}"
        if not supa.config():
            return self.send_json(503, {"error": "חדר הצוות החי עוד לא מחובר"})
        client = self.req_client()
        if client is None:
            return
        query = scope(query, client)
        if query is None:
            return self.send_json(200, {"items": [], "now": now_iso()})
        try:
            rows = supa.rest("GET", "leads", query)
        except supa.SupaError as e:
            if str(e).startswith("404"):
                return self.send_json(503, {"error": "טבלת הלידים עוד לא נוצרה (live/schema_leads.sql)"})
            sys.stderr.write("supabase leads read failed\n")
            return self.send_json(502, {"error": "אין חיבור ל-Supabase"})
        self.send_json(200, {"items": rows, "now": now_iso()})

    def api_leads_update(self):
        """מתן מעדכן ליד מהטאב: מצב, שם, טלפון, הערה, סכום עסקה. מאחורי כניסה (read_json_body)."""
        got = self.read_json_body()
        if got is None:
            return
        _, d = got
        try:
            lid = int(d.get("id"))
        except (TypeError, ValueError):
            return self.send_json(400, {"error": "ליד לא תקין"})
        body = {}
        if "status" in d:
            if d.get("status") not in LEAD_STATUSES:
                return self.send_json(400, {"error": "מצב לא מוכר"})
            body.update(status=d["status"], status_changed_at=now_iso())
        if "note" in d:
            body["note"] = str(d.get("note") or "").strip()[:1000] or None
        if "name" in d:      # פנייה מוואטסאפ מגיעה בלי פרטים - מתן משלים אותם מהשיחה
            body["name"] = str(d.get("name") or "").strip()[:120] or None
        if "phone" in d:
            body["phone"] = str(d.get("phone") or "").strip()[:40] or None
        if "deal_value_ils" in d:
            v = d.get("deal_value_ils")
            if v in (None, ""):
                body["deal_value_ils"] = None
            else:
                try:
                    f = float(v)
                except (TypeError, ValueError):
                    return self.send_json(400, {"error": "סכום לא תקין"})
                if not 0 <= f <= 10_000_000:
                    return self.send_json(400, {"error": "סכום לא תקין"})
                body["deal_value_ils"] = round(f, 2)
        if not body:
            return self.send_json(400, {"error": "אין מה לעדכן"})
        body["updated_at"] = now_iso()
        if not supa.config():
            return self.send_json(503, {"error": "חדר הצוות החי עוד לא מחובר"})
        client = self.req_client()
        if client is None:
            return
        where = scope({"id": f"eq.{lid}", "select": LEAD_PUBLIC}, client)    # רק ליד של הלקוח שהדף שלו פתוח
        if where is None:
            return self.send_json(404, {"error": "הליד לא נמצא"})
        try:
            rows = supa.rest("PATCH", "leads", where, body, "return=representation")
        except supa.SupaError:
            sys.stderr.write("supabase lead update failed\n")
            return self.send_json(502, {"error": "אין חיבור ל-Supabase"})
        if not rows:
            return self.send_json(404, {"error": "הליד לא נמצא"})
        with _live_lock:
            _live["data"] = None
        self.send_json(200, {"ok": True, "item": lead_public(rows[0])})

    def api_leads_add(self):
        """ליד ידני - פנייה שהגיעה ישר לוואטסאפ או לטלפון בלי דף נחיתה. מאחורי כניסה."""
        got = self.read_json_body()
        if got is None:
            return
        _, d = got
        name = str(d.get("name") or "").strip()[:120]
        phone = str(d.get("phone") or "").strip()[:40]
        campaign = str(d.get("campaign") or "").strip()[:200]
        note = str(d.get("note") or "").strip()[:1000]
        if not (name or phone):
            return self.send_json(400, {"error": "צריך לפחות שם או טלפון"})
        if campaign and not LEAD_FILTER_RE.fullmatch(campaign):
            return self.send_json(400, {"error": "שם קמפיין לא תקין (אותיות, ספרות, מקף)"})
        row = {"code": new_lead_code(), "kind": "manual", "slug": "manual", "utm_source": "manual",
               "campaign": campaign or None, "name": name or None, "phone": phone or None, "note": note or None}
        if not supa.config():
            return self.send_json(503, {"error": "חדר הצוות החי עוד לא מחובר"})
        client = self.req_client()
        if client is None:
            return
        if client.slug != DEFAULT_CLIENT and not client_col():
            return self.send_json(409, {"error": "להריץ קודם live/schema_clients.sql ב-Supabase (עמודת לקוח)"})
        row = with_client(row, client)
        try:
            rows = insert_lead(row, "return=representation")
        except supa.SupaError:
            sys.stderr.write("supabase lead add failed\n")
            return self.send_json(502, {"error": "אין חיבור ל-Supabase"})
        with _live_lock:
            _live["data"] = None
        self.send_json(201, {"ok": True, "item": lead_public(rows[0])})

    # ---------- הסטודיו ----------

    def api_studio(self):
        """הלוח: הפוסטים של מתן (45 יום אחורה וקדימה, וטיוטות בלי שעה) + תמונת המצב מהמק (הפוסטים של מאיה,
        מה מתוזמן בפייסבוק) + השעה בישראל (מתן בחו"ל - השעון בדף הוא שעון ישראל)."""
        if self.api_user() is None:
            return
        if not supa.config():
            return self.send_json(503, {"error": "חדר הצוות החי עוד לא מחובר"})
        since = (il_now() - dt.timedelta(days=45)).strftime("%Y-%m-%dT%H:%M")
        client = self.req_client()
        if client is None:
            return
        try:
            q = scope({"select": studio_fields(), "or": f"(time.gte.{since},time.is.null)",
                       "order": "time.asc.nullslast,id.desc", "limit": "200"}, client)
            posts = supa.rest("GET", "studio_posts", q) if q is not None else []
            board = supa.rest("GET", "studio_sync", {"select": "data,updated_at", "id": f"eq.{board_id(client)}"})
            approvals = week_approvals(client)
            runner = live_snapshot().get("runner")
        except supa.SupaError as e:
            if str(e).startswith("404"):
                return self.send_json(503, {"error": "טבלאות הסטודיו עוד לא נוצרו (live/schema_studio.sql)"})
            sys.stderr.write("supabase studio read failed\n")
            return self.send_json(502, {"error": "אין חיבור ל-Supabase"})
        b = board[0] if board else {}
        self.send_json(200, {"posts": posts, "board": b.get("data") or {}, "board_at": b.get("updated_at"),
                             "approvals": approvals, "client": client.slug,
                             "meta": client.has_meta,     # בלי חיבור Meta - הלקוח מפרסם בעצמו, הסטודיו לא מתזמן עבורו
                             "legacy": _studio_probe["legacy"],     # הטבלה עוד בלי סטורי/ריל - הדף מסתיר את בורר הסוג
                             "runner": runner, "now_il": il_now().strftime("%Y-%m-%dT%H:%M"), "now": now_iso(),
                             "limits": {"min_lead_min": STUDIO_MIN_LEAD_MIN, "max_ahead_days": STUDIO_MAX_AHEAD_DAYS,
                                        "max_images": STUDIO_MAX_IMAGES, "caption_max": STUDIO_CAPTION_MAX,
                                        "max_video_mb": STUDIO_MAX_VIDEO // (1024 * 1024), "story_sec": 60, "reel_sec": 90}})

    def api_studio_post(self):
        """שמירה / "לתזמון" / החזרה לטיוטה / ביטול / מחיקה של פוסט בסטודיו. מאחורי כניסה.
        "לתזמון" (action=ready) = ה"כן" של מתן: השורה הופכת ready, וה-runner במק מריץ את הכלי הנעול עם --confirm."""
        got = self.read_json_body()
        if got is None:
            return
        email, d = got
        action = str(d.get("action") or "save")
        if action not in ("save", "ready", "unready", "cancel", "delete"):
            return self.send_json(400, {"error": "פעולה לא מוכרת"})
        if not supa.config():
            return self.send_json(503, {"error": "חדר הצוות החי עוד לא מחובר"})
        fields, err = studio_clean(d)
        if err:
            return self.send_json(400, {"error": err})
        pid = d.get("id")
        client = self.req_client()
        if client is None:
            return
        if not client.has_meta:
            return self.send_json(409, {"error": f"ל{client.name} אין חיבור Meta - המכונה לא מתזמנת עבורו. הוא מפרסם בעצמו."})
        try:
            if pid in (None, "", 0):
                if action not in ("save", "ready"):
                    return self.send_json(400, {"error": "הפוסט עוד לא נשמר"})
                row = supa.rest("POST", "studio_posts", {"select": studio_fields()},
                                studio_body(with_client(dict(fields, created_by=email, status="draft"), client)), "return=representation")[0]
            else:
                try:
                    pid = int(pid)
                except (TypeError, ValueError):
                    return self.send_json(400, {"error": "פוסט לא תקין"})
                row = studio_get(pid)
                if not row or (row.get("client") or DEFAULT_CLIENT) != client.slug:
                    return self.send_json(404, {"error": "הפוסט לא נמצא"})
            now = now_iso()
            if action in ("save", "ready"):
                if row["status"] not in STUDIO_EDITABLE:
                    return self.send_json(409, {"error": "אפשר לערוך רק טיוטה. פוסט שכבר יצא לדרך - מבטלים ופותחים חדש."})
                merged = dict(row, **fields)
                body = studio_body(dict(fields, updated_at=now, status="draft", error=None))
                if fields:
                    body["check"] = None     # השדות השתנו - המק יבדוק מחדש
                if action == "ready":
                    errs = studio_ready_errors(merged)
                    if errs:
                        return self.send_json(400, {"error": "עוד לא אפשר לתזמן: " + "; ".join(errs), "missing": errs})
                    body.update(status="ready", ready_at=now)
                rows = supa.rest("PATCH", "studio_posts", {"id": f"eq.{row['id']}", "status": f"in.({','.join(STUDIO_EDITABLE)})",
                                                           "select": studio_fields()}, body, "return=representation")
            elif action == "unready":
                rows = supa.rest("PATCH", "studio_posts", {"id": f"eq.{row['id']}", "status": "eq.ready", "select": studio_fields()},
                                 {"status": "draft", "ready_at": None, "updated_at": now}, "return=representation")
                if not rows:
                    return self.send_json(409, {"error": "המק כבר לקח את הפוסט - אי אפשר להחזיר לטיוטה"})
            elif action == "cancel":
                if row["status"] in ("draft", "failed", "ready"):
                    rows = supa.rest("PATCH", "studio_posts", {"id": f"eq.{row['id']}", "status": "in.(draft,failed,ready)",
                                                               "select": studio_fields()},
                                     {"status": "cancelled", "updated_at": now}, "return=representation")
                elif row["status"] == "scheduled":
                    rows = supa.rest("PATCH", "studio_posts", {"id": f"eq.{row['id']}", "select": studio_fields()},
                                     {"cancel_requested": True, "updated_at": now}, "return=representation")
                else:
                    return self.send_json(409, {"error": "הפוסט בעבודה עכשיו במק - עוד רגע"})
            else:   # delete
                if row["status"] not in ("draft", "failed", "cancelled"):
                    return self.send_json(409, {"error": "מוחקים רק טיוטה או פוסט שבוטל"})
                studio_delete_files(row)
                supa.rest("DELETE", "studio_posts", {"id": f"eq.{row['id']}"}, None, "return=minimal")
                return self.send_json(200, {"ok": True, "deleted": row["id"]})
        except supa.SupaError:
            sys.stderr.write("supabase studio write failed\n")
            return self.send_json(502, {"error": "אין חיבור ל-Supabase"})
        if not rows:
            return self.send_json(409, {"error": "הפוסט השתנה בינתיים - לרענן"})
        self.send_json(200, {"ok": True, "item": rows[0]})

    def api_approvals(self):
        """מרכז האישורים (מתן 08/11/2026): כל מה שמחכה למתן במקום אחד. קריאה בלבד - התשובות דרך /api/asks ו-/api/studio/week.
        ?count=1 - רק המספר, לתג באריח בדף השער."""
        user = self.api_user()
        if user is None:
            return
        if not supa.config():
            return self.send_json(503, {"error": "חדר הצוות החי עוד לא מחובר"})
        week_ago = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 7 * 86400))
        client = self.req_client()
        if client is None:
            return
        try:
            q = scope({"select": "*", "or": f"(status.in.(open,forwarded),answered_at.gt.{week_ago})",
                       "order": "created_at.desc", "limit": "80"}, client)
            asks = supa.rest("GET", "asks", q) if q is not None else []
            board = supa.rest("GET", "studio_sync", {"select": "data,updated_at", "id": f"eq.{board_id(client)}"})
            approvals = week_approvals(client)
            runner = live_snapshot().get("runner")
        except supa.SupaError:
            sys.stderr.write("supabase approvals read failed\n")
            return self.send_json(502, {"error": "אין חיבור ל-Supabase"})
        try:     # בקשות הפעולה (live/schema_actions.sql). עד שהטבלה קיימת - בלי, והדף ממשיך לעבוד
            actions = supa.rest("GET", "actions", {"select": "*", "client": f"eq.{client.slug}", "order": "id.desc", "limit": "40",
                                                   "or": f"(status.in.({','.join(ACTION_LIVE)}),updated_at.gt.{week_ago})"}) or []
        except supa.SupaError:
            actions = []
        b = board[0] if board else {}
        weeks = (b.get("data") or {}).get("weeks") or []
        # תוכניות חודשיות מהריפו (מה שנדחף אחרון): החודש הזה והבאים, ואם אין בהן "✅ אושר" בראש הקובץ - מחכות
        this_month = il_now().strftime("%Y-%m")
        plans = []
        for f in sorted((client.dir / "organic").glob("plan-*.md")):
            month = f.stem[5:]
            if not re.fullmatch(r"\d{4}-\d{2}", month) or month < this_month:
                continue
            head = "\n".join(f.read_text(encoding="utf-8", errors="ignore").splitlines()[:6])
            title = (head.splitlines() or [""])[0].lstrip("# ").strip()
            plans.append({"month": month, "file": f"organic/{f.name}", "title": title, "approved": "✅ אושר" in head})
        open_asks = [a for a in asks if a["status"] == "open"]
        waiting_weeks = [w for w in weeks if w.get("ok") and w.get("pending")
                         and (approvals.get(w.get("week")) or {}).get("status") not in ("ready", "working")]
        count = (len(open_asks) + len(waiting_weeks) + sum(1 for p in plans if not p["approved"])
                 + sum(1 for a in actions if a["status"] == "ready"))
        if "count=1" in (urllib.parse.urlsplit(self.path).query or ""):
            return self.send_json(200, {"count": count})
        self.send_json(200, {"count": count, "asks": asks, "weeks": weeks, "approvals": approvals, "plans": plans,
                             "actions": actions, "can_act": self.approver() is not None, "email_login": self.email_login_url(client),
                             "board_at": b.get("updated_at"), "runner": runner, "now": now_iso(),
                             "now_il": il_now().strftime("%Y-%m-%dT%H:%M")})

    def api_studio_week(self):
        """"לתזמון" לחבילת שבוע של מאיה (מתן 08/11/2026). מאחורי כניסה. רק חבילה שבלוח מהמק, שה-dry-run שלה תקין ויש בה
        מה לתזמן, ורק בטביעת האצבע שמתן ראה (hash) - אם החבילה השתנתה מאז, המק לא יתזמן. ready = ה"כן" של מתן;
        ה-runner במק מריץ את הכלי הנעול עם --confirm על התיקייה הזו בלבד. unready - רק לפני שהמק לקח."""
        got = self.read_json_body()
        if got is None:
            return
        email, d = got
        week, action, h = str(d.get("week") or ""), str(d.get("action") or ""), str(d.get("hash") or "")
        if action not in ("ready", "unready") or not WEEK_RE.match(week):
            return self.send_json(400, {"error": "בקשה לא תקינה"})
        if not supa.config():
            return self.send_json(503, {"error": "חדר הצוות החי עוד לא מחובר"})
        client = self.req_client()
        if client is None:
            return
        if action == "ready" and not client.has_meta:
            return self.send_json(409, {"error": f"ל{client.name} אין חיבור Meta - המכונה לא מתזמנת עבורו."})
        rid = week_prefix(client) + week
        try:
            if action == "unready":
                rows = supa.rest("PATCH", "studio_sync", {"id": f"eq.{rid}", "data->>status": "eq.ready", "select": "id,data"},
                                 {"data": {"status": "cancelled", "by": email, "at": now_iso()}, "updated_at": now_iso()},
                                 "return=representation")
                if not rows:
                    cur = supa.rest("GET", "studio_sync", {"select": "data", "id": f"eq.{rid}"})
                    if not cur:
                        return self.send_json(409, {"error": "אין אישור פתוח לחבילה הזו"})
                    return self.send_json(409, {"error": "המק כבר לקח את החבילה - אי אפשר לבטל מכאן"})
                return self.send_json(200, {"ok": True, "approval": rows[0]["data"]})
            board = supa.rest("GET", "studio_sync", {"select": "data", "id": f"eq.{board_id(client)}"})
            weeks = {w.get("week"): w for w in ((board[0].get("data") or {}).get("weeks") or [])} if board else {}
            w = weeks.get(week)
            if not w:
                return self.send_json(404, {"error": "החבילה לא בלוח (אולי כבר תוזמנה) - לרענן"})
            if not w.get("ok") or not w.get("pending"):
                return self.send_json(400, {"error": "הבדיקה במק לא עברה, או שאין בחבילה מה לתזמן"})
            if h != w.get("hash"):
                return self.send_json(409, {"error": "החבילה השתנתה במק מאז שהדף נטען - לרענן ולבדוק שוב"})
            cur = supa.rest("GET", "studio_sync", {"select": "data", "id": f"eq.{rid}"})
            if cur and (cur[0].get("data") or {}).get("status") in ("ready", "working"):
                return self.send_json(409, {"error": "החבילה כבר בדרך לתזמון"})
            data = {"status": "ready", "hash": h, "by": email, "at": now_iso(), "pending": w.get("pending"),
                    "title": w.get("title") or ""}
            supa.rest("POST", "studio_sync", {"on_conflict": "id"}, {"id": rid, "data": data, "updated_at": now_iso()},
                      "resolution=merge-duplicates,return=minimal")
        except supa.SupaError:
            sys.stderr.write("supabase studio week write failed\n")
            return self.send_json(502, {"error": "אין חיבור ל-Supabase"})
        self.send_json(200, {"ok": True, "approval": data})

    def api_ads(self):
        """הפס "ב-Meta עכשיו" בכרטיסי הקמפיינים: תמונת המצב מהמק (קריאה בלבד), 30 הלחיצות האחרונות, ומתי המק דיבר לאחרונה."""
        if self.api_user() is None:
            return
        client = self.req_client()
        if client is None:
            return
        if not client.has_meta:
            return self.send_json(200, {"enabled": False})
        if not supa.config():
            return self.send_json(503, {"error": "חדר הצוות החי עוד לא מחובר"})
        try:
            snap = supa.rest("GET", "studio_sync", {"select": "data,updated_at", "id": f"eq.ads:{client.slug}"})
            runner = supa.rest("GET", "agents", {"select": "updated_at,status", "name": "eq.runner"})
        except supa.SupaError:
            return self.send_json(502, {"error": "אין חיבור ל-Supabase"})
        try:
            actions = supa.rest("GET", "ads_actions", {"select": "id,created_at,updated_at,action,campaign_id,params,status,error,done_at,result",
                                                       "client": f"eq.{client.slug}", "order": "id.desc", "limit": "30"})
            table = True
        except supa.SupaError:
            actions, table = [], False
        for a in actions:      # לדף מספיק מה קרה, לא כל הפלט של הכלי
            res = a.pop("result", None) or {}
            a["after"] = res.get("after")
        self.send_json(200, {"enabled": True, "table": table, "actions_allowed": list(ADS_ACTIONS),
                             "registry": list(ads_registry(client).values()),
                             "snapshot": (snap[0].get("data") if snap else None),
                             "runner": runner[0] if runner else None, "now": now_iso()})

    def approver(self):
        """המייל של מי שרשאי לאשר פעולות, או None. בודק רק את הכניסה דרך מערכת מדפסה - כניסה עם סיסמה באותו דפדפן
        לא מסתירה אותה (18/11/2026: מתן היה מחובר בשתיהן, והכפתור לא הופיע)."""
        status, email = check_user(self.headers.get("Cookie"), email_only=True)
        return email if status == "ok" and approver_ok(email) else None

    def email_login_url(self, client):
        back = urllib.parse.quote(f"{PUBLIC_URL}/c/{client.slug}/hub/approvals.html", safe="")
        return f"{APP_URL}/auth/signin?callbackUrl={back}"

    def api_actions(self):
        """"לאשר ולבצע" / "לא עכשיו" לבקשת פעולה של איתן (מתן 18/11/2026). הלחיצה, מאחורי הכניסה עם המייל של מתן, היא
        ה"כן" הטרי - אבל רק לכרטיס במצב ready ורק בטביעת האצבע שבכרטיס (מה שמתן ראה). השרת רק רושם; המק מבצע."""
        got = self.read_json_body()
        if got is None:
            return
        email, d = got
        decision, h = str(d.get("decision") or ""), str(d.get("hash") or "")
        try:
            aid = int(d.get("id"))
        except (TypeError, ValueError):
            return self.send_json(400, {"error": "בקשה לא תקינה"})
        if decision not in ACTION_DECISIONS or (decision == "approve" and not ACTION_HASH_RE.fullmatch(h)):
            return self.send_json(400, {"error": "בקשה לא תקינה"})
        if decision == "approve":
            email = self.approver()
        if decision == "approve" and not email:
            return self.send_json(403, {"error": "אישור פעולות רק בכניסה עם המייל שלך דרך מערכת מדפסה, לא עם שם משתמש וסיסמה"})
        if not supa.config():
            return self.send_json(503, {"error": "חדר הצוות החי עוד לא מחובר"})
        client = self.req_client()
        if client is None:
            return
        try:
            rows = supa.rest("GET", "actions", {"select": "id,status,check,client", "id": f"eq.{aid}",
                                                "client": f"eq.{client.slug}"})
            if not rows:
                return self.send_json(404, {"error": "הבקשה לא נמצאה"})
            row = rows[0]
            if row["status"] != "ready":
                return self.send_json(409, {"error": "הבקשה כבר לא מחכה לאישור - לרענן"})
            if decision == "approve" and h != (row.get("check") or {}).get("hash"):
                return self.send_json(409, {"error": "הבדיקה במק התעדכנה מאז שהדף נטען - לרענן ולבדוק שוב"})
            body = ({"status": "approved", "approved_by": email, "approved_at": now_iso(), "approved_hash": h}
                    if decision == "approve" else {"status": "declined", "approved_by": email, "done_at": now_iso()})
            body["updated_at"] = now_iso()
            done = supa.rest("PATCH", "actions", {"id": f"eq.{aid}", "status": "eq.ready"}, body, "return=representation")
            if not done:
                return self.send_json(409, {"error": "הבקשה כבר נענתה"})
        except supa.SupaError as e:
            sys.stderr.write("supabase actions write failed\n")
            if "actions" in str(e) or str(e).startswith("404"):
                return self.send_json(503, {"error": "הטבלה עוד לא קיימת - צריך להריץ live/schema_actions.sql ב-Supabase"})
            return self.send_json(502, {"error": "אין חיבור ל-Supabase"})
        self.send_json(200, {"ok": True, "status": done[0]["status"]})

    def api_ads_request(self):
        """לחיצה על "להשהות" / "תאריך סיום" (מתן 18/11/2026). הלחיצה מאחורי הכניסה היא ה"כן" - המק מבצע דרך הכלי הנעול.
        כאן: רק קמפיין שברשימה של הלקוח, רק פעולות שלב 1, תאריך בפורמט, ובלי בקשה פתוחה כפולה לאותו קמפיין."""
        got = self.read_json_body()
        if got is None:
            return
        email, d = got
        cid, action = str(d.get("campaign_id") or ""), str(d.get("action") or "")
        if action not in ADS_ACTIONS or not ADS_ID_RE.fullmatch(cid):
            return self.send_json(400, {"error": "בקשה לא תקינה"})
        client = self.req_client()
        if client is None:
            return
        if not client.has_meta:
            return self.send_json(409, {"error": f"ל{client.name} אין חיבור Meta"})
        entry = ads_registry(client).get(cid)
        if not entry:
            return self.send_json(404, {"error": "הקמפיין לא ברשימת הקמפיינים של המכונה"})
        params, expected = {}, {}
        if action == "set_end":
            end = str(d.get("end") or "")
            if not ADS_DATE_RE.fullmatch(end):
                return self.send_json(400, {"error": "תאריך לא תקין"})
            try:
                if dt.date.fromisoformat(end) < il_now().date():
                    return self.send_json(400, {"error": "התאריך כבר עבר"})
            except ValueError:
                return self.send_json(400, {"error": "תאריך לא תקין"})
            before = d.get("end_before")
            if before is not None and not (isinstance(before, str) and ADS_DATE_RE.fullmatch(before)):
                return self.send_json(400, {"error": "בקשה לא תקינה"})
            params, expected = {"end": end}, {"end_before": before}
        if not supa.config():
            return self.send_json(503, {"error": "חדר הצוות החי עוד לא מחובר"})
        try:
            open_rows = supa.rest("GET", "ads_actions", {"select": "id", "campaign_id": f"eq.{cid}",
                                                         "status": f"in.({','.join(ADS_OPEN)})", "limit": "1"})
            if open_rows:
                return self.send_json(409, {"error": "יש כבר בקשה פתוחה לקמפיין הזה - מחכים שהמק יסיים"})
            row = supa.rest("POST", "ads_actions", None,
                            {"client": client.slug, "created_by": email, "action": action, "campaign_id": cid,
                             "campaign_folder": entry["folder"], "campaign_label": entry["label"],
                             "params": params, "expected": expected or None}, "return=representation")
        except supa.SupaError as e:
            sys.stderr.write("supabase ads write failed\n")
            if "ads_actions" in str(e) or str(e).startswith("404"):
                return self.send_json(503, {"error": "הטבלה עוד לא קיימת - צריך להריץ live/schema_ads.sql ב-Supabase"})
            return self.send_json(502, {"error": "אין חיבור ל-Supabase"})
        self.send_json(201, {"ok": True, "id": row[0]["id"] if row else None})

    def api_studio_upload(self):
        """תמונה אחת (עד 10MB) או סרטון (עד 50MB, לסטורי/ריל) מהטלפון, בגוף הבקשה כמו שהיא (בלי multipart).
        הסוג נקבע לפי הבייטים. ← דלי studio/<פוסט>/<שם>. סרטון חדש מחליף את הקודם (אחד לפוסט)."""
        origin = self.headers.get("Origin", "")
        if origin and urllib.parse.urlsplit(origin).hostname != self.host() and not DEV_USER:
            return self.send(403, b'{"error":"origin"}', "application/json")
        if self.api_user() is None:
            return
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        try:
            pid = int((q.get("id") or [""])[0])
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self.send_json(400, {"error": "בקשה לא תקינה"})
        if not 0 < n <= STUDIO_MAX_VIDEO:
            return self.send_json(413, {"error": f"הקובץ גדול מ-{STUDIO_MAX_VIDEO // (1024 * 1024)}MB"})
        if not supa.config():
            return self.send_json(503, {"error": "חדר הצוות החי עוד לא מחובר"})
        data = self.rfile.read(n)
        kind = image_kind(data)
        vkind = None if kind else video_kind(data)
        if not kind and not vkind:
            return self.send_json(415, {"error": "זה לא קובץ תמונה (JPEG, PNG, WebP, HEIC) ולא סרטון (MP4, MOV)"})
        if kind and n > STUDIO_MAX_IMAGE:
            return self.send_json(413, {"error": "התמונה גדולה מ-10MB"})
        name = (q.get("name") or [""])[0][:80]
        try:
            row = studio_get(pid)
            if not row:
                return self.send_json(404, {"error": "הפוסט לא נמצא"})
            if row["status"] not in STUDIO_EDITABLE:
                return self.send_json(409, {"error": "אפשר להוסיף קבצים רק לטיוטה"})
            pkind = row.get("kind") or "post"
            body = {"check": None, "updated_at": now_iso()}
            if vkind:
                if pkind == "post":
                    return self.send_json(400, {"error": "סרטון מעלים לסטורי או לריל - לבחור סוג קודם"})
                old = row.get("video") or {}
                if old:
                    studio_delete_files({"images": [], "video": old})
                path = f"{pid}/{secrets.token_hex(6)}.{vkind}"
                supa.storage("POST", f"studio/{path}", data, "video/quicktime" if vkind == "mov" else "video/mp4")
                body["video"] = {"path": path, "name": name, "size": n, "kind": vkind}
            else:
                images = list(row.get("images") or [])
                cap = 1 if pkind == "story" else STUDIO_MAX_IMAGES
                if pkind == "reel":
                    return self.send_json(400, {"error": "לריל מעלים סרטון - הכריכה נלקחת ממנו"})
                if len(images) >= cap:
                    return self.send_json(400, {"error": "סטורי: תמונה אחת בלבד" if pkind == "story" else f"עד {STUDIO_MAX_IMAGES} תמונות בפוסט"})
                path = f"{pid}/{secrets.token_hex(6)}.{kind}"
                supa.storage("POST", f"studio/{path}", data, f"image/{'jpeg' if kind == 'jpg' else kind}")
                images.append({"path": path, "name": name, "size": n, "kind": kind})
                body["images"] = images
            rows = supa.rest("PATCH", "studio_posts", {"id": f"eq.{pid}", "select": studio_fields()}, body, "return=representation")
        except supa.SupaError as e:
            sys.stderr.write(f"studio upload failed: {str(e)[:80]}\n")
            return self.send_json(502, {"error": "ההעלאה נכשלה - אין חיבור לאחסון"})
        self.send_json(201, {"ok": True, "item": rows[0] if rows else None})

    def api_studio_image_remove(self):
        got = self.read_json_body()
        if got is None:
            return
        _, d = got
        path = str(d.get("path") or "")
        try:
            pid = int(d.get("id"))
        except (TypeError, ValueError):
            return self.send_json(400, {"error": "פוסט לא תקין"})
        if not STUDIO_PATH_RE.fullmatch(path) or not path.startswith(f"{pid}/"):
            return self.send_json(400, {"error": "תמונה לא תקינה"})
        if not supa.config():
            return self.send_json(503, {"error": "חדר הצוות החי עוד לא מחובר"})
        try:
            row = studio_get(pid)
            if not row:
                return self.send_json(404, {"error": "הפוסט לא נמצא"})
            if row["status"] not in STUDIO_EDITABLE:
                return self.send_json(409, {"error": "אפשר להסיר קבצים רק מטיוטה"})
            vid = row.get("video") or {}
            if vid and vid.get("path") == path:
                studio_delete_files({"images": [], "video": vid})
                body = {"video": None, "check": None, "updated_at": now_iso()}
            else:
                keep = [im for im in row.get("images") or [] if im.get("path") != path]
                studio_delete_files({"images": [im for im in row.get("images") or [] if im.get("path") == path]})
                body = {"images": keep, "check": None, "updated_at": now_iso()}
            rows = supa.rest("PATCH", "studio_posts", {"id": f"eq.{pid}", "select": studio_fields()}, body, "return=representation")
        except supa.SupaError:
            return self.send_json(502, {"error": "אין חיבור ל-Supabase"})
        self.send_json(200, {"ok": True, "item": rows[0] if rows else None})

    def api_studio_file(self):
        """תמונה מהדלי הפרטי, רק אחרי כניסה. השמות אקראיים ולא משתנים - אפשר לשמור במטמון של הדפדפן."""
        if self.api_user() is None:
            return
        p = (urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("p") or [""])[0]
        if not STUDIO_PATH_RE.fullmatch(p):
            return self.send_json(400, {"error": "נתיב לא תקין"})
        if not supa.config():
            return self.send_json(503, {"error": "חדר הצוות החי עוד לא מחובר"})
        try:
            data = supa.storage("GET", f"studio/{p}")
        except supa.SupaError as e:
            return self.send_json(404 if str(e).startswith(("400", "404")) else 502, {"error": "התמונה לא נמצאה"})
        ext = p.rsplit(".", 1)[-1]
        self.send(200, data, {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp", "mp4": "video/mp4",
                              "mov": "video/quicktime"}.get(ext, "image/heic"), cache="private, max-age=86400")

    def do_POST(self):
        path = urllib.parse.urlsplit(self.path).path
        if path == "/login":
            return self.do_login()
        if orders.post(self, path):
            return
        if path == "/api/studio/post":
            return self.api_studio_post()
        if path == "/api/studio/week":
            return self.api_studio_week()
        if path == "/api/ads/request":
            return self.api_ads_request()
        if path == "/api/actions":
            return self.api_actions()
        if path == "/api/studio/upload":
            return self.api_studio_upload()
        if path == "/api/studio/image/remove":
            return self.api_studio_image_remove()
        if path == "/api/commands":
            return self.api_commands()
        if path == "/api/asks":
            return self.api_asks()
        if path == "/api/lead":
            return self.api_lead()
        if path == "/api/leads/update":
            return self.api_leads_update()
        if path == "/api/leads/add":
            return self.api_leads_add()
        if path != "/api/tasks":
            return self.send(404, b'{"error":"not found"}', "application/json")
        got = self.read_json_body()
        if got is None:
            return
        email, d = got
        text = str(d.get("text") or "").strip()
        kind = d.get("kind") if d.get("kind") in ("task", "question") else "task"
        to = d.get("to") if re.fullmatch(r"[a-z][a-z-]{1,30}", str(d.get("to") or "")) else "manager"
        if not text or len(text) > TASK_TEXT_MAX:
            return self.send(400, json.dumps({"error": "הטקסט ריק או ארוך מדי"}, ensure_ascii=False).encode(), "application/json")
        if not TOKEN:
            return self.send(503, json.dumps({"error": "התיבה אונליין עוד לא מחוברת (חסר GITHUB_TOKEN)"}, ensure_ascii=False).encode(),
                             "application/json")
        ok, res = github_issue(kind, to, text, email)
        if not ok:
            return self.send_json(502, {"error": res})
        self.send(201, json.dumps({"ok": True, "number": res}).encode(), "application/json")


def _do_login(self):
    ip = self.client_ip()
    try:
        n = int(self.headers.get("Content-Length") or 0)
    except ValueError:
        n = 0
    form = urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8", "replace")) if 0 < n <= 4096 else {}
    nxt = self.safe_next((form.get("next") or [""])[0])
    origin = self.headers.get("Origin", "")
    if origin and urllib.parse.urlsplit(origin).hostname != self.host():
        return self.send(403, page("אין גישה", "<p>הבקשה לא הגיעה מהדף הזה.</p>"))
    if locked(ip):
        return self.login_page(nxt, "יותר מדי ניסיונות. נסו שוב בעוד רבע שעה.", 429)
    if not password_ok((form.get("user") or [""])[0], (form.get("password") or [""])[0]):
        note_fail(ip)
        time.sleep(0.6)   # מאט ניחושים
        return self.login_page(nxt, "שם המשתמש או הסיסמה לא נכונים.", 401, (form.get("user") or [""])[0])
    with _fails_lock:
        _fails.pop(ip, None)
    cookie = (f"{HUB_COOKIE}={make_session(LOGIN_USER)}; Path=/; Max-Age={HUB_DAYS * 86400}; HttpOnly; SameSite=Lax"
              + ("; Secure" if self.is_https() else ""))
    self.send(302, b"", headers={"Location": nxt, "Set-Cookie": cookie})


Hub.do_login = _do_login


def main():
    if not ALLOWED and not (LOGIN_USER and LOGIN_PASS):
        sys.stderr.write("אזהרה: אין HUB_USER/HUB_PASSWORD ואין HUB_ALLOWED_EMAILS - אף אחד לא ייכנס.\n")
    elif LOGIN_PASS and len(LOGIN_PASS) < 10:
        sys.stderr.write("אזהרה: HUB_PASSWORD קצרה מ-10 תווים.\n")
    if not ROOT.is_dir() or not MACHINE_HUB.is_dir():
        sys.exit(f"לא נמצאו התיקיות {ROOT} / {MACHINE_HUB}")
    srv = ThreadingHTTPServer((BIND, PORT), Hub)
    srv.daemon_threads = True
    sys.stderr.write(f"madpesa-hub מאזין ב-{BIND}:{PORT}, {len(reg.all_clients())} לקוחות, {len(ALLOWED)} מיילים מורשים\n")
    srv.serve_forever()


if __name__ == "__main__":
    main()
