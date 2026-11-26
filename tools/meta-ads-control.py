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
#   python3 tools/meta-ads-control.py activate <id> --start now|YYYY-MM-DD --end YYYY-MM-DD   ← dry-run: סכום, תקרות
#   ... --confirm --request N                                                  ← ביצוע לבקשה מכפתורי הקמפיין (pause / set-end)
#   ... --confirm --action N                                                   ← ביצוע לכרטיס "לבצע" שמתן אישר (activate)
#   ... --confirm --chat                                                       ← ביצוע לפי "כן" טרי של מתן בסשן במק
#
# activate (אושר ע"י מתן 26/11/2026, "כן, עם כרטיס אישור"; התוכנית והתקרות מ-18/11/2026): קובע תאריכים לאד-סט ומדליק
#   לפי הסדר מודעות ← אד-סט ← הקמפיין (המתג הראשי אחרון, כך שכשל באמצע לא מוציא שקל). שני נתיבים בלבד:
#   כרטיס במרכז האישורים (איתן פותח ask.py action activate, המק מריץ dry-run, מתן לוחץ "להפעיל, עד X ₪" עם המייל,
#   live/actions.py מריץ --confirm --action N), או --chat בסשן במק. הבדיקות: תאריך סיום חובה, תקציב יומי עד
#   maxDailyBudgetIls, עד maxCampaignDays ימים, סכום יומי של כל הפעילים בחשבון עד maxActiveDailyIls, חשבון תקין ב-ILS,
#   בלי מודעה שנדחתה. ב---action: הסכום שמתן ראה בכרטיס (check.expect) - אם עכשיו יוצא יותר, מסרב.
#
# --chat (אושר ע"י מתן 26/11/2026, "ביטול מלא" של האיסור על סשנים): סשן של קלוד במק, שמתן ביקש ממנו במפורש בצ'אט,
#   מריץ dry-run, מציג, מקבל "כן" טרי, ורק אז --confirm --chat. בלי שורה ב-ads_actions. בנתיב הזה מותר גם להאריך
#   תאריך סיום (ה-dry-run מזהיר). כל שאר הבדיקות זהות. סוכנים שרצים מהממשק נשארים חסומים מהכלי (live/agents.json).
#
# מה הכלי אוכף (ולא ניתן לעקוף מבחוץ):
#   - רק השהיה (status=PAUSED לקמפיין), תאריך סיום (end_time לאד-סט) והפעלה (למעלה). אין מחיקה, אין שינוי תקציב,
#     קהל, קריאייטיב או טקסט. הפונקציות לא קיימות.
#   - --confirm רק עם --request או עם --chat (לא שניהם). --request: שורה ב-ads_actions במצב working, מאותו לקוח,
#     אותה פעולה, אותו קמפיין ואותו תאריך, שנוצרה ע"י משתמש מחובר, טרייה (השהיה עד 24 שעות, תאריך סיום עד 15 דקות),
#     ושלא בוצעה כבר (יומן). --chat: נרשם ביומן כ-by="chat".
#   - רק קמפיינים שברשימה meta_campaigns ב-campaign.json, אצל לקוח עם meta ב-client.json; ובקריאה מ-Meta: שייך
#     לחשבון המודעות, השם זהה ל-name בקובץ ה-plan שלו, אד-סט אחד בתקציב יומי.
#   - תאריך סיום: לפחות שעה קדימה, לפחות 24 שעות אחרי ההתחלה (דרישה של Meta). מהדף (--request): רק מוקדם מהתאריך
#     הקיים - לא מאריכים. מהצ'אט (--chat): מותר גם להאריך.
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
SAFETY = ROOT / "config" / "safety.json"
GRAPH = "https://graph.facebook.com"
TZ = ZoneInfo("Asia/Jerusalem")
ACTIONS = {"pause": "pause", "set-end": "set_end", "activate": "activate"}   # פקודה ← action
MAX_AGE_MIN = {"pause": 24 * 60, "set_end": 15}          # בקשה ישנה מזה - לא מתבצעת
ACTION_APPROVAL_MAX_MIN = 30                            # כרטיס "לבצע" שאושר לפני יותר מזה - לא מתבצע (כמו live/actions.py)
EMAIL_RE = re.compile(r"^[^@\s:]+@[^@\s]+\.[^@\s]+$")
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
    """תאריך סיום לאד-סט (unix timestamp)."""
    return _graph_post(env, adset_id, {"end_time": str(int(end_ts))})


def write_times(env, adset_id, start_ts, end_ts):
    """הפעלה, שלב א׳: תאריכים לאד-סט. start_ts=None - לא נוגעים בהתחלה."""
    fields = {"end_time": str(int(end_ts))}
    if start_ts is not None:
        fields["start_time"] = str(int(start_ts))
    return _graph_post(env, adset_id, fields)


def write_active(env, obj_id):
    """הפעלה, שלב ב׳: מודעה / אד-סט / קמפיין ל-ACTIVE. הקמפיין תמיד אחרון."""
    return _graph_post(env, obj_id, {"status": "ACTIVE"})


def safety_caps():
    try:
        s = json.loads(SAFETY.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Blocked("config/safety.json לא נקרא")
    caps = {k: s.get(k) for k in ("maxDailyBudgetIls", "maxCampaignDays", "maxActiveDailyIls")}
    missing = [k for k, v in caps.items() if not isinstance(v, (int, float)) or v <= 0]
    if missing:
        raise Blocked(f"חסרות תקרות ב-config/safety.json: {', '.join(missing)} - בלי תקרה אין הפעלה")
    return caps


def account_check(env):
    acc = graph_get(env, f"act_{env['META_AD_ACCOUNT_ID']}", fields="account_status,currency")
    errs = []
    if acc.get("account_status") != 1:
        errs.append(f"חשבון המודעות לא במצב תקין (account_status={acc.get('account_status')}) - לבדוק ב-Ads Manager")
    if acc.get("currency") != "ILS":
        errs.append("מטבע החשבון לא ILS")
    return errs


def active_daily_elsewhere(env, cid):
    """כמה ₪ ליום מוציאים עכשיו כל הקמפיינים הפעילים בחשבון (כולל ידניים), חוץ מהקמפיין הזה."""
    got = graph_get(env, f"act_{env['META_AD_ACCOUNT_ID']}/campaigns", limit=100,
                    fields="id,daily_budget,adsets.limit(25){effective_status,daily_budget}",
                    effective_status=json.dumps(["ACTIVE"]))
    total = 0.0
    for c in got.get("data") or []:
        if str(c.get("id")) == cid:
            continue
        if c.get("daily_budget"):
            total += int(c["daily_budget"]) / 100
            continue
        for a in (c.get("adsets") or {}).get("data") or []:
            if a.get("effective_status") == "ACTIVE" and a.get("daily_budget"):
                total += int(a["daily_budget"]) / 100
    return round(total, 2)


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
        "ads": [{"id": x.get("id"), "status": x.get("status"), "effective_status": x.get("effective_status")} for x in ads],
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


def already_done(req_id, key="request"):
    if not LEDGER.exists():
        return False
    for line in LEDGER.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get(key) == req_id and e.get("result") == "done":
            return True
    return False


def load_action(action_id, cid, entry, start, end):
    """כרטיס "לבצע" במרכז האישורים (טבלת actions) שמתן אישר עכשיו, בדיוק להפעלה הזו."""
    try:
        rows = supa.rest("GET", "actions", {"select": "*", "id": f"eq.{action_id}"})
    except supa.SupaError as e:
        raise Blocked(f"אין חיבור ל-Supabase לבדיקת הכרטיס: {e}")
    if not rows:
        raise Blocked(f"כרטיס #{action_id} לא נמצא")
    r = rows[0]
    p = r.get("params") or {}
    if r.get("kind") != "activate_ads":
        raise Blocked(f"כרטיס #{action_id} הוא לא כרטיס הפעלה")
    if r.get("status") != "working":
        raise Blocked(f"כרטיס #{action_id} לא במצב ביצוע ({r.get('status')})")
    if str(p.get("campaign_id")) != cid or p.get("start") != start or p.get("end") != end:
        raise Blocked(f"כרטיס #{action_id} הוא לקמפיין או לתאריכים אחרים")
    if (r.get("client") or "") != entry["client"]:
        raise Blocked(f"כרטיס #{action_id} של לקוח אחר")
    if not EMAIL_RE.fullmatch(str(r.get("approved_by") or "").strip()):
        raise Blocked(f"כרטיס #{action_id} לא אושר ע\"י כניסה עם מייל")
    try:
        approved = dt.datetime.fromisoformat(str(r.get("approved_at")).replace("Z", "+00:00"))
    except ValueError:
        raise Blocked(f"כרטיס #{action_id} בלי זמן אישור")
    if (dt.datetime.now(dt.timezone.utc) - approved).total_seconds() > ACTION_APPROVAL_MAX_MIN * 60:
        raise Blocked("האישור ישן מדי - לאשר שוב אחרי בדיקה טרייה")
    if already_done(action_id, "action"):
        raise Blocked(f"כרטיס #{action_id} כבר בוצע")
    return r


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
    res = {"ok": False, "action": action, "campaign_id": cid, "confirm": bool(a.confirm), "request": a.request,
           "chat": bool(a.chat)}
    try:
        if not ID_RE.match(cid):
            raise Blocked("מזהה קמפיין לא תקין")
        if a.request and a.chat:
            raise Blocked("או --request (בקשה מהדף) או --chat (\"כן\" של מתן בסשן במק) - לא שניהם")
        if a.confirm and not a.request and not a.chat:
            raise Blocked("--confirm רק עם --request <מספר> (בקשה מהכפתור בדף) או עם --chat (\"כן\" טרי של מתן בסשן במק, אחרי dry-run)")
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
            extends = bool(cur_end and new_end >= cur_end)
            if extends and not a.chat:
                raise Blocked(f"אפשר רק להקדים את תאריך הסיום (היום: {before['end']}). הארכה - ב-Ads Manager, או בבקשה מפורשת בצ'אט")
            noop = False
            after = dict(before, end=end)
            out(f"{'הרצת ניסיון' if not a.confirm else 'ביצוע'} - תאריך סיום: {entry['label']} ({cid})")
            out(f"  לפני: {before['end'] or 'בלי תאריך סיום'}  ←  אחרי: {end} 23:59 (שעון ישראל)")
            if extends:
                out(f"  ⚠️  הארכה: הקמפיין ימשיך להוציא עד {before['daily_ils']} ₪ ליום עד התאריך החדש.")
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
        ledger({"request": a.request, "by": req.get("created_by") if req else ("chat" if a.chat else None),
                "client": entry["client"],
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


def cmd_activate(a):
    cid = a.id
    res = {"ok": False, "action": "activate", "campaign_id": cid, "confirm": bool(a.confirm),
           "action_id": a.action, "chat": bool(a.chat)}
    try:
        if not ID_RE.match(cid):
            raise Blocked("מזהה קמפיין לא תקין")
        if a.action and a.chat:
            raise Blocked("או --action (כרטיס מאושר) או --chat (\"כן\" של מתן בסשן במק) - לא שניהם")
        if a.confirm and not a.action and not a.chat:
            raise Blocked("הפעלה עם --confirm רק עם --action <מספר> (כרטיס שמתן אישר במרכז האישורים) או --chat (\"כן\" טרי בסשן במק)")
        start_arg, end = (a.start or "").strip(), (a.end or "").strip()
        if start_arg != "now" and not DATE_RE.match(start_arg):
            raise Blocked("--start: now או YYYY-MM-DD")
        if not DATE_RE.match(end):
            raise Blocked("חובה תאריך סיום: --end YYYY-MM-DD")
        entry = registry().get(cid)
        if not entry:
            raise Blocked("הקמפיין לא ברשימה meta_campaigns של אף campaign.json - לא קמפיין של המכונה")
        res.update(label=entry["label"], client=entry["client"], folder=entry["folder"])
        card = load_action(a.action, cid, entry, start_arg, end) if a.action else None
        caps = safety_caps()
        env = load_env()
        snap = snapshot(env, cid)
        errs = problems(env, entry, snap, need_single_adset=True) + account_check(env)
        if errs:
            raise Blocked("; ".join(errs))
        adset = snap["adset"]
        if snap["status"] == "ACTIVE" and snap["effective_status"] == "ACTIVE":
            raise Blocked("הקמפיין כבר פעיל. לשינוי תאריך הסיום - set-end")
        if not snap["ads"]:
            raise Blocked("אין מודעות בקמפיין")
        bad = [x["id"] for x in snap["ads"] if x.get("effective_status") in ("DISAPPROVED", "WITH_ISSUES")]
        if bad:
            raise Blocked(f"יש מודעה שנדחתה או עם בעיות ({', '.join(bad)}) - לטפל ב-Ads Manager לפני הפעלה")

        now = dt.datetime.now(TZ)
        cur_start = ts_of(adset.get("start"))
        if start_arg == "now":
            start_dt = now
            # התחלה בעבר נשארת כמו שהיא (Meta לא תמיד מרשה לשנות). התחלה מתוזמנת לעתיד - מקדימים לעכשיו.
            start_ts = (now + dt.timedelta(minutes=2)).timestamp() if cur_start and cur_start > now else None
        else:
            start_dt = dt.datetime.strptime(start_arg, "%Y-%m-%d").replace(tzinfo=TZ)
            if start_dt.date() < now.date():
                raise Blocked("תאריך ההתחלה כבר עבר")
            if start_dt.date() == now.date():
                start_dt = now
                start_ts = (now + dt.timedelta(minutes=2)).timestamp() if cur_start and cur_start > now else None
            else:
                start_ts = start_dt.timestamp()
        end_dt = dt.datetime.strptime(end, "%Y-%m-%d").replace(hour=23, minute=59, tzinfo=TZ)
        if end_dt < now + dt.timedelta(minutes=MIN_LEAD_MIN):
            raise Blocked("תאריך הסיום חייב להיות לפחות שעה קדימה")
        if end_dt < start_dt + dt.timedelta(hours=MIN_RUN_HOURS):
            raise Blocked("Meta דורשת לפחות 24 שעות ריצה בין ההתחלה לסיום")
        days = -(-int((end_dt - start_dt).total_seconds()) // 86400)        # עיגול כלפי מעלה
        daily = float(adset["daily_ils"])
        total = round(daily * days, 2)
        others = active_daily_elsewhere(env, cid)
        limits = []
        if daily > caps["maxDailyBudgetIls"]:
            limits.append(f"תקציב יומי {daily} ₪ מעל התקרה ({caps['maxDailyBudgetIls']} ₪)")
        if days > caps["maxCampaignDays"]:
            limits.append(f"{days} ימים - מעל התקרה ({caps['maxCampaignDays']})")
        if others + daily > caps["maxActiveDailyIls"]:
            limits.append(f"עם ההפעלה הזו כל הפעילים יחד יוציאו {others + daily:g} ₪ ליום - מעל התקרה ({caps['maxActiveDailyIls']} ₪)")
        if limits:
            raise Blocked("; ".join(limits))
        expect = {"daily_ils": daily, "days": days, "total_ils": total, "start": start_arg, "end": end,
                  "start_day": start_dt.strftime("%Y-%m-%d"), "active_after_ils": round(others + daily, 2),
                  "max_active_ils": caps["maxActiveDailyIls"]}
        if card is not None:
            seen = (card.get("check") or {}).get("expect") or {}
            if seen.get("daily_ils") != daily or float(seen.get("total_ils") or -1) < total:
                raise Blocked(f"הנתונים ב-Meta השתנו מאז שאישרת (בכרטיס: {seen.get('daily_ils')} ₪ ליום, עד "
                              f"{seen.get('total_ils')} ₪; עכשיו: {daily} ₪ ליום, עד {total} ₪) - צריך כרטיס חדש")
        before = {"status": snap["status"], "effective_status": snap["effective_status"], "start": adset.get("start_day"),
                  "end": adset.get("end_day"), "daily_ils": daily}
        res.update(before=before, expect=expect)
        when = "מיד" if start_dt == now else f"{start_dt:%d/%m}"
        out(f"{'הרצת ניסיון' if not a.confirm else 'ביצוע'} - הפעלה: {entry['label']} ({cid})")
        out(f"  לפני: {STATUS_HE.get(snap['effective_status'], snap['effective_status'])} · "
            f"{before['start'] or '-'} עד {before['end'] or 'בלי סוף'}")
        out(f"  אחרי: פעיל · מ-{when} עד {end_dt:%d/%m} 23:59")
        out(f"  💰 {daily:g} ₪ ליום × {days} ימים = עד {total:g} ₪")
        out(f"  כל הפעילים בחשבון אחרי ההפעלה: {others + daily:g} ₪ ליום מתוך {caps['maxActiveDailyIls']}")
        if not a.confirm:
            out("👀 הרצת ניסיון בלבד - שום דבר לא השתנה.")
            res["ok"] = True
            finish(0, res)

        # הסדר: תאריכים ← מודעות ← אד-סט ← הקמפיין (המתג הראשי אחרון)
        write_times(env, adset["id"], start_ts, end_dt.timestamp())
        for ad in snap["ads"]:
            if ad.get("status") != "ACTIVE":
                write_active(env, ad["id"])
        if adset.get("status") != "ACTIVE":
            write_active(env, adset["id"])
        write_active(env, cid)
        check = snapshot(env, cid)
        res["after"] = {"status": check["status"], "effective_status": check["effective_status"],
                        "start": (check["adset"] or {}).get("start_day"), "end": (check["adset"] or {}).get("end_day"),
                        "daily_ils": (check["adset"] or {}).get("daily_ils")}
        good = check["status"] == "ACTIVE" and res["after"]["end"] == end
        res["ok"] = good
        ledger({"action": a.action, "by": (card or {}).get("approved_by") or ("chat" if a.chat else None),
                "client": entry["client"], "action_kind": "activate", "campaign_id": cid, "adset_id": adset["id"],
                "before": before, "after": res["after"], "expect": expect, "result": "done" if good else "unverified"})
        if not good:
            out("⚠️  Meta קיבלה את הבקשה, אבל הבדיקה אחריה לא מראה קמפיין פעיל עם התאריך הנכון. לבדוק ב-Ads Manager.")
            finish(1, dict(res, error="ההפעלה לא נראית ב-Meta אחרי הביצוע"))
        out(f"✅ הופעל: {STATUS_HE.get(check['effective_status'], check['effective_status'])} עד {end_dt:%d/%m}")
        finish(0, res)
    except Blocked as e:
        out(f"⛔ {e}")
        if a.confirm:
            ledger({"action": a.action, "action_kind": "activate", "campaign_id": cid, "result": "refused", "error": str(e)})
        finish(1, dict(res, error=str(e)))
    except MetaError as e:
        out(f"❌ Meta: {e}")
        if a.confirm:
            ledger({"action": a.action, "action_kind": "activate", "campaign_id": cid, "result": "error", "error": str(e)})
        finish(1, dict(res, error=f"Meta: {e}"))


def main():
    ap = argparse.ArgumentParser(description="השהיה, תאריך סיום והפעלה לקמפיינים ממומנים של המכונה (בקשה מהדף, כרטיס מאושר, או כן טרי של מתן בצ׳אט)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("status")
    s.add_argument("--client")
    s.add_argument("--json", action="store_true")
    p = sub.add_parser("activate")
    p.add_argument("id")
    p.add_argument("--start", required=True, help="now או YYYY-MM-DD")
    p.add_argument("--end", required=True, help="YYYY-MM-DD (חובה)")
    p.add_argument("--action", type=int, help="מספר כרטיס \"לבצע\" שמתן אישר (live/actions.py)")
    p.add_argument("--chat", action="store_true", help="\"כן\" טרי של מתן בסשן במק, אחרי dry-run")
    p.add_argument("--confirm", action="store_true")
    for name in ("pause", "set-end"):
        p = sub.add_parser(name)
        p.add_argument("id")
        if name == "set-end":
            p.add_argument("--end", required=True)
        p.add_argument("--request", type=int)
        p.add_argument("--chat", action="store_true",
                       help="\"כן\" טרי של מתן בסשן במק, אחרי dry-run (במקום --request)")
        p.add_argument("--confirm", action="store_true")
    a = ap.parse_args()
    if a.cmd == "status":
        try:
            cmd_status(a)
        except (Blocked, MetaError) as e:
            out(f"❌ {e}")
            finish(1, {"ok": False, "error": str(e)})
    if a.cmd == "activate":
        cmd_activate(a)
    cmd_write(a, a.cmd)


if __name__ == "__main__":
    main()
