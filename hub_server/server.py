#!/usr/bin/env python3
# השרת של hub.madpesa.co.il - דף הבית וחדר הצוות של מכונת הקמפיינים, מאחורי הכניסה של מערכת מדפסה.
#
# מה הוא עושה:
#   - מגיש קבצים רק מתוך clients/Madpesa/. הכתובת = הנתיב היחסי לתיקייה, ולכן הקישורים היחסיים
#     בדפים (../reports/, ../campaigns/...) עובדים בדיוק כמו במק. "/" מפנה ל-"/hub/".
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
#
# משתני סביבה (ב-DigitalOcean; מתן מזין בעצמו, לעולם לא בקובץ):
#   HUB_USER            שם המשתמש לכניסה עם סיסמה
#   HUB_PASSWORD        הסיסמה (Encrypt בדשבורד). בלי שניהם - אין כניסה עם סיסמה
#   HUB_ALLOWED_EMAILS  מיילים מורשים לכניסה דרך מערכת מדפסה, מופרדים בפסיק
#   GITHUB_TOKEN        טוקן fine-grained: הריפו הזה בלבד, Issues קריאה וכתיבה (רק לתיבה)
#   GITHUB_REPO         ברירת מחדל MatanNavon2024/Marketing-For-Madpesa
#   SUPABASE_URL, SUPABASE_SERVICE_KEY  חדר הצוות החי (SECRET). בלי שניהם - /api/live מחזיר 503 והדף נשאר סטטי
#   HUB_PUBLIC_URL      ברירת מחדל https://hub.madpesa.co.il
#   MADPESA_APP_URL     ברירת מחדל https://app.madpesa.co.il
#   PORT                ברירת מחדל 8080
# בדיקה מקומית בלבד: HUB_DEV_USER=<מייל> עוקף את בדיקת הכניסה - ורק כשהשרת מאזין ל-127.0.0.1.
#
# ספריית התקן בלבד. לא כותב ללוג עוגיות, טוקנים או גוף בקשות.

import base64
import calendar
import hashlib
import hmac
import html
import json
import mimetypes
import os
import re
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

ROOT = (REPO_ROOT / "clients" / "Madpesa").resolve()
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
MAX_BODY = 16 * 1024          # משימה של 4000 תווים בעברית ≈ 8KB
TASK_TEXT_MAX = 2000
COMMAND_MAX = 4000
RUNNER_ONLINE_SECONDS = 60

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


def check_user(cookie_header):
    """('ok', מי) / ('signin', None) / ('denied', מייל) / ('error', None)."""
    if DEV_USER:
        return ("ok", DEV_USER) if DEV_USER in ALLOWED else ("denied", DEV_USER)
    user = read_session(cookie_header)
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


# ---------- עמודים קטנים ----------

PAGE = """<!DOCTYPE html><html lang="he" dir="rtl"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0"><meta name="robots" content="noindex, nofollow">
<title>{title} - מכונת הקמפיינים</title>
<style>body{{font-family:Heebo,-apple-system,"Segoe UI",Arial,sans-serif;color:#181B1E;background:#F5F7F8;margin:0;
display:grid;place-items:center;min-height:100vh;padding:24px;box-sizing:border-box}}main{{background:#fff;border-radius:20px;
padding:32px;max-width:440px;box-shadow:0 0 0 1px #DDE3E6}}h1{{font-size:24px;margin:0 0 8px}}p{{line-height:1.6;color:#3B4146}}
a{{color:#007D8C;font-weight:700}}</style></head><body><main><h1>{title}</h1>{body}</main></body></html>"""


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
    css = """*{box-sizing:border-box;margin:0;padding:0}html{color-scheme:light}
body{font-family:"Heebo",-apple-system,"Segoe UI",Arial,sans-serif;font-size:16px;line-height:1.55;color:#181B1E;background:#F5F7F8;
-webkit-font-smoothing:antialiased;min-height:100dvh;display:grid;place-items:center;padding:28px 16px}
main{inline-size:100%;max-inline-size:420px}
.logo{display:block;inline-size:44%;block-size:auto;margin:0 auto 26px}.logo-text{text-align:center;font-weight:900;font-size:28px;color:#007D8C;margin-bottom:26px}
.team{display:flex;justify-content:center;margin-block-end:-23px;position:relative;z-index:1}
.team svg{inline-size:46px;block-size:46px;border-radius:50%;background:#fff;box-shadow:0 0 0 3px #F5F7F8;margin-inline-start:-9px;flex:none}
.team svg:first-child{margin-inline-start:0}
.card{background:#fff;border-radius:20px;padding:44px 24px 26px;box-shadow:0 0 0 1px #DDE3E6}
h1{font-size:24px;font-weight:900;text-align:center;letter-spacing:-.01em}
.sub{text-align:center;color:#3B4146;font-size:15px;margin-block-start:4px}
label{display:block;font-size:15px;font-weight:700;margin:16px 0 6px}
input{inline-size:100%;min-block-size:48px;padding:0 14px;font:inherit;font-size:17px;border-radius:12px;background:#fff;border:1.5px solid #AEB7BD;color:#181B1E}
input:focus{outline:3px solid #13ABBD;outline-offset:1px;border-color:#007D8C}
.go{margin-block-start:20px;inline-size:100%;min-block-size:52px;border:0;border-radius:12px;font:inherit;font-size:17px;font-weight:800;
cursor:pointer;background:#007D8C;color:#fff;transition:background .15s}.go:hover{background:#066573}
.or{display:flex;align-items:center;gap:12px;margin:22px 0 14px;font-size:14px;color:#687077}
.or::before,.or::after{content:"";flex:1;border-block-start:1px solid #DDE3E6}
.google{display:flex;align-items:center;justify-content:center;gap:10px;min-block-size:50px;border-radius:12px;font-weight:700;
text-decoration:none;font-size:15px;border:1.5px solid #DDE3E6;color:#181B1E;background:#fff;transition:background .15s}.google:hover{background:#F5F7F8}
.google svg{inline-size:20px;block-size:20px}
.err{margin-block-start:18px;padding:10px 14px;border-radius:10px;background:#FFF3EB;color:#C44000;font-weight:700;font-size:15px;border-inline-start:3px solid #EA591B}
.note{margin-block-start:18px;color:#3B4146;font-size:15px}
.foot{text-align:center;color:#687077;font-size:13px;margin-block-start:16px}
:focus-visible{outline:3px solid #13ABBD;outline-offset:2px}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}"""
    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow"><title>כניסה - חדר הצוות של מדפסה</title>
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700;800;900&display=swap" rel="stylesheet">
<style>{css}</style></head><body>{sprite}
<main>{logo_html}{team}<div class="card"><h1>הצוות מחכה לך</h1><p class="sub">כניסה לחדר הצוות של מכונת הקמפיינים</p>
__FORM__</div><p class="foot">למורשים בלבד</p></main></body></html>"""


GOOGLE_G = ('<svg viewBox="0 0 48 48" aria-hidden="true"><path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z"/>'
            '<path fill="#FF3D00" d="m6.3 14.7 6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/>'
            '<path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z"/>'
            '<path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z"/></svg>')
LOGIN_PAGE = _build_login_page()


# ---------- השרת ----------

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
        nxt = nxt or "/hub/"
        return nxt if nxt.startswith("/") and not nxt.startswith("//") and "\\" not in nxt else "/hub/"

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
            return self.redirect("/hub/")
        if path == "/login":
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            nxt = self.safe_next((q.get("next") or [""])[0])
            if check_user(self.headers.get("Cookie"))[0] == "ok":
                return self.redirect(nxt)
            return self.login_page(nxt)
        if path == "/logout":
            return self.send(302, b"", headers={"Location": "/login",
                                                "Set-Cookie": f"{HUB_COOKIE}=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"
                                                              + ("; Secure" if self.is_https() else "")})
        if path == "/api/live":
            return self.api_live()
        if path == "/api/thread":
            return self.api_thread()
        if self.gate() is None:
            return
        if not path.endswith("/") and self.is_folder(path):
            return self.redirect(urllib.parse.quote(path) + "/")
        target = self.resolve(path)
        if target is None:
            return self.send(404, page("לא נמצא", "<p>הקובץ הזה לא נמצא אונליין. תמונות מלאות והתיבה נשארות רק במק.</p>"
                                                   "<p><a href=\"/hub/\">לדף הבית</a></p>"))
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
        parts = [p for p in path.split("/") if p]
        if not parts or any(p.startswith(".") or p in ("..",) for p in parts) or parts[0] in BLOCKED_TOP:
            return None
        target = (ROOT.joinpath(*parts)).resolve()
        try:
            target.relative_to(ROOT)
        except ValueError:
            return None
        if target.is_dir():
            if not path.endswith("/"):
                return None
            target = target / "index.html"
        elif path.endswith("/"):
            return None   # team.html/ - היה שובר את הקישורים היחסיים
        return target if target.is_file() else None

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
        try:
            row = supa.rest("POST", "commands", None, {"agent_name": agent, "prompt": prompt,
                                                       "resume": d.get("resume") is True}, "return=representation")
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
            supa.rest("POST", "commands", None, {"agent_name": ask["agent_name"], "prompt": prompt[:4000], "resume": True},
                      "return=minimal")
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

    def do_POST(self):
        path = urllib.parse.urlsplit(self.path).path
        if path == "/login":
            return self.do_login()
        if path == "/api/commands":
            return self.api_commands()
        if path == "/api/asks":
            return self.api_asks()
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
    if not ROOT.is_dir():
        sys.exit(f"לא נמצאה התיקייה {ROOT}")
    srv = ThreadingHTTPServer((BIND, PORT), Hub)
    srv.daemon_threads = True
    sys.stderr.write(f"madpesa-hub מאזין ב-{BIND}:{PORT}, מגיש את {ROOT.name}, {len(ALLOWED)} מיילים מורשים\n")
    srv.serve_forever()


if __name__ == "__main__":
    main()
