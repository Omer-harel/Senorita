#!/usr/bin/env python3
# פעולות של איתן מהממשק - הצד של המק (docs/eitan-actions.md, אושר ע"י מתן 18/11/2026).
#
# איתן (או סוכן אחר) מכין פעולה ופותח בקשה: python3 live/ask.py action landing|ads|activate ... ← שורה בטבלת actions (pending).
# activate (מ-26/11/2026): הפעלת קמפיין קיים דרך tools/meta-ads-control.py. הכרטיס מציג את הסכום מה-dry-run (check.expect),
#   והביצוע עובר --action <id>, שהכלי עצמו בודק מול השורה (אושרה, טרייה, אותם תאריכים, אותו סכום).
# ה-runner (live/runner.py, thread "actions") מריץ:
#   python3 live/actions.py tick     כל 20 שניות:
#       pending  ← dry-run של הכלי הנעול + טביעת אצבע של הקבצים ← ready (כרטיס במרכז האישורים) או invalid
#       approved ← (מתן לחץ "לאשר ולבצע" מאחורי הכניסה, רק עם המייל) טביעת האצבע לא השתנתה? dry-run טרי ←
#                  אותה פקודה עם --confirm ← push של הנתיבים של הפעולה בלבד ← done / failed / refused
#   python3 live/actions.py status   קריאה בלבד: הבקשות האחרונות
#
# זה סקריפט, לא סוכן. הוא מריץ רק את הכלים הנעולים, רק לסוגים שברשימה KINDS, רק עם פרמטרים שעברו בדיקה, ו---confirm רק
# לשורה שמתן אישר עכשיו. הכלים עצמם לא השתנו: התקרות, PAUSED והבדיקות שלהם בתוקף. סוכנים חסומים מהקובץ הזה (agents.json).

import argparse
import contextlib
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import supa  # noqa: E402
import clients  # noqa: E402
import studio  # noqa: E402  (push עם אינדקס זמני - רק הנתיבים של הפעולה, גם כשיש שינויים אחרים בתיקייה)

LANDING_TOOL = ROOT / "tools" / "publish-landing.py"
ADS_TOOL = ROOT / "tools" / "meta-upload.js"
GO_URL = "https://go.madpesa.co.il"
LEDGER = ROOT / "logs" / "actions-ledger.jsonl"

CAMPAIGN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,80}$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,60}$")
PLAN_RE = re.compile(r"^plan(-[a-z0-9-]{1,40})?\.json$")
RESERVED_SLUGS = {"public", "_static", "dist", "build", "index.html", "404.html", "robots.txt"}
EMAIL_RE = re.compile(r"^[^@\s:]+@[^@\s]+\.[^@\s]+$")

APPROVAL_MAX_MIN = 30        # אישור שהמק לא לקח תוך חצי שעה - פג (מתן לוחץ שוב אחרי בדיקה טרייה)
READY_MAX_H = 72             # כרטיס שלא נענה 3 ימים - פג, איתן פותח מחדש אם עדיין רלוונטי
STUCK_MIN = 30               # working יותר מזה - ה-runner נפל באמצע
LABEL = {"publish_landing": "פרסום דף נחיתה", "create_ads": "יצירת מודעות ב-Meta (מושהות)",
         "activate_ads": "הפעלת קמפיין ב-Meta"}


class Refuse(Exception):
    """הבקשה לא עוברת את הבדיקות - הסיבה למתן ולסוכן, בעברית."""


def log(msg):
    print(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} פעולות: {msg}", flush=True)


def now():
    return dt.datetime.now(dt.timezone.utc)


def iso(t=None):
    return (t or now()).isoformat(timespec="seconds")


def parse_ts(s):
    return dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))


def approvers():
    """מי רשאי לאשר: HUB_ALLOWED_EMAILS מהסביבה או מ-.env (כמו בשרת). אם לא מוגדר במק - רק בדיקת פורמט של מייל."""
    raw = os.environ.get("HUB_ALLOWED_EMAILS", "")
    if not raw:
        try:
            for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
                k, sep, v = line.partition("=")
                if sep and k.strip() == "HUB_ALLOWED_EMAILS":
                    raw = v.strip().strip('"').strip("'")
        except OSError:
            pass
    return {e.strip().lower() for e in raw.split(",") if e.strip()}


# ---------- טביעת אצבע ----------

def tree_hash(h, base, rel_root):
    """כל הקבצים מתחת ל-base (בלי קבצים נסתרים), לפי סדר קבוע: נתיב + תוכן."""
    if not base.exists():
        h.update(f"missing:{rel_root}\n".encode())
        return
    for p in sorted(base.rglob("*")):
        if p.is_file() and not any(part.startswith(".") for part in p.relative_to(base).parts):
            h.update(f"{rel_root}/{p.relative_to(base).as_posix()}\n".encode())
            h.update(hashlib.sha256(p.read_bytes()).digest())


def file_hash(h, path, rel):
    h.update(f"{rel}\n".encode())
    h.update(hashlib.sha256(path.read_bytes()).digest() if path.is_file() else b"missing")


# ---------- הסוגים ----------
# כל סוג: prepare(row) ← מה מריצים ואיך מזהים שהקבצים לא השתנו. אין כאן פקודה חופשית: הסוכן שולח רק שם קמפיין
# (ושם קובץ תוכנית / slug), והמק בונה את הפקודה.

def campaign_dir(client, params):
    name = str(params.get("campaign") or "")
    if not CAMPAIGN_RE.fullmatch(name):
        raise Refuse("שם קמפיין לא תקין")
    d = client.dir / "campaigns" / name
    if not d.is_dir():
        raise Refuse(f"אין קמפיין בשם {name} אצל {client.name}")
    return name, d


def read_campaign_json(d):
    try:
        return json.loads((d / "campaign.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def prepare_landing(client, params):
    name, d = campaign_dir(client, params)
    if not (d / "landing" / "index.html").is_file():
        raise Refuse("אין דף נחיתה בקמפיין (landing/index.html)")
    slug = str(params.get("slug") or read_campaign_json(d).get("landing_slug") or name).strip().lower()
    if not SLUG_RE.fullmatch(slug) or slug in RESERVED_SLUGS:
        raise Refuse(f"כתובת לא תקינה: {slug}")
    # כתובת שקמפיין אחר כבר מחזיק - לא דורסים דף של קמפיין אחר
    for c in clients.all_clients():
        for other in (c.dir / "campaigns").glob("*/campaign.json"):
            if other.parent == d:
                continue
            try:
                theirs = json.loads(other.read_text(encoding="utf-8")).get("landing_slug")
            except (OSError, ValueError):
                continue
            if theirs == slug:
                raise Refuse(f"הכתובת /{slug}/ שייכת לקמפיין אחר ({c.name} / {other.parent.name})")
    h = hashlib.sha256(f"publish_landing|{client.slug}|{name}|{slug}\n".encode())
    tree_hash(h, d / "landing", "landing")
    tree_hash(h, client.dir / "landing-shared", "landing-shared")
    return {
        "cmd": [sys.executable, str(LANDING_TOOL), name, "--client", client.dirname, "--slug", slug],
        "hash": h.hexdigest()[:20],
        "summary": f"{GO_URL}/{slug}/",
        "url": f"{GO_URL}/{slug}/",
        "push": [f"public/{slug}"],
        "slug": slug, "campaign": name, "dir": d,
    }


def prepare_ads(client, params):
    if not client.has_meta:
        raise Refuse(f"ל{client.name} אין חיבור Meta - המכונה לא מעלה עבורו מודעות")
    name, d = campaign_dir(client, params)
    plan = str(params.get("plan") or "plan.json")
    if not PLAN_RE.fullmatch(plan) or not (d / plan).is_file():
        raise Refuse(f"אין קובץ תוכנית {plan} בקמפיין")
    try:
        p = json.loads((d / plan).read_text(encoding="utf-8"))
    except ValueError as e:
        raise Refuse(f"{plan} לא תקין: {e}") from None
    h = hashlib.sha256(f"create_ads|{client.slug}|{name}|{plan}\n".encode())
    file_hash(h, d / plan, plan)
    videos = p.get("videos") or []
    media = list(p.get("images") or []) + list(videos) + list(p.get("video_thumbnails") or [])
    media += [re.sub(r"\.[^.]+$", ".jpg", v) for v in videos]          # הפוסטר שהכלי לוקח כשאין video_thumbnails
    for rel in sorted({str(m) for m in media}):
        if ".." in Path(rel).parts:
            raise Refuse("נתיב קריאייטיב לא תקין בתוכנית")
        file_hash(h, d / rel, rel)
    budget = p.get("daily_budget_ils")
    warnings = []
    for e in read_campaign_json(d).get("meta_campaigns") or []:
        if e.get("plan") == plan:
            warnings.append(f"כבר נוצר קמפיין מהתוכנית הזו ({e.get('id')}) - האישור ייצור עוד אחד")
    return {
        "cmd": ["node", str(ADS_TOOL), f"clients/{client.dirname}/campaigns/{name}"],
        "hash": h.hexdigest()[:20],
        "summary": f"{p.get('name') or name} · {budget}₪ ליום כשיופעל · נוצר מושהה",
        "push": [f"clients/{client.dirname}/campaigns/{name}/campaign.json"],
        "plan": plan, "plan_name": p.get("name") or "", "campaign": name, "dir": d, "warnings": warnings,
    }


ID_RE = re.compile(r"^\d{6,25}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def prepare_activate(client, params):
    """הפעלת קמפיין קיים (אושר ע"י מתן 26/11/2026). הכלי הנעול בודק תקרות, חשבון ומודעות, ומחשב את הסכום שמוצג בכרטיס."""
    if not client.has_meta:
        raise Refuse(f"ל{client.name} אין חיבור Meta")
    cid, start, end = str(params.get("campaign_id") or ""), str(params.get("start") or ""), str(params.get("end") or "")
    if not ID_RE.fullmatch(cid):
        raise Refuse("מזהה קמפיין לא תקין")
    if start != "now" and not DATE_RE.fullmatch(start):
        raise Refuse("תאריך התחלה: now או YYYY-MM-DD")
    if not DATE_RE.fullmatch(end):
        raise Refuse("חובה תאריך סיום (YYYY-MM-DD)")
    found = None
    for f in sorted((client.dir / "campaigns").glob("*/campaign.json")):
        for e in read_campaign_json(f.parent).get("meta_campaigns") or []:
            if str(e.get("id")) == cid:
                found = (f.parent, e)
    if not found:
        raise Refuse(f"הקמפיין {cid} לא ברשימה meta_campaigns של {client.name}")
    d, e = found
    h = hashlib.sha256(f"activate_ads|{client.slug}|{cid}|{start}|{end}|{json.dumps(e, sort_keys=True)}\n".encode())
    return {
        "cmd": [sys.executable, str(ROOT / "tools" / "meta-ads-control.py"), "activate", cid, "--start", start, "--end", end],
        "hash": h.hexdigest()[:20],
        "summary": f"{e.get('label') or cid}",
        "push": [],
        "campaign": d.name, "dir": d, "campaign_id": cid,
    }


KINDS = {"publish_landing": prepare_landing, "create_ads": prepare_ads, "activate_ads": prepare_activate}


@contextlib.contextmanager
def plan_in_place(prep):
    """meta-upload.js קורא תמיד plan.json. תוכנית אחרת (plan-real-a.json) - מועתקת אליו לזמן הריצה, ואחר כך מוחזר המקור."""
    plan = prep.get("plan")
    if not plan or plan == "plan.json":
        yield
        return
    target = prep["dir"] / "plan.json"
    backup = target.read_bytes() if target.is_file() else None
    target.write_bytes((prep["dir"] / plan).read_bytes())
    try:
        yield
    finally:
        if backup is None:
            target.unlink(missing_ok=True)
        else:
            target.write_bytes(backup)


def run_tool(prep, confirm=False, timeout=1500):
    """מריץ את הכלי. השורה RESULT {json} (של meta-ads-control.py) לא מוצגת בכרטיס - נשמרת ב-prep["result_json"]."""
    cmd = prep["cmd"] + (["--confirm"] + list(prep.get("confirm_args") or []) if confirm else [])
    with plan_in_place(prep):
        try:
            r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout,
                               env=dict(os.environ, NO_COLOR="1"))
        except subprocess.TimeoutExpired:
            return 1, ["הכלי לא סיים בזמן"]
        except OSError as e:
            return 1, [f"הכלי לא רץ: {e}"]
    text = (r.stdout or "") + ("\n" + r.stderr if r.returncode and r.stderr else "")
    text = text.replace(str(ROOT) + "/", "")          # נתיבים יחסיים בכרטיס, בלי התיקייה של המק
    prep["result_json"] = None
    keep = []
    for l in text.splitlines():
        if l.startswith("RESULT "):
            try:
                prep["result_json"] = json.loads(l[7:])
            except ValueError:
                pass
        else:
            keep.append(l)
    text = "\n".join(keep)
    lines = [l.rstrip()[:300] for l in text.splitlines() if l.strip()]
    lines = [l for l in lines if "--confirm" not in l and "git add public/" not in l]   # הוראות לטרמינל - לא רלוונטי בכרטיס
    return r.returncode, lines[-40:]


# ---------- Supabase ----------

def patch(row_id, body, where=None):
    q = {"id": f"eq.{row_id}"}
    q.update(where or {})
    got = supa.rest("PATCH", "actions", q, dict(body, updated_at=iso()), "return=representation")
    return got[0] if got else None


def event(message):
    try:
        supa.add_event({"agent_name": "manager", "event": "Runner", "message": message[:500],
                        "payload": {"actions": True, "runner": True}})
    except supa.SupaError:
        pass


def tell_agent(row, text):
    """התוצאה חוזרת לסוכן שפתח את הבקשה כמשימה (resume), כמו תשובה ל-ask - כדי שיעדכן את campaign.json וימשיך."""
    body = {"agent_name": row["agent_name"], "prompt": text[:3800], "resume": True}
    if row.get("client"):
        body["client"] = row["client"]
    try:
        supa.rest("POST", "commands", None, body, "return=minimal")
    except supa.SupaError as e:
        log(f"#{row['id']}: לא הצלחתי להחזיר תשובה לסוכן - {e}")


def ledger(entry):
    try:
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        with LEDGER.open("a", encoding="utf-8") as f:
            f.write(json.dumps(dict(entry, at=iso()), ensure_ascii=False) + "\n")
    except OSError:
        pass


def client_of(row):
    c = clients.by_slug(clients.slug_of_row(row))
    if c is None:
        raise Refuse("לקוח לא מוכר")
    return c


# ---------- הסבב ----------

def handle_pending(row):
    """בקשה חדשה: בדיקה, dry-run, טביעת אצבע ← ready (כרטיס למתן) או invalid (חוזר לסוכן)."""
    took = patch(row["id"], {"status": "working"}, {"status": "eq.pending"})
    if not took:
        return
    try:
        prep = KINDS[row["kind"]](client_of(row), row.get("params") or {})
    except Refuse as e:
        patch(row["id"], {"status": "invalid", "error": str(e)[:500], "done_at": iso()})
        tell_agent(row, f"בקשת הפעולה #{row['id']} ({row['title']}) לא עלתה למתן: {e}. לתקן ולפתוח בקשה חדשה.")
        log(f"#{row['id']}: לא תקין - {e}")
        return
    code, lines = run_tool(prep)
    check = {"ok": code == 0, "hash": prep["hash"], "lines": lines, "summary": prep["summary"],
             "warnings": prep.get("warnings") or [], "at": iso()}
    if row["kind"] == "activate_ads" and code == 0:
        x = (prep.get("result_json") or {}).get("expect") or {}
        if not x.get("total_ils"):
            code = 1
            lines = lines + ["❌ הכלי לא החזיר סכום - אין כרטיס הפעלה בלי סכום"]
            check.update(ok=False, lines=lines)
        else:
            check["expect"] = x
            start = "מיד" if x.get("start") == "now" else x.get("start_day")
            check["summary"] = (f"{prep['summary']} · {x['daily_ils']:g} ₪ ליום × {x['days']} ימים = עד {x['total_ils']:g} ₪ · "
                                f"מ-{start} עד {x['end']} · כל הפעילים אחרי: {x['active_after_ils']:g} מתוך {x['max_active_ils']:g} ₪ ליום")
    if code != 0:
        err = next((l for l in reversed(lines) if l.startswith("❌")), lines[-1] if lines else "ה-dry-run נכשל")
        patch(row["id"], {"status": "invalid", "check": check, "error": err[:500], "done_at": iso()})
        tell_agent(row, f"בקשת הפעולה #{row['id']} ({row['title']}) לא עלתה למתן - ה-dry-run נכשל: {err}. לתקן ולפתוח בקשה חדשה.")
        log(f"#{row['id']}: dry-run נכשל")
        return
    patch(row["id"], {"status": "ready", "check": check})
    event(f"פעולות: \"{row['title']}\" מחכה לאישור שלך במרכז האישורים")
    log(f"#{row['id']}: מוכן לאישור")


def same_hash_history(row, h):
    """create_ads: אותה תוכנית בדיוק כבר נוצרה (או נוצרה חלקית) - לא יוצרים שוב."""
    rows = supa.rest("GET", "actions", {"select": "id,status,result", "kind": "eq.create_ads", "approved_hash": f"eq.{h}",
                                        "id": f"neq.{row['id']}", "status": "in.(working,done,failed)"}) or []
    for r in rows:
        if r["status"] in ("working", "done") or ((r.get("result") or {}).get("created")):
            return r["id"]
    return None


def created_ids(lines):
    out = {}
    for key, pat in (("campaign", r"קמפיין נוצר: (\d+)"), ("adset", r"אד-סט נוצר: (\d+)"), ("ad", r"מודעה נוצרה: (\d+)")):
        for l in lines:
            m = re.search(pat, l)
            if m:
                out[key] = m.group(1)
    return out


def record_campaign(prep, ids):
    """meta_campaigns ב-campaign.json - כדי שכפתורי ההשהיה ותאריך הסיום בדף הבית יכירו את הקמפיין (docs/ads-control.md)."""
    f = prep["dir"] / "campaign.json"
    try:
        data = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    except ValueError:
        return False
    lst = data.setdefault("meta_campaigns", [])
    if any(str(e.get("id")) == ids["campaign"] for e in lst):
        return True
    lst.append({"id": ids["campaign"], "label": prep.get("plan_name") or prep["plan"], "plan": prep["plan"]})
    data["updated"] = dt.date.today().isoformat()
    f.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return True


def finish(row, status, result=None, error=None, notify=None):
    patch(row["id"], {"status": status, "result": result, "error": (error or None) and error[:500], "done_at": iso()})
    ledger({"id": row["id"], "kind": row["kind"], "client": row.get("client"), "status": status,
            "approved_by": row.get("approved_by"), "hash": row.get("approved_hash"), "error": error,
            "result": {k: v for k, v in (result or {}).items() if k != "lines"}})
    if notify:
        tell_agent(row, notify)


def handle_approved(row):
    """מתן אישר מהדף. בודקים הכל שוב, ורק אז --confirm."""
    if not row.get("approved_at") or (now() - parse_ts(row["approved_at"])).total_seconds() > APPROVAL_MAX_MIN * 60:
        patch(row["id"], {"status": "expired", "error": "האישור ישן מדי - המק לא היה מחובר. איתן יפתח בקשה חדשה", "done_at": iso()},
              {"status": "eq.approved"})
        return
    took = patch(row["id"], {"status": "working"}, {"status": "eq.approved"})     # שלא נבצע פעמיים
    if not took:
        return
    title = row["title"]
    who = str(row.get("approved_by") or "").strip().lower()
    allowed = approvers()
    if not EMAIL_RE.fullmatch(who) or (allowed and who not in allowed):
        return finish(row, "refused", error="האישור לא הגיע מהמייל של מתן")
    try:
        prep = KINDS[row["kind"]](client_of(row), row.get("params") or {})
    except Refuse as e:
        return finish(row, "refused", error=str(e), notify=f"הפעולה #{row['id']} ({title}) לא בוצעה: {e}")
    if prep["hash"] != row.get("approved_hash") or prep["hash"] != (row.get("check") or {}).get("hash"):
        return finish(row, "refused", error="הקבצים השתנו מאז שמתן ראה את הכרטיס - צריך בדיקה ואישור חדשים",
                      notify=f"הפעולה #{row['id']} ({title}) לא בוצעה: הקבצים השתנו אחרי שמתן אישר. לפתוח בקשה חדשה.")
    if row["kind"] == "create_ads":
        dup = same_hash_history(row, prep["hash"])
        if dup:
            return finish(row, "refused", error=f"התוכנית הזו בדיוק כבר נוצרה ב-Meta (בקשה #{dup}) - לבדוק ב-Ads Manager")
    code, lines = run_tool(prep)
    if code != 0:
        return finish(row, "refused", {"lines": lines}, "ה-dry-run הטרי נכשל",
                      notify=f"הפעולה #{row['id']} ({title}) לא בוצעה: ה-dry-run הטרי נכשל.\n" + "\n".join(lines[-8:]))
    if row["kind"] == "activate_ads":
        seen = (row.get("check") or {}).get("expect") or {}
        x = (prep.get("result_json") or {}).get("expect") or {}
        if x.get("daily_ils") != seen.get("daily_ils") or float(x.get("total_ils") or 1e9) > float(seen.get("total_ils") or -1):
            return finish(row, "refused", {"lines": lines}, "הנתונים ב-Meta השתנו מאז שמתן ראה את הכרטיס - צריך כרטיס חדש",
                          notify=f"ההפעלה #{row['id']} ({title}) לא בוצעה: התקציב או הסכום ב-Meta השתנו מאז האישור. לפתוח כרטיס חדש.")
        prep["confirm_args"] = ["--action", str(row["id"])]
    log(f"#{row['id']}: מבצע ({row['kind']}, אישר {who})")
    code, lines = run_tool(prep, confirm=True)
    result = {"lines": lines}
    if row["kind"] == "create_ads":
        result["created"] = created_ids(lines)
    if code != 0:
        part = " חלק מהדברים נוצרו - לבדוק ב-Ads Manager." if result.get("created") else ""
        why = next((l.lstrip("❌ ").strip() for l in reversed(lines) if l.startswith("❌")), "הכלי נכשל")
        event(f"פעולות: \"{title}\" נכשלה")
        return finish(row, "failed", result, why + part,
                      notify=f"הפעולה #{row['id']} ({title}) נכשלה באמצע.{part}\n" + "\n".join(lines[-8:]))
    if row["kind"] == "activate_ads":           # אין קבצים לדחוף - רק Meta
        x = (row.get("check") or {}).get("expect") or {}
        result["expect"] = x
        event(f"פעולות: \"{title}\" - הקמפיין הופעל עד {x.get('end')}, עד {x.get('total_ils')} ₪")
        log(f"#{row['id']}: הופעל")
        return finish(row, "done", result, notify=f"ההפעלה #{row['id']} ({title}) בוצעה אחרי אישור של מתן מהדף: "
                      f"{x.get('daily_ils')} ₪ ליום עד {x.get('end')} (עד {x.get('total_ils')} ₪). "
                      "לעדכן את campaign.json (סטטוס: פעיל, עד מתי) ולסיים.")
    # הצליח. עכשיו ה-push של הנתיבים של הפעולה בלבד (כמו בסטודיו).
    if row["kind"] == "create_ads" and result["created"].get("campaign"):
        record_campaign(prep, result["created"])
    msg = (f"Publish landing page: {prep['slug']} (approved in hub)" if row["kind"] == "publish_landing"
           else f"Record Meta campaign {result['created'].get('campaign', '')}: {prep['campaign']} (approved in hub)")
    pushed, how = studio.push(prep["push"], msg + f"\n\nAction #{row['id']}, approved by {who}.")
    result.update(pushed=pushed, push=how)
    if prep.get("url"):
        result["url"] = prep["url"]
    if row["kind"] == "publish_landing" and not pushed:
        event(f"פעולות: \"{title}\" נכתב במק אבל לא עלה לאוויר - {how}")
        return finish(row, "failed", result, f"הדף נכתב במק אבל ה-push נכשל: {how}",
                      notify=f"הפעולה #{row['id']} ({title}): הדף נכתב ל-public/ במק אבל ה-push נכשל ({how}). צריך סשן במק.")
    if row["kind"] == "publish_landing":
        done_msg = f"הדף עלה: {prep['url']} (הפריסה לוקחת כדקה)."
    else:
        ids = result["created"]
        done_msg = (f"נוצר ב-Meta, מושהה: קמפיין {ids.get('campaign')}, אד-סט {ids.get('adset')}, מודעה {ids.get('ad')}. "
                    "ההפעלה - רק ידנית ב-Ads Manager." + ("" if pushed else f" (campaign.json לא נדחף: {how})"))
    event(f"פעולות: \"{title}\" בוצעה")
    log(f"#{row['id']}: בוצע")
    finish(row, "done", result, notify=f"הפעולה #{row['id']} ({title}) בוצעה אחרי אישור של מתן מהדף. {done_msg} "
                                       "לעדכן את campaign.json (סטטוס, הצעד הבא) ולסיים.")


def tick():
    old = iso(now() - dt.timedelta(minutes=STUCK_MIN))
    supa.rest("PATCH", "actions", {"status": "eq.working", "updated_at": f"lt.{old}"},
              {"status": "failed", "error": "המק נפל באמצע - לבדוק את המצב ולנסות שוב", "done_at": iso(), "updated_at": iso()},
              "return=minimal")
    stale = iso(now() - dt.timedelta(hours=READY_MAX_H))
    supa.rest("PATCH", "actions", {"status": "eq.ready", "updated_at": f"lt.{stale}"},
              {"status": "expired", "error": "לא נענתה 3 ימים", "done_at": iso(), "updated_at": iso()}, "return=minimal")
    changed = False
    for row in supa.rest("GET", "actions", {"select": "*", "status": "in.(pending,approved)", "order": "id.asc", "limit": "10"}) or []:
        if row["kind"] not in KINDS:
            patch(row["id"], {"status": "invalid", "error": "סוג פעולה לא מוכר", "done_at": iso()})
            continue
        try:
            if row["status"] == "pending":
                try:
                    handle_pending(row)
                except (OSError, ValueError, RuntimeError) as e:      # תקלה בבדיקה - לא משאירים "בודק" חצי שעה
                    patch(row["id"], {"status": "invalid", "error": f"הבדיקה במק נכשלה: {e}"[:500], "done_at": iso()},
                          {"status": "eq.working"})
            else:
                handle_approved(row)
                changed = True
        except supa.SupaError as e:
            log(f"#{row['id']}: Supabase - {e}")
    print("changed" if changed else "quiet")


def status():
    for r in supa.rest("GET", "actions", {"select": "id,created_at,client,agent_name,kind,title,status,error,approved_by",
                                          "order": "id.desc", "limit": "15"}) or []:
        print(f"#{r['id']} {r['created_at'][:16]} {r['client']} {r['agent_name']} {LABEL.get(r['kind'], r['kind'])} "
              f"\"{r['title']}\" - {r['status']}{(' - ' + r['error']) if r.get('error') else ''}")


def main():
    ap = argparse.ArgumentParser(description="פעולות של איתן מהממשק - הצד של המק")
    ap.add_argument("cmd", choices=("tick", "status"))
    a = ap.parse_args()
    if not supa.config():
        sys.exit("Supabase לא מוגדר")
    try:
        {"tick": tick, "status": status}[a.cmd]()
    except supa.SupaError as e:
        if "actions" in str(e) and ("404" in str(e) or "PGRST" in str(e) or "does not exist" in str(e)):
            sys.exit("הטבלה actions לא קיימת - להריץ live/schema_actions.sql ב-SQL Editor")
        sys.exit(f"Supabase: {e}")


if __name__ == "__main__":
    main()
