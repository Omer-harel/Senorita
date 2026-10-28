#!/usr/bin/env python3
# דוח ביצועים ברמת האד-סט + מדדי וואטסאפ. קריאה בלבד, בטוח תמיד.
#
# למה הכלי הזה קיים:
#   tools/meta-report.js מדווח ברמת הקמפיין וסופר רק לידים (lead / onsite_web_lead).
#   קמפיין click-to-WhatsApp רץ כ-A/B עם שני אד-סטים בתקציב שווה, והתוצאה האמיתית
#   שלו היא "שיחות וואטסאפ שנפתחו" - לא ליד מטופס/אתר. הכלי הזה מדווח לכל אד-סט
#   בנפרד (כדי להשוות A מול B) וחושף את מדדי הוואטסאפ, בדיוק הפער שסומן בצ'קליסט
#   ב-docs/lessons-first-campaign.md (סעיף 6: "שיחות ועלות לשיחה, A מול B").
#
# שימוש:
#   python3 tools/meta-adset-report.py                     ← כל האד-סטים (7 ימים אחרונים)
#   python3 tools/meta-adset-report.py --days 14           ← טווח אחר
#   python3 tools/meta-adset-report.py --campaign caps     ← רק קמפיינים ששמם מכיל "caps"
#   python3 tools/meta-adset-report.py --json              ← פלט JSON (לדשבורד של האנליסט)
#
# כמו meta-report.js: קריאה בלבד. הכלי לעולם לא יוצר/מעדכן/מכבה/מוחק שום דבר ב-Meta,
# ולעולם לא מדפיס את הטוקן מ-.env. אימות מול Meta זהה ל-meta-report.js: הטוקן והחשבון
# נטענים מ-.env (META_ADS_ACCESS_TOKEN, META_AD_ACCOUNT_ID), והקריאה היא GET רגיל ל-Graph API.
#
# מה צריך כדי להריץ מול החשבון החי:
#   קובץ .env בשורש הפרויקט עם META_ADS_ACCESS_TOKEN ו-META_AD_ACCOUNT_ID (טוקן עם ads_read).
#   בלי .env / בלי הערכים - הכלי נעצר מיד עם הודעה ברורה ולא נוגע ב-API. אין צורך בהתקנות
#   (רק ספריית התקן של פייתון). אם משהו נשבר: npm run doctor.

import argparse
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GRAPH = "https://graph.facebook.com"

# שמות סוגי ה-actions שבהם Meta מדווחת על תוצאות click-to-WhatsApp. השמות משתנים מעט בין
# גרסאות ה-API, ולכן אנחנו משווים לפי תת-מחרוזת ולא לפי התאמה מדויקת.
WA_CONVERSATION_SUBSTR = "messaging_conversation_started"  # שיחות שנפתחו (המדד המרכזי)
WA_FIRST_REPLY_SUBSTR = "messaging_first_reply"            # תגובות ראשונות
WA_CONNECTION_SUBSTR = "total_messaging_connection"        # חיבורי התכתבות


def load_env():
    """טוען .env מהשורש בלי תלות חיצונית - אותה שיטה כמו tools/lib/env.js."""
    env = {}
    env_path = ROOT / ".env"
    if not env_path.exists():
        return env
    for line in env_path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$", line)
        if not m:
            continue
        value = re.sub(r"^[\"']|[\"']$", "", m.group(2))
        if value:
            env[m.group(1)] = value
    return env


def require_meta_env(env):
    """מוודא שהטוקן והחשבון קיימים. לא מדפיס ערכים - רק שמות חסרים."""
    missing = [k for k in ("META_ADS_ACCESS_TOKEN", "META_AD_ACCOUNT_ID") if not env.get(k)]
    if missing:
        sys.exit(
            f"❌ חסרים ערכים ב-.env: {', '.join(missing)}. "
            "ממלאים אותם בקובץ .env שבשורש הפרויקט (אותם ערכים ש-meta-report.js משתמש בהם)."
        )


def graph_get(env, path, params):
    """GET רגיל ל-Graph API. READ-ONLY. הטוקן נשלח כפרמטר ולעולם לא מודפס."""
    version = env.get("META_GRAPH_VERSION", "v21.0")
    query = dict(params)
    query["access_token"] = env["META_ADS_ACCESS_TOKEN"]
    url = f"{GRAPH}/{version}/{path}?{urllib.parse.urlencode(query)}"
    try:
        with urllib.request.urlopen(url, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        # גוף השגיאה של Meta מכיל הסבר ברור - מציגים אותו (בלי ה-URL, שמכיל טוקן).
        try:
            body = json.loads(e.read().decode("utf-8"))
            msg = body.get("error", {}).get("error_user_msg") or body.get("error", {}).get("message")
        except Exception:
            msg = None
        raise RuntimeError(msg or f"HTTP {e.code}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"בעיית רשת: {e.reason}")
    if isinstance(data, dict) and data.get("error"):
        raise RuntimeError(data["error"].get("error_user_msg") or data["error"].get("message"))
    return data


def _num(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _sum_actions(actions, substring):
    total = 0.0
    for action in actions or []:
        if substring in action.get("action_type", ""):
            total += _num(action.get("value"))
    return total


def summarize(row):
    """שורת insights גולמית של אד-סט → המדדים שמעניינים אותנו."""
    spend = _num(row.get("spend"))
    wa_conversations = _sum_actions(row.get("actions"), WA_CONVERSATION_SUBSTR)
    cost_per_wa = spend / wa_conversations if wa_conversations else None
    return {
        "campaign": row.get("campaign_name"),
        "adset": row.get("adset_name"),
        "spend_ils": round(spend, 2),
        "impressions": int(_num(row.get("impressions"))),
        "reach": int(_num(row.get("reach"))),
        "clicks": int(_num(row.get("clicks"))),
        "ctr_pct": round(_num(row.get("ctr")), 2),
        "cpc_ils": round(_num(row.get("cpc")), 2),
        "cpm_ils": round(_num(row.get("cpm")), 2),
        "frequency": round(_num(row.get("frequency")), 2),
        "wa_conversations": int(wa_conversations),
        "wa_first_replies": int(_sum_actions(row.get("actions"), WA_FIRST_REPLY_SUBSTR)),
        "wa_connections": int(_sum_actions(row.get("actions"), WA_CONNECTION_SUBSTR)),
        "cost_per_wa_ils": round(cost_per_wa, 2) if cost_per_wa is not None else None,
    }


def fetch(env, days, campaign_filter):
    """שליפת insights ברמת אד-סט. READ-ONLY."""
    until = date.today()
    since = until - timedelta(days=days)
    params = {
        "level": "adset",
        "time_range": json.dumps({"since": since.isoformat(), "until": until.isoformat()}),
        "fields": "campaign_name,adset_name,spend,impressions,reach,clicks,ctr,cpc,cpm,frequency,actions,cost_per_action_type",
        "limit": 100,
    }
    if campaign_filter:
        params["filtering"] = json.dumps(
            [{"field": "campaign.name", "operator": "CONTAIN", "value": campaign_filter}]
        )
    account = env["META_AD_ACCOUNT_ID"].replace("act_", "")
    res = graph_get(env, f"act_{account}/insights", params)
    return since.isoformat(), until.isoformat(), [summarize(r) for r in res.get("data", [])]


def print_report(since, until, rows):
    print(f"\n=== דוח ברמת אד-סט + וואטסאפ · {since} עד {until} ===")
    if not rows:
        print("   אין עדיין נתונים בטווח הזה (אד-סט מושהה או חדש = 0 הוצאה, וזה תקין).")
        return
    for r in rows:
        print(f"\n📣 {r['campaign']}  ←  אד-סט: {r['adset']}")
        print(f"   הוצאה: {r['spend_ils']}₪ · חשיפות: {r['impressions']} · reach: {r['reach']} · קליקים: {r['clicks']}")
        print(f"   CTR: {r['ctr_pct']}% · CPC: {r['cpc_ils']}₪ · CPM: {r['cpm_ils']}₪")
        cpwa = f"{r['cost_per_wa_ils']}₪" if r["cost_per_wa_ils"] is not None else "—"
        print(f"   וואטסאפ: {r['wa_conversations']} שיחות שנפתחו · עלות לשיחה: {cpwa} · תגובות ראשונות: {r['wa_first_replies']}")

    costed = [r for r in rows if r["cost_per_wa_ils"] is not None]
    if len(costed) >= 2:
        best = min(costed, key=lambda r: r["cost_per_wa_ils"])
        print(f"\n✅ הזול ביותר לשיחת וואטסאפ: \"{best['adset']}\" ({best['cost_per_wa_ils']}₪ לשיחה)")
    print("\nℹ️  נתוני קריאה בלבד. כל שינוי בקמפיין - ידנית ב-Ads Manager, באישור מתן.")


def main():
    parser = argparse.ArgumentParser(description="Meta ad-set report incl. WhatsApp (read-only)")
    parser.add_argument("--days", type=int, default=7, help="טווח אחורה בימים (ברירת מחדל 7)")
    parser.add_argument("--campaign", help="רק אד-סטים שקמפיין שלהם מכיל את הטקסט הזה")
    parser.add_argument("--json", action="store_true", help="פלט JSON מובנה במקום טבלה")
    args = parser.parse_args()

    env = load_env()
    require_meta_env(env)

    try:
        since, until, rows = fetch(env, max(1, args.days), args.campaign)
    except RuntimeError as e:
        print(f"❌ שליפת הדוח נכשלה: {e}")
        print("טיפ: הריצו npm run doctor, או הדביקו את השגיאה לקלוד.")
        sys.exit(1)

    if args.json:
        print(json.dumps({"since": since, "until": until, "adsets": rows}, ensure_ascii=False, indent=2))
    else:
        print_report(since, until, rows)


if __name__ == "__main__":
    main()
