# הזמנות אונליין - הקיוסק ומסך המטבח (docs/orders.md). נטען ע"י hub_server/server.py.
#
# מי מדבר עם מה:
#   הקיוסק (דף סטטי ב-go.madpesa.co.il, בטלפון של הלקוח או בטאבלט על הדלפק)
#       GET  /api/order/menu?client=<slug>   התפריט, "פתוח עכשיו?", אופן התשלום
#       POST /api/order                      הזמנה חדשה ← מספר הזמנה + token אקראי למעקב
#       GET  /api/order?t=<token>            מצב ההזמנה (הדף של הלקוח שואל כל כמה שניות)
#       POST /api/order/pay                  "תשלום לדוגמה" - רק כש-pay_mode של הלקוח הוא demo
#   מסך המטבח (הדף hub_server/kitchen.html, נפתח בקישור סודי /k/<kitchen_token> - בלי כניסה, כמו /s/<token>)
#       GET  /api/kitchen?k=<token>          ההזמנות הפתוחות של היום
#       POST /api/kitchen                    שינוי מצב: חדשה / בהכנה / מוכנה / בהשהייה / נמסרה / ביטול / שולם בקופה
#
# כללים:
#   - המחיר מחושב כאן בלבד, מתוך clients/<לקוח>/order/menu.json. הדפדפן שולח רק מזהי מנות, כמויות ובחירות.
#   - השרת לא רואה ולא שומר פרטי אשראי. סליקה אמיתית (pay_mode: card) תהיה דף תשלום של חברת הסליקה - עוד לא מחובר.
#   - הנתיבים הציבוריים: רק מהדפים שלנו (Origin, כמו /api/lead), גוף קטן, רשימת שדות סגורה, honeypot והגבלת קצב.
#   - הזמנה נשמרת בטבלת orders ב-Supabase (live/schema_orders.sql). בבדיקה מקומית בלי Supabase - בזיכרון בלבד.
#
# הגדרות הלקוח - ב-client.json:  "orders": {"live": true, "menu": "order/menu.json", "pay_mode": "counter", "kitchen_token": "..."}
#   live: בלי true הכל תצוגה מקדימה - הדפים נפתחים ומדגימים בדפדפן, והשרת לא שומר הזמנות ולא נוגע במסד (is_live).
#   pay_mode: counter = משלמים בקופה באיסוף (ההזמנה נכנסת למטבח מיד) · demo = תשלום לדוגמה (בדיקות) · card = סליקה (בהמשך)

import datetime as dt
import hmac
import json
import os
import re
import secrets
import threading
import time
import urllib.parse

import supa

MAX_BODY = 8 * 1024
MAX_LINES, MAX_QTY, MAX_UNITS = 30, 20, 60
RATE_MAX, RATE_WINDOW = 40, 600            # הזמנות לכתובת IP ב-10 דקות (וייפיי של בית הקפה = כתובת אחת לכולם)
PLACES = ("takeaway", "dinein")
SOURCES = ("phone", "kiosk")
PAY_MODES = ("counter", "demo", "card")
OPEN_STATUSES = ("new", "preparing", "ready", "hold")      # ארבע העמודות של לוח המטבח
KITCHEN_STATUSES = OPEN_STATUSES + ("done", "cancelled")
# מצב יעד ← מאילו מצבים מותר להגיע אליו. בין ארבע העמודות עוברים חופשי (גרירה בלוח); "נמסרה" אפשר להחזיר ל"מוכן".
MOVES = {
    "new": ("preparing", "ready", "hold"),
    "preparing": ("new", "ready", "hold"),
    "ready": ("new", "preparing", "hold", "done"),
    "hold": ("new", "preparing", "ready"),
    "done": OPEN_STATUSES,
    "cancelled": OPEN_STATUSES,
}
TOKEN_RE = re.compile(r"[A-Za-z0-9_-]{16,64}")
ID_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,40}")
PHONE_RE = re.compile(r"0\d{8,9}")
FIELDS = ("id,client,token,number,day,created_at,updated_at,status,place,source,name,phone,note,items,total_ils,"
          "pay_mode,paid,paid_at,ready_at,done_at")

_cfg = {"origin_ok": lambda o: False, "ip_hash": lambda ip: ip, "dev": False, "tz": dt.timezone(dt.timedelta(hours=2)), "reg": None}
_menus = {}                 # נתיב -> (mtime, תפריט)
_hits, _lock = {}, threading.Lock()
_mem = {"rows": [], "seq": 0}     # בדיקה מקומית בלי Supabase


def setup(origin_ok, ip_hash, dev, tz, reg):
    _cfg.update(origin_ok=origin_ok, ip_hash=ip_hash, dev=bool(dev), tz=tz, reg=reg)


# ---------- הגדרות ותפריט ----------

def settings(client):
    """הגדרות ההזמנות של הלקוח, או None כשאין לו קיוסק."""
    s = (client.data or {}).get("orders") if client is not None else None
    if not isinstance(s, dict) or s.get("pay_mode") not in PAY_MODES:
        return None
    if _cfg["dev"] and os.environ.get("ORDERS_DEV_PAY_MODE") in PAY_MODES:      # בדיקה מקומית בלבד: לנסות את "תשלום לדוגמה"
        return dict(s, pay_mode=os.environ["ORDERS_DEV_PAY_MODE"])
    return s


def is_live(client):
    """האם הלקוח באמת מקבל הזמנות. בלי "live": true ב-client.json הכל תצוגה מקדימה: הקיוסק והלוח נפתחים ומדגימים
    בתוך הדפדפן, והשרת לא שומר ולא קורא שום הזמנה (לא צריך את טבלת orders). בבדיקה מקומית: חי, אלא אם ORDERS_DEV_PREVIEW=1."""
    s = settings(client)
    if s is None:
        return False
    if _cfg["dev"]:
        return os.environ.get("ORDERS_DEV_PREVIEW") != "1"
    return s.get("live") is True


def load_menu(client):
    s = settings(client)
    if s is None:
        return None
    f = (client.dir / str(s.get("menu") or "order/menu.json")).resolve()
    try:
        f.relative_to(client.dir.resolve())
        mtime = f.stat().st_mtime
    except (OSError, ValueError):
        return None
    hit = _menus.get(str(f))
    if hit and hit[0] == mtime:
        return hit[1]
    try:
        menu = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    _menus[str(f)] = (mtime, menu)
    return menu


def il_now():
    return dt.datetime.now(_cfg["tz"]).replace(tzinfo=None)


def open_state(menu, now=None):
    """(פתוח עכשיו?, שעות היום כטקסט או ''). יום שלא מופיע ב-hours = סגור."""
    now = now or il_now()
    span = (menu.get("hours") or {}).get(str((now.weekday() + 1) % 7))     # אצלנו 0 = ראשון
    if not span or len(span) != 2:
        return False, ""
    return span[0] <= now.strftime("%H:%M") < span[1], f"{span[0]}-{span[1]}"


def public_menu(client, menu):
    is_open, today = open_state(menu)
    return {
        "client": client.slug, "name": client.title, "tagline": client.tagline,
        "open": is_open or _cfg["dev"], "hours_today": today, "pay_mode": settings(client)["pay_mode"],
        "preview": not is_live(client),
        "prep_minutes": menu.get("prep_minutes") or 10, "options": menu.get("options") or {},
        "categories": [{"id": c["id"], "name": c["name"], "note": c.get("note") or "", "img": c.get("img") or "",
                        "items": [{k: i[k] for k in ("id", "name", "desc", "price", "options", "off", "img") if k in i}
                                  for i in c.get("items") or []]}
                       for c in menu.get("categories") or []],
    }


# ---------- בדיקת ההזמנה ----------

def _text(v, n):
    if v is None or isinstance(v, (dict, list)):
        return ""
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]+", " ", str(v))).strip()[:n]


def _phone(v):
    p = re.sub(r"[^\d+]", "", _text(v, 30))
    if p.startswith("+972"):
        p = "0" + p[4:]
    return p if PHONE_RE.fullmatch(p) else ""


def build(client, menu, d):
    """מהגוף שהדפדפן שלח לשורה מוכנה לשמירה. מחזיר (שורה, None) או (None, הודעת שגיאה בעברית).
    בוט (honeypot מלא) או גוף שבור - (None, "")."""
    if not isinstance(d, dict) or _text(d.get("website"), 10):
        return None, ""
    place = d.get("place") if d.get("place") in PLACES else "takeaway"
    source = d.get("source") if d.get("source") in SOURCES else "phone"
    name = _text(d.get("name"), 40)
    if len(name) < 2:
        return None, "חסר שם להזמנה"
    phone = _phone(d.get("phone"))
    if not phone and (source == "phone" or _text(d.get("phone"), 30)):
        return None, "מספר הטלפון לא תקין"
    raw = d.get("items")
    if not isinstance(raw, list) or not 0 < len(raw) <= MAX_LINES:
        return None, "ההזמנה ריקה"
    items = {i["id"]: i for c in menu.get("categories") or [] for i in c.get("items") or []}
    groups = menu.get("options") or {}
    lines, total, units = [], 0, 0
    for r in raw:
        if not isinstance(r, dict):
            return None, "ההזמנה לא תקינה"
        item = items.get(str(r.get("id") or ""))
        try:
            qty = int(r.get("qty"))
        except (TypeError, ValueError):
            qty = 0
        if item is None or not 0 < qty <= MAX_QTY:
            return None, "אחת המנות לא נמצאה בתפריט. כדאי לרענן את הדף"
        if item.get("off"):
            return None, f"{item['name']} אזל להיום"
        chosen = r.get("opts") if isinstance(r.get("opts"), dict) else {}
        unit, opts = item["price"], []
        for gid in item.get("options") or []:
            g = groups.get(gid) or {}
            choices = g.get("choices") or []
            pick = next((c for c in choices if c["id"] == str(chosen.get(gid) or "")), choices[0] if choices else None)
            if pick is None:
                continue
            unit += pick.get("add") or 0
            opts.append({"group": gid, "label": g.get("name") or "", "choice": pick["id"], "name": pick["name"],
                         "add": pick.get("add") or 0, "default": pick is choices[0]})
        units += qty
        total += unit * qty
        lines.append({"id": item["id"], "name": item["name"], "qty": qty, "unit": unit, "sum": unit * qty, "opts": opts})
    if units > MAX_UNITS:
        return None, "הזמנה גדולה מדי להזמנה אונליין. נשמח לקבל אותה בטלפון"
    pay_mode = settings(client)["pay_mode"]
    if pay_mode == "card":
        return None, "התשלום בכרטיס עוד לא מחובר"
    now = il_now()
    return {
        "client": client.slug, "token": secrets.token_urlsafe(18), "day": now.strftime("%Y-%m-%d"),
        "status": "new" if pay_mode == "counter" else "awaiting_payment", "place": place, "source": source,
        "name": name, "phone": phone or None, "note": _text(d.get("note"), 200) or None,
        "items": lines, "total_ils": total, "pay_mode": pay_mode, "paid": False,
    }, None


# ---------- שמירה ----------

def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def storage_ready():
    return bool(supa.config()) or _cfg["dev"]


def _use_mem():
    return not supa.config()


def insert(row):
    """שומר הזמנה עם המספר הבא של היום. המספר ייחודי ליום (אינדקס) - בהתנגשות מנסים שוב."""
    for _ in range(4):
        if _use_mem():
            with _lock:
                today = [r["number"] for r in _mem["rows"] if r["client"] == row["client"] and r["day"] == row["day"]]
                _mem["seq"] += 1
                full = dict(row, id=_mem["seq"], number=max(today or [0]) + 1, created_at=now_iso(), updated_at=now_iso(),
                            paid_at=None, ready_at=None, done_at=None)
                _mem["rows"].append(full)
                return dict(full)
        last = supa.rest("GET", "orders", {"select": "number", "client": f"eq.{row['client']}", "day": f"eq.{row['day']}",
                                           "order": "number.desc", "limit": "1"})
        try:
            got = supa.rest("POST", "orders", None, dict(row, number=(last[0]["number"] if last else 0) + 1), "return=representation")
            return got[0]
        except supa.SupaError as e:
            if not str(e).startswith("409"):
                raise
    raise supa.SupaError("order number collision")


def by_token(token):
    if _use_mem():
        with _lock:
            return next((dict(r) for r in _mem["rows"] if r["token"] == token), None)
    rows = supa.rest("GET", "orders", {"select": FIELDS, "token": f"eq.{token}", "limit": "1"})
    return rows[0] if rows else None


def update(client_slug, where, allowed, patch):
    """עדכון הזמנה אחת, רק אם היא במצב מותר. where = ("id", 5) או ("token", "..."). מחזיר את השורה או None."""
    patch = dict(patch, updated_at=now_iso())
    if _use_mem():
        with _lock:
            for r in _mem["rows"]:
                if r["client"] == client_slug and r[where[0]] == where[1] and r["status"] in allowed:
                    r.update(patch)
                    return dict(r)
        return None
    rows = supa.rest("PATCH", "orders", {where[0]: f"eq.{where[1]}", "client": f"eq.{client_slug}",
                                         "status": f"in.({','.join(allowed)})"}, patch, "return=representation")
    return rows[0] if rows else None


def kitchen_rows(client_slug):
    """ההזמנות של אתמול והיום שהמטבח צריך לראות (בלי כאלה שמחכות לתשלום), מהישנה לחדשה."""
    since = (il_now() - dt.timedelta(days=1)).strftime("%Y-%m-%d")
    if _use_mem():
        with _lock:
            return [dict(r) for r in _mem["rows"] if r["client"] == client_slug and r["day"] >= since
                    and r["status"] in KITCHEN_STATUSES]
    return supa.rest("GET", "orders", {"select": FIELDS, "client": f"eq.{client_slug}", "day": f"gte.{since}",
                                       "status": f"in.({','.join(KITCHEN_STATUSES)})", "order": "created_at.asc", "limit": "300"})


# ---------- מה חוזר לדפדפן ----------

def customer_view(row, menu):
    return {
        "token": row["token"], "number": row["number"], "status": row["status"], "place": row["place"],
        "name": row["name"], "total": float(row["total_ils"]), "pay_mode": row["pay_mode"], "paid": bool(row["paid"]),
        "created_at": row["created_at"], "ready_at": row.get("ready_at"), "prep_minutes": (menu or {}).get("prep_minutes") or 10,
        "items": [{"name": l["name"], "qty": l["qty"], "sum": l["sum"],
                   "opts": [o["name"] for o in l.get("opts") or [] if not o.get("default")]} for l in row["items"]],
    }


def kitchen_view(row):
    return {
        "id": row["id"], "number": row["number"], "status": row["status"], "place": row["place"], "source": row["source"],
        "name": row["name"], "phone": row.get("phone") or "", "note": row.get("note") or "",
        "total": float(row["total_ils"]), "pay_mode": row["pay_mode"], "paid": bool(row["paid"]),
        "created_at": row["created_at"], "ready_at": row.get("ready_at"), "done_at": row.get("done_at"), "day": row["day"],
        "items": [{"name": l["name"], "qty": l["qty"],
                   "opts": [o["name"] for o in l.get("opts") or [] if not o.get("default")]} for l in row["items"]],
    }


# ---------- הנתיבים ----------

def _rate_ok(key):
    now = time.time()
    with _lock:
        if len(_hits) > 2000:
            for k in [k for k, v in _hits.items() if not v or v[-1] < now - RATE_WINDOW]:
                _hits.pop(k, None)
        hits = [t for t in _hits.get(key, []) if t > now - RATE_WINDOW]
        ok = len(hits) < RATE_MAX
        if ok:
            hits.append(now)
        _hits[key] = hits
        return ok


def _cors(origin):
    return {"Access-Control-Allow-Origin": origin, "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type", "Access-Control-Max-Age": "86400", "Vary": "Origin"}


def _json(h, code, obj, headers=None):
    h.send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", headers)


def _body(h, headers=None):
    try:
        n = int(h.headers.get("Content-Length") or 0)
    except ValueError:
        n = 0
    if not 0 < n <= MAX_BODY:
        _json(h, 413, {"error": "הבקשה גדולה מדי"}, headers)
        return None
    try:
        d = json.loads(h.rfile.read(n).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        _json(h, 400, {"error": "בקשה לא תקינה"}, headers)
        return None
    if not isinstance(d, dict):
        _json(h, 400, {"error": "בקשה לא תקינה"}, headers)
        return None
    return d


def _public_gate(h):
    """הנתיבים של הקיוסק: רק מהדפים שלנו. מחזיר את כותרות ה-CORS, או None אחרי שכבר ענה."""
    origin = h.headers.get("Origin", "")
    if not _cfg["origin_ok"](origin):
        h.send(403, b'{"error":"origin"}', "application/json")
        return None
    return _cors(origin)


def _client_with_orders(h, slug, headers):
    client = _cfg["reg"].by_slug(slug) if ID_RE.fullmatch(slug or "") else None
    menu = load_menu(client) if client is not None else None
    if menu is None:
        _json(h, 404, {"error": "אין כאן הזמנות אונליין"}, headers)
        return None, None
    return client, menu


def kitchen_client(token):
    """הלקוח לפי הקישור הסודי של המטבח. משווים לכל הלקוחות בזמן קבוע."""
    hit = None
    for c in _cfg["reg"].all_clients():
        s = settings(c)
        t = str((s or {}).get("kitchen_token") or "")
        if len(t) >= 20 and hmac.compare_digest(t.encode(), (token or "").encode()):
            hit = c
    return hit


def handles(path):
    return path in ("/api/order", "/api/order/menu", "/api/order/pay")


def options(h, path):
    cors = _public_gate(h)
    if cors is not None:
        h.send(204, headers=cors)


def get(h, path, query):
    """GET של הקיוסק ושל המטבח. מחזיר True אם הנתיב שלנו (וכבר נענה)."""
    q = urllib.parse.parse_qs(query)
    if path == "/api/order/menu":
        cors = _public_gate(h)
        if cors is None:
            return True
        client, menu = _client_with_orders(h, (q.get("client") or [""])[0], cors)
        if client is not None:
            _json(h, 200, public_menu(client, menu), cors)
        return True
    if path == "/api/order":
        cors = _public_gate(h)
        if cors is None:
            return True
        token = (q.get("t") or [""])[0]
        if not TOKEN_RE.fullmatch(token):
            _json(h, 404, {"error": "ההזמנה לא נמצאה"}, cors)
            return True
        try:
            row = by_token(token)
        except supa.SupaError:
            _json(h, 502, {"error": "אין חיבור כרגע"}, cors)
            return True
        if row is None:
            _json(h, 404, {"error": "ההזמנה לא נמצאה"}, cors)
            return True
        _json(h, 200, customer_view(row, load_menu(_cfg["reg"].by_slug(row["client"]))), cors)
        return True
    if path == "/api/kitchen":
        client = kitchen_client((q.get("k") or [""])[0])
        if client is None:
            _json(h, 404, {"error": "הקישור לא פעיל"})
            return True
        menu = load_menu(client) or {}
        is_open, hours = open_state(menu)
        if not is_live(client):      # תצוגה מקדימה: הדף מדגים עם הזמנות לדוגמה בתוך הדפדפן. לא נוגעים במסד
            _json(h, 200, {"name": client.title, "open": is_open, "hours_today": hours, "pay_mode": settings(client)["pay_mode"],
                           "now": now_iso(), "preview": True, "orders": [], "closed": []})
            return True
        try:
            rows = kitchen_rows(client.slug)
        except supa.SupaError:
            _json(h, 502, {"error": "אין חיבור כרגע"})
            return True
        today = il_now().strftime("%Y-%m-%d")
        closed = [r for r in rows if r["status"] in ("done", "cancelled") and r["day"] == today][-30:]
        _json(h, 200, {"name": client.title, "open": is_open, "hours_today": hours, "pay_mode": settings(client)["pay_mode"],
                       "now": now_iso(), "orders": [kitchen_view(r) for r in rows if r["status"] in OPEN_STATUSES],
                       "closed": [kitchen_view(r) for r in closed]})
        return True
    return False


def post(h, path):
    """POST של הקיוסק ושל המטבח. מחזיר True אם הנתיב שלנו (וכבר נענה)."""
    if path == "/api/order":
        cors = _public_gate(h)
        if cors is None:
            return True
        d = _body(h, cors)
        if d is None:
            return True
        client, menu = _client_with_orders(h, str(d.get("client") or ""), cors)
        if client is None:
            return True
        if not is_live(client):
            _json(h, 409, {"error": "זו תצוגה מקדימה. ההזמנות עוד לא פעילות"}, cors)
            return True
        if not _rate_ok("o:" + _cfg["ip_hash"](h.client_ip())):
            _json(h, 429, {"error": "יותר מדי הזמנות מהרשת הזו. נסו שוב בעוד כמה דקות"}, cors)
            return True
        if not (open_state(menu)[0] or _cfg["dev"]):
            _json(h, 409, {"error": "אנחנו סגורים עכשיו. אפשר להזמין בשעות הפתיחה"}, cors)
            return True
        row, err = build(client, menu, d)
        if row is None:
            _json(h, 400, {"error": err or "ההזמנה לא תקינה"}, cors)
            return True
        if not storage_ready():
            _json(h, 503, {"error": "ההזמנות עוד לא מחוברות"}, cors)
            return True
        try:
            saved = insert(row)
        except supa.SupaError:
            h.log_error("order insert failed")
            _json(h, 502, {"error": "לא הצלחנו לשמור את ההזמנה. נסו שוב"}, cors)
            return True
        _json(h, 201, customer_view(saved, menu), cors)
        return True
    if path == "/api/order/pay":
        cors = _public_gate(h)
        if cors is None:
            return True
        d = _body(h, cors)
        if d is None:
            return True
        token = str(d.get("token") or "")
        try:
            row = by_token(token) if TOKEN_RE.fullmatch(token) else None
            if row is None or row["pay_mode"] != "demo":
                _json(h, 404, {"error": "אין תשלום פתוח להזמנה הזו"}, cors)
                return True
            paid = update(row["client"], ("token", token), ("awaiting_payment",),
                          {"status": "new", "paid": True, "paid_at": now_iso()}) or by_token(token)
        except supa.SupaError:
            _json(h, 502, {"error": "אין חיבור כרגע"}, cors)
            return True
        _json(h, 200, customer_view(paid, load_menu(_cfg["reg"].by_slug(paid["client"]))), cors)
        return True
    if path == "/api/kitchen":
        origin = h.headers.get("Origin", "")
        if origin and urllib.parse.urlsplit(origin).hostname != h.host():
            h.send(403, b'{"error":"origin"}', "application/json")
            return True
        d = _body(h)
        if d is None:
            return True
        client = kitchen_client(str(d.get("k") or ""))
        if client is None:
            _json(h, 404, {"error": "הקישור לא פעיל"})
            return True
        if not is_live(client):
            _json(h, 409, {"error": "זו תצוגה מקדימה. שום דבר לא נשמר"})
            return True
        action = str(d.get("action") or "")
        try:
            oid = int(d.get("id"))
        except (TypeError, ValueError):
            oid = 0
        if oid <= 0 or (action != "paid" and action not in MOVES):
            _json(h, 400, {"error": "בקשה לא תקינה"})
            return True
        if action == "paid":
            allowed, patch = OPEN_STATUSES + ("done",), {"paid": True, "paid_at": now_iso()}
        else:
            allowed, patch = MOVES[action], {"status": action}
            if action == "ready":
                patch["ready_at"] = now_iso()
            if action == "done":
                patch["done_at"] = now_iso()
        try:
            row = update(client.slug, ("id", oid), allowed, patch)
        except supa.SupaError:
            _json(h, 502, {"error": "אין חיבור כרגע"})
            return True
        if row is None:
            _json(h, 409, {"error": "ההזמנה כבר עודכנה ממסך אחר"})
            return True
        _json(h, 200, {"ok": True, "order": kitchen_view(row)})
        return True
    return False
