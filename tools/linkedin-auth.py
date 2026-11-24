#!/usr/bin/env python3
# התחברות לינקדאין (OAuth) לדף החברה של מדפסה - חלק מכלי הפרסום הנעול tools/linkedin-organic.py.
# הכלי הזה לא מפרסם כלום: הוא רק מקבל מלינקדאין מפתח גישה ושומר אותו ב-.env, בלי להדפיס אותו.
#
# שימוש:
#   python3 tools/linkedin-auth.py            ← נפתח דפדפן, מתן מאשר בלינקדאין, המפתחות נשמרים ב-.env
#   python3 tools/linkedin-auth.py refresh    ← חידוש המפתח עם LINKEDIN_REFRESH_TOKEN (בלי דפדפן)
#   python3 tools/linkedin-auth.py status     ← מה קיים ב-.env ועד מתי בתוקף (בלי ערכים)
#
# לפני הפעם הראשונה (docs/linkedin-publishing.md, שלב א׳): באפליקציה ב-LinkedIn Developers, בלשונית Auth,
# מוסיפים את כתובת החזרה http://localhost:8765/callback (פורט אחר: LINKEDIN_REDIRECT_PORT ב-.env).
#
# מה נכתב ל-.env: LINKEDIN_ACCESS_TOKEN, LINKEDIN_REFRESH_TOKEN (סודיים - לא מודפסים לעולם),
# ו-LINKEDIN_TOKEN_EXPIRES_AT / LINKEDIN_REFRESH_EXPIRES_AT (תאריכים, לא סודיים).
#
# קודי יציאה: 0 תקין · 1 שגיאה · 2 שימוש שגוי

import argparse
import datetime as dt
import http.server
import json
import os
import re
import secrets
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"
OAUTH = "https://www.linkedin.com/oauth/v2"
SCOPES = ["w_organization_social", "r_organization_social"]
TZ = ZoneInfo("Asia/Jerusalem")
LOGIN_TIMEOUT_SECONDS = 300
SECRET_KEYS = ("LINKEDIN_ACCESS_TOKEN", "LINKEDIN_REFRESH_TOKEN", "LINKEDIN_CLIENT_SECRET")


def load_env():
    """אותה שיטה כמו tools/meta-organic.py. לא מדפיס ערכים."""
    env = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$", line)
            if m:
                value = re.sub(r"^[\"']|[\"']$", "", m.group(2))
                if value:
                    env[m.group(1)] = value
    return env


def require_env(env, keys):
    missing = [k for k in keys if not env.get(k)]
    if missing:
        sys.exit(f"❌ חסרים ב-.env: {', '.join(missing)}. מתן מכניס אותם בעצמו (docs/linkedin-publishing.md, שלב א׳).")


def write_env(values):
    """מעדכן או מוסיף שורות KEY=value ב-.env בלי לגעת בשאר, בכתיבה אטומית ועם הרשאות 600. לא מדפיס ערכים."""
    lines = ENV_PATH.read_text(encoding="utf-8").splitlines() if ENV_PATH.exists() else []
    done = set()
    for i, line in enumerate(lines):
        m = re.match(r"^\s*([A-Z0-9_]+)\s*=", line)
        if m and m.group(1) in values:
            lines[i] = f"{m.group(1)}={values[m.group(1)]}"
            done.add(m.group(1))
    missing = [k for k in values if k not in done]
    if missing:
        if lines and lines[-1].strip():
            lines.append("")
        if not any("LinkedIn" in ln for ln in lines):
            lines.append("# ===== LinkedIn - נכתב ע\"י tools/linkedin-auth.py =====")
        lines += [f"{k}={values[k]}" for k in missing]
    tmp = ENV_PATH.with_suffix(".tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, ENV_PATH)


def post_form(url, fields):
    data = urllib.parse.urlencode(fields).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode("utf-8"))
        except ValueError:
            err = {}
        sys.exit(f"❌ לינקדאין דחה את הבקשה: {err.get('error_description') or err.get('error') or f'HTTP {e.code}'}")
    except urllib.error.URLError as e:
        sys.exit(f"❌ אין חיבור ללינקדאין: {e.reason}")


def save_tokens(tok, refreshing=False):
    """שומר את התשובה של לינקדאין ב-.env ומדפיס רק תאריכים. בחידוש בלי מפתח חידוש חדש - הקיים נשאר כמו שהוא."""
    if not tok.get("access_token"):
        sys.exit("❌ לינקדאין לא החזיר מפתח גישה.")
    now = dt.datetime.now(TZ)
    values = {"LINKEDIN_ACCESS_TOKEN": tok["access_token"],
              "LINKEDIN_TOKEN_EXPIRES_AT": (now + dt.timedelta(seconds=int(tok.get("expires_in", 0)))).isoformat(timespec="minutes")}
    if tok.get("refresh_token"):
        values["LINKEDIN_REFRESH_TOKEN"] = tok["refresh_token"]
        values["LINKEDIN_REFRESH_EXPIRES_AT"] = (now + dt.timedelta(seconds=int(tok.get("refresh_token_expires_in", 0)))).isoformat(timespec="minutes")
    write_env(values)
    granted = set((tok.get("scope") or "").replace(",", " ").split())
    print(f"✅ המפתח נשמר ב-.env (לא מוצג). בתוקף עד {values['LINKEDIN_TOKEN_EXPIRES_AT'][:16].replace('T', ' ')}.")
    if "LINKEDIN_REFRESH_EXPIRES_AT" in values:
        print(f"   מפתח החידוש בתוקף עד {values['LINKEDIN_REFRESH_EXPIRES_AT'][:10]} - הכלי מחדש לבד לפני שהמפתח פג.")
    elif not refreshing:
        print("   ⚠️ לינקדאין לא נתן מפתח חידוש - בעוד כחודשיים צריך להריץ את הכלי הזה שוב.")
    if granted and not set(SCOPES) <= granted:
        print(f"   ⚠️ ההרשאות שהתקבלו: {', '.join(sorted(granted))}. חסר: {', '.join(sorted(set(SCOPES) - granted))}.")
    return 0


def cmd_login(env):
    require_env(env, ("LINKEDIN_CLIENT_ID", "LINKEDIN_CLIENT_SECRET"))
    port = int(env.get("LINKEDIN_REDIRECT_PORT", "8765"))
    redirect = f"http://localhost:{port}/callback"
    state = secrets.token_urlsafe(24)
    result = {}
    done = threading.Event()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            if u.path != "/callback":
                self.send_response(404)
                self.end_headers()
                return
            q = urllib.parse.parse_qs(u.query)
            if q.get("state", [""])[0] != state:
                result["error"] = "state לא תואם - ייתכן שזו לא הבקשה שלנו"
            elif "error" in q:
                result["error"] = q.get("error_description", q["error"])[0]
            else:
                result["code"] = q.get("code", [""])[0]
            ok = "code" in result
            page = ("<h2>מעולה - אפשר לסגור את החלון ולחזור למחשב.</h2>" if ok
                    else f"<h2>ההתחברות לא הצליחה: {result.get('error', '')}</h2>")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(f'<!doctype html><html dir="rtl" lang="he"><meta charset="utf-8"><body style="font-family:sans-serif;padding:40px">{page}</body></html>'.encode("utf-8"))
            done.set()

        def log_message(self, *_):   # בלי הדפסה של הבקשה (יש בה את הקוד)
            pass

    try:
        server = http.server.HTTPServer(("127.0.0.1", port), Handler)
    except OSError:
        sys.exit(f"❌ הפורט {port} תפוס. אפשר לבחור אחר עם LINKEDIN_REDIRECT_PORT ב-.env (ולעדכן גם באפליקציה בלינקדאין).")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"{OAUTH}/authorization?" + urllib.parse.urlencode({
        "response_type": "code", "client_id": env["LINKEDIN_CLIENT_ID"], "redirect_uri": redirect,
        "state": state, "scope": " ".join(SCOPES)})
    print("🔐 נפתח דפדפן לאישור בלינקדאין. מתחברים עם החשבון שמנהל את דף החברה של מדפסה, ולוחצים Allow.")
    print(f"   אם הדפדפן לא נפתח - מעתיקים את הכתובת הזו:\n   {url}")
    webbrowser.open(url)
    finished = done.wait(LOGIN_TIMEOUT_SECONDS)
    server.shutdown()
    if not finished:
        sys.exit(f"❌ לא התקבלה תשובה תוך {LOGIN_TIMEOUT_SECONDS // 60} דקות. מריצים שוב.")
    if "code" not in result:
        sys.exit(f"❌ {result.get('error', 'ההתחברות לא הצליחה')}")
    tok = post_form(f"{OAUTH}/accessToken", {
        "grant_type": "authorization_code", "code": result["code"], "redirect_uri": redirect,
        "client_id": env["LINKEDIN_CLIENT_ID"], "client_secret": env["LINKEDIN_CLIENT_SECRET"]})
    return save_tokens(tok)


def cmd_refresh(env):
    require_env(env, ("LINKEDIN_CLIENT_ID", "LINKEDIN_CLIENT_SECRET", "LINKEDIN_REFRESH_TOKEN"))
    tok = post_form(f"{OAUTH}/accessToken", {
        "grant_type": "refresh_token", "refresh_token": env["LINKEDIN_REFRESH_TOKEN"],
        "client_id": env["LINKEDIN_CLIENT_ID"], "client_secret": env["LINKEDIN_CLIENT_SECRET"]})
    return save_tokens(tok, refreshing=True)


def cmd_status(env):
    for k in ("LINKEDIN_CLIENT_ID", "LINKEDIN_CLIENT_SECRET", "LINKEDIN_ORG_ID", "LINKEDIN_ACCESS_TOKEN", "LINKEDIN_REFRESH_TOKEN"):
        print(f"{'✅' if env.get(k) else '❌'} {k}" + ("" if env.get(k) else " - חסר"))
    now = dt.datetime.now(TZ)
    for k, label in (("LINKEDIN_TOKEN_EXPIRES_AT", "מפתח הגישה"), ("LINKEDIN_REFRESH_EXPIRES_AT", "מפתח החידוש")):
        if env.get(k):
            try:
                t = dt.datetime.fromisoformat(env[k])
                days = (t - now).days
                print(f"   {label} בתוקף עד {env[k][:16].replace('T', ' ')} ({'פג!' if t < now else f'עוד {days} ימים'})")
            except ValueError:
                print(f"   {label}: תאריך לא תקין ב-{k}")
    return 0


def main():
    ap = argparse.ArgumentParser(description="התחברות לינקדאין (OAuth) - שומר מפתחות ב-.env בלי להדפיס אותם")
    ap.add_argument("cmd", nargs="?", default="login", choices=["login", "refresh", "status"])
    args = ap.parse_args()
    env = load_env()
    sys.exit({"login": cmd_login, "refresh": cmd_refresh, "status": cmd_status}[args.cmd](env))


if __name__ == "__main__":
    main()
