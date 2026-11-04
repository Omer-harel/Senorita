#!/usr/bin/env python3
# בדיקות לחדר הצוות החי (לא חלק מהריצה הרגילה).
#
#   python3 live/check.py                          # החיבור עובד? מה יש בטבלאות? anon חסום?
#   python3 live/check.py send copywriter "..." [--resume]   # שולח משימה לתור, כמו הכפתור בדף
#   python3 live/check.py watch [id]               # מצב הסוכנים והמשימות האחרונות (או משימה אחת)

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import supa  # noqa: E402

STATUS = {"idle": "פנוי", "working": "עובד", "waiting_approval": "ממתין לאישור", "error": "נתקע", "offline": "מנותק"}


def check():
    cfg = supa.config()
    if not cfg:
        sys.exit("חסרים SUPABASE_URL / SUPABASE_SERVICE_KEY ב-.env")
    for t in ("agents", "agent_events", "commands", "asks", "leads", "studio_posts", "studio_sync"):
        try:
            rows = supa.rest("GET", t, {"select": "name" if t == "agents" else "id", "limit": "1000"})
        except supa.SupaError as e:
            sql = "schema_studio.sql" if t.startswith("studio") else f"schema_{t}.sql"
            print(f"⚠️ {t}: הטבלה עוד לא קיימת? ({str(e)[:60]}) - להריץ live/{sql} ב-SQL Editor")
            continue
        print(f"✅ {t}: {len(rows)} שורות")
    anon = os.environ.get("SUPABASE_ANON_KEY")
    if not anon:
        print("(לבדיקת חסימה: SUPABASE_ANON_KEY=... python3 live/check.py - המפתח הציבורי, לא נשמר בשום מקום)")
        return
    for t in ("agents", "commands"):
        req = urllib.request.Request(f"{cfg[0]}/rest/v1/{t}?select=*",
                                     headers={"apikey": anon})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                rows = json.loads(r.read())
            print(("✅" if not rows else "❌") + f" anon קורא {t}: {len(rows)} שורות")
        except urllib.error.HTTPError as e:
            print(f"✅ anon נחסם ב-{t} ({e.code})")
    body = json.dumps({"agent_name": "copywriter", "prompt": "בדיקה"}).encode()
    req = urllib.request.Request(f"{cfg[0]}/rest/v1/commands", data=body, method="POST",
                                 headers={"apikey": anon, "Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=5)
        print("❌ anon הצליח להכניס משימה!")
    except urllib.error.HTTPError as e:
        print(f"✅ anon לא יכול להכניס משימה ({e.code})")


def send(agent, prompt, resume):
    row = supa.rest("POST", "commands", None, {"agent_name": agent, "prompt": prompt, "resume": resume},
                    "return=representation")
    print(f"נשלחה משימה #{row[0]['id']} ל-{agent}. מעקב: python3 live/check.py watch {row[0]['id']}")


def watch(cid):
    if cid:
        c = supa.rest("GET", "commands", {"select": "*", "id": f"eq.{cid}"})
        print(json.dumps(c[0] if c else {}, ensure_ascii=False, indent=2))
        return
    for a in supa.rest("GET", "agents", {"select": "*", "order": "name"}):
        print(f"{a['name']:16} {STATUS.get(a['status'], a['status']):14} {a['updated_at'][:19]}  "
              f"{a.get('current_task') or ''} {('[' + a['current_tool'] + ']') if a.get('current_tool') else ''}")
    print()
    for c in supa.rest("GET", "commands", {"select": "id,agent_name,status,prompt,created_at",
                                           "order": "id.desc", "limit": "8"}):
        print(f"#{c['id']:<4} {c['agent_name']:16} {c['status']:8} {c['prompt'][:60]}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("send")
    s.add_argument("agent")
    s.add_argument("prompt")
    s.add_argument("--resume", action="store_true")
    w = sub.add_parser("watch")
    w.add_argument("id", nargs="?")
    a = ap.parse_args()
    try:
        if a.cmd == "send":
            send(a.agent, a.prompt, a.resume)
        elif a.cmd == "watch":
            watch(a.id)
        else:
            check()
    except supa.SupaError as e:
        sys.exit(f"שגיאה מול Supabase: {e}")


if __name__ == "__main__":
    main()
