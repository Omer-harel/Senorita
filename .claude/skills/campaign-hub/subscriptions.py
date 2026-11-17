#!/usr/bin/env python3
# דף המנויים - כל השירותים שהמכונה מחוברת אליהם: מסלול, עלות, יתרות, טוקנים ומה נבדק. אוסף נתונים בלבד;
# הדף נבנה מ-subscriptions_page.py (דרך build_hub.py).
#
# שלושה מקורות:
#   1. config/subscriptions.json - מה שלא נשלף לבד: מסלול, מחיר, למה משתמשים, איפה המפתח יושב.
#   2. logs/subscriptions-live.json - תמונת מצב חיה. נכתבת רק ע"י הפקודות כאן, לא ע"י build_hub.py:
#      refresh  - Meta (תוקף והרשאות הטוקנים, חשבון המודעות, הוצאה, פיקסל, עמוד ואינסטגרם), DigitalOcean
#                 (האפליקציות בחשבון), GitHub (דקות Actions החודש), Supabase (הפרויקט עונה), ואילו מפתחות
#                 קיימים ב-.env. קריאה בלבד - GET בלבד, שום דבר לא נוצר ולא משתנה.
#      record   - מה שזמין רק דרך מחברי ה-MCP בסשן של קלוד: Runway (show_plans_and_credits) ו-Claude
#                 (get_usage). איתן מריץ את כלי הקריאה ורושם כאן את התוצאה.
#   3. היומנים הקיימים: logs/media-ledger.jsonl וקבצי העלות של התמונות (דרך control.py).
#
# לעולם לא נכתבים לתמונת המצב ערכי מפתחות, טוקנים או מזהי חשבון - רק תוקף, הרשאות, יתרות ושמות.
# OpenAI לא נבדק מכאן בכוונה (חוק 8 - בלי קריאות ישירות ל-API שלו).
#
# שימוש:
#   python3 .claude/skills/campaign-hub/subscriptions.py refresh
#   python3 .claude/skills/campaign-hub/subscriptions.py record runway '{"plan":"Pro","plan_credits":0,"purchased_credits":62}'
#   python3 .claude/skills/campaign-hub/subscriptions.py record claude '{"plan":"Team","windows":[...]}'
#   python3 .claude/skills/campaign-hub/subscriptions.py           # הדפסת מה ייכנס לדף

import datetime as dt
import json
import math
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import control  # noqa: E402

ROOT = control.ROOT
REG = ROOT / "config" / "subscriptions.json"
LIVE = ROOT / "logs" / "subscriptions-live.json"
GRAPH = "https://graph.facebook.com"
STALE_HOURS = 36   # תמונת מצב ישנה מזה = הדף אומר שהנתונים לא עדכניים


def load_env():
    """כמו tools/meta-adset-report.py. הערכים נשארים בזיכרון ולא נכתבים לשום מקום."""
    env, p = {}, ROOT / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$", line)
            if m:
                env[m.group(1)] = re.sub(r"^[\"']|[\"']$", "", m.group(2))
    return env


def stamp():
    return control.now().isoformat(timespec="seconds")


# ---------- refresh: Meta ----------

def graph(env, path, token, **q):
    q["access_token"] = token
    url = f"{GRAPH}/{env.get('META_GRAPH_VERSION', 'v21.0')}/{path}?{urllib.parse.urlencode(q)}"
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            msg = json.load(e).get("error", {}).get("message", "")
        except ValueError:
            msg = ""
        return {"error": f"{e.code} {msg}"[:160]}
    except (OSError, ValueError) as e:
        return {"error": str(e)[:160]}


def token_info(env, key):
    tok = env.get(key)
    if not tok:
        return {"present": False}
    d = graph(env, "debug_token", tok, input_token=tok)
    if "error" in d:
        return {"present": True, "error": d["error"]}
    d = d.get("data", {})
    exp = d.get("expires_at") or 0
    return {"present": True, "valid": bool(d.get("is_valid")), "type": d.get("type"), "app": d.get("application"),
            "app_id": d.get("app_id"), "expires": None if not exp else dt.datetime.fromtimestamp(exp, control.TZ).isoformat(),
            "scopes": d.get("scopes") or []}


def refresh_meta(env):
    out = {"checked_at": stamp(), "tokens": {k: token_info(env, k) for k in ("META_ADS_ACCESS_TOKEN", "META_ORGANIC_ACCESS_TOKEN")}}
    tok = env.get("META_ADS_ACCESS_TOKEN")
    acct = env.get("META_AD_ACCOUNT_ID", "")
    if tok and acct:
        acct = acct if acct.startswith("act_") else "act_" + acct
        a = graph(env, acct, tok, fields="name,account_status,disable_reason,currency,amount_spent,spend_cap,balance,timezone_name,business{name},created_time")
        if "error" in a:
            out["account"] = {"error": a["error"]}
        else:
            minor = lambda v: round(float(v or 0) / 100, 2)   # Meta מחזירה סכומים באגורות
            out["account"] = {"name": a.get("name"), "status": a.get("account_status"), "disable_reason": a.get("disable_reason"),
                              "currency": a.get("currency"), "spent_total": minor(a.get("amount_spent")),
                              "spend_cap": minor(a.get("spend_cap")), "balance_due": minor(a.get("balance")),
                              "business": (a.get("business") or {}).get("name"), "created": a.get("created_time")}
        spend = {}
        for preset in ("this_month", "last_month", "maximum"):
            r = graph(env, acct + "/insights", tok, date_preset=preset, fields="spend,impressions,clicks")
            row = (r.get("data") or [{}])[0] if "error" not in r else {}
            spend[preset] = {"spend": float(row.get("spend") or 0), "impressions": int(row.get("impressions") or 0),
                             "clicks": int(row.get("clicks") or 0)} if "error" not in r else {"error": r["error"]}
        out["spend"] = spend
        c = graph(env, acct + "/campaigns", tok, fields="effective_status", limit=200)
        if "error" not in c:
            st = [x.get("effective_status") for x in c.get("data", [])]
            out["campaigns"] = {"total": len(st), "active": st.count("ACTIVE"), "paused": st.count("PAUSED")}
    if tok and env.get("META_PIXEL_ID"):
        p = graph(env, env["META_PIXEL_ID"], tok, fields="name,last_fired_time,is_unavailable")
        out["pixel"] = {"error": p["error"]} if "error" in p else {"name": p.get("name"), "last_fired": p.get("last_fired_time"),
                                                                    "unavailable": p.get("is_unavailable")}
    org = env.get("META_ORGANIC_ACCESS_TOKEN") or tok
    if org and env.get("META_PAGE_ID"):
        p = graph(env, env["META_PAGE_ID"], org, fields="name,followers_count,instagram_business_account{username,followers_count,media_count}")
        if "error" in p:
            out["page"] = {"error": p["error"]}
        else:
            ig = p.get("instagram_business_account") or {}
            out["page"] = {"name": p.get("name"), "followers": p.get("followers_count"),
                           "ig_username": ig.get("username"), "ig_followers": ig.get("followers_count"), "ig_posts": ig.get("media_count")}
    # האפליקציה שב-.env מול האפליקציה שהטוקנים שייכים לה (משווים מזהים, לא כותבים אותם)
    tok_app = next((t.get("app_id") for t in out["tokens"].values() if t.get("app_id")), None)
    out["app"] = {"name": next((t.get("app") for t in out["tokens"].values() if t.get("app")), None),
                  "env_matches_tokens": (env.get("META_APP_ID") == tok_app) if tok_app and env.get("META_APP_ID") else None}
    for t in out["tokens"].values():
        t.pop("app_id", None)
    return out


# ---------- refresh: שאר הספקים ----------

def refresh_do(env, reg):
    tok = env.get("DIGITALOCEAN_ACCESS_TOKEN")
    if not tok:
        return {"checked_at": stamp(), "error": "אין DIGITALOCEAN_ACCESS_TOKEN ב-.env"}
    run_env = dict(os.environ, DIGITALOCEAN_ACCESS_TOKEN=tok)
    try:
        r = subprocess.run(["doctl", "apps", "list", "-o", "json"], capture_output=True, text=True, timeout=40, env=run_env)
        apps = json.loads(r.stdout) if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, ValueError):
        apps = None
    if apps is None:
        return {"checked_at": stamp(), "error": "doctl לא החזיר תשובה (אולי בלי רשת)"}
    prices = reg.get("app_prices", {})
    mine = set(reg.get("machine_apps", []))
    rows = []
    for a in apps:
        s = a.get("spec", {})
        sizes = [x.get("instance_size_slug") for x in s.get("services", []) + s.get("workers", [])]
        known = [prices.get(z) for z in sizes]
        rows.append({"name": s.get("name"), "machine": s.get("name") in mine, "sizes": sizes,
                     "static": len(s.get("static_sites", [])),
                     "usd_month": sum(known) if all(p is not None for p in known) else None,
                     "phase": (a.get("active_deployment") or {}).get("phase"),
                     "last_deploy": a.get("last_deployment_active_at")})
    return {"checked_at": stamp(), "token_ok": True, "apps": rows}


def refresh_github():
    month = control.now().strftime("%Y-%m")
    try:
        r = subprocess.run(["gh", "run", "list", "--repo", control.GH_REPO, "--limit", "1000",
                            "--json", "createdAt,updatedAt,conclusion"], capture_output=True, text=True, timeout=40)
        runs = json.loads(r.stdout) if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, ValueError):
        runs = None
    if runs is None:
        return {"checked_at": stamp(), "error": "gh לא החזיר תשובה"}
    sel = [x for x in runs if str(x.get("createdAt", "")).startswith(month)]
    minutes = 0
    for x in sel:
        a, b = control.parse_time(x.get("createdAt")), control.parse_time(x.get("updatedAt"))
        if a and b:
            minutes += max(1, math.ceil((b - a).total_seconds() / 60))   # GitHub מעגל כל הרצה למעלה לדקה
    return {"checked_at": stamp(), "auth_ok": True, "runs_month": len(sel), "minutes_month": minutes,
            "failed_month": sum(1 for x in sel if x.get("conclusion") in ("failure", "timed_out"))}


def refresh_supabase(env):
    url, key = env.get("SUPABASE_URL"), env.get("SUPABASE_SERVICE_KEY")
    if not (url and key):
        return {"checked_at": stamp(), "error": "חסרים SUPABASE_URL / SUPABASE_SERVICE_KEY"}
    url = url.strip().rstrip("/")
    url = url[: -len("/rest/v1")] if url.endswith("/rest/v1") else url   # כמו live/supa.py
    req = urllib.request.Request(url + "/rest/v1/agents?select=*&limit=1",
                                 headers={"apikey": key.strip(), "Authorization": f"Bearer {key.strip()}"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            ok = r.status < 400
    except Exception as e:   # noqa: BLE001 - כל כשל = "לא עונה", בלי להדפיס את הבקשה
        return {"checked_at": stamp(), "ok": False, "error": type(e).__name__}
    return {"checked_at": stamp(), "ok": ok}


def read_live():
    return control.read_json(LIVE) or {}


def write_live(d):
    LIVE.parent.mkdir(parents=True, exist_ok=True)
    LIVE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def refresh():
    env = load_env()
    reg = {s["id"]: s for s in (control.read_json(REG) or {}).get("services", [])}
    live = read_live()
    live["meta"] = refresh_meta(env)
    live["digitalocean"] = refresh_do(env, reg.get("digitalocean", {}))
    live["github"] = refresh_github()
    live["supabase"] = refresh_supabase(env)
    live["env"] = {"checked_at": stamp(), "present": sorted(k for k, v in env.items() if v)}
    live["refreshed_at"] = stamp()
    write_live(live)
    m = live["meta"]
    print("✅ תמונת מצב נשמרה:", LIVE.relative_to(ROOT))
    print("   Meta:", "טוקנים תקינים" if all(t.get("valid") for t in m["tokens"].values()) else "בעיה בטוקן",
          "| הוצאה החודש:", m.get("spend", {}).get("this_month", {}).get("spend"))
    print("   DigitalOcean:", live["digitalocean"].get("error") or f"{len(live['digitalocean']['apps'])} אפליקציות")
    print("   GitHub:", live["github"].get("error") or f"{live['github']['minutes_month']} דקות Actions החודש")
    print("   Supabase:", "עונה" if live["supabase"].get("ok") else live["supabase"].get("error"))


def record(service, payload):
    data = json.loads(payload)
    bad = [k for k in data if re.search(r"key|token|secret|password", k, re.I)]
    if bad:
        sys.exit(f"לא רושם שדות שנראים כמו סודות: {', '.join(bad)}")
    live = read_live()
    live[service] = dict(data, checked_at=stamp())
    write_live(live)
    print(f"✅ נרשם: {service}")


# ---------- הרכבה לדף ----------

def ledger_month(provider, month):
    return sum(float(d.get("credits") or 0) for d in control.read_jsonl(ROOT / "logs" / "media-ledger.jsonl")
               if d.get("provider") == provider and str(d.get("at", "")).startswith(month))


def age_hours(iso):
    t = control.parse_time(iso) if iso else None
    return None if not t else (control.now() - t).total_seconds() / 3600


def collect(client_dir):
    reg = control.read_json(REG) or {}
    live = read_live()
    t = control.now()
    month = t.strftime("%Y-%m")
    prev = (t.replace(day=1) - dt.timedelta(days=1)).strftime("%Y-%m")
    safety = control.read_json(ROOT / "config" / "safety.json") or {}
    images = [i for d in control.all_client_dirs() for i in control.image_costs(d, control.campaign_names(d))]   # כל הלקוחות - מנוי אחד
    usage = {
        "openai_month": sum(i["usd"] for i in images if i["at"].strftime("%Y-%m") == month),
        "openai_prev": sum(i["usd"] for i in images if i["at"].strftime("%Y-%m") == prev),
        "openai_all": sum(i["usd"] for i in images), "openai_images": len(images),
        "runway_month": ledger_month("runway", month), "runway_prev": ledger_month("runway", prev),
        "elevenlabs_month": ledger_month("elevenlabs", month), "elevenlabs_prev": ledger_month("elevenlabs", prev),
        "runway_cap": safety.get("maxRunwayCreditsPerMonth"), "elevenlabs_cap": safety.get("maxElevenLabsCreditsPerMonth"),
        "daily_budget_ils": safety.get("maxDailyBudgetIls"),
    }
    present = set((live.get("env") or {}).get("present", []))
    keys = []
    for k in reg.get("keys", []):
        row = dict(k)
        if k["where"].startswith(".env"):
            row["present"] = (k["name"] in present) if live.get("env") else None
        keys.append(row)
    return {"services": reg.get("services", []), "keys": keys, "live": live, "usage": usage, "updated": t,
            "live_age": age_hours(live.get("refreshed_at")), "stale_hours": STALE_HOURS}


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "refresh":
        refresh()
    elif len(sys.argv) > 3 and sys.argv[1] == "record":
        record(sys.argv[2], sys.argv[3])
    else:
        d = collect(control.all_client_dirs()[0])
        print("שירותים:", ", ".join(s["name"] for s in d["services"]))
        print("תמונת מצב:", "אין - להריץ refresh" if d["live_age"] is None else f"לפני {d['live_age']:.1f} שעות")
        print("שימוש:", json.dumps(d["usage"], ensure_ascii=False))
