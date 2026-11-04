# חיבור משותף ל-Supabase (REST בלבד, stdlib) - ל-hook, ל-runner, ל-check ולשרת ה-hub.
# המפתחות נקראים מהסביבה, ואם אין - רק שני המפתחות האלה מתוך .env (לא טוענים את שאר הקובץ).
# לעולם לא מדפיסים אותם.

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEYS = ("SUPABASE_URL", "SUPABASE_SERVICE_KEY")


def _from_dotenv():
    out = {}
    try:
        for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
            k, sep, v = line.partition("=")
            if sep and k.strip() in KEYS:
                out[k.strip()] = v.strip().strip('"').strip("'")
    except OSError:
        pass
    return out


def config():
    env = {k: os.environ.get(k, "") for k in KEYS}
    if not all(env.values()):
        env.update({k: v for k, v in _from_dotenv().items() if not env.get(k)})
    if not all(env.values()):
        return None
    url = env["SUPABASE_URL"].strip().rstrip("/")
    if url.endswith("/rest/v1"):   # מדביקים לפעמים את כתובת ה-API במקום כתובת הפרויקט
        url = url[: -len("/rest/v1")]
    return url, env["SUPABASE_SERVICE_KEY"].strip()


class SupaError(Exception):
    pass


def rest(method, table, query=None, body=None, prefer=None, timeout=5, cfg=None):
    """קריאה ל-PostgREST. מחזיר את ה-JSON (או None). זורק SupaError על כל כשל."""
    cfg = cfg or config()
    if not cfg:
        raise SupaError("Supabase לא מוגדר (SUPABASE_URL / SUPABASE_SERVICE_KEY)")
    url, key = cfg
    q = ("?" + urllib.parse.urlencode(query, safe="*,.()")) if query else ""
    headers = {"apikey": key, "Content-Type": "application/json"}
    if key.startswith("eyJ"):   # מפתח ישן (JWT) גם ב-Authorization. החדש (sb_secret_...) - רק ב-apikey
        headers["Authorization"] = f"Bearer {key}"
    if prefer:
        headers["Prefer"] = prefer
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
    req = urllib.request.Request(f"{url}/rest/v1/{table}{q}", data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        raise SupaError(f"{e.code} {e.read()[:200].decode(errors='replace')}") from None
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise SupaError(str(e)[:200]) from None
    return json.loads(raw) if raw else None


def upsert_agent(row, **kw):
    return rest("POST", "agents", {"on_conflict": "name"}, row, "resolution=merge-duplicates,return=minimal", **kw)


def add_event(row, **kw):
    return rest("POST", "agent_events", None, row, "return=minimal", **kw)


def storage(method, path, body=None, ctype=None, timeout=60, cfg=None):
    """Supabase Storage (קבצים). path = "<דלי>/<נתיב>". GET מחזיר bytes; POST/DELETE מחזירים את ה-JSON (או None).
    בשימוש הסטודיו (דלי studio, פרטי) - רק עם ה-service key, כמו הטבלאות."""
    cfg = cfg or config()
    if not cfg:
        raise SupaError("Supabase לא מוגדר (SUPABASE_URL / SUPABASE_SERVICE_KEY)")
    url, key = cfg
    headers = {"apikey": key, "Authorization": f"Bearer {key}"}
    if ctype:
        headers["Content-Type"] = ctype
    if method == "POST":
        headers["x-upsert"] = "true"
    req = urllib.request.Request(f"{url}/storage/v1/object/{path}", data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        raise SupaError(f"{e.code} {e.read()[:200].decode(errors='replace')}") from None
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise SupaError(str(e)[:200]) from None
    if method == "GET":
        return raw
    return json.loads(raw) if raw else None
