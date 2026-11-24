#!/usr/bin/env python3
# חדר הצוות: מה כל סוכן עושה, מה הוא עשה לאחרונה, ומה מחכה למתן.
#
# שלושה מקורות, בסדר הזה:
#   1. logs/agent-status.jsonl - דיווח ישיר. איתן כותב שורה בתחילת ובסוף כל משימה (פקודת log למטה).
#   2. היומנים הקיימים - logs/media-ledger.jsonl (עומר), logs/organic-ledger.jsonl (תזמונים של איתן).
#   3. הקבצים שכל סוכן מייצר (copy.md = נועה, creatives/ = יעל, landing/ = טל...). הזמן נלקח מה-commit
#      האחרון ב-git, ומזמן הקובץ רק כשהקובץ שונה או לא נשמר ב-git (מיזוג של git "נוגע" בכל הקבצים).
# כלל: בלי דיווח ישיר אין "עובד עכשיו". מצב שלא ידוע מוצג "בהפסקת קפה" (לא דיווח), לעולם לא כהצלחה.
#
# תיבת המשימות: hub/tasks/inbox/*.json. הדף team.html מוריד קובץ madpesa-task-*.json לתיקיית ההורדות,
# והפקודה tasks (או הרצת build_hub.py) מעבירה אותו לתיבה. משימה בתיבה היא בקשה - לא אישור לשום הוצאה.
#
# שימוש:
#   python3 .claude/skills/campaign-hub/team.py log --agent copywriter --state working --task "כיתובים לשבוע 15/11" [--campaign premium-bottles] [--note ...] [--task-id <id>]
#   python3 .claude/skills/campaign-hub/team.py tasks                 # משימות פתוחות בתיבה
#   python3 .claude/skills/campaign-hub/team.py done <id> --answer "..."  # סגירת משימה עם תשובה למתן
#   python3 .claude/skills/campaign-hub/team.py snapshot              # כל הנתונים כ-JSON (לבדיקה)

import argparse
import datetime as dt
import glob
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CLIENTS = ROOT / "clients"
STATUS_LOG = ROOT / "logs" / "agent-status.jsonl"
DOWNLOADS = Path.home() / "Downloads"
TZ = dt.datetime.now().astimezone().tzinfo

STATES = ("working", "waiting", "done", "failed", "idle")
STATE_LABELS = {"working": "עובד עכשיו", "waiting": "מחכה לך", "done": "סיים", "failed": "נתקע",
                "idle": "פנוי", "unknown": "בהפסקת קפה"}   # מתן ביקש 03/11: קליל, עם אייקון קפה
STALE_HOURS = 6          # "עובד" בלי עדכון יותר מזה = כנראה הסשן נסגר → "בהפסקת קפה"
FRESH_DONE_DAYS = 3      # "סיים" נשאר מוצג כמה ימים, אחר כך פנוי

# סדר התצוגה = סדר העבודה בקמפיין (manager.md): איתן מנתב, מאיה, אורי (לינקדאין) ונועה כותבים, יעל ועומר מייצרים, טל ודניאל מעלים, רועי מודד.
ORDER = ["manager", "social", "linkedin", "copywriter", "creative", "video", "landing-builder", "campaigner", "analyst"]
# התפקיד שמוצג מתחת לשם בכל מקום בחדר הצוות (מתן ביקש 03/11: תפקיד מתחת לכל שם)
ROLES = {"manager": "המנכ\"ל", "social": "סוכנת הסושיאל", "linkedin": "סוכן הלינקדאין", "copywriter": "קופירייטרית", "creative": "קריאייטיבית",
         "video": "מפיק הווידאו", "landing-builder": "בונה דפי נחיתה", "campaigner": "מנהל הקמפיינים", "analyst": "האנליסט"}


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
                continue
    return out


def ago(t, ref=None):
    """'לפני 3 שעות' / 'אתמול' / 'לפני 5 ימים' / '28/10'."""
    if not t:
        return ""
    s = ((ref or now()) - t).total_seconds()
    if s < 90:
        return "עכשיו"
    if s < 3600:
        m = round(s / 60)
        return f"לפני {m} דקות"
    if s < 86400:
        h = round(s / 3600)
        return "לפני שעה" if h == 1 else ("לפני שעתיים" if h == 2 else f"לפני {h} שעות")
    d = (now().date() - t.astimezone(TZ).date()).days
    if d == 1:
        return "אתמול"
    if d < 7:
        return f"לפני {d} ימים"
    return f"{t.day}/{t.month}"


# ---------- הצוות ----------

def read_agents():
    team = {}
    for f in glob.glob(str(ROOT / ".claude" / "agents" / "*.md")):
        t = Path(f).read_text(encoding="utf-8")
        desc = re.search(r"^description:\s*(.+)$", t, re.M)
        heb = re.search(r"קוראים לך\s+([א-ת]+)", t)
        d = desc.group(1).strip() if desc else ""
        title = re.match(r"(.+?)\s+של המחלקה", d)
        team[Path(f).stem] = {"id": Path(f).stem, "name": heb.group(1) if heb else Path(f).stem,
                              "title": title.group(1) if title else d.split(".")[0],
                              "role": ROLES.get(Path(f).stem, ""), "desc": d}
    ids = [a for a in ORDER if a in team] + sorted(a for a in team if a not in ORDER)
    return [team[a] for a in ids]


# ---------- זמני קבצים ----------

def git_times(paths_root):
    """נתיב יחסי לשורש → זמן ה-commit האחרון שנגע בו."""
    times = {}
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "log", "--format=%x00%cI", "--name-only", "--", paths_root],
                             capture_output=True, text=True, check=False, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return times
    cur = None
    for line in out.splitlines():
        if line.startswith("\x00"):
            cur = parse_time(line[1:])
        elif line and cur and line not in times:
            times[line] = cur
    return times


def git_dirty():
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "-uall", "-z"],
                             capture_output=True, text=True, check=False, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return set()
    return {e[3:] for e in out.split("\x00") if len(e) > 3}


class FileClock:
    def __init__(self, client_dir):
        rel = str(client_dir.relative_to(ROOT))
        self.commits = git_times(rel)
        self.dirty = git_dirty()

    def time(self, p):
        rel = str(Path(p).relative_to(ROOT))
        if rel in self.commits and rel not in self.dirty:
            return self.commits[rel]
        try:
            return dt.datetime.fromtimestamp(Path(p).stat().st_mtime, TZ)
        except OSError:
            return None


# ---------- אותות מהקבצים ----------

def week_label(folder):
    m = re.match(r"\d{4}-(\d{2})-(\d{2})$", folder)
    return f"שבוע {int(m.group(2))}/{int(m.group(1))}" if m else folder


HEB_MONTHS = ["ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי", "אוגוסט", "ספטמבר", "אוקטובר", "נובמבר", "דצמבר"]


def file_signals(client_dir, campaigns, clock):
    """רשימת אירועים מקובצים: (סוכן, תיאור, קמפיין) → הזמן האחרון וכמה קבצים."""
    C = client_dir
    name = lambda slug: campaigns.get(slug, "ספריית התמונות")  # תיקייה בלי campaign.json = ספרייה, לא קמפיין
    rules = [
        # (סוכן, glob, פונקציה שמחזירה (תיאור, קמפיין))
        ("copywriter", "campaigns/*/copy.md", lambda p: (f"קופי ל{name(p.parts[-2])}", p.parts[-2])),
        ("copywriter", "organic/*/posts.md", lambda p: (f"כיתובים ל{week_label(p.parts[-2])}", None)),
        ("social", "organic/*/briefs.md", lambda p: (f"בריפים ל{week_label(p.parts[-2])}", None)),
        ("social", "organic/*/publish-guide.md", lambda p: (f"מדריך פרסום ל{week_label(p.parts[-2])}", None)),
        ("social", "organic/*/schedule.json", lambda p: (f"לוח תזמון ל{week_label(p.parts[-2])}", None)),
        ("social", "organic/plan-*.md", lambda p: (plan_label(p), None)),
        ("linkedin", "linkedin/*/posts.md", lambda p: (f"פוסטי לינקדאין ל{week_label(p.parts[-2])}", None)),
        ("linkedin", "linkedin/*/schedule.json", lambda p: (f"לוח לינקדאין ל{week_label(p.parts[-2])}", None)),
        ("linkedin", "linkedin/plan-*.md", lambda p: (f"לינקדאין: {plan_label(p)}", None)),
        ("creative", "campaigns/*/creatives/*.png", lambda p: (creative_label(p, name), p.parts[-3])),
        ("creative", "campaigns/*/creatives/*.jpg", lambda p: (creative_label(p, name), p.parts[-3])),
        ("creative", "organic/*/post-*.jpg", lambda p: (f"תמונות ל{week_label(p.parts[-2])}", None)),
        ("creative", "organic/*/story-*.jpg", lambda p: (f"סטוריז ל{week_label(p.parts[-2])}", None)),
        ("video", "campaigns/*/creatives/*.mp4", lambda p: (f"סרטון ל{name(p.parts[-3])}", p.parts[-3])),
        ("landing-builder", "campaigns/*/landing/index.html", lambda p: (f"דף נחיתה ל{name(p.parts[-3])}", p.parts[-3])),
        ("campaigner", "campaigns/*/plan.json", lambda p: (f"תוכנית העלאה ל{name(p.parts[-2])}", p.parts[-2])),
        ("campaigner", "campaigns/*/manual-setup.md", lambda p: (f"מדריך הקמה ידני ל{name(p.parts[-2])}", p.parts[-2])),
        ("analyst", "reports/*.html", lambda p: (f"דוח ביצועים {report_date(p)}", None)),
        ("manager", "campaigns/*/campaign.json", lambda p: (f"עדכון מצב: {name(p.parts[-2])}", p.parts[-2])),
    ]
    groups = {}
    for agent, pattern, label in rules:
        for f in glob.glob(str(C / pattern)):
            p = Path(f)
            if "_archive" in p.parts:
                continue
            t = clock.time(p)
            if not t:
                continue
            what, camp = label(p)
            g = groups.setdefault((agent, what), {"agent": agent, "what": what, "campaign": camp, "at": t,
                                                  "count": 0, "path": p, "source": "files"})
            g["count"] += 1
            if t > g["at"]:
                g.update(at=t, path=p)
    return list(groups.values())


def plan_label(p):
    m = re.search(r"plan-(\d{4})-(\d{2})", p.name)
    return f"תוכנית {HEB_MONTHS[int(m.group(2)) - 1]}" if m else "תוכנית חודשית"


def creative_label(p, name):
    return f"תמונות לאורגני של {name(p.parts[-3])}" if p.name.startswith("organic-") else f"קריאייטיב ל{name(p.parts[-3])}"


def report_date(p):
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", p.name)
    return f"{int(m.group(3))}/{int(m.group(2))}" if m else ""


# ---------- אותות מהיומנים ----------

MEDIA_KINDS = {"tts": "קריינות", "music": "מוזיקה", "video": "קליפ וידאו", "image": "תמונת פתיחה", "sfx": "אפקט קול"}


def ledger_signals(client_dir, campaigns):
    out, groups = [], {}
    for d in read_jsonl(ROOT / "logs" / "media-ledger.jsonl"):
        t = parse_time(d.get("at"))
        if not t:
            continue
        tool = str(d.get("tool", ""))
        what = ("מוזיקה" if "music" in tool else "אפקט קול" if "sound_effect" in tool
                else MEDIA_KINDS.get(d.get("kind"), "יצירת מדיה"))
        what += " ב-Runway" if d.get("provider") == "runway" else " ב-ElevenLabs"
        key = (what, t.astimezone(TZ).date())
        g = groups.setdefault(key, {"agent": "video", "what": what, "campaign": None, "at": t, "count": 0,
                                    "credits": 0.0, "source": "media-ledger"})
        g["count"] += 1
        g["credits"] += float(d.get("credits") or 0)
        g["at"] = max(g["at"], t)
    out += groups.values()

    groups = {}
    for d in read_jsonl(ROOT / "logs" / "organic-ledger.jsonl"):
        t = parse_time(d.get("at"))
        a = d.get("action", "")
        if not t or a == "ig_check":
            continue
        week = re.search(r"organic/(\d{4}-\d{2}-\d{2})", d.get("key", ""))
        camp = re.search(r"campaigns/([^/#]+)", d.get("key", ""))
        wl = week_label(week.group(1)) if week else (campaigns.get(camp.group(1), camp.group(1)) if camp else "פוסט")
        kind = {"story": "סטורי", "reel": "ריל"}.get(d.get("kind"), "פוסט")
        if a in ("fb_scheduled", "ig_queued", "fb_queued"):
            agent, what = "manager", f"תזמון פוסטים ל{wl}"
        elif a in ("ig_published", "fb_published"):
            agent, what = None, f"{'אינסטגרם' if a.startswith('ig') else 'פייסבוק'} פרסם {kind} {'עכשיו מהמק' if d.get('now') else 'מהתור'}"
        elif a in ("ig_missed", "fb_missed", "ig_error", "fb_error"):
            agent, what = None, f"{kind} לא עלה בזמן" if a.endswith("missed") else f"שגיאה בפרסום {kind}"
        else:
            continue
        key = (agent, what, t.astimezone(TZ).date())
        g = groups.setdefault(key, {"agent": agent, "what": what, "campaign": None, "at": t, "count": 0,
                                    "source": "organic-ledger", "alert": a.endswith(("missed", "error"))})
        g["count"] += 1
        g["at"] = max(g["at"], t)
    out += groups.values()
    return out


def status_events():
    out = []
    for d in read_jsonl(STATUS_LOG):
        t = parse_time(d.get("at"))
        if t and d.get("agent") and d.get("state") in STATES:
            out.append({**d, "at": t, "source": "status"})
    return sorted(out, key=lambda e: e["at"])


# ---------- מה מחכה למתן (מהקבצים עצמם) ----------

# שורה בטבלת "הגרסאות שנבחרו" שלא מחכה למתן: נבחרה גרסה, או שהצוות עוד עובד עליה (🔄 / "עוד לא נכתבו")
NOT_MATAN = ("גרסה", "🔄", "עוד לא נכתב", "נכתבות", "בכתיבה")


def pending_choices(posts_md):
    """כמה פוסטים בחבילה מחכים שמתן יבחר גרסה, לפי הטבלה "הגרסאות שנבחרו". None = אין טבלה בקובץ."""
    rows, inside = [], False
    for line in posts_md.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            inside = "הגרסאות שנבחרו" in line
            continue
        if inside and line.startswith("|") and not line.startswith("|---"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) >= 2 and cells[0] != "פוסט":
                rows.append(cells[1])
    if not rows:
        return None
    return sum(1 for v in rows if not any(k in v for k in NOT_MATAN))


def waiting_items(client_dir, tasks):
    items = []
    for f in sorted(glob.glob(str(client_dir / "organic" / "plan-*.md"))):
        head = Path(f).read_text(encoding="utf-8")[:400]
        if "⏳" in head:
            items.append({"agent": "social", "what": f"{plan_label(Path(f))} מחכה לאישור שלך",
                          "how": "לעבור על הטבלה ולענות לשאלות של מאיה", "path": Path(f)})
    for f in sorted(glob.glob(str(client_dir / "linkedin" / "plan-*.md"))):
        if "⏳" in Path(f).read_text(encoding="utf-8")[:400]:
            items.append({"agent": "linkedin", "what": f"תוכנית הלינקדאין ({plan_label(Path(f))}) מחכה לאישור שלך",
                          "how": "לעבור על הטבלה ולענות לשאלות של אורי", "path": Path(f)})
    today = now().date()
    for d in sorted(glob.glob(str(client_dir / "organic" / "2*"))):
        p = Path(d)
        try:
            start = dt.date.fromisoformat(p.name)
        except ValueError:
            continue
        if (p / "posts.md").exists() and not (p / "schedule.json").exists() and start + dt.timedelta(days=6) >= today:
            n = pending_choices(p / "posts.md")
            if n:          # None = אין טבלת בחירות בקובץ → כמו פעם, מחכה למתן
                what = (f"החבילה ל{week_label(p.name)} מחכה שתבחר גרסאות" if n is None else
                        f"בחבילה ל{week_label(p.name)}: " + ("פוסט אחד מחכה שתבחר גרסה" if n == 1 else f"{n} פוסטים מחכים שתבחר גרסה"))
                items.append({"agent": "social", "what": what,
                              "how": "לבחור גרסה לכל פוסט, ואז איתן מתזמן", "path": p / "posts.md"})
    opened = [t for t in tasks if t.get("status") != "done"]
    if opened:
        n = len(opened)
        items.append({"agent": "manager", "what": "משימה אחת שלך בתיבה" if n == 1 else f"{n} משימות שלך בתיבה",
                      "how": "איתן יטפל בהן בסשן הבא", "path": None, "from_inbox": True})
    return items


# ---------- תיבת המשימות ----------

def inbox_dir(client_dir):
    return client_dir / "hub" / "tasks" / "inbox"


def sweep_downloads(client_dir):
    """קבצי madpesa-task-*.json מהדף ← לתיבה. מחזיר כמה הועברו."""
    box = inbox_dir(client_dir)
    moved = 0
    for f in sorted(DOWNLOADS.glob("madpesa-task-*.json")):
        d = read_json(f)
        if not isinstance(d, dict) or not str(d.get("text", "")).strip():
            continue
        box.mkdir(parents=True, exist_ok=True)
        d.setdefault("status", "open")
        d["id"] = re.sub(r"[^\w-]", "", str(d.get("id") or f.stem.replace("madpesa-task-", "")))[:40] or f.stem
        (box / f"{d['id']}.json").write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
        f.unlink()
        moved += 1
    return moved


GH_REPO = "MatanNavon2024/Marketing-For-Madpesa"
GH_LABEL = "משימה-מהדף"   # השרת של hub.madpesa.co.il פותח issue עם התווית הזו לכל משימה מהדף אונליין


def gh(*args, timeout=30):
    try:
        r = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError) as e:
        return None, str(e)
    return (r.stdout if r.returncode == 0 else None), r.stderr.strip()


def pull_issues(client_dir):
    """issues פתוחים מהדף אונליין ← hub/tasks/inbox/gh-<מספר>.json. מחזיר (כמה חדשים, שגיאה או None)."""
    out, err = gh("issue", "list", "--repo", GH_REPO, "--label", GH_LABEL, "--state", "open",
                  "--json", "number,title,body,createdAt", "--limit", "50")
    if out is None:
        return 0, err or "gh לא זמין"
    box = inbox_dir(client_dir)
    new = 0
    for it in json.loads(out or "[]"):
        f = box / f"gh-{it['number']}.json"
        if f.exists():
            continue
        m = re.search(r"```json\s*(\{.*?\})\s*```", it.get("body") or "", re.S)
        try:
            d = json.loads(m.group(1)) if m else {}
        except ValueError:
            d = {}
        d = {"id": f"gh-{it['number']}", "created": d.get("created") or it.get("createdAt"), "kind": d.get("kind", "task"),
             "to": d.get("to", "manager"), "text": d.get("text") or it.get("title", ""), "status": "open",
             "source": "online", "issue": it["number"]}
        box.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
        new += 1
    return new, None


def read_tasks(client_dir):
    out = []
    for f in sorted(glob.glob(str(inbox_dir(client_dir) / "*.json"))):
        d = read_json(f)
        if isinstance(d, dict):
            d["file"] = Path(f)
            d["created_t"] = parse_time(d.get("created"))
            d["answered_t"] = parse_time(d.get("answered_at"))
            out.append(d)
    return sorted(out, key=lambda d: d.get("created_t") or now(), reverse=True)


# ---------- הרכבה ----------

def campaign_names(client_dir):
    out = {}
    for f in glob.glob(str(client_dir / "campaigns" / "*" / "campaign.json")):
        c = read_json(f) or {}
        out[Path(f).parent.name] = c.get("name") or Path(f).parent.name
    return out


def collect(client_dir, sweep=True):
    moved = sweep_downloads(client_dir) if sweep else 0
    if sweep:
        pulled, _ = pull_issues(client_dir)   # משימות מהדף אונליין; בלי רשת - ממשיכים בלי
        moved += pulled
    agents = read_agents()
    campaigns = campaign_names(client_dir)
    clock = FileClock(client_dir)
    signals = file_signals(client_dir, campaigns, clock) + ledger_signals(client_dir, campaigns)
    reports = status_events()
    tasks = read_tasks(client_dir)
    waits = waiting_items(client_dir, tasks)
    t_now = now()

    for a in agents:
        mine = sorted([s for s in signals if s["agent"] == a["id"]], key=lambda s: s["at"], reverse=True)
        rep = [e for e in reports if e["agent"] == a["id"]]
        a["recent"] = mine[:4]
        a["last"] = mine[0] if mine else None
        a["waiting"] = [w for w in waits if w["agent"] == a["id"]]
        a["report"] = rep[-1] if rep else None
        state, note = "unknown", "עוד לא דיווח מה הוא עושה - כנראה מחכה למשימה הבאה"
        r = a["report"]
        if r:
            age_h = (t_now - r["at"]).total_seconds() / 3600
            if r["state"] == "working" and age_h > STALE_HOURS:
                state, note = "unknown", f"התחיל \"{r.get('task', '')}\" {ago(r['at'])} - אין עדכון מאז"
            elif r["state"] == "done" and age_h > FRESH_DONE_DAYS * 24:
                state, note = "idle", ""
            else:
                state, note = r["state"], r.get("note") or ""
        if a["waiting"] and state in ("unknown", "idle", "done"):
            state, note = "waiting", a["waiting"][0]["what"]
        a["state"], a["state_label"], a["state_note"] = state, STATE_LABELS[state], note
        a["campaign"] = (r or {}).get("campaign") or ((a["last"] or {}).get("campaign"))
        a["campaign_name"] = campaigns.get(a["campaign"], a["campaign"]) if a["campaign"] else None

    feed = [{**s, "kind": "work"} for s in signals]
    feed += [{"agent": e["agent"], "what": e.get("task", ""), "at": e["at"], "state": e["state"],
              "note": e.get("note"), "campaign": e.get("campaign"), "kind": "status", "count": 1} for e in reports]
    feed += [{"agent": None, "what": ("שאלה" if t.get("kind") == "question" else "משימה") + " ממתן: " + t.get("text", ""),
              "at": t["created_t"], "kind": "task", "count": 1, "from": "matan"} for t in tasks if t.get("created_t")]
    feed += [{"agent": "manager", "what": "ענה לך: " + t.get("answer", ""), "at": t["answered_t"], "kind": "answer", "count": 1}
             for t in tasks if t.get("answered_t") and t.get("answer")]
    feed.sort(key=lambda e: e["at"], reverse=True)

    return {"agents": agents, "feed": feed[:40], "waiting": waits, "tasks": tasks, "moved": moved, "signals": signals,
            "has_reports": bool(reports), "campaigns": campaigns, "updated": t_now}


# ---------- CLI ----------

def only_client():
    """חדר הצוות משותף לכל הלקוחות (מ-17/11/2026): היומן והתיבה יושבים אצל מדפסה, אלא אם צוין --client."""
    sys.path.insert(0, str(ROOT / "live"))
    import clients
    return clients.resolve(None, default=clients.DEFAULT_SLUG).dirname


def cmd_log(a):
    ids = {x["id"] for x in read_agents()}
    if a.agent not in ids:
        sys.exit(f"אין סוכן בשם {a.agent}. יש: {', '.join(sorted(ids))}")
    row = {"at": now().isoformat(timespec="seconds"), "agent": a.agent, "state": a.state, "task": a.task}
    for k in ("campaign", "note", "task_id"):
        if getattr(a, k):
            row[k] = getattr(a, k)
    STATUS_LOG.parent.mkdir(parents=True, exist_ok=True)
    with STATUS_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"נרשם: {a.agent} - {STATE_LABELS[a.state]} - {a.task}")


def cmd_tasks(a):
    client_dir = CLIENTS / (a.client or only_client())
    moved = sweep_downloads(client_dir)
    if moved:
        print("הועבר קובץ אחד מההורדות לתיבה." if moved == 1 else f"הועברו {moved} קבצים מההורדות לתיבה.")
    new, err = pull_issues(client_dir)
    if err:
        print(f"לא הצלחתי לבדוק משימות מהדף אונליין ({err[:120]}). ההורדות נבדקו.")
    elif new:
        print("נוספה משימה אחת מהדף אונליין." if new == 1 else f"נוספו {new} משימות מהדף אונליין.")
    open_ = [t for t in read_tasks(client_dir) if t.get("status") != "done"]
    if not open_:
        print("התיבה ריקה - אין משימות פתוחות ממתן.")
        return
    names = {x["id"]: x["name"] for x in read_agents()}
    for t in open_:
        kind = "שאלה" if t.get("kind") == "question" else "משימה"
        to = names.get(t.get("to") or "manager", t.get("to"))
        print(f"- [{t['id']}] {kind} ל-{to} ({ago(t.get('created_t'))}): {t.get('text', '').strip()}")


def cmd_done(a):
    client_dir = CLIENTS / (a.client or only_client())
    f = inbox_dir(client_dir) / f"{a.id}.json"
    d = read_json(f)
    if not d:
        sys.exit(f"לא מצאתי משימה {a.id} בתיבה")
    if d.get("issue"):
        out, err = gh("issue", "close", str(d["issue"]), "--repo", GH_REPO, "--comment", f"איתן: {a.answer}")
        if out is None:
            sys.exit(f"לא הצלחתי לסגור את ה-issue {d['issue']} ב-GitHub ({err[:120]}). המשימה נשארה פתוחה - נסו שוב.")
    d.update(status="done", answer=a.answer, answered_at=now().isoformat(timespec="seconds"))
    f.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"נסגרה: {a.id}" + (" (וה-issue נסגר עם התשובה)" if d.get("issue") else ""))


def cmd_snapshot(a):
    client_dir = CLIENTS / (a.client or only_client())
    data = collect(client_dir, sweep=False)

    def enc(o):
        if isinstance(o, dt.datetime):
            return o.isoformat(timespec="minutes")
        if isinstance(o, Path):
            return str(o.relative_to(ROOT))
        return str(o)
    print(json.dumps(data, ensure_ascii=False, indent=1, default=enc))


def main():
    ap = argparse.ArgumentParser(description="חדר הצוות - סטטוס סוכנים ותיבת משימות")
    ap.add_argument("--client")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("log", help="דיווח מצב של סוכן")
    p.add_argument("--agent", required=True)
    p.add_argument("--state", required=True, choices=STATES)
    p.add_argument("--task", required=True)
    p.add_argument("--campaign")
    p.add_argument("--note")
    p.add_argument("--task-id", dest="task_id")
    p.set_defaults(fn=cmd_log)
    p = sub.add_parser("tasks", help="משימות פתוחות בתיבה")
    p.set_defaults(fn=cmd_tasks)
    p = sub.add_parser("done", help="סגירת משימה עם תשובה")
    p.add_argument("id")
    p.add_argument("--answer", required=True)
    p.set_defaults(fn=cmd_done)
    p = sub.add_parser("snapshot", help="כל הנתונים כ-JSON")
    p.set_defaults(fn=cmd_snapshot)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
