#!/usr/bin/env python3
# כפתורי הקמפיינים - הצד של המק (docs/ads-control.md). ה-runner (live/runner.py) מריץ:
#   python3 live/ads.py tick     כל 20 שניות: בקשות שמתן לחץ בדף (ads_actions) ← dry-run ← ביצוע דרך הכלי הנעול
#   python3 live/ads.py sync     כל 15 דקות ואחרי כל ביצוע: המצב ב-Meta (קריאה בלבד) ← studio_sync בשורה ads:<slug>
#   python3 live/ads.py status   קריאה בלבד: הבקשות האחרונות
#
# הסקריפט לא מדבר עם Meta בעצמו - רק מריץ את tools/meta-ads-control.py. --confirm רק לשורה שהוא תפס עכשיו
# (requested ← working), עם המספר שלה. הלחיצה של מתן מאחורי הכניסה היא ה"כן" (אושר 18/11/2026).

import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import supa  # noqa: E402
import clients  # noqa: E402

TOOL = ROOT / "tools" / "meta-ads-control.py"
CMD = {"pause": "pause", "set_end": "set-end"}
MAX_AGE_MIN = {"pause": 24 * 60, "set_end": 15}     # זהה לכלי - כאן רק כדי לסמן "פג" בלי להריץ אותו
STUCK_MIN = 30                                       # working יותר מזה - ה-runner נפל באמצע
LABEL = {"pause": "השהיה", "set_end": "תאריך סיום"}


def log(msg):
    print(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} קמפיינים: {msg}", flush=True)


def iso(t=None):
    return (t or dt.datetime.now(dt.timezone.utc)).isoformat(timespec="seconds")


def age_min(row):
    t = dt.datetime.fromisoformat(str(row["created_at"]).replace("Z", "+00:00"))
    return (dt.datetime.now(dt.timezone.utc) - t).total_seconds() / 60


def patch(row_id, body, where=None):
    q = {"id": f"eq.{row_id}"}
    q.update(where or {})
    got = supa.rest("PATCH", "ads_actions", q, dict(body, updated_at=iso()), "return=representation")
    return got[0] if got else None


def event(message):
    try:
        supa.add_event({"agent_name": "manager", "event": "Runner", "message": message[:500],
                        "payload": {"ads": True, "runner": True}})
    except supa.SupaError:
        pass


def tool(args, timeout=180):
    """מריץ את הכלי הנעול ומחזיר (קוד, תוצאה, שורות לתצוגה)."""
    try:
        r = subprocess.run([sys.executable, str(TOOL), *args], cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 1, {"ok": False, "error": "הכלי לא סיים בזמן"}, []
    lines = (r.stdout or "").splitlines()
    res = {}
    for line in lines:
        if line.startswith("RESULT "):
            try:
                res = json.loads(line[7:])
            except ValueError:
                pass
    shown = [l for l in lines if l.strip() and not l.startswith("RESULT ")][-8:]
    if not res:
        res = {"ok": False, "error": ((r.stderr or "").strip().splitlines() or ["הכלי לא החזיר תוצאה"])[-1][:300]}
    return r.returncode, res, shown


def args_for(row):
    a = [CMD[row["action"]], str(row["campaign_id"])]
    if row["action"] == "set_end":
        a += ["--end", str((row.get("params") or {}).get("end") or "")]
    return a + ["--request", str(row["id"])]


def handle(row):
    """בקשה אחת: תפיסה ← dry-run ← ביצוע. מחזיר True אם משהו השתנה ב-Meta (כדי לרענן את תמונת המצב)."""
    if age_min(row) > MAX_AGE_MIN[row["action"]]:
        patch(row["id"], {"status": "expired", "error": "המק לא לקח את הבקשה בזמן - ללחוץ שוב בדף", "done_at": iso()},
              {"status": "eq.requested"})
        log(f"#{row['id']}: פג")
        return False
    took = patch(row["id"], {"status": "working"}, {"status": "eq.requested"})     # שלא נבצע פעמיים
    if not took:
        return False
    name = row.get("campaign_label") or row["campaign_id"]
    code, check, shown = tool(args_for(row))
    if code != 0:
        patch(row["id"], {"status": "refused", "check": dict(check, lines=shown), "error": (check.get("error") or "נחסם")[:500],
                          "done_at": iso()})
        log(f"#{row['id']}: נחסם - {check.get('error')}")
        event(f"קמפיינים: {LABEL[row['action']]} ל\"{name}\" לא בוצעה - {check.get('error')}")
        return False
    code, res, shown = tool(args_for(row) + ["--confirm"])
    err = res.get("error") or ""
    status = "done" if code == 0 else ("failed" if err.startswith("Meta") or "לא נראה" in err else "refused")
    patch(row["id"], {"status": status, "check": check, "result": dict(res, lines=shown),
                      "error": None if code == 0 else (res.get("error") or "נכשל")[:500], "done_at": iso()})
    if code == 0:
        what = "מושהה" if row["action"] == "pause" else f"מסתיים ב-{(row.get('params') or {}).get('end')}"
        log(f"#{row['id']}: בוצע")
        event(f"קמפיינים: \"{name}\" {what}" + (" (כבר היה כך)" if res.get("noop") else ""))
    else:
        log(f"#{row['id']}: {status} - {res.get('error')}")
        event(f"קמפיינים: {LABEL[row['action']]} ל\"{name}\" נכשלה - {res.get('error')}")
    return True


def tick():
    changed = False
    old = iso(dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=STUCK_MIN))
    supa.rest("PATCH", "ads_actions", {"status": "eq.working", "updated_at": f"lt.{old}"},
              {"status": "failed", "error": "המק נפל באמצע - לבדוק את המצב ב-Ads Manager ולנסות שוב", "done_at": iso(),
               "updated_at": iso()}, "return=minimal")
    for row in supa.rest("GET", "ads_actions", {"select": "*", "status": "eq.requested", "order": "id.asc", "limit": "10"}) or []:
        try:
            changed = handle(row) or changed
        except supa.SupaError as e:
            log(f"#{row['id']}: Supabase - {e}")
    print("changed" if changed else "quiet")


def sync():
    """המצב ב-Meta לכל לקוח עם meta ← studio_sync (ads:<slug>). הדף קורא את זה דרך /api/ads."""
    for c in clients.all_clients():
        if not c.has_meta:
            continue
        code, res, _ = tool(["status", "--client", c.slug, "--json"], timeout=240)
        data = {"at": iso(), "ok": code == 0, "error": res.get("error"),
                "campaigns": [{k: v for k, v in x.items() if k not in ("account_id",)} for x in res.get("campaigns") or []]}
        supa.rest("POST", "studio_sync", {"on_conflict": "id"}, {"id": f"ads:{c.slug}", "data": data, "updated_at": iso()},
                  "resolution=merge-duplicates,return=minimal")
        log(f"מצב מ-Meta: {c.slug}, {len(data['campaigns'])} קמפיינים" + ("" if code == 0 else f" (שגיאה: {res.get('error')})"))


def status():
    for r in supa.rest("GET", "ads_actions", {"select": "id,created_at,client,action,campaign_label,status,error",
                                              "order": "id.desc", "limit": "15"}) or []:
        print(f"#{r['id']} {r['created_at'][:16]} {r['client']} {LABEL.get(r['action'], r['action'])} "
              f"\"{r.get('campaign_label')}\" - {r['status']}{(' - ' + r['error']) if r.get('error') else ''}")


def main():
    ap = argparse.ArgumentParser(description="כפתורי הקמפיינים - הצד של המק")
    ap.add_argument("cmd", choices=("tick", "sync", "status"))
    a = ap.parse_args()
    if not supa.config():
        sys.exit("Supabase לא מוגדר")
    try:
        {"tick": tick, "sync": sync, "status": status}[a.cmd]()
    except supa.SupaError as e:
        if "ads_actions" in str(e) and ("404" in str(e) or "PGRST" in str(e) or "does not exist" in str(e)):
            sys.exit("הטבלה ads_actions לא קיימת - להריץ live/schema_ads.sql ב-SQL Editor")
        sys.exit(f"Supabase: {e}")


if __name__ == "__main__":
    main()
