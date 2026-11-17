#!/usr/bin/env python3
# מרכז הבקרה - עלויות ותקלות של מכונת הקמפיינים. אוסף נתונים בלבד; הדף נבנה מ-build_hub.py (בהמשך).
#
# עלויות (רק מה שבאמת נמדד - כל השאר נאמר במפורש כ"לא נמדד"):
#   - תמונות (יעל, OpenAI): קבצי ה-JSON שליד כל קריאייטיב. run_cost_usd הוא עלות הריצה כולה וחוזר בכל
#     תמונה - מחלקים ב-images_in_run (כמו collect_costs ב-build_hub.py).
#   - וידאו, קול ומוזיקה (עומר, Runway / ElevenLabs): logs/media-ledger.jsonl. אלה קרדיטים מתוך מנוי
#     ששולם מראש - מוצגים כ"צריכה מהמנוי" עם שווי בדולרים (Runway: קרדיט = $0.01; ElevenLabs Starter:
#     30,000 קרדיטים ב-$6). רינדור מקומי (ffmpeg / HyperFrames) = $0.
#   - קבועות: אחסון hub.madpesa.co.il ב-DigitalOcean ($5 לחודש מ-03/11/2026). דפי הנחיתה - חינם.
#   - לא נמדד: השימוש ב-Claude (כלול במנוי) ותקציב הפרסום ב-Meta (בדוחות של רועי, בנפרד מעלויות AI).
#
# תקלות: פוסט שלא עלה (organic/queue.json, logs/organic-ledger.jsonl), סוכן שדיווח "נתקע"
# (logs/agent-status.jsonl), עבודה שממתינה למתן יותר מדי זמן, הרצות שנכשלו בשעון של GitHub,
# האתר hub ודפי הנחיתה (בדיקת חיים), וקרדיטים שמתקרבים לתקרה החודשית.
#
# תקלה שטופלה (למשל פוסט שפורסם ידנית אחרי שהשעון פספס): נרשמת ב-logs/resolved-incidents.jsonl ועוברת
# ל"טופלו לאחרונה". התור (queue.json) והכלי הנעול לא משתנים. כשמסמנים פוסט שפוספס כ"טופל", גם הרצות
# השעון שנכשלו עד אותו רגע נספרות כטופלו (הן הסיבה שהפוסט פוספס).
#
# ספריית התקן בלבד. לא קורא את .env.
# בדיקה:        python3 .claude/skills/campaign-hub/control.py
# רשימת תקלות:  python3 .claude/skills/campaign-hub/control.py incidents
# סימון טופל:   python3 .claude/skills/campaign-hub/control.py resolve <id> --note "פורסם ידנית ב-Business Suite"

import datetime as dt
import glob
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TZ = dt.datetime.now().astimezone().tzinfo
CREDIT_USD = {"runway": 0.01, "elevenlabs": 6 / 30000}
PROVIDER_NAME = {"runway": "Runway", "elevenlabs": "ElevenLabs", "openai": "OpenAI"}
KIND_NAME = {"video": "קליפ וידאו", "tts": "קריינות", "music": "מוזיקה", "image": "תמונה", "fixed": "מוזיקה"}
FIXED = [{"name": "אחסון hub.madpesa.co.il", "vendor": "DigitalOcean", "usd_month": 5.0, "since": "2026-11-03"},
         {"name": "דפי הנחיתה go.madpesa.co.il", "vendor": "DigitalOcean", "usd_month": 0.0, "since": "2026-10-28"}]
HEALTH_URLS = {"hub": "https://hub.madpesa.co.il/healthz",
               "landing": "https://go.madpesa.co.il/"}
GH_REPO = "MatanNavon2024/Marketing-For-Madpesa"
STALE_WAIT_DAYS = 2      # עבודה שמחכה למתן יותר מזה = אזהרה
RESOLVED_LOG = ROOT / "logs" / "resolved-incidents.jsonl"
RESOLVED_SHOW_DAYS = 14  # כמה זמן "טופלו לאחרונה" מוצג


def now():
    return dt.datetime.now(TZ)


def parse_time(s):
    try:
        t = dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=TZ)


def read_json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def read_jsonl(p):
    out = []
    if Path(p).exists():
        for line in Path(p).read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def campaign_names(client_dir):
    out = {}
    for f in glob.glob(str(client_dir / "campaigns" / "*" / "campaign.json")):
        out[Path(f).parent.name] = (read_json(f) or {}).get("name") or Path(f).parent.name
    return out


# ---------- עלויות ----------

def image_costs(client_dir, names):
    items = []
    for f in glob.glob(str(client_dir / "campaigns" / "**" / "*.json"), recursive=True):
        d = read_json(f)
        if not isinstance(d, dict) or "run_cost_usd" not in d:
            continue
        rel = Path(f).relative_to(client_dir / "campaigns").parts
        slug = rel[1] if rel[0] == "_archive" and len(rel) > 1 else rel[0]
        t = parse_time(d.get("created_at")) or dt.datetime.fromtimestamp(Path(f).stat().st_mtime, TZ)
        items.append({"at": t, "agent": "creative", "provider": "openai", "kind": "image",
                      "campaign": names.get(slug, "ספריית תמונות וארכיון"),
                      "usd": float(d["run_cost_usd"]) / (d.get("images_in_run") or 1), "credits": None,
                      "model": d.get("model") or "", "prepaid": False})
    return items


def media_costs():
    items = []
    for d in read_jsonl(ROOT / "logs" / "media-ledger.jsonl"):
        t = parse_time(d.get("at"))
        prov = d.get("provider")
        if not t or prov not in CREDIT_USD:
            continue
        credits = float(d.get("credits") or 0)
        tool = str(d.get("tool", ""))
        kind = "music" if "music" in tool or d.get("kind") == "music" else d.get("kind")
        items.append({"at": t, "agent": "video", "provider": prov, "kind": kind, "campaign": "וידאו וקול - לא משויך לקמפיין",
                      "usd": credits * CREDIT_USD[prov], "credits": credits, "model": str(d.get("detail", ""))[:60],
                      "prepaid": True})
    return items


def summarize(items, since=None):
    sel = [i for i in items if since is None or i["at"] >= since]
    by = lambda key: sorted(((k, sum(i["usd"] for i in sel if i[key] == k)) for k in {i[key] for i in sel}),
                            key=lambda kv: -kv[1])
    return {"total": sum(i["usd"] for i in sel), "paid": sum(i["usd"] for i in sel if not i["prepaid"]),
            "prepaid": sum(i["usd"] for i in sel if i["prepaid"]), "count": len(sel),
            "by_agent": by("agent"), "by_provider": by("provider"),
            "by_campaign": by("campaign") if any(i["campaign"] for i in sel) else []}


def daily(items, days=30):
    today = now().date()
    out = []
    for k in range(days - 1, -1, -1):
        day = today - dt.timedelta(days=k)
        sel = [i for i in items if i["at"].astimezone(TZ).date() == day]
        out.append({"day": day, "paid": sum(i["usd"] for i in sel if not i["prepaid"]),
                    "prepaid": sum(i["usd"] for i in sel if i["prepaid"])})
    return out


def credit_caps():
    s = read_json(ROOT / "config" / "safety.json") or {}
    month = now().strftime("%Y-%m")
    used = {}
    for d in read_jsonl(ROOT / "logs" / "media-ledger.jsonl"):
        if str(d.get("at", "")).startswith(month):
            used[d.get("provider")] = used.get(d.get("provider"), 0.0) + float(d.get("credits") or 0)
    return [{"provider": p, "name": PROVIDER_NAME[p], "used": used.get(p, 0.0), "cap": cap,
             "pct": (100 * used.get(p, 0.0) / cap) if cap else 0}
            for p, cap in (("runway", s.get("maxRunwayCreditsPerMonth")), ("elevenlabs", s.get("maxElevenLabsCreditsPerMonth")))]


# ---------- תקלות ----------

def resolved():
    """id -> הרישום האחרון, ו-"עד מתי הרצות שנכשלו כבר טופלו"."""
    out, runs_ok_until = {}, None
    for d in read_jsonl(RESOLVED_LOG):
        if d.get("id"):
            out[d["id"]] = d
        t = parse_time(d.get("runs_ok_until"))
        if t and (runs_ok_until is None or t > runs_ok_until):
            runs_ok_until = t
    return out, runs_ok_until


def git_time(path):
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "log", "-1", "--format=%cI", "--", str(path)],
                             capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        out = ""
    return parse_time(out) if out else None


def week_label(name):
    m = re.match(r"\d{4}-(\d{2})-(\d{2})$", name)
    return f"שבוע {int(m.group(2))}/{int(m.group(1))}" if m else name


def incidents(client_dir):
    out = []
    # פוסטים שלא עלו
    for it in (read_json(client_dir / "organic" / "queue.json") or {}).get("items", []):
        st = it.get("status")
        if st in ("missed", "error", "blocked", "failed"):
            t = parse_time(it.get("time"))
            net = "פייסבוק" if it.get("platform") == "facebook" else "אינסטגרם"
            kind = {"story": "סטורי", "reel": "ריל"}.get(it.get("kind"), "פוסט")
            out.append({"id": f"queue:{it.get('key')}:{it.get('platform') or 'instagram'}", "at": t, "severity": "problem",
                        "system": net, "agent": "manager",
                        "title": f"{kind} \"{it.get('name') or it.get('key')}\" לא עלה ב{net}",
                        "detail": it.get("error") or {"missed": "פוספס", "blocked": "נחסם", "failed": "נכשל"}.get(st, st),
                        "fix": "לפרסם ידנית ב-Business Suite, או לבקש מאיתן לתזמן מחדש"})
    for d in read_jsonl(ROOT / "logs" / "organic-ledger.jsonl"):
        if d.get("action") in ("ig_error", "fb_error"):
            out.append({"id": f"ledger:{d.get('action')}:{d.get('key')}:{d.get('at')}", "at": parse_time(d.get("at")), "severity": "problem",
                        "system": "פייסבוק" if d["action"].startswith("fb") else "אינסטגרם", "agent": "manager",
                        "title": "שגיאה בתזמון פוסט", "detail": str(d.get("error", ""))[:140], "fix": "לבדוק עם איתן"})
    # סוכן שנתקע (רק אם הדיווח האחרון על אותה משימה הוא failed)
    last = {}
    for d in read_jsonl(ROOT / "logs" / "agent-status.jsonl"):
        last[(d.get("agent"), d.get("task"))] = d
    for (agent, task), d in last.items():
        if d.get("state") == "failed":
            out.append({"id": f"agent:{agent}:{task}", "at": parse_time(d.get("at")), "severity": "problem", "system": "סוכן", "agent": agent,
                        "title": f"נתקע: {task}", "detail": d.get("note") or "", "fix": "לשאול את איתן מה חסר"})
    # עבודה שמחכה למתן יותר מדי זמן
    today = now()
    for f in sorted(glob.glob(str(client_dir / "organic" / "plan-*.md"))):
        if "⏳" in Path(f).read_text(encoding="utf-8")[:400]:
            t = git_time(f)
            if t and (today - t).days >= STALE_WAIT_DAYS:
                m = re.search(r"plan-(\d{4})-(\d{2})", f)
                months = ["ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי", "אוגוסט", "ספטמבר", "אוקטובר", "נובמבר", "דצמבר"]
                out.append({"id": f"plan:{Path(f).name}", "at": t, "severity": "warning", "system": "אישורים", "agent": "social",
                            "title": f"התוכנית ל{months[int(m.group(2)) - 1]} מחכה לאישור כבר {(today - t).days} ימים",
                            "detail": "", "fix": "לעבור על הטבלה ולענות לשאלות של מאיה"})
    for folder in sorted(glob.glob(str(client_dir / "organic" / "2*"))):
        p = Path(folder)
        try:
            start = dt.date.fromisoformat(p.name)
        except ValueError:
            continue
        if (p / "posts.md").exists() and not (p / "schedule.json").exists():
            left = (start - today.date()).days
            if 0 <= left <= 7:
                out.append({"id": f"week:{p.name}", "at": git_time(p / "posts.md") or today, "severity": "warning" if left > 2 else "problem",
                            "system": "אישורים", "agent": "social",
                            "title": f"החבילה ל{week_label(p.name)} עוד לא מתוזמנת - השבוע מתחיל בעוד {left} ימים",
                            "detail": "", "fix": "לבחור גרסאות, ואיתן מתזמן"})
    # קרדיטים מול התקרה
    for c in credit_caps():
        if c["cap"] and c["pct"] >= 80:
            out.append({"id": f"cap:{c['provider']}:{today:%Y-%m}", "at": today, "severity": "problem" if c["pct"] >= 95 else "warning", "system": c["name"],
                        "agent": "video", "title": f"{c['name']}: נוצלו {c['pct']:.0f}% מהתקרה החודשית",
                        "detail": f"{c['used']:,.0f} מתוך {c['cap']:,}", "fix": "יצירה חדשה תיחסם בתקרה"})
    done, _ = resolved()
    for i in out:
        r = done.get(i["id"])
        if r:
            i.update(severity="resolved", resolved_at=parse_time(r.get("at")), resolved_note=r.get("note") or "")
    out = [i for i in out if i["severity"] != "resolved" or
           (i.get("resolved_at") and (today - i["resolved_at"]).days < RESOLVED_SHOW_DAYS)]
    rank = {"problem": 0, "warning": 1, "resolved": 2}
    return sorted(out, key=lambda i: (rank[i["severity"]], -(i["at"].timestamp() if i["at"] else 0)))


def workflow_runs():
    """הרצות השעון של אינסטגרם ב-GitHub (7 ימים). בלי רשת או gh - None."""
    try:
        r = subprocess.run(["gh", "run", "list", "--repo", GH_REPO, "--limit", "100", "--json", "conclusion,createdAt"],
                           capture_output=True, text=True, timeout=20)
        runs = json.loads(r.stdout) if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, ValueError):
        runs = None
    if runs is None:
        return None
    since = now() - dt.timedelta(days=7)
    runs = [x for x in runs if (parse_time(x.get("createdAt")) or since) >= since]
    _, ok_until = resolved()
    bad = [x for x in runs if x.get("conclusion") in ("failure", "timed_out")]
    handled = [x for x in bad if ok_until and (parse_time(x.get("createdAt")) or since) <= ok_until]
    return {"total": len(runs), "failed": len(bad) - len(handled), "handled": len(handled),
            "ok": sum(1 for x in runs if x.get("conclusion") == "success")}


def ping(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "madpesa-control"}), timeout=8) as r:
            return r.status < 400
    except Exception:
        return False


def health(client_dir, incs):
    runs = workflow_runs()
    missed = [i for i in incs if i["system"] == "אינסטגרם" and i["severity"] != "resolved"]
    caps = credit_caps()
    rows = [
        {"system": "השעון של אינסטגרם", "what": "מפרסם בשעה את הפוסטים שבתור",
         "state": "unknown" if runs is None else ("problem" if runs["failed"] else ("warning" if missed else "ok")),
         "detail": "לא הצלחתי לבדוק" if runs is None else
                   (f"{runs['ok']} הרצות תקינות ב-7 ימים" + (f", {runs['failed']} נכשלו" if runs["failed"] else "") +
                    ((", הרצה אחת שנכשלה כבר טופלה" if runs["handled"] == 1 else f", {runs['handled']} שנכשלו כבר טופלו")
                     if runs.get("handled") else "") +
                    (f". {len(missed)} פוסט פוספס" if missed else ""))},
        {"system": "האתר hub", "what": "דף הבית וחדר הצוות אונליין",
         "state": "ok" if ping(HEALTH_URLS["hub"]) else "problem", "detail": "עונה" if ping(HEALTH_URLS["hub"]) else "לא עונה"},
        {"system": "דפי הנחיתה", "what": "go.madpesa.co.il (כרגע בכתובת הזמנית)",
         "state": "ok" if ping(HEALTH_URLS["landing"]) else "problem", "detail": "עונים" if ping(HEALTH_URLS["landing"]) else "לא עונים"},
    ]
    for c in caps:
        rows.append({"system": c["name"], "what": "קרדיטים החודש מול התקרה",
                     "state": "problem" if c["pct"] >= 95 else ("warning" if c["pct"] >= 80 else "ok"),
                     "detail": f"{c['used']:,.0f} מתוך {c['cap']:,} ({c['pct']:.0f}%)", "pct": c["pct"]})
    return rows


# ---------- הרכבה ----------

def collect_all(client_dirs):
    """מרכז הבקרה משותף לכל הלקוחות (מ-17/11/2026): עלויות התמונות ותקלות מכל תיקיות הלקוחות.
    client_dirs[0] = מדפסה (הבדיקות של האתרים). תקלה/עלות של לקוח אחר מסומנת בשמו."""
    out = None
    for i, cdir in enumerate(client_dirs):
        names = campaign_names(cdir)
        items = image_costs(cdir, names)
        incs = incidents(cdir)
        if i:
            label = client_label(cdir)
            for it in items:
                it["campaign"] = f"{label} · {it.get('campaign') or ''}".rstrip(" ·")
            # הלוגים ותקרות הקרדיטים משותפים - כבר נספרו אצל הלקוח הראשון
            incs = [x for x in incs if not x["id"].startswith(("ledger:", "agent:", "cap:"))]
            for inc in incs:
                inc["title"] = f"{label}: {inc['title']}"
        if out is None:
            out = {"items": items, "incs": incs}
        else:
            out["items"] += items
            out["incs"] += incs
    return _assemble(client_dirs[0], out["items"] + media_costs(), out["incs"])


def client_label(cdir):
    data = read_json(cdir / "client.json") or {}
    return data.get("name") or cdir.name


def collect(client_dir):
    names = campaign_names(client_dir)
    return _assemble(client_dir, image_costs(client_dir, names) + media_costs(), incidents(client_dir))


def _assemble(client_dir, items, incs):
    t = now()
    month_start = t.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    prev_month_start = (month_start - dt.timedelta(days=1)).replace(day=1)
    return {"items": items, "month": summarize(items, month_start),
            "prev_month": summarize([i for i in items if prev_month_start <= i["at"] < month_start]),
            "all": summarize(items), "daily": daily(items), "caps": credit_caps(), "fixed": FIXED,
            "incidents": incs, "health": health(client_dir, incs), "updated": t,
            "first": min((i["at"] for i in items), default=None)}


def all_client_dirs():
    sys.path.insert(0, str(ROOT / "live"))
    import clients
    return [c.dir for c in clients.all_clients()]


def cmd_resolve(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="control.py resolve", description="סימון תקלה כטופלה")
    ap.add_argument("id")
    ap.add_argument("--note", required=True, help="מה נעשה, במשפט אחד")
    a = ap.parse_args(argv)
    ids = {i["id"]: i for i in collect_all(all_client_dirs())["incidents"]}
    if a.id not in ids:
        sys.exit("אין תקלה פתוחה עם המזהה הזה. הרשימה: python3 .claude/skills/campaign-hub/control.py incidents")
    row = {"at": now().isoformat(timespec="seconds"), "id": a.id, "note": a.note}
    if a.id.startswith("queue:"):
        row["runs_ok_until"] = row["at"]   # ההרצות שנכשלו עד עכשיו הן הסיבה לפספוס - טופלו יחד איתו
    RESOLVED_LOG.parent.mkdir(parents=True, exist_ok=True)
    with RESOLVED_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"סומן כטופל: {ids[a.id]['title']}")


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "incidents":
    for i in collect_all(all_client_dirs())["incidents"]:
        print(f"[{i['id']}] {i['severity']} | {i['title']}")
    sys.exit(0)
if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "resolve":
    cmd_resolve(sys.argv[2:])
    sys.exit(0)

if __name__ == "__main__":
    d = collect_all(all_client_dirs())
    f = lambda v: f"${v:,.2f}"
    print("החודש:", f(d["month"]["total"]), "| ישיר:", f(d["month"]["paid"]), "| מהמנויים:", f(d["month"]["prepaid"]))
    print("חודש קודם:", f(d["prev_month"]["total"]), "| מההתחלה:", f(d["all"]["total"]), "| מאז", d["first"])
    print("לפי סוכן (הכל):", [(a, f(v)) for a, v in d["all"]["by_agent"]])
    print("לפי ספק (הכל):", [(a, f(v)) for a, v in d["all"]["by_provider"]])
    print("לפי קמפיין (הכל):", [(a, f(v)) for a, v in d["all"]["by_campaign"]][:8])
    print("תקרות:", [(c["name"], round(c["pct"])) for c in d["caps"]])
    print("תקלות:")
    for i in d["incidents"]:
        print("  ", i["severity"], "|", i["system"], "|", i["title"], "|", i["detail"][:60])
    print("בריאות:")
    for h in d["health"]:
        print("  ", h["state"], "|", h["system"], "|", h["detail"])
