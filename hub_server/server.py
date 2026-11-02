#!/usr/bin/env python3
# השרת של hub.madpesa.co.il - דף הבית וחדר הצוות של מכונת הקמפיינים, מאחורי הכניסה של מערכת מדפסה.
#
# מה הוא עושה:
#   - מגיש קבצים רק מתוך clients/Madpesa/. הכתובת = הנתיב היחסי לתיקייה, ולכן הקישורים היחסיים
#     בדפים (../reports/, ../campaigns/...) עובדים בדיוק כמו במק. "/" מפנה ל-"/hub/".
#   - כל בקשה עוברת שער: עוגיית ה-session של מערכת מדפסה (NextAuth, מוגדרת ל-.madpesa.co.il) נשלחת
#     מהשרת ל-app.madpesa.co.il/api/auth/me, ורק מייל שברשימה HUB_ALLOWED_EMAILS נכנס.
#     כל חשבון Google יכול להיכנס למערכת מדפסה (כלקוח) - לכן בודקים מייל, לא רק שיש session.
#   - POST /api/tasks: משימה או שאלה ממתן ← issue בריפו הפרטי עם התווית "משימה-מהדף". איתן אוסף
#     אותם עם team.py tasks. משימה היא בקשה, לא אישור לשום הוצאה.
#
# משתני סביבה (ב-DigitalOcean; מתן מזין בעצמו, לעולם לא בקובץ):
#   HUB_ALLOWED_EMAILS  מיילים מורשים, מופרדים בפסיק (חובה - בלי זה אף אחד לא נכנס)
#   GITHUB_TOKEN        טוקן fine-grained: הריפו הזה בלבד, Issues קריאה וכתיבה (רק לתיבה)
#   GITHUB_REPO         ברירת מחדל MatanNavon2024/Marketing-For-Madpesa
#   HUB_PUBLIC_URL      ברירת מחדל https://hub.madpesa.co.il
#   MADPESA_APP_URL     ברירת מחדל https://app.madpesa.co.il
#   PORT                ברירת מחדל 8080
# בדיקה מקומית בלבד: HUB_DEV_USER=<מייל> עוקף את בדיקת הכניסה - ורק כשהשרת מאזין ל-127.0.0.1.
#
# ספריית התקן בלבד. לא כותב ללוג עוגיות, טוקנים או גוף בקשות.

import hashlib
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

ROOT = (Path(__file__).resolve().parent.parent / "clients" / "Madpesa").resolve()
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
MAX_BODY = 8 * 1024
TASK_TEXT_MAX = 2000

if DEV_USER and BIND != "127.0.0.1":
    sys.exit("HUB_DEV_USER מותר רק עם HUB_BIND=127.0.0.1 (בדיקה מקומית)")

_cache = {}
_cache_lock = threading.Lock()


# ---------- כניסה ----------

def session_cookies(header):
    """רק עוגיות ה-session של NextAuth (כולל חלקים .0/.1). שאר העוגיות לא נשלחות הלאה."""
    out = []
    for part in (header or "").split(";"):
        name, _, value = part.strip().partition("=")
        if SESSION_COOKIE.match(name) and value:
            out.append(f"{name}={value}")
    return "; ".join(sorted(out))


def check_user(cookie_header):
    """('ok', מייל) / ('signin', None) / ('denied', מייל) / ('error', None)."""
    if DEV_USER:
        return ("ok", DEV_USER) if DEV_USER in ALLOWED else ("denied", DEV_USER)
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

    def gate(self):
        """מחזיר מייל אם מותר; אחרת כבר ענה ומחזיר None."""
        status, email = check_user(self.headers.get("Cookie"))
        if status == "ok":
            return email
        if status == "signin":
            back = PUBLIC_URL + self.path
            self.redirect(f"{APP_URL}/auth/signin?callbackUrl={urllib.parse.quote(back, safe='')}")
        elif status == "denied":
            self.send(403, page("אין גישה",
                                f"<p>החשבון <b dir=\"ltr\">{html.escape(email or '')}</b> לא מורשה לראות את הדפים האלה.</p>"
                                f"<p><a href=\"{APP_URL}/api/auth/logout\">יציאה וכניסה עם חשבון אחר</a></p>"))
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

    def do_POST(self):
        path = urllib.parse.urlsplit(self.path).path
        if path != "/api/tasks":
            return self.send(404, b'{"error":"not found"}', "application/json")
        origin = self.headers.get("Origin", "")
        if origin and origin.rstrip("/") != PUBLIC_URL and not DEV_USER:
            return self.send(403, b'{"error":"origin"}', "application/json")
        status, email = check_user(self.headers.get("Cookie"))
        if status != "ok":
            return self.send(401 if status == "signin" else 403, json.dumps({"error": status}).encode(), "application/json")
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        if not 0 < n <= MAX_BODY or "application/json" not in self.headers.get("Content-Type", ""):
            return self.send(400, b'{"error":"bad request"}', "application/json")
        try:
            d = json.loads(self.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return self.send(400, b'{"error":"bad json"}', "application/json")
        text = str(d.get("text") or "").strip()
        kind = d.get("kind") if d.get("kind") in ("task", "question") else "task"
        to = d.get("to") if re.fullmatch(r"[a-z][a-z-]{1,30}", str(d.get("to") or "")) else "manager"
        if not text or len(text) > TASK_TEXT_MAX:
            return self.send(400, json.dumps({"error": "הטקסט ריק או ארוך מדי"}, ensure_ascii=False).encode(), "application/json")
        if not TOKEN:
            return self.send(503, json.dumps({"error": "התיבה אונליין עוד לא מחוברת (חסר GITHUB_TOKEN)"}, ensure_ascii=False).encode(),
                             "application/json")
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
                issue = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            sys.stderr.write(f"github issue create failed: {e.code}\n")
            return self.send(502, json.dumps({"error": f"GitHub החזיר {e.code}"}, ensure_ascii=False).encode(), "application/json")
        except (urllib.error.URLError, OSError, ValueError):
            return self.send(502, json.dumps({"error": "אין חיבור ל-GitHub"}, ensure_ascii=False).encode(), "application/json")
        self.send(201, json.dumps({"ok": True, "number": issue.get("number")}).encode(), "application/json")


def main():
    if not ALLOWED:
        sys.stderr.write("אזהרה: HUB_ALLOWED_EMAILS ריק - אף אחד לא ייכנס.\n")
    if not ROOT.is_dir():
        sys.exit(f"לא נמצאה התיקייה {ROOT}")
    srv = ThreadingHTTPServer((BIND, PORT), Hub)
    srv.daemon_threads = True
    sys.stderr.write(f"madpesa-hub מאזין ב-{BIND}:{PORT}, מגיש את {ROOT.name}, {len(ALLOWED)} מיילים מורשים\n")
    srv.serve_forever()


if __name__ == "__main__":
    main()
