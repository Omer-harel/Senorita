#!/usr/bin/env python3
# בקשה של סוכן למתן - מופיעה בחדר הצוות ב"מחכה לך" עם כפתורים. מתן עונה מהדף, והתשובה חוזרת לסוכן כמשימה.
#
#   python3 live/ask.py approve --agent social --title "תוכנית דצמבר מחכה לאישור" --body "14 פוסטים..." [--source clients/Madpesa/organic/plan-2026-12.md]
#   python3 live/ask.py reply   --agent copywriter --title "איזה טון לפוסט על הרשויות?" --body "..."
#   python3 live/ask.py multi   --agent social --title "4 שאלות על דצמבר" --source ... \
#        --item "ביגוד חורף (13/12)" "איזה פריט לדחוף?" "קפוצ'ון|סווטשירט|סופטשל" \
#        --item "פניות בדצמבר" "אתם ערוכים לקלוט יותר פניות?" ""
#   python3 live/ask.py paid    --agent creative --title "תמונה לקמפיין הכובעים" --body "dry-run מוכן, עלות משוערת..."
#   python3 live/ask.py action landing --campaign winter-bag-umbrella [--slug bag-umbrella] --title "לפרסם את דף התיק והמטריה"
#   python3 live/ask.py action ads --campaign winter-bag-umbrella --plan plan-real-a.json --title "ליצור את קמפיין A (מושהה)"
#   python3 live/ask.py action activate --campaign winter-bag-umbrella --id 120252946015470512 --start now --end 2026-11-30 \
#        --title "להפעיל את A - צילום אמיתי עד 30/11"   (מ-26/11/2026: הכרטיס מציג את הסכום, מתן לוחץ "להפעיל, עד X ₪")
#        ← בקשת פעולה (docs/eitan-actions.md): המק מריץ dry-run, מתן רואה כרטיס במרכז האישורים ולוחץ "לאשר ולבצע",
#          והמק מבצע דרך הכלי הנעול. התוצאה חוזרת אליך כמשימה. הסוכן לא מבצע בעצמו ולא שולח פקודה - רק קמפיין וקובץ.
#   python3 live/ask.py actions                    # בקשות הפעולה האחרונות והמצב שלהן (קריאה בלבד)
#   python3 live/ask.py list                       # מה פתוח
#   python3 live/ask.py inbox                      # מה מתן העביר לאיתן במק ("להעביר לאיתן במק") - איתן מריץ בתחילת סשן
#   python3 live/ask.py handled <id>               # איתן טיפל בבקשה שהועברה (אחרי "כן" של מתן בסשן)
#
# סוגים: approve = מאשר / לא מאשר + הערה · reply = תיבת תשובה · multi = כמה סעיפים (לכל סעיף אפשרויות, או "" לטקסט חופשי)
#        paid = משהו שעולה כסף או מפרסם. מהדף אפשר רק "להעביר לאיתן במק" או "לא עכשיו" - האישור עצמו רק בסשן במק.
# בקשה היא לא אישור. גם אחרי "מאשר" מהדף - שום פעולה בתשלום לא רצה מהממשק.

import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import supa  # noqa: E402
import clients  # noqa: E402

AGENTS = {p.stem for p in (HERE.parent / ".claude" / "agents").glob("*.md")}


def create(a):
    agent = a.agent or os.environ.get("AGENT_NAME") or ""
    if agent not in AGENTS:
        sys.exit(f"אין סוכן בשם '{agent}'. יש: {', '.join(sorted(AGENTS))}")
    items = []
    for i, (title, text, opts) in enumerate(a.item or [], 1):
        options = [o.strip() for o in opts.split("|") if o.strip()] if opts else []
        items.append({"id": str(i), "title": title.strip(), "text": text.strip(), "options": options, "note": bool(options)})
    if a.kind == "multi" and not items:
        sys.exit("בקשה מסוג multi צריכה לפחות --item אחד.")
    row = {"agent_name": agent, "kind": a.kind, "title": a.title.strip()[:200], "body": (a.body or "").strip()[:4000] or None,
           "items": items, "source": a.source}
    # הלקוח של הבקשה: --client, או לפי הקובץ שב---source (clients/<לקוח>/...). בלי - מדפסה (ברירת המחדל בטבלה).
    cl = clients.resolve(a.client) if a.client else (clients.by_dir(HERE.parent / a.source) if a.source else None)
    if cl is not None:
        row["client"] = cl.slug
    try:
        got = supa.rest("POST", "asks", None, row, "return=representation")
    except supa.SupaError as e:
        if "client" not in row or not str(e).startswith("400"):
            raise
        row.pop("client")      # live/schema_clients.sql עוד לא הורץ
        got = supa.rest("POST", "asks", None, row, "return=representation")
    print(f"✅ בקשה #{got[0]['id']} נוספה ל\"מחכה לך\" בחדר הצוות. כשמתן יענה - התשובה תגיע אליך כמשימה.")


ACTION_KINDS = {"landing": "publish_landing", "ads": "create_ads", "activate": "activate_ads"}
ACTION_STATUS = {"pending": "המק בודק", "invalid": "לא עבר בדיקה", "ready": "מחכה למתן", "declined": "מתן: לא עכשיו",
                 "approved": "אושר, מחכה למק", "working": "בעבודה", "done": "בוצע", "failed": "נכשל", "refused": "המק סירב",
                 "expired": "פג"}


def action(a):
    """בקשת פעולה: שורה בטבלת actions. בלי פקודה - רק סוג, לקוח, קמפיין, וקובץ תוכנית / כתובת. המק בונה את הפקודה."""
    agent = a.agent or os.environ.get("AGENT_NAME") or "manager"
    if agent not in AGENTS:
        sys.exit(f"אין סוכן בשם '{agent}'. יש: {', '.join(sorted(AGENTS))}")
    cl = clients.resolve(a.client) if a.client else clients.resolve()
    if cl is None:
        sys.exit("לא ברור לאיזה לקוח - להוסיף --client")
    if not (cl.dir / "campaigns" / a.campaign).is_dir():
        sys.exit(f"אין קמפיין בשם {a.campaign} אצל {cl.name}")
    params = {"campaign": a.campaign}
    if a.what == "landing" and a.slug:
        params["slug"] = a.slug
    if a.what == "ads":
        params["plan"] = a.plan or "plan.json"
    if a.what == "activate":
        if not (a.id and a.start and a.end):
            sys.exit("הפעלה צריכה --id (מזהה הקמפיין ב-Meta), --start (now או YYYY-MM-DD) ו---end (YYYY-MM-DD, חובה)")
        params.update(campaign_id=a.id, start=a.start, end=a.end)
    row = {"client": cl.slug, "agent_name": agent, "kind": ACTION_KINDS[a.what], "params": params,
           "title": a.title.strip()[:200], "body": (a.body or "").strip()[:4000] or None}
    got = supa.rest("POST", "actions", None, row, "return=representation")
    print(f"✅ בקשת פעולה #{got[0]['id']} נשלחה. המק מריץ dry-run (עד דקה), ואז מתן רואה כרטיס במרכז האישורים. "
          "התוצאה תגיע אליך כמשימה. לא מבצעים בעצמך.")


def list_actions(_):
    rows = supa.rest("GET", "actions", {"select": "id,client,agent_name,kind,title,status,error,created_at",
                                        "order": "id.desc", "limit": "15"}) or []
    if not rows:
        print("אין בקשות פעולה.")
    for r in rows:
        print(f"#{r['id']:<4} {r['client']:12} {r['agent_name']:14} {ACTION_STATUS.get(r['status'], r['status']):14} {r['title']}"
              + (f" - {r['error']}" if r.get("error") else ""))


def list_open(_):
    rows = supa.rest("GET", "asks", {"select": "id,agent_name,kind,title,created_at", "status": "eq.open", "order": "created_at.desc"})
    if not rows:
        print("אין בקשות פתוחות.")
    for r in rows:
        print(f"#{r['id']:<4} {r['agent_name']:16} {r['kind']:8} {r['title']}")


def inbox(_):
    rows = supa.rest("GET", "asks", {"select": "id,agent_name,title,body,answer,answered_at", "status": "eq.forwarded",
                                     "order": "answered_at.asc"})
    if not rows:
        print("אין בקשות שמתן העביר לטיפול במק.")
    for r in rows:
        note = (r.get("answer") or {}).get("note")
        print(f"#{r['id']} ({r['agent_name']}) {r['title']}" + (f"\n   {r['body']}" if r.get("body") else "")
              + (f"\n   הערה של מתן: {note}" if note else ""))
    if rows:
        print("\nאלה מחכים ל\"כן\" טרי של מתן כאן בסשן - להציג לו, ואחרי הטיפול: python3 live/ask.py handled <id>")


def handled(a):
    supa.rest("PATCH", "asks", {"id": f"eq.{a.id}", "status": "eq.forwarded"}, {"status": "answered"}, "return=minimal")
    print(f"✅ בקשה #{a.id} סומנה כמטופלת.")


def main():
    ap = argparse.ArgumentParser(description="בקשה למתן בחדר הצוות")
    sub = ap.add_subparsers(dest="kind", required=True)
    for k in ("approve", "reply", "multi", "paid"):
        s = sub.add_parser(k)
        s.add_argument("--agent", help="ברירת מחדל: AGENT_NAME")
        s.add_argument("--title", required=True)
        s.add_argument("--body")
        s.add_argument("--source", help="הקובץ שהבקשה עליו")
        s.add_argument("--client", help="הלקוח (slug או תיקייה). בלי - לפי --source, ואם אין - מדפסה")
        if k == "multi":
            s.add_argument("--item", nargs=3, action="append", metavar=("TITLE", "TEXT", "OPTIONS"),
                           help='OPTIONS: "א|ב|ג", או "" לתשובה חופשית')
        s.set_defaults(fn=create)
    s = sub.add_parser("action", help="בקשת פעולה: מתן מאשר מהדף, המק מבצע")
    s.add_argument("what", choices=sorted(ACTION_KINDS),
                   help="landing = פרסום דף נחיתה · ads = יצירת מודעות מושהות ב-Meta · activate = הפעלת קמפיין קיים")
    s.add_argument("--id", help="activate: מזהה הקמפיין ב-Meta (מ-meta_campaigns ב-campaign.json)")
    s.add_argument("--start", help="activate: now או YYYY-MM-DD")
    s.add_argument("--end", help="activate: YYYY-MM-DD (חובה)")
    s.add_argument("--campaign", required=True, help="שם תיקיית הקמפיין")
    s.add_argument("--slug", help="landing: הכתובת ב-go.madpesa.co.il (ברירת מחדל: landing_slug ב-campaign.json, אחרת שם הקמפיין)")
    s.add_argument("--plan", help="ads: קובץ התוכנית בתיקיית הקמפיין (ברירת מחדל plan.json)")
    s.add_argument("--agent", help="ברירת מחדל: AGENT_NAME, אחרת manager")
    s.add_argument("--title", required=True)
    s.add_argument("--body", help="מה ולמה, בשתי שורות - מופיע בכרטיס")
    s.add_argument("--client", help="הלקוח (slug או תיקייה). חובה כשיש כמה לקוחות")
    s.set_defaults(fn=action)
    sub.add_parser("actions").set_defaults(fn=list_actions)
    sub.add_parser("list").set_defaults(fn=list_open)
    sub.add_parser("inbox").set_defaults(fn=inbox)
    h = sub.add_parser("handled")
    h.add_argument("id", type=int)
    h.set_defaults(fn=handled)
    a = ap.parse_args()
    if a.kind != "multi":
        a.item = getattr(a, "item", None)
    try:
        a.fn(a)
    except supa.SupaError as e:
        sys.exit(f"לא נשמר - בעיה מול Supabase: {e}")


if __name__ == "__main__":
    main()
