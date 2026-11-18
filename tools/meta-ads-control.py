#!/usr/bin/env python3
# 🛑 השהיה ותאריך סיום לקמפיינים ממומנים - מהכפתורים בדף הקמפיינים בהאב. הכלי הנעול השלישי שמותר לו לכתוב ל-Meta
# (כלל בלם #1 ו-#4 ב-CLAUDE.md, נבנה באישור מתן 18/11/2026, שלב 1). לא משנים אותו בלי בקשה מפורשת.
#
# למה הכלי הזה קיים:
#   מתן לוחץ "להשהות" או "תאריך סיום" בכרטיס הקמפיין (hub.madpesa.co.il, מאחורי הכניסה). השרת כותב בקשה לטבלה
#   ads_actions ב-Supabase, וה-runner במק (live/ads.py) מריץ את הכלי הזה עם מספר הבקשה. הלחיצה היא ה"כן" הטרי.
#
# שימוש:
#   python3 tools/meta-ads-control.py status [--client X] [--json]            ← קריאה בלבד: מצב, תקציב, תאריכים, הוצאה
#   python3 tools/meta-ads-control.py pause <id> [--request N]                ← dry-run: מה ישתנה
#   python3 tools/meta-ads-control.py set-end <id> --end YYYY-MM-DD [--request N]
#   ... --confirm --request N                                                  ← ביצוע, רק לבקשה מהדף
#
# מה הכלי אוכף (ולא ניתן לעקוף מבחוץ):
#   - רק השהיה (status=PAUSED לקמפיין) ותאריך סיום (end_time לאד-סט). אין הפעלה (שלב 2, באישור נפרד), אין מחיקה,
#     אין שינוי תקציב, קהל, קריאייטיב או טקסט. הפונקציות לא קיימות.
#   - --confirm רק עם --request: שורה ב-ads_actions במצב working, מאותו לקוח, אותה פעולה, אותו קמפיין ואותו תאריך,
#     שנוצרה ע"י משתמש מחובר, טרייה (השהיה עד 24 שעות, תאריך סיום עד 15 דקות), ושלא בוצעה כבר (יומן).
#   - רק קמפיינים שברשימה meta_campaigns ב-campaign.json, אצל לקוח עם meta ב-client.json; ובקריאה מ-Meta: שייך
#     לחשבון המודעות, השם זהה ל-name בקובץ ה-plan שלו, אד-סט אחד בתקציב יומי.
#   - תאריך סיום: לפחות שעה קדימה, לפחות 24 שעות אחרי ההתחלה (דרישה של Meta), ורק מוקדם מהתאריך הקיים - לא מאריכים.
#   - "מה שראית": אם תאריך הסיום ב-Meta שונה ממה שמתן ראה בדף (expected.end_before) - מסרב.
#   - יומן: logs/ads-control-ledger.jsonl. מפתח: רק META_ADS_ACCESS_TOKEN (+ META_AD_ACCOUNT_ID), לעולם לא מודפס.
#
# השורה האחרונה של כל פקודה: RESULT {json} - בשביל live/ads.py.
# קודי יציאה: 0 תקין · 1 נחסם / שגיאה · 2 שימוש שגוי

import argparse
import datetime as dt
import glob
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "live"))
import clients  # noqa: E402  (רישום הלקוחות - client.json)
import supa  # noqa: E402

LEDGER = ROOT / "logs" / "ads-control-ledger.jsonl"
GRAPH = "https://graph.facebook.com"
TZ = ZoneInfo("Asia/Jerusalem")
ACTIONS = {"pause": "pause", "set-end": "set_end"}       # פקודה ← action בטבלה. activate - שלב 2, לא כאן.
MAX_AGE_MIN = {"pause": 24 * 60, "set_end": 15}          # בקשה ישנה מזה - לא מתבצעת
MIN_LEAD_MIN = 60                                       # תאריך סיום לפחות שעה קדימה
MIN_RUN_HOURS = 24                                      # Meta: אד-סט בתקציב יומי רץ לפחות 24 שעות
ID_RE = re.compile(r"^\d{6,25}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
STATUS_HE = {"ACTIVE": "פעיל", "PAUSED": "מושהה", "CAMPAIGN_PAUSED": "מושהה", "ADSET_PAUSED": "האד-סט מושהה",
             "IN_PROCESS": "בעיבוד", "WITH_ISSUES": "עם בעיות", "DELETED": "נמחק", "ARCHIVED": "בארכיון",
             "PENDING_REVIEW": "בבדיקה של Meta", "DISAPPROVED": "נדחה", "PREAPPROVED": "אושר מראש",
             "PENDING_BILLING_INFO": "מחכה לפרטי תשלום"}


class Blocked(Exception):
    pass


class MetaError(Exception):
    pass


def out(line=""):
    print(line, flush=True)


def finish(code, result):
    out("RESULT " + json.dumps(result, ensure_ascii=False))
    sys.exit(code)


# ---------- סביבה ו-Meta (קריאה + שתי כתיבות בלבד) ----------

def load_env():
    """רק שלושת הערכים שהכלי צריך, מ-.env ומהסביבה. לא מדפיס ערכים."""
    keys = ("META_ADS_ACCESS_TOKEN", "META_AD_ACCOUNT_ID", "META_GRAPH_VERSION")
    env = {}
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$", line)
            if m and m.group(1) in keys:
                v = re.sub(r"^[\"']|[\"']$", "", m.group(2))
                if v:
                    env[m.group(1)] = v
    for k in keys:
        if os.environ.get(k):
            env[k] = os.environ[k]
    missing = [k for k in keys[:2] if not env.get(k)]
    if missing:
        raise Blocked(f"חסרים ערכים ב-.env: {', '.join(missing)}")
    env["META_AD_ACCOUNT_ID"] = env["META_AD_ACCOUNT_ID"].removeprefix("act_")
    return env


def _open(req):
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode("utf-8")).get("error", {})
        except ValueError:
            err = {}
        raise MetaError(err.get("error_user_msg") or err.get("message") or f"HTTP {e.code}")
    except (urllib.error.URLError, OSError) as e:
        raise MetaError(f"אין חיבור ל-Meta: {getattr(e, 'reason', e)}")


def _url(env, path):
    return f"{GRAPH}/{env.get('META_GRAPH_VERSION', 'v21.0')}/{path}"


def graph_get(env, path, **params):
    params["access_token"] = env["META_ADS_ACCESS_TOKEN"]
    return _open(urllib.request.Request(_url(env, path) + "?" + urllib.parse.urlencode(params)))


def _graph_post(env, obj_id, fields):
    data = urllib.parse.urlencode(dict(fields, access_token=env["META_ADS_ACCESS_TOKEN"])).encode("utf-8")
    return _open(urllib.request.Request(_url(env, obj_id), data=data, method="POST"))


def write_pause(env, campaign_id):
    """הכתיבה הראשונה מתוך שתיים: הקמפיין (המתג הראשי) ל-PAUSED."""
    return _graph_post(env, campaign_id, {"status": "PAUSED"})


def write_end(env, adset_id, end_ts):
    """הכתיבה השנייה מתוך שתיים: תאריך סיום לאד-סט (unix timestamp)."""
    return _graph_post(env, adset_id, {"end_time": str(int(end_ts))})


# ---------- רשימת הקמפיינים של המכונה ----------

def registry():
    """כל הקמפיינים ב-meta_campaigns של campaign.json, אצל לקוחות עם meta. {id: entry}."""
    reg = {}
    for c in clients.all_clients():
        for f in sorted(glob.glob(str(c.dir / "campaigns" / "*" / "campaign.json"))):
            try:
                data = json.loads(Path(f).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            folder = Path(f).parent
            for mc in data.get("meta_campaigns") or []:
                cid = str(mc.get("id") or "")
                if not ID_RE.match(cid):
                    continue
                reg[cid] = {"id": cid, "label": mc.get("label") or cid, "plan": mc.get("plan") or "",
                            "client": c.slug, "client_name": c.name, "has_meta": c.has_meta,
                            "folder": folder.name, "dir": folder}
    return reg


def plan_name(entry):
    p = entry["dir"] / entry["plan"] if entry["plan"] else None
    if not p or not p.is_file() or p.parent != entry["dir"]:
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8")).get("name")
    except (OSError, ValueError):
        return None


# ---------- קריאה מ-Meta ----------

def ts_of(s):
    """זמן של Meta (2026-11-22T00:00:00+0200) ← datetime, או None."""
    if not s:
        return None
    try:
        return dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%S%z")
    except ValueError:
        return None


def day_of(s):
    t = ts_of(s)
    return t.astimezone(TZ).strftime("%Y-%m-%d") if t else None


def snapshot(env, cid):
    c = graph_get(env, cid, fields=(
        "id,name,status,effective_status,account_id,daily_budget,lifetime_budget,"
        "adsets.limit(10){id,name,status,effective_status,daily_budget,lifetime_budget,start_time,end_time},"
        "ads.limit(20){id,status,effective_status}"))
    try:
        ins = graph_get(env, f"{cid}/insights", fields="spend", date_preset="maximum").get("data") or []
        spend = float(ins[0].get("spend") or 0) if ins else 0.0
    except MetaError:
        spend = None
    adsets = (c.get("adsets") or {}).get("data") or []
    ads = (c.get("ads") or {}).get("data") or []
    a = adsets[0] if len(adsets) == 1 else {}
    return {
        "id": c.get("id"), "name": c.get("name"), "status": c.get("status"),
        "effective_status": c.get("effective_status"), "account_id": str(c.get("account_id") or ""),
        "campaign_budget": bool(c.get("daily_budget") or c.get("lifetime_budget")),
        "adset_count": len(adsets),
        "adset": {"id": a.get("id"), "status": a.get("status"), "effective_status": a.get("effective_status"),
                  "daily_ils": (int(a["daily_budget"]) / 100) if a.get("daily_budget") else None,
                  "lifetime": bool(a.get("lifetime_budget") and int(a.get("lifetime_budget") or 0)),
                  "start": a.get("start_time"), "end": a.get("end_time"),
                  "start_day": day_of(a.get("start_time")), "end_day": day_of(a.get("end_time"))} if a else None,
        "ads": [{"id": x.get("id"), "effective_status": x.get("effective_status")} for x in ads],
        "spend_ils": spend,
    }


def problems(env, entry, snap, need_single_adset):
    """למה אסור לגעת בקמפיין הזה. רשימה ריקה = מותר."""
    errs = []
    if not entry["has_meta"]:
        errs.append(f"ללקוח {entry['client_name']} אין חיבור Meta (client.json)")
    if snap["account_id"] != env["META_AD_ACCOUNT_ID"]:
        errs.append("הקמפיין לא בחשבון המודעות של המכונה")
    want = plan_name(entry)
    if not want:
        errs.append(f"לא נמצא קובץ plan ({entry['plan'] or 'חסר'}) בתיקיית הקמפיין - אי אפשר לוודא שהמכונה יצרה אותו")
    elif snap["name"] != want:
        errs.append("השם ב-Meta שונה מהשם בקובץ ה-plan - לא נוגעים בקמפיין שלא בטוח שהמכונה יצרה")
    if snap["status"] in ("DELETED", "ARCHIVED"):
        errs.append("הקמפיין נמחק או בארכיון")
    if need_single_adset:
        if snap["adset_count"] != 1:
            errs.append(f"בקמפיין {snap['adset_count']} אד-סטים - הכלי עובד רק עם אד-סט אחד")
        elif snap["campaign_budget"] or (snap["adset"] or {}).get("lifetime") or not (snap["adset"] or {}).get("daily_ils"):
            errs.append("התקציב לא יומי ברמת האד-סט - הכלי לא נוגע בזה")
    return errs


# ---------- הבקשה מהדף ----------

def ledger(entry):
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    entry = dict(entry, at=dt.datetime.now(TZ).isoformat(timespec="seconds"))
    with open(LEDGER, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def already_done(req_id):
    if not LEDGER.exists():
        return False
    for line in LEDGER.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("request") == req_id and e.get("result") == "done":
            return True
    return False


def load_request(req_id, action, cid, entry, end, confirm):
    try:
        rows = supa.rest("GET", "ads_actions", {"select": "*", "id": f"eq.{req_id}"})
    except supa.SupaError as e:
        raise Blocked(f"אין חיבור ל-Supabase לבדיקת הבקשה: {e}")
    if not rows:
        raise Blocked(f"בקשה #{req_id} לא נמצאה")
    r = rows[0]
    if confirm and r.get("status") != "working":
        raise Blocked(f"בקשה #{req_id} לא במצב ביצוע ({r.get('status')})")
    if r.get("action") != action or str(r.get("campaign_id")) != cid:
        raise Blocked(f"בקשה #{req_id} היא לפעולה או לקמפיין אחר")
    if (r.get("client") or "") != entry["client"]:
        raise Blocked(f"בקשה #{req_id} של לקוח אחר")
    if not (r.get("created_by") or "").strip():
        raise Blocked(f"בקשה #{req_id} בלי משתמש מחובר")
    if action == "set_end" and (r.get("params") or {}).get("end") != end:
        raise Blocked(f"בקשה #{req_id} לתאריך אחר")
    created = dt.datetime.fromisoformat(str(r.get("created_at")).replace("Z", "+00:00"))
    age = (dt.datetime.now(dt.timezone.utc) - created).total_seconds() / 60
    if age > MAX_AGE_MIN[action]:
        raise Blocked(f"הבקשה ישנה מדי ({int(age)} דקות) - ללחוץ שוב בדף")
    if already_done(req_id):
        raise Blocked(f"בקשה #{req_id} כבר בוצעה")
    return r


# ---------- פקודות ----------

def cmd_status(a):
    env = load_env()
    reg = registry()
    items = []
    for cid, e in reg.items():
        if a.client and a.client not in (e["client"], e["dir"].parent.parent.name):
            continue
        row = {"id": cid, "label": e["label"], "client": e["client"], "folder": e["folder"]}
        try:
            snap = snapshot(env, cid)
            row.update(snap)
            row["problems"] = problems(env, e, snap, need_single_adset=True)
        except MetaError as err:
            row["error"] = str(err)
        items.append(row)
    if not a.json:
        out(f"קמפיינים ברשימה: {len(items)}")
        for r in items:
            if r.get("error"):
                out(f"❌ {r['label']} ({r['id']}): {r['error']}")
                continue
            ad = r.get("adset") or {}
            out(f"• {r['label']} ({r['id']}) · {STATUS_HE.get(r['effective_status'], r['effective_status'])} · "
                f"{ad.get('daily_ils') or '?'} ₪ ליום · {ad.get('start_day') or '-'} עד {ad.get('end_day') or 'בלי סוף'} · "
                f"הוצאה {r.get('spend_ils') if r.get('spend_ils') is not None else '?'} ₪")
            for p in r.get("problems") or []:
                out(f"   ⚠️  {p}")
    finish(0, {"ok": True, "at": dt.datetime.now(TZ).isoformat(timespec="seconds"), "campaigns": items})


def cmd_write(a, cmd):
    action = ACTIONS[cmd]
    cid = a.id
    res = {"ok": False, "action": action, "campaign_id": cid, "confirm": bool(a.confirm), "request": a.request}
    try:
        if not ID_RE.match(cid):
            raise Blocked("מזהה קמפיין לא תקין")
        if a.confirm and not a.request:
            raise Blocked("--confirm רק עם --request <מספר> - בקשה מהכפתור בדף. אין דרך אחרת")
        entry = registry().get(cid)
        if not entry:
            raise Blocked("הקמפיין לא ברשימה meta_campaigns של אף campaign.json - לא קמפיין של המכונה")
        res.update(label=entry["label"], client=entry["client"], folder=entry["folder"])
        end = None
        if action == "set_end":
            end = a.end or ""
            if not DATE_RE.match(end):
                raise Blocked("חסר --end YYYY-MM-DD")
        req = load_request(a.request, action, cid, entry, end, a.confirm) if a.request else None
        env = load_env()
        snap = snapshot(env, cid)
        errs = problems(env, entry, snap, need_single_adset=(action == "set_end"))
        if errs:
            raise Blocked("; ".join(errs))
        before = {"status": snap["status"], "effective_status": snap["effective_status"],
                  "end": (snap["adset"] or {}).get("end_day"), "start": (snap["adset"] or {}).get("start_day"),
                  "daily_ils": (snap["adset"] or {}).get("daily_ils")}
        res["before"] = before

        if action == "pause":
            noop = snap["status"] == "PAUSED"
            after = dict(before, status="PAUSED")
            out(f"{'הרצת ניסיון' if not a.confirm else 'ביצוע'} - השהיה: {entry['label']} ({cid})")
            out(f"  לפני: {STATUS_HE.get(snap['effective_status'], snap['effective_status'])}  ←  אחרי: מושהה")
            if noop:
                out("  הקמפיין כבר מושהה - אין מה לשנות.")
        else:
            adset = snap["adset"]
            now = dt.datetime.now(TZ)
            new_end = dt.datetime.strptime(end, "%Y-%m-%d").replace(hour=23, minute=59, tzinfo=TZ)
            cur_end = ts_of(adset.get("end"))
            start = max(ts_of(adset.get("start")) or now, now)
            if req is not None:
                seen = (req.get("expected") or {}).get("end_before")
                if (seen or None) != (before["end"] or None):
                    raise Blocked(f"תאריך הסיום ב-Meta השתנה מאז שהדף נטען ({seen or 'בלי'} ← {before['end'] or 'בלי'}) - לרענן ולבחור שוב")
            if new_end < now + dt.timedelta(minutes=MIN_LEAD_MIN):
                raise Blocked("תאריך הסיום חייב להיות לפחות שעה קדימה")
            if new_end < start + dt.timedelta(hours=MIN_RUN_HOURS):
                raise Blocked(f"Meta דורשת לפחות 24 שעות ריצה אחרי ההתחלה ({start.astimezone(TZ):%d/%m %H:%M})")
            if cur_end and new_end >= cur_end:
                raise Blocked(f"אפשר רק להקדים את תאריך הסיום (היום: {before['end']}). הארכה - ב-Ads Manager")
            noop = False
            after = dict(before, end=end)
            out(f"{'הרצת ניסיון' if not a.confirm else 'ביצוע'} - תאריך סיום: {entry['label']} ({cid})")
            out(f"  לפני: {before['end'] or 'בלי תאריך סיום'}  ←  אחרי: {end} 23:59 (שעון ישראל)")
        res["after"] = after
        res["noop"] = noop

        if not a.confirm:
            out("👀 הרצת ניסיון בלבד - שום דבר לא השתנה.")
            res["ok"] = True
            finish(0, res)

        if not noop:
            if action == "pause":
                write_pause(env, cid)
            else:
                write_end(env, snap["adset"]["id"], new_end.timestamp())
        check = snapshot(env, cid)
        res["after"] = {"status": check["status"], "effective_status": check["effective_status"],
                        "end": (check["adset"] or {}).get("end_day"), "start": (check["adset"] or {}).get("start_day"),
                        "daily_ils": (check["adset"] or {}).get("daily_ils")}
        good = check["status"] == "PAUSED" if action == "pause" else res["after"]["end"] == end
        res["ok"] = good
        ledger({"request": a.request, "by": req.get("created_by") if req else None, "client": entry["client"],
                "action": action, "campaign_id": cid, "adset_id": (snap["adset"] or {}).get("id"),
                "before": before, "after": res["after"], "noop": noop, "result": "done" if good else "unverified"})
        if not good:
            out("⚠️  Meta קיבלה את הבקשה, אבל הבדיקה אחריה לא מראה את השינוי. לבדוק ב-Ads Manager.")
            finish(1, dict(res, error="השינוי לא נראה ב-Meta אחרי הביצוע"))
        out("✅ בוצע" + (" (כבר היה כך)" if noop else ""))
        finish(0, res)
    except Blocked as e:
        out(f"⛔ {e}")
        if a.confirm:
            ledger({"request": a.request, "action": action, "campaign_id": cid, "result": "refused", "error": str(e)})
        finish(1, dict(res, error=str(e)))
    except MetaError as e:
        out(f"❌ Meta: {e}")
        if a.confirm:
            ledger({"request": a.request, "action": action, "campaign_id": cid, "result": "error", "error": str(e)})
        finish(1, dict(res, error=f"Meta: {e}"))


def main():
    ap = argparse.ArgumentParser(description="השהיה ותאריך סיום לקמפיינים ממומנים של המכונה (בקשות מהדף בלבד)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("status")
    s.add_argument("--client")
    s.add_argument("--json", action="store_true")
    for name in ACTIONS:
        p = sub.add_parser(name)
        p.add_argument("id")
        if name == "set-end":
            p.add_argument("--end", required=True)
        p.add_argument("--request", type=int)
        p.add_argument("--confirm", action="store_true")
    a = ap.parse_args()
    if a.cmd == "status":
        try:
            cmd_status(a)
        except (Blocked, MetaError) as e:
            out(f"❌ {e}")
            finish(1, {"ok": False, "error": str(e)})
    cmd_write(a, a.cmd)


if __name__ == "__main__":
    main()
