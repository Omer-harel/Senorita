#!/usr/bin/env python3
# לידים (docs/leads.md) - קריאה בלבד מטבלת leads ב-Supabase. לאנליסט (רועי) ולמתן.
#
#   python3 live/leads.py list --client madpesa [--since 30] [--status new|replied|quote|won|lost] [--campaign hitech-tshirts-a] [--slug X] [--json]
#   python3 live/leads.py stats --client madpesa [--since 30] [--json]
#   (--client: slug או שם תיקייה. לקוח יחיד = ברירת מחדל; כמה לקוחות - חובה. כל לקוח רואה רק את הלידים שלו.)
#
# list  - טבלה: #id · תאריך · קוד · סוג · קמפיין · מצב · שם. בלי סכומים - אלה רק ב---json.
# stats - לכל קמפיין (utm_campaign): כמה לידים, לפי סוג ולפי מצב, כמה נסגרו, סכום העסקאות (רק ב---json),
#         ושם הקמפיין ב-Meta (meta_campaign) - נגזר מ-clients/<לקוח>/campaigns/*/plan*.json (name + url_tags),
#         כדי לחבר ל-node tools/meta-report.js --json (שם מדווח campaign = השם ב-Meta).
#
# ערכי עסקה (deal_value_ils), שמות וטלפונים של לקוחות - רק ל---json ולדוח ה-HTML מאחורי הכניסה. לא לצ'אט, לא ל-campaign.json.
# הכלי אף פעם לא כותב. הכתיבה היחידה לטבלה - משרת ה-hub (דפי הנחיתה וחדר הצוות).

import argparse
import json
import sys
import time
import urllib.parse
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import supa  # noqa: E402
import clients  # noqa: E402

ROOT = HERE.parent
SCANNER_NOTE = "סורק אוטומטי"   # הערה שמתחילה כך על ליד "לא רלוונטי" = סורק, לא פנייה (docs/leads.md)
STATUS = {"new": "חדש", "replied": "נענה", "quote": "הצעה", "won": "נסגר", "lost": "לא רלוונטי"}
KIND = {"form": "טופס", "whatsapp": "וואטסאפ", "phone": "טלפון", "manual": "ידני"}
NO_UTM = "(ללא utm)"


def since_iso(days):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - days * 86400))


def fetch(days, select, status=None, campaign=None, slug=None, client=None):
    q = {"select": select, "created_at": f"gte.{since_iso(days)}", "order": "created_at.desc", "limit": "1000"}
    if client is not None:
        q["client"] = f"eq.{client.slug}"
    if status:
        q["status"] = f"eq.{status}"
    if campaign:
        q["campaign"] = f"eq.{campaign}"
    if slug:
        q["slug"] = f"eq.{slug}"
    try:
        return supa.rest("GET", "leads", q) or []
    except supa.SupaError as e:
        if "client" in q and str(e).startswith("400") and "client" in str(e):
            # live/schema_clients.sql עוד לא הורץ - כל הלידים עדיין של מדפסה
            if client.slug != clients.DEFAULT_SLUG:
                return []
            q.pop("client")
            return supa.rest("GET", "leads", q) or []
        if str(e).startswith("404"):
            sys.exit("טבלת leads עוד לא קיימת ב-Supabase - להריץ פעם אחת את live/schema_leads.sql ב-SQL Editor.")
        raise


def client_dir(name):
    """חוק הניתוב: לקוח יחיד = ברירת מחדל; יותר מאחד - חייבים --client (slug או שם תיקייה)."""
    return clients.resolve(name).dir


def meta_names(cdir):
    """utm_campaign → שם הקמפיין ב-Meta, מתוך plan*.json של כל קמפיין (name + url_tags)."""
    out = {}
    for p in sorted(cdir.glob("campaigns/*/plan*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        utm = (urllib.parse.parse_qs(d.get("url_tags") or "").get("utm_campaign") or [""])[0]
        if utm and d.get("name"):
            out[utm] = d["name"]
    return out


def day(iso):
    return f"{int(iso[8:10])}/{int(iso[5:7])}" if iso and len(iso) >= 10 else ""


def cmd_list(a):
    rows = fetch(a.since, "id,code,created_at,kind,slug,campaign,utm_content,status,name,phone,email,note,deal_value_ils",
                 a.status, a.campaign, a.slug, clients.resolve(a.client))
    if a.json:
        print(json.dumps({"since": since_iso(a.since), "days": a.since, "items": rows}, ensure_ascii=False, indent=2))
        return
    if not rows:
        print(f"אין לידים ב-{a.since} הימים האחרונים" + (" בסינון הזה." if (a.status or a.campaign or a.slug) else "."))
        return
    print(f"{'#':<5} {'תאריך':<6} {'קוד':<7} {'סוג':<8} {'קמפיין':<24} {'מצב':<10} שם")
    for r in rows:
        print(f"{r['id']:<5} {day(r['created_at']):<6} {r['code']:<7} {KIND.get(r['kind'], r['kind']):<8} "
              f"{(r.get('campaign') or NO_UTM):<24} {STATUS.get(r['status'], r['status']):<10} {r.get('name') or ''}")
    print(f"\n{len(rows)} לידים. סכומי עסקאות - רק עם --json (לא לצ'אט).")


def cmd_stats(a):
    c = clients.resolve(a.client)
    names = meta_names(c.dir)
    rows = fetch(a.since, "campaign,slug,kind,status,deal_value_ils,note", client=c)
    groups = {}
    scanner = 0
    for r in rows:
        if r["status"] == "lost" and (r.get("note") or "").startswith(SCANNER_NOTE):
            scanner += 1          # לחיצות של סורק אוטומטי (Meta בודקת מודעה חדשה) - לא פניות, לא נספרות
            continue
        g = groups.setdefault(r.get("campaign") or NO_UTM, {"kind": Counter(), "status": Counter(), "slug": Counter(), "won": 0, "deal": 0.0, "n": 0})
        g["n"] += 1
        g["kind"][r["kind"]] += 1
        g["status"][r["status"]] += 1
        g["slug"][r.get("slug") or ""] += 1
        if r["status"] == "won":
            g["won"] += 1
            g["deal"] += float(r.get("deal_value_ils") or 0)
    out = []
    for camp, g in sorted(groups.items(), key=lambda kv: -kv[1]["n"]):
        out.append({"campaign": camp, "meta_campaign": names.get(camp), "slug": g["slug"].most_common(1)[0][0] if g["slug"] else None,
                    "leads": g["n"], "by_kind": dict(g["kind"]), "by_status": dict(g["status"]), "won": g["won"],
                    "deal_total_ils": round(g["deal"], 2)})
    if a.json:
        print(json.dumps({"since": since_iso(a.since), "days": a.since, "scanner_skipped": scanner, "campaigns": out}, ensure_ascii=False, indent=2))
        return
    if not out:
        print(f"אין לידים ב-{a.since} הימים האחרונים.")
        return
    print(f"לידים ב-{a.since} הימים האחרונים, לפי קמפיין (utm_campaign):\n")
    for c in out:
        meta = f" ← ב-Meta: {c['meta_campaign']}" if c["meta_campaign"] else "  (בלי התאמה ל-Meta - לא נמדד בדף)"
        kinds = ", ".join(f"{KIND.get(k, k)} {v}" for k, v in c["by_kind"].items())
        sts = ", ".join(f"{STATUS.get(k, k)} {v}" for k, v in c["by_status"].items())
        print(f"• {c['campaign']}{meta}\n   {c['leads']} לידים ({kinds}) · {sts} · נסגרו: {c['won']}")
    print("\nסכומי עסקאות - רק עם --json ובדוח ה-HTML, לא בצ'אט.")


def main():
    ap = argparse.ArgumentParser(description="לידים מדפי הנחיתה - קריאה בלבד")
    sub = ap.add_subparsers(dest="cmd", required=True)
    l = sub.add_parser("list")
    l.add_argument("--since", type=int, default=30, help="ימים אחורה (ברירת מחדל 30)")
    l.add_argument("--status", choices=sorted(STATUS))
    l.add_argument("--campaign")
    l.add_argument("--slug")
    l.add_argument("--json", action="store_true")
    l.add_argument("--client")
    l.set_defaults(fn=cmd_list)
    s = sub.add_parser("stats")
    s.add_argument("--since", type=int, default=30)
    s.add_argument("--json", action="store_true")
    s.add_argument("--client")
    s.set_defaults(fn=cmd_stats)
    a = ap.parse_args()
    if not 1 <= a.since <= 365:
        sys.exit("--since: בין 1 ל-365 ימים")
    try:
        a.fn(a)
    except supa.SupaError as e:
        sys.exit(f"בעיה מול Supabase: {e}")


if __name__ == "__main__":
    main()
