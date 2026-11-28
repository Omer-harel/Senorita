#!/usr/bin/env python3
# בונה את דף הבית של מכונת הקמפיינים: clients/<לקוח>/hub/index.html - מקומי בלבד, לעולם לא ב-public/.
# עיצוב: "קוקפיט" כהה כמו מרכז הבקרה (06/11/2026) - שורת מדדים, הקמפיין הפעיל ותוכניות החודש בפאנלי זכוכית.
# השכבה המשותפת והפס העליון (רק "לדף הראשי", בלי קישורים לדפי ההאב האחרים - הכרעת מתן) - hub_theme.py.
# המבנה המקורי: סקיצה א׳ "עכשיו" (30/10/2026) והפיד של החודש, סקיצה ב׳ (31/10/2026) - בהיסטוריית git.
#
# קורא: campaigns/*/campaign.json (רק קמפיין עם הקובץ הזה מוצג), public/<slug>/ (מה חי),
# reports/*.html, organic/posts.md, organic/plan-YYYY-MM.md (תוכניות מאיה), inbox/ (תיבת החומרים), קבצי ה-JSON שליד הקריאייטיבים (עלויות), logs/media-ledger.jsonl
# (קרדיטים), config/safety.json (תקרות), .claude/agents/*.md (הצוות).
# לא קורא את .env ולא מציג מזהי חשבון, טוקנים או App ID.
#
# שימוש: python3 .claude/skills/campaign-hub/build_hub.py [--client Madpesa]

import argparse
import datetime as dt
import glob
import html
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CLIENTS = ROOT / "clients"
PUBLIC = ROOT / "public"
TEMP_BASE = "https://go.madpesa.co.il"   # הדומיין הקבוע פעיל מ-08/11/2026 (הזמני היה madpesa-go-8mwnt.ondigitalocean.app)
ACTIVE = ("running", "organic", "ready", "paused", "draft")


def esc(s):
    return html.escape(str(s or ""), quote=True)


def read_json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


# ---------- איסוף נתונים ----------

def live_url(slug):
    page = PUBLIC / slug / "index.html"
    if not page.exists():
        return None
    m = re.search(r'property="og:url"\s+content="([^"]+)"', page.read_text(encoding="utf-8"))
    return m.group(1) if m else f"{TEMP_BASE}/{slug}/"


def collect_campaigns(client_dir):
    out = []
    for f in sorted(glob.glob(str(client_dir / "campaigns" / "*" / "campaign.json"))):
        c = read_json(f)
        if not c:
            continue
        folder = Path(f).parent
        c["slug"] = folder.name
        c["dir"] = folder
        c["live_url"] = live_url(c["landing_slug"]) if c.get("landing_slug") else None
        c["has_draft_landing"] = (folder / "landing" / "index.html").exists()
        c["thumb_src"] = next((folder / x["path"] for x in c.get("final_creatives", [])
                               if (folder / x["path"]).exists()), None)
        out.append(c)
    order = {"running": 0, "organic": 1, "ready": 2, "paused": 3, "draft": 4, "off": 5}
    return sorted(out, key=lambda c: (order.get(c.get("status"), 9), -int((c.get("dates") or {}).get("end", "0").replace("-", "") or 0)))


def parse_posts(md, slug):
    """posts.md בפורמט של הסקיל social-post: טבלת 'לוח פרסום מוצע' + '**תמונה:**' בכל '## פוסט N'."""
    text = md.read_text(encoding="utf-8")
    images = {}
    for m in re.finditer(r"^## פוסט (\d+).*?(?=^## |\Z)", text, re.S | re.M):
        im = re.search(r"\*\*תמונה:\*\*[^`\n]*`([^`]+)`", m.group(0))   # גם "קרוסלה של 4: `post-x.jpg` · ..." - הראשונה
        if im:
            images[m.group(1)] = im.group(1)
    sched = text.split("## לוח פרסום מוצע", 1)[-1]
    out = []
    for m in re.finditer(r"^\|\s*(\d+)\.\s*([^|]+?)\s*\|\s*\*\*([^*]+)\*\*", sched, re.M):
        title, when = m.group(2).strip(), m.group(3).strip()
        dm = re.search(r"(\d{1,2})/(\d{1,2})", when)
        tm = re.search(r"\d{1,2}:\d{2}", when)
        wd = when.split()[0] if when.split() else ""
        day = dt.date(dt.date.today().year, int(dm.group(2)), int(dm.group(1))) if dm else None
        img = images.get(m.group(1))
        img_path = md.parent / img if img and (md.parent / img).exists() else None
        if img_path is None and img and (md.parent.parent / img).exists():   # נתיב יחסי לתיקיית הקמפיין
            img_path = md.parent.parent / img
        out.append({"slug": slug, "title": title.split(' "')[0], "dm": dm.group(0) if dm else "",
                    "weekday": wd, "time": tm.group(0) if tm else "", "date": day,
                    "image": img_path, "dir": md.parent})
    return out


QUEUE_LABELS = {"pending": "בתור", "published": "פורסם", "missed": "פוספס", "cancelled": "בוטל", "blocked": "נחסם", "failed": "נכשל"}
IG_LABELS = {k: f"אינסטגרם {v}" for k, v in QUEUE_LABELS.items()}
FBQ_LABELS = {k: f"פייסבוק {v}" for k, v in QUEUE_LABELS.items()}   # סטורי בפייסבוק - דרך התור והשעון (מ-06/11/2026)
KIND_LABELS = {"post": "פוסט", "story": "סטורי", "reel": "ריל"}


def schedule_states(client_dir):
    """מצב התזמון לפי מפתח פריט (<שבוע>#<id>): פייסבוק מהיומן של tools/meta-organic.py (פוסט/ריל מתוזמנים ב-Meta)
    או מהתור (סטורי); אינסטגרם מהתור. פריט תור בלי platform הוא אינסטגרם (פריטים מלפני 06/11/2026)."""
    states = {}
    ledger = ROOT / "logs" / "organic-ledger.jsonl"
    if ledger.exists():
        for line in ledger.read_text(encoding="utf-8").splitlines():
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("action") == "fb_scheduled":
                states.setdefault(d["key"], {})["fb"] = True
            elif d.get("action") == "fb_published" and d.get("now"):     # פוסט/ריל "עכשיו" בפייסבוק (06/11/2026)
                states.setdefault(d["key"], {}).update(fb=True, fb_now=True)
    for it in (read_json(client_dir / "organic" / "queue.json") or {}).get("items", []):
        if (it.get("platform") or "instagram") == "instagram":
            states.setdefault(it["key"], {}).update(ig=it.get("status"), link=it.get("permalink"))
        else:
            states.setdefault(it["key"], {}).update(fbq=it.get("status"))
    return states


def state_parts(st):
    """(טקסט המצב, אזהרה) מתוך רשומת schedule_states."""
    parts = []
    if st.get("fb"):
        parts.append("פייסבוק פורסם" if st.get("fb_now") else "פייסבוק מתוזמן")
    elif st.get("fbq"):
        parts.append(FBQ_LABELS.get(st["fbq"], st["fbq"]))
    if st.get("ig"):
        parts.append(IG_LABELS.get(st["ig"], st["ig"]))
    warn = st.get("ig") in ("missed", "blocked", "failed") or st.get("fbq") in ("missed", "blocked", "failed")
    return " · ".join(parts), warn


def attach_states(posts, client_dir):
    """מצמיד לכל פוסט את מצב התזמון שלו, לפי השעה ב-schedule.json שבתיקיית השבוע."""
    states = schedule_states(client_dir)
    queue = (read_json(client_dir / "organic" / "queue.json") or {}).get("items", [])
    for p in posts:
        sched = read_json(p["dir"] / "schedule.json") or {}
        week = p["dir"].relative_to(client_dir).as_posix()
        when = f"{p['date']:%Y-%m-%d}T{int(p['time'].split(':')[0]):02d}:{p['time'].split(':')[1]}" \
            if p["date"] and p["time"] else None
        sp = next((s for s in sched.get("posts", []) if s.get("time") == when and (s.get("kind") or "post") == "post"), None)
        key = f"{week}#{sp['id']}" if sp else None
        if not key and when:   # פוסט שפורסם "עכשיו", או שהתזמון שלו בתיקייה אחרת: מזהים לפי התור - אותה שעה ואותו שם
            key = next((it["key"] for it in queue if it.get("time") == when and (it.get("kind") or "post") == "post"
                        and (it.get("name") or "").startswith(p["title"])), None)
        st = states.get(key, {}) if key else {}
        p["key"] = key   # לעדכון החי מהתור אונליין (LIVE_JS)
        p["fb"] = bool(st.get("fb"))
        text, warn = state_parts(st)
        p["state"] = text or ("מוכן לתזמון" if sp else "")
        p["state_warn"] = warn
        p["link"] = st.get("link")
        alt = sp.get("alt_text") if sp else None
        p["alt"] = (alt[0] if alt else "") if isinstance(alt, list) else (alt or "")


def collect_extras(client_dir, campaigns):
    """סטוריז ורילים מ-schedule.json של כל שבוע (רשומות שאינן post). אין להם שורה ב-posts.md, אז הם נאספים
    ישירות מהתזמון ומוצגים ליד הפוסטים של אותו שבוע, עם אותו מצב (state_html)."""
    states = schedule_states(client_dir)
    dirs = [(client_dir / "campaigns" / c["slug"] / c["organic"], c["slug"]) for c in campaigns
            if c.get("organic") and (client_dir / "campaigns" / c["slug"] / c["organic"]).exists()]
    dirs += [(Path(p).parent, None) for p in sorted(glob.glob(str(client_dir / "organic" / "*" / "schedule.json")))
             if Path(p).parent.name != "studio"]
    out = []
    for d, slug in dirs:
        week = d.relative_to(client_dir).as_posix()
        for sp in (read_json(d / "schedule.json") or {}).get("posts", []):
            kind = sp.get("kind") or "post"
            if kind == "post" or not sp.get("time"):
                continue
            try:
                t = dt.datetime.fromisoformat(sp["time"])
            except ValueError:
                continue
            key = f"{week}#{sp.get('id')}"
            st = states.get(key, {})
            text, warn = state_parts(st)
            img = sp.get("cover") or (sp.get("images") or [None])[0]
            out.append({"kind": kind, "kind_label": KIND_LABELS[kind], "title": sp.get("name") or sp.get("id"), "slug": slug,
                        "date": t.date(), "time": f"{t:%H:%M}", "dm": f"{t.day}/{t.month}", "weekday": HEB_DAYS[t.weekday()],
                        "image": str(d / img) if img else None, "video": sp.get("video"), "key": key, "fb": bool(st.get("fb")),
                        "state": text or "מוכן לתזמון", "state_warn": warn, "link": st.get("link"), "platforms": sp.get("platforms") or []})
    return sorted(out, key=lambda e: (e["date"], e["time"]))


def collect_organic(client_dir, campaigns):
    posts = []
    for c in campaigns:   # שבוע של קמפיין: campaign.json -> "organic"
        if c.get("organic") and (client_dir / "campaigns" / c["slug"] / c["organic"]).exists():
            posts += parse_posts(client_dir / "campaigns" / c["slug"] / c["organic"], c["slug"])
    for md in sorted(glob.glob(str(client_dir / "organic" / "*" / "posts.md"))):   # שבועות כלליים של מאיה
        posts += parse_posts(Path(md), None)
    attach_states(posts, client_dir)
    return sorted(posts, key=lambda p: p["date"] or dt.date.max)


HEB_DAYS = ("שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת", "ראשון")
HEB_MONTHS = ("ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי", "אוגוסט", "ספטמבר", "אוקטובר", "נובמבר", "דצמבר")
WHAT_NEEDED = "מה-צריך.txt"


def real_file(x):
    """קובץ אמיתי בתיבה. קובץ iCloud שעוד לא ירד למק נראה כמו '.שם.icloud' - גם הוא נספר."""
    if not x.is_file():
        return False
    return not x.name.startswith(".") or x.name.endswith(".icloud")


def md_section(text, title):
    """התוכן שמתחת ל-'## <title>' עד ה-'## ' הבא (כותרות ### נשארות בפנים)."""
    m = re.search(r"^##\s+" + re.escape(title) + r"[^\n]*\n(.*?)(?=^##\s|\Z)", text, re.S | re.M)
    return m.group(1) if m else None


def md_clean(s):
    return re.sub(r"\*\*|`", "", s or "").strip()


def md_table(block):
    """הטבלה הראשונה בבלוק -> רשימת שורות כמילון לפי שמות העמודות בשורת הכותרת (לא לפי מיקום)."""
    lines = []
    for line in (block or "").splitlines():
        if line.strip().startswith("|"):
            lines.append(line.strip())
        elif lines:
            break

    def cells(line):
        parts = line.replace("\\|", "\x00").strip().strip("|").split("|")
        return [p.replace("\x00", "|").strip() for p in parts]

    if len(lines) < 2:
        return []
    head = [md_clean(h) for h in cells(lines[0])]
    rows = []
    for line in lines[1:]:
        if re.fullmatch(r"[\s|:\-]+", line):
            continue
        c = cells(line)
        rows.append(dict(zip(head, c + [""] * (len(head) - len(c)))))
    return rows


def pick(row, name):
    """ערך העמודה לפי השם: קודם שם מדויק, אחר כך עמודה ששמה מכיל את השם. עמודה חסרה -> ''."""
    if name in row:
        return row[name]
    return next((v for k, v in row.items() if name in k), "")


def md_inline(s):
    out = esc(s)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    return re.sub(r"`([^`]+)`", r'<code dir="ltr">\1</code>', out)


def dm_txt(d):
    return f"{d.day}/{d.month}" if d else ""


def span_txt(a, b):
    if not a or not b:
        return dm_txt(a or b)
    if a == b:
        return dm_txt(a)
    if a.month == b.month:
        return f"{a.day}-{b.day}/{b.month}"
    return f"{a.day}/{a.month}-{b.day}/{b.month}"


def image_source(cell):
    """מקור התמונה לפי האימוג'י בעמודת 'תמונה'.
    need  - 📥 בלי חלופה: חייבים צילום ממתן (כתום).
    maybe - 📥 עם 🎨 או עם 'ואם לא/ואם אין': צילום אם יש, ואם לא - יעל (אפור).
    art / old / reel - 🎨 יעל תכין / 🖼️ תמונה קיימת / 🎬 ריל - לפי האימוג'י הראשון בתא."""
    if "📂" in cell:   # לקוח שמעלה חומרים לגוגל דרייב משלו (לירז), בלי תיבה בריפו
        return {"kind": "need", "label": "צילום מהדרייב"}
    has_in, has_art = "📥" in cell, "🎨" in cell
    fallback = re.search(r"ואם (לא|אין)|אם אין|אחרת", cell)
    path = re.search(r"`([^`]+)`", cell)
    if has_in and not has_art and not fallback:
        return {"kind": "need", "label": "צילום ממך"}
    if has_in:
        if has_art and cell.index("🎨") < cell.index("📥"):
            return {"kind": "maybe", "label": "יעל, או צילום שלך", "icon": "brush"}
        return {"kind": "maybe", "label": "צילום שלך, או יעל" if has_art else "צילום שלך, אם יש", "icon": "cam"}
    found = sorted((cell.index(e), k) for e, k in (("🖼", "old"), ("🎨", "art"), ("🎬", "reel")) if e in cell)
    kind = found[0][1] if found else ""
    label = {"old": "תמונה קיימת", "art": "יעל תכין", "reel": "ריל, עומר"}.get(kind, "")
    return {"kind": kind, "label": label, "path": path.group(1) if (kind == "old" and path) else None}


def inbox_index(inbox):
    """תיקיות הפוסטים בתיבה: <YYYY-MM>/<dd-mm> <שם>/ -> {(יום, חודש): {dir, files}}.
    'הגיע חומר' = יש בתיקייה קובץ שהוא לא מה-צריך.txt."""
    out = {}
    if not inbox.is_dir():
        return out
    for month in inbox.iterdir():
        if not (month.is_dir() and re.fullmatch(r"\d{4}-\d{2}", month.name)):
            continue
        for d in month.iterdir():
            m = re.match(r"\s*(\d{1,2})[-./](\d{1,2})", d.name)
            if not (d.is_dir() and m):
                continue
            files = [x for x in d.rglob("*") if real_file(x) and x.name != WHAT_NEEDED]
            out[(int(m.group(1)), int(m.group(2)))] = {"dir": d, "files": len(files)}
    return out


SRC_EMOJI = re.compile(r"[📂📥🎨🖼🎬️]")


def collect_briefs(client_dir):
    """הבריפים של מאיה לפי יום: '## פוסט N - ... · <יום> dd/mm, hh:mm' בכל organic/*/briefs.md -> {(יום, חודש): טקסט}."""
    out = {}
    files = sorted(glob.glob(str(client_dir / "organic" / "*" / "briefs.md")))
    files += sorted(glob.glob(str(client_dir / "campaigns" / "*" / "*" / "briefs.md")))
    for f in files:
        text = Path(f).read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"^##\s+([^\n]*)\n(.*?)(?=^##\s|\Z)", text, re.S | re.M):
            dm = re.search(r"(\d{1,2})/(\d{1,2})", m.group(1))
            if dm and "פוסט" in m.group(1):
                out.setdefault((int(dm.group(1)), int(dm.group(2))), {"head": m.group(1).strip(), "body": m.group(2).strip(),
                                                                    "file": str(Path(f).relative_to(client_dir))})
    return out


def week_folder_files(client_dir, n):
    """תיבה בנויה לפי שבועות (לירז, גוגל דרייב): כמה קבצים בתיקייה 'שבוע <n> ...', בלי קובץ ה-📌."""
    inbox = client_dir / "inbox"
    if not n or not inbox.exists():
        return None
    for d in inbox.iterdir():
        if d.is_dir() and re.match(rf"שבוע\s*{n}\b", d.name):
            return sum(1 for x in d.rglob("*") if real_file(x) and not x.name.startswith("📌"))
    return None


def parse_plan(path, year, month, client_dir, posts_by_date, inbox_dirs):
    text = path.read_text(encoding="utf-8")
    head = text[:400]
    status = "approved" if "✅ אושר" in head else ("pending" if "⏳" in head else "draft")

    # חומרים לבקש: שבוע -> תאריך היעד ומה מבקשים
    materials, due_by_week = [], {}
    for r in md_table(md_section(text, "חומרים לבקש")):
        wk = re.match(r"\s*(\d+)", md_clean(pick(r, "שבוע")))
        due = md_clean(pick(r, "עד מתי"))
        dm = re.search(r"(\d{1,2})/(\d{1,2})", due)
        if wk and dm:
            due_by_week[wk.group(1)] = f"{int(dm.group(1))}/{int(dm.group(2))}"
        materials.append({"week": md_clean(pick(r, "שבוע")), "what": pick(r, "מה לבקש") or pick(r, "מה"),
                          "due": re.sub(r"\s*\(.*?\)", "", due)})

    questions = []
    for line in (md_section(text, "שאלות למתן") or "").splitlines():
        m = re.match(r"\s*\d+\.\s+(.+)$", line)
        if m:
            questions.append(m.group(1).strip())
        elif questions and line.strip() and not line.lstrip().startswith((">", "#", "|", "-")):
            questions[-1] += " " + line.strip()

    weeks, order, cur = {}, [], None
    briefs = collect_briefs(client_dir)
    table = md_table(md_section(text, "לוח החודש"))
    for r in table:
        wk = re.match(r"\s*(\d+)\s*(?:\(([^)]*)\))?\s*(.*)$", md_clean(pick(r, "שבוע")))
        when = md_clean(pick(r, "יום ושעה") or pick(r, "יום"))
        dm = re.search(r"(\d{1,2})/(\d{1,2})", when)
        tm = re.search(r"\d{1,2}:\d{2}", when)
        day = None
        if dm:
            mo = int(dm.group(2))
            yr = year + 1 if mo < month - 6 else (year - 1 if mo > month + 6 else year)
            try:
                day = dt.date(yr, mo, int(dm.group(1)))
            except ValueError:
                day = None
        wd = when.split()[0] if when and not when[0].isdigit() else ""
        if wk and wk.group(1):
            cur = wk.group(1)
        key = cur or (str(day - dt.timedelta(days=(day.weekday() + 1) % 7)) if day else "?")
        if key not in weeks:
            weeks[key] = {"range": "", "label": "", "tiles": []}
            order.append(key)
        if wk and wk.group(2):
            weeks[key]["range"] = wk.group(2).strip()
        if wk and wk.group(3) and not weeks[key]["label"]:
            weeks[key]["label"] = wk.group(3).strip()

        topic = md_clean(pick(r, "נושא"))
        short = md_clean(pick(r, "שם קצר"))
        if not short:   # עמודה חסרה או ריקה: הנושא עד הנקודתיים, עד 3 מילים
            short = " ".join(re.sub(r"\(.*?\)", "", topic.split(":")[0]).split()[:3])
        src = image_source(pick(r, "תמונה"))
        if src.get("path") and (client_dir / src["path"]).exists():
            src["image"] = client_dir / src["path"]
        due = due_by_week.get(cur) if cur else None
        if not due and day:   # ברירת מחדל: יום רביעי שלפני השבוע של הפוסט
            due = dm_txt(day - dt.timedelta(days=(day.weekday() + 1) % 7 + 4))
        weeks[key]["tiles"].append({
            "date": day, "dm": dm_txt(day), "weekday": wd, "time": tm.group(0) if tm else "",
            "topic": topic, "short": short or topic[:24], "aud": md_clean(pick(r, "קהל")),
            "src": src, "due": due, "post": posts_by_date.get(day) if day else None,
            "inbox": inbox_dirs.get((day.day, day.month)) if day else None,
            "product": md_clean(pick(r, "מוצר")), "angle": md_clean(pick(r, "זווית")),
            "fmt": md_clean(pick(r, "פורמט")), "week_n": cur,
            "shoot": re.sub(r"^\s*(מהדרייב|מהתיבה)\s*:\s*", "", SRC_EMOJI.sub("", pick(r, "תמונה")).strip()),
            "brief": briefs.get((day.day, day.month)) if day else None})

    tiles = [t for k in order for t in weeks[k]["tiles"]]
    cj = read_json(client_dir / "client.json") or {}
    wf = {}
    for t in tiles:
        if t["week_n"] not in wf:
            wf[t["week_n"]] = week_folder_files(client_dir, t["week_n"])
        t["week_files"] = wf[t["week_n"]]
        t["drive"] = cj.get("materials_url")
    for k in order:
        w = weeks[k]
        ds = [t["date"] for t in w["tiles"] if t["date"]]
        if not w["range"] and ds:
            w["range"] = span_txt(min(ds), max(ds))
    ds = [t["date"] for t in tiles if t["date"]]
    return {"path": path, "ym": f"{year}-{month:02d}", "month_name": HEB_MONTHS[month - 1], "status": status,
            "weeks": [weeks[k] for k in order], "tiles": tiles, "questions": questions, "materials": materials,
            "first": min(ds) if ds else None, "last": max(ds) if ds else None, "has_table": bool(table)}


def collect_organic_desk(client_dir, posts):
    """התוכניות החודשיות של מאיה: שתי התוכניות הקרובות מהחודש הנוכחי והלאה (ב-31/10 - נובמבר ודצמבר),
    מחוברות לשבועות שכבר נבנו (תמונה + מצב תזמון) ולתיבת החומרים (הגיע חומר)."""
    today = dt.date.today()
    inbox = client_dir / "inbox"
    inbox_dirs = inbox_index(inbox)
    posts_by_date = {}
    for p in posts:
        if p["date"] and p["date"] not in posts_by_date:
            posts_by_date[p["date"]] = p
    found = []
    for f in sorted(glob.glob(str(client_dir / "organic" / "plan-*.md"))):
        m = re.search(r"plan-(\d{4})-(\d{2})\.md$", f)
        if m and (int(m.group(1)), int(m.group(2))) >= (today.year, today.month):
            found.append((int(m.group(1)), int(m.group(2)), Path(f)))
    plans = [parse_plan(p, y, mo, client_dir, posts_by_date, inbox_dirs) for y, mo, p in found[:2]]
    # החודש שאחרי התוכנית האחרונה - אם חסרה לו תוכנית, הדף אומר את זה
    if found:
        y, mo = found[min(len(found), 2) - 1][:2]
        y, mo = (y + 1, 1) if mo == 12 else (y, mo + 1)
    else:   # אין שום תוכנית: בסוף החודש כבר מבקשים את החודש הבא
        y, mo = today.year, today.month
        if today.day > 20:
            y, mo = (y + 1, 1) if mo == 12 else (y, mo + 1)
    missing = HEB_MONTHS[mo - 1] if len(plans) < 2 else None
    files = [x for x in inbox.rglob("*") if real_file(x)
             and x.name not in ("README.md", WHAT_NEEDED) and not x.name.startswith("📌")
             and "used" not in x.relative_to(inbox).parts] if inbox.exists() else []
    refs = [x for x in files if "references" in x.relative_to(inbox).parts or x.name.lower().lstrip(".").startswith("reference")]
    shown = {t["date"] for pl in plans for t in pl["tiles"] if t["date"]}
    queued = [p for p in posts if p["date"] and p["date"] >= today and p["date"] not in shown]
    return {"plans": plans, "missing": missing, "queued": queued,
            "inbox": len(files) - len(refs), "refs": len(refs), "inbox_dir": inbox}


def collect_reports(client_dir):
    out = []
    for f in sorted(glob.glob(str(client_dir / "reports" / "*.html")), reverse=True):
        t = Path(f).read_text(encoding="utf-8", errors="ignore")
        m = re.search(r"<title>(.*?)</title>", t, re.S)
        d = re.search(r"(\d{4})-(\d{2})-(\d{2})", Path(f).name)
        out.append({"file": Path(f).name, "title": html.unescape(m.group(1).strip()) if m else Path(f).stem,
                    "date": f"{int(d.group(3))}/{int(d.group(2))}" if d else ""})
    return out


def collect_costs(client_dir):
    """עלות תמונות: run_cost_usd הוא עלות הריצה כולה וחוזר בכל תמונה - מחלקים ב-images_in_run."""
    per = {}
    for f in glob.glob(str(client_dir / "campaigns" / "**" / "*.json"), recursive=True):
        name = os.path.basename(f)
        if name == "campaign.json" or name.startswith("plan"):
            continue
        d = read_json(f)
        if not isinstance(d, dict):
            continue
        folder = Path(f).relative_to(client_dir / "campaigns").parts[0]
        if "run_cost_usd" in d:
            per[folder] = per.get(folder, 0.0) + float(d["run_cost_usd"]) / (d.get("images_in_run") or 1)
        elif "render_cost_usd" in d:
            per[folder] = per.get(folder, 0.0) + float(d.get("render_cost_usd") or 0)
    return per


def collect_credits():
    ledger = ROOT / "logs" / "media-ledger.jsonl"
    month = dt.date.today().strftime("%Y-%m")
    used = {}
    if ledger.exists():
        for line in ledger.read_text(encoding="utf-8").splitlines():
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if str(d.get("at", "")).startswith(month):
                used[d.get("provider")] = used.get(d.get("provider"), 0.0) + float(d.get("credits") or 0)
    return used


def collect_team():
    team = []
    for f in sorted(glob.glob(str(ROOT / ".claude" / "agents" / "*.md"))):
        t = Path(f).read_text(encoding="utf-8")
        desc = re.search(r"^description:\s*(.+)$", t, re.M)
        heb = re.search(r"קוראים לך\s+([א-ת]+)", t)
        team.append({"id": Path(f).stem, "hebrew": heb.group(1) if heb else Path(f).stem,
                     "desc": desc.group(1).strip() if desc else ""})
    return team


def short_title(h):
    """'קופי - קמפיין יום גיבוש הייטק | מדפסה' ← 'יום גיבוש הייטק'"""
    h = re.sub(r"\(.*?\)", "", h).strip()
    if "קמפיין:" in h:
        h = h.split("קמפיין:", 1)[1]
    elif "קמפיין " in h:
        h = h.split("קמפיין ", 1)[1]
    else:
        h = h.split(" - ", 1)[0]
    return h.split("|")[0].strip()


def collect_archive(client_dir):
    out = []
    for d in sorted(glob.glob(str(client_dir / "campaigns" / "_archive" / "*"))):
        if not os.path.isdir(d):
            continue
        title = Path(d).name
        for md in ("copy.md", "products.md"):
            p = Path(d) / md
            if p.exists():
                m = re.search(r"^#\s+(.+)$", p.read_text(encoding="utf-8"), re.M)
                if m:
                    title = short_title(m.group(1))
                break
        out.append(title)
    return out


def collect_radar(client_dir):
    """הבריף האחרון של רדאר המתחרים (סקיל competitor-radar): תאריך, נתיב, ו"בשורה אחת"."""
    briefs = sorted(glob.glob(str(client_dir / "radar" / "20*" / "brief.md")))
    if not briefs:
        return None
    path = Path(briefs[-1])
    line, grab = "", False
    for l in path.read_text(encoding="utf-8").splitlines():
        if l.startswith("## "):
            if grab:
                break
            grab = "בשורה אחת" in l
        elif grab and l.strip():
            line = l.strip()
            break
    return {"date": path.parent.name, "path": path, "line": line}


def collect(client):
    client_dir = CLIENTS / client
    campaigns = collect_campaigns(client_dir)
    organic = collect_organic(client_dir, campaigns)
    return {
        "client": client,
        "updated": dt.datetime.now(),
        "campaigns": campaigns,
        "organic": organic,
        "desk": collect_organic_desk(client_dir, organic),
        "extras": collect_extras(client_dir, campaigns),   # סטוריז ורילים מ-schedule.json
        "radar": collect_radar(client_dir),
        "reports": collect_reports(client_dir),
        "costs": collect_costs(client_dir),
        "credits": collect_credits(),
        "safety": read_json(ROOT / "config" / "safety.json") or {},
        "team": collect_team(),
        "archive": collect_archive(client_dir),
    }


# ---------- תמונות ממוזערות ----------

def make_thumb(src, out_dir, name, width):
    """הקריאייטיבים הסופיים שוקלים 1-1.7MB - מקטינים עם sips (מובנה ב-macOS). בלי sips: המקור."""
    if not src:
        return None
    dst = out_dir / "thumbs" / f"{name}.jpg"
    dst.parent.mkdir(parents=True, exist_ok=True)
    if shutil.which("sips"):
        if not dst.exists() or dst.stat().st_mtime < Path(src).stat().st_mtime:
            subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "82",
                            "--resampleWidth", str(width), str(src), "--out", str(dst)],
                           check=False, capture_output=True)
        if dst.exists():
            return f"thumbs/{dst.name}"
    return os.path.relpath(src, out_dir)


# ---------- עדכון חי אונליין ----------
# שעון האינסטגרם בענן משנה את organic/queue.json ב-GitHub, ו-DigitalOcean פורס מחדש - אבל הדף הזה נבנה רק במק.
# לכן אונליין הדף טוען את queue.json (מוגש אחרי כניסה, באותו שרת) ומעדכן לבד את מצב האינסטגרם של כל פוסט:
# בתור / פורסם (עם קישור) / פוספס. מצב הפייסבוק (data-fb) נקבע במק מהיומן - הוא לא משתנה בענן. בקובץ מקומי: כלום.
LIVE_JS = """<script>
(function(){
if(location.protocol.indexOf('http')!==0)return;
var L={pending:'בתור',published:'פורסם',missed:'פוספס',cancelled:'בוטל',blocked:'נחסם',failed:'נכשל'},bad={missed:1,blocked:1,failed:1};
fetch('../organic/queue.json',{credentials:'same-origin',cache:'no-store'}).then(function(r){return r.ok?r.json():null}).then(function(q){
 if(!q||!q.items)return;var m={};q.items.forEach(function(it){if(it.key)m[it.key+'@'+(it.platform||'instagram')]={st:it.status,link:it.permalink||''}});
 document.querySelectorAll('[data-key]').forEach(function(el){
  var k=el.getAttribute('data-key'),ig=m[k+'@instagram'],fb=m[k+'@facebook'];if(!ig&&!fb)return;
  var warn=!!((ig&&bad[ig.st])||(fb&&bad[fb.st]));el.classList.toggle('warn',warn);
  if(!el.hasAttribute('data-label'))return;
  var parts=[];if(el.getAttribute('data-fb')==='1')parts.push('פייסבוק מתוזמן');else if(fb&&L[fb.st])parts.push('פייסבוק '+L[fb.st]);
  if(ig&&L[ig.st])parts.push('אינסטגרם '+L[ig.st]);
  if(parts.length)el.textContent=parts.join(' · ');
  var link=ig&&ig.link;
  if(link&&el.tagName!=='A'){var a=document.createElement('a');a.className=el.className;a.href=link;a.textContent=el.textContent;
   ['data-key','data-fb','data-label'].forEach(function(n){if(el.hasAttribute(n))a.setAttribute(n,el.getAttribute(n))});el.replaceWith(a)}
  else if(link)el.href=link;
 });
 var h=document.querySelector('.queued h3 span[data-range]');
 if(h){var li=document.querySelectorAll('.queued .mini span[data-key]'),n=li.length,fb=0,ig=0;
  li.forEach(function(s){var k=s.getAttribute('data-key'),i=m[k+'@instagram'],f=m[k+'@facebook'];if(s.getAttribute('data-fb')==='1'||(f&&f.st==='pending'))fb++;if(i&&i.st==='pending')ig++});
  var bits=[h.getAttribute('data-range')];if(fb)bits.push(fb<n?'פייסבוק מתוזמן ל-'+fb:'פייסבוק מתוזמן');if(ig)bits.push(ig<n?'אינסטגרם בתור ל-'+ig:'אינסטגרם בתור');
  h.textContent=bits.join(', ')}
}).catch(function(){});
})();
</script>"""


# ---------- תצוגה (סקיצה א׳ - "עכשיו") ----------

CSS = """
img{display:block;max-inline-size:100%}
a{font-weight:700;text-underline-offset:3px}
summary:focus-visible{outline:3px solid var(--accent);outline-offset:2px;border-radius:3px}
.sec{margin-block-start:16px}
.now{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.1fr);gap:28px;align-items:center;padding:20px}
.now-shot img{inline-size:100%;aspect-ratio:1/1;object-fit:cover;object-position:50% 45%;border-radius:14px}
.status{display:inline-flex;align-items:center;gap:8px;font-size:15px;font-weight:700;color:var(--soft)}
.status::before{content:"";inline-size:10px;block-size:10px;border-radius:50%;background:var(--muted)}
.status.on{color:var(--b700)}.status.on::before{background:var(--brand);box-shadow:0 0 10px var(--brand)}
.now-body h2{margin-block-start:4px;font-size:40px;line-height:1.08;font-weight:900;letter-spacing:-.6px;max-inline-size:16ch}
.now .meta{margin-block-start:8px;font-size:15px;color:var(--soft)}
.posts{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-block-start:16px}
.posts li{list-style:none;padding:12px;border-radius:14px;background:rgba(255,255,255,.04);border:1px solid var(--line)}
.posts b{display:block;font-size:22px;font-weight:900;line-height:1.1;font-variant-numeric:tabular-nums}
.posts span{display:block;font-size:13.5px;color:var(--soft);line-height:1.35}
.posts.extras li{background:transparent;border-style:dashed}
.state,.posts .state{display:block;font-size:12.5px;font-weight:700;color:var(--b700);margin-block-start:6px}
.state.warn,.posts .state.warn{color:var(--accent)}
.next{margin-block-start:14px;font-size:15.5px;color:var(--soft)}.next strong{font-weight:700;color:var(--ink)}
.links{display:flex;flex-wrap:wrap;gap:6px 18px;margin-block-start:10px;font-size:15px}
.links a,.links span{padding-block:6px}.links span{color:var(--muted)}
.block h2,.off h2{font-size:19px;font-weight:900}
.block h2+p,.off h2+p{font-size:14.5px;color:var(--muted);margin-block-end:4px}
.rows{list-style:none;margin-block-start:12px;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
.rows li{display:grid;grid-template-columns:72px 1fr;gap:12px;padding:12px;border-radius:14px;background:rgba(255,255,255,.035);border:1px solid var(--line)}
.rows img{inline-size:72px;block-size:72px;object-fit:cover;border-radius:10px}
.rows h3{font-size:16.5px;font-weight:700;line-height:1.3}
.rows p{font-size:14.5px;line-height:1.45;color:var(--soft)}
.rows .links{margin-block-start:2px;font-size:14px;gap:0 14px}
.rows .links a,.rows .links span{padding-block:4px}
.cols{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;margin-block-start:16px;align-items:start}
.list{list-style:none;margin-block-start:10px}
.list li{display:flex;justify-content:space-between;gap:16px;padding-block:10px;border-block-start:1px solid var(--line);font-size:15px}
.list li span:last-child{color:var(--soft);white-space:nowrap;font-variant-numeric:tabular-nums}
.list li.total{font-weight:900}
.bar{block-size:8px;background:rgba(255,255,255,.07);border-radius:999px;overflow:hidden;margin-block-start:6px}
.bar span{display:block;block-size:100%;background:var(--brand);box-shadow:0 0 10px rgba(46,196,201,.6)}
.credit{padding-block:10px;border-block-start:1px solid var(--line);font-size:15px}
.team{list-style:none;margin-block-start:10px}
.team li{padding-block:8px;border-block-start:1px solid var(--line);font-size:15px;color:var(--soft)}
.team b{color:var(--ink)}
.asks{margin-block-start:12px;font-size:15px;color:var(--soft)}
code{font-size:14px;background:rgba(255,255,255,.08);color:var(--soft);padding:1px 6px;border-radius:4px}
details.arch{margin-block-start:16px;padding-block:14px}
summary{cursor:pointer;font-weight:700}
details ul{margin-block-start:8px;padding-inline-start:20px;color:var(--soft)}
@media(max-width:900px){.now{grid-template-columns:minmax(0,1fr);gap:14px;padding:14px}.now-shot img{aspect-ratio:16/10}
.now-body h2{font-size:30px}.rows,.cols{grid-template-columns:minmax(0,1fr)}}
@media(prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
"""


def fmt_dm(iso):
    try:
        d = dt.date.fromisoformat(iso)
        return f"{d.day}/{d.month}"
    except (TypeError, ValueError):
        return ""


def extras_html(extras, hub_dir, label):
    """רשימת הסטוריז והרילים של שבוע/קמפיין, באותו סגנון של לוח הפוסטים ועם אותו מצב חי (data-key)."""
    if not extras:
        return ""
    items = ""
    for e in extras:
        items += (f'<li><b>{esc(e["dm"])}</b><span>{esc(e["weekday"])} {esc(e["time"])}<br>{esc(e["kind_label"])}: {esc(e["title"])}</span>'
                  f'{state_html(e)}</li>')
    return f'<ol class="posts extras" aria-label="{esc(label)}">{items}</ol>'


def state_html(p):
    """שורת מצב התזמון של פוסט: מתוזמן / בתור / פורסם (עם קישור) / פוספס."""
    if not p.get("state"):
        return ""
    cls = "state warn" if p.get("state_warn") else "state"
    live = live_attrs(p, label=True)
    if p.get("link"):
        return f'<a class="{cls}"{live} href="{esc(p["link"])}">{esc(p["state"])}</a>'
    return f'<span class="{cls}"{live}>{esc(p["state"])}</span>'


def live_attrs(p, label=False):
    """תכונות לעדכון החי אונליין: הדף טוען את organic/queue.json ומעדכן את מצב האינסטגרם לבד (LIVE_JS)."""
    if not p.get("key"):
        return ""
    return f' data-key="{esc(p["key"])}" data-fb="{int(bool(p.get("fb")))}"' + (" data-label" if label else "")


def campaign_links(c, hub_dir, compact=False):
    """רק מה שנפתח מהאינטרנט: דף הנחיתה החי. בלי קישורים לקבצים במק (copy.md, posts.md, creatives/) - הכרעת מתן 06/11/2026:
    הם לא עולים לאוויר ממילא, ובדף הם רק רעש."""
    out = []
    if c.get("live_url"):
        out.append(f'<a href="{esc(c["live_url"])}" target="_blank" rel="noopener">דף נחיתה</a>')
    elif c.get("destination") == "whatsapp":
        out.append("<span>יעד וואטסאפ</span>")
    return "".join(out)


# ---------- התוכנית האורגנית (סקיצה ב׳ - "הפיד של החודש", בחירה של מתן 31/10/2026) ----------

ICONS = """<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false">
<symbol id="ic-cam" viewBox="0 0 24 24"><path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/></symbol>
<symbol id="ic-brush" viewBox="0 0 24 24"><path d="M14.5 4.5l5 5L11 18l-5-5z"/><path d="M6 13c-2 0-3 1.5-3 3.5V20h3.5C8.5 20 10 19 10 17"/></symbol>
<symbol id="ic-play" viewBox="0 0 24 24"><path d="M7 5l12 7-12 7z"/></symbol>
<symbol id="ic-image" viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 16l5-5 4 4 3-3 6 6"/></symbol>
<symbol id="ic-check" viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></symbol>
<symbol id="ok" viewBox="0 0 24 24"><circle cx="12" cy="12" r="12" style="fill:var(--brand)"/><path d="M6.5 12.5l3.8 3.8L17.5 8.8" style="fill:none;stroke:#0B1418" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></symbol>
<symbol id="aud-gen" viewBox="0 0 12 12"><circle cx="6" cy="6" r="4.5" fill="none" stroke="currentColor" stroke-width="2"/></symbol>
<symbol id="aud-big" viewBox="0 0 12 12"><rect x="1" y="1" width="10" height="10" fill="currentColor"/></symbol>
<symbol id="aud-small" viewBox="0 0 12 12"><path d="M6 .5 11.5 6 6 11.5.5 6z" fill="currentColor"/></symbol>
<symbol id="aud-tech" viewBox="0 0 12 12"><circle cx="6" cy="6" r="5.5" fill="currentColor"/></symbol>
<symbol id="aud-gov" viewBox="0 0 12 12"><path d="M6 .8 11.5 11H.5z" fill="currentColor"/></symbol>
<symbol id="aud-res" viewBox="0 0 12 12"><rect x=".5" y="3" width="11" height="6" fill="currentColor"/></symbol>
<symbol id="aud-edu" viewBox="0 0 12 12"><rect x="1.5" y="1.5" width="9" height="9" fill="none" stroke="currentColor" stroke-width="2"/></symbol>
<symbol id="aud-sec" viewBox="0 0 12 12"><path d="M6 11.2.5 1h11z" fill="currentColor"/></symbol>
</svg>"""

# קהל -> צורה (קבוע בין החודשים, כדי שאותו קהל ייראה אותו דבר בנובמבר ובדצמבר)
AUD_GLYPHS = (("כללי", "aud-gen"), ("גדולות", "aud-big"), ("קטנים", "aud-small"), ("הייטק", "aud-tech"),
              ("רשויות", "aud-gov"), ("ציבור", "aud-gov"), ("מילואי", "aud-res"), ("מכללות", "aud-edu"),
              ("אוניברסיט", "aud-edu"), ("ביטחון", "aud-sec"))
PLAN_CSS = """
.sr{position:absolute;inline-size:1px;block-size:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
svg.i{inline-size:20px;block-size:20px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;flex:none}
svg.g{inline-size:11px;block-size:11px;flex:none}
.plan{scroll-margin-block-start:80px;margin-block-start:16px}
.band{display:flex;flex-wrap:wrap;align-items:end;justify-content:space-between;gap:12px 40px}
.band.hot{border-color:rgba(255,159,28,.6);box-shadow:inset 0 1px 0 rgba(255,255,255,.08),0 0 30px rgba(255,159,28,.2),0 14px 40px rgba(0,0,0,.35)}
.band h2{display:flex;align-items:center;gap:10px;font-size:28px;line-height:1.12;font-weight:900;letter-spacing:-.5px}
.band.hot h2{color:var(--accent)}
.band h2 svg{inline-size:28px;block-size:28px;flex:none}
.band p{margin-block-start:8px;font-size:16px;max-inline-size:52ch;color:var(--soft)}
.band .links{flex:none;max-inline-size:44%;justify-content:end;margin:0}
.body{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:16px;align-items:start;margin-block-start:16px}
.feed{padding:4px 20px 20px}
.week{margin-block-start:16px}
.week h3{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 10px;font-size:17px;font-weight:900;line-height:1.2;font-variant-numeric:tabular-nums}
.week h3 span{font-size:14.5px;font-weight:500;color:var(--soft)}
.tiles{list-style:none;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-block-start:8px}
.tile{position:relative;aspect-ratio:4/5;border-radius:12px;overflow:hidden;display:flex;flex-direction:column;justify-content:space-between;gap:6px;padding:12px;
background:rgba(46,196,201,.10);border:1px solid rgba(46,196,201,.28)}
.tile .when{font-size:14px;font-weight:700;line-height:1.2;font-variant-numeric:tabular-nums;color:var(--soft)}
.tile .what{display:block;font-size:19px;font-weight:900;line-height:1.12;letter-spacing:-.2px;color:var(--ink);text-decoration:none}
.tile .aud{display:flex;align-items:center;gap:5px;margin-block-start:4px;font-size:14px;color:var(--soft);line-height:1.2}
.tile .src{display:flex;align-items:center;gap:5px;font-size:14px;font-weight:700;color:var(--b700);line-height:1.2}
.tile .due{display:block;font-size:14px;font-weight:700;color:var(--accent);font-variant-numeric:tabular-nums}
.tile.need{background:rgba(255,159,28,.05);border:2px dashed rgba(255,159,28,.75)}
.tile.need .src{color:var(--accent)}
.tile.maybe{background:rgba(255,255,255,.04);border-color:var(--line)}
.tile.maybe .src{color:var(--soft)}
.tile.got{background:rgba(46,196,201,.06);border:2px solid var(--brand);box-shadow:0 0 16px rgba(46,196,201,.2)}
.tile.img{padding:0;background:#000;border-color:var(--line);color:#fff}
.tile.img img{position:absolute;inset:0;inline-size:100%;block-size:100%;object-fit:cover;object-position:50% 85%}
.tile.img .over{position:relative;flex:1;display:flex;flex-direction:column;justify-content:space-between;gap:6px;padding:12px;
background:linear-gradient(to bottom,rgba(11,20,24,.65),rgba(11,20,24,0) 32%,rgba(11,20,24,0) 46%,rgba(11,20,24,.9))}
.tile.img .when,.tile.img .aud,.tile.img .src{color:#fff}
.tile .st{align-self:flex-start;margin-block-start:6px;padding:3px 9px;border-radius:999px;background:rgba(11,20,24,.82);border:1px solid rgba(46,196,201,.5);color:var(--b700);font-size:13px;font-weight:700;line-height:1.35}
.tile .st.warn{color:var(--accent);border-color:rgba(255,159,28,.6)}
.tile a.what::after{content:"";position:absolute;inset:0;border-radius:inherit}
.tile .hit{position:absolute;inset:0;z-index:2;border:0;border-radius:inherit;background:transparent;cursor:pointer}
.tile .hit:hover{background:rgba(255,255,255,.05)}
.tile .hit:focus-visible{outline:3px solid var(--accent);outline-offset:-3px}
.pd{margin:auto;inline-size:min(560px,calc(100vw - 32px));max-block-size:calc(100dvh - 48px);padding:0;border:1px solid var(--edge);border-radius:16px;
background:var(--bg2);color:var(--ink);box-shadow:0 24px 64px rgba(0,0,0,.6)}
.pd::backdrop{background:rgba(4,10,12,.72);-webkit-backdrop-filter:blur(4px);backdrop-filter:blur(4px)}
.pd-in{position:relative;padding:22px 22px 24px}
.pd .x{position:absolute;inset-block-start:10px;inset-inline-end:10px;inline-size:40px;block-size:40px;border:0;border-radius:10px;background:transparent;color:var(--soft);font-size:28px;line-height:1;cursor:pointer}
.pd .x:hover{background:rgba(255,255,255,.06);color:var(--ink)}
.pd-when{font-size:14px;font-weight:700;color:var(--soft);font-variant-numeric:tabular-nums}
.pd h3{margin-block:4px 14px;padding-inline-end:36px;font-size:22px;font-weight:900;line-height:1.25}
.pd .pic{display:block;inline-size:100%;max-block-size:280px;object-fit:cover;border-radius:12px;margin-block-end:14px}
.pd .chips{list-style:none;display:flex;flex-wrap:wrap;gap:6px;margin-block-end:14px}
.pd .chips li{padding:4px 10px;border-radius:999px;background:rgba(46,196,201,.08);border:1px solid rgba(46,196,201,.28);font-size:14px;line-height:1.4}
.pd .chips b{font-weight:700;color:var(--b700);margin-inline-end:6px}
.pd dl{display:grid;grid-template-columns:auto 1fr;gap:8px 14px;font-size:15.5px;line-height:1.5}
.pd dt{font-weight:700;color:var(--soft);white-space:nowrap}
.pd dd{margin:0}
.pd dd a{color:var(--b700)}
.pd .btn{display:inline-flex;align-items:center;gap:8px;margin-block-start:16px;min-block-size:44px;padding:10px 16px;border-radius:10px;background:var(--brand);color:#06262a;font-weight:800;text-decoration:none}
.pd .btn .i{inline-size:18px;block-size:18px}
.pd .brief{margin-block-start:20px;padding-block-start:16px;border-block-start:1px solid var(--line);font-size:15px;line-height:1.6}
.pd .brief h4{font-size:16px;font-weight:900;margin-block-end:8px}
.pd .brief h5{font-size:15px;font-weight:800;margin-block:10px 4px}
.pd .brief ul{padding-inline-start:18px;margin-block:2px}
.pd .brief li{margin-block:3px}
.pd .brief p{margin-block:6px}
.pd .brief .from{font-size:13px;color:var(--muted)}
.pd .nobrief{margin-block-start:18px;font-size:14.5px;color:var(--soft)}
.tile a.what:focus-visible{outline:none}
.tile a.what:focus-visible::after{outline:3px solid var(--accent);outline-offset:-3px}
.tile a.what:hover{text-decoration:underline}
.side h3,.side .split{font-size:16px}
.queued{padding-block-end:14px;margin-block-end:4px;border-block-end:1px solid var(--line)}
.queued h3{font-size:16px;font-weight:900}
.queued h3 span{font-size:14px;font-weight:400;color:var(--soft)}
.mini{list-style:none;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin-block-start:10px}
.mini a,.mini .q{display:block;color:var(--soft);font-weight:400;text-decoration:none}
.mini img{inline-size:100%;aspect-ratio:4/5;object-fit:cover;border-radius:8px;background:rgba(255,255,255,.05)}
.mini span{display:block;margin-block-start:3px;font-size:13px;text-align:center;font-variant-numeric:tabular-nums}
.mini span.warn{color:var(--accent);font-weight:700}
.split{margin-block-start:14px;font-size:15px;color:var(--soft)}
.split b{color:var(--ink)}
.side .key{list-style:none;display:flex;flex-wrap:wrap;gap:4px 14px;margin-block-start:6px;font-size:14px;color:var(--soft)}
.side .key li{display:flex;align-items:center;gap:6px}
.plan details{margin-block:14px 0;border-block-start:1px solid var(--line);padding-block:12px 0}
.plan summary{font-size:17px;font-weight:900}
.plan summary span{font-size:14px;font-weight:400;color:var(--muted)}
.plan details ol,.plan details ul{margin-block-start:8px;padding-inline-start:22px;font-size:15px;color:var(--soft)}
.plan details ul{list-style:none;padding-inline-start:0}
.plan details li{padding-block:5px}
.plan details li b{color:var(--ink)}
.plan .note{margin-block-start:14px;font-size:15px;color:var(--soft)}
@media(max-width:900px){.band{display:block}.band h2{font-size:24px}.band .links{max-inline-size:none;justify-content:start;margin-block-start:8px}
.body{grid-template-columns:minmax(0,1fr)}.feed{padding:2px 12px 14px}.tiles{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.tile{padding:8px;border-radius:10px}
.tile.img{padding:0}.tile.img .over{padding:8px}.tile .what{font-size:15px}.tile .when,.tile .aud,.tile .src,.tile .due,.tile .st{font-size:12.5px}
.tile.img .src{display:none}}
"""


def aud_glyph(aud):
    return next((g for k, g in AUD_GLYPHS if k in (aud or "")), "aud-gen")


def heb_count(n, one, many):
    return one if n == 1 else f"{n} {many}"


def brief_html(md):
    """בריף של מאיה (רשימות ופסקאות) -> HTML פשוט. רשימה מקוננת לפי הזחה."""
    out, depth = [], 0
    for line in md.splitlines():
        if not line.strip() or line.lstrip().startswith(">"):
            continue
        m = re.match(r"^(\s*)[-*]\s+(.*)$", line)
        if m:
            lvl = len(m.group(1)) // 2 + 1
            while depth < lvl:
                out.append("<ul>")
                depth += 1
            while depth > lvl:
                out.append("</ul>")
                depth -= 1
            out.append(f"<li>{md_inline(m.group(2))}</li>")
        else:
            while depth:
                out.append("</ul>")
                depth -= 1
            h = re.match(r"^#{3,}\s+(.*)$", line)
            out.append(f"<h5>{md_inline(h.group(1))}</h5>" if h else f"<p>{md_inline(line.strip())}</p>")
    out += ["</ul>"] * depth
    return "".join(out)


def post_dialog(t, did, hub_dir, img=None, share=False):
    """חלון הפרטים של פוסט בתוכנית: מה, למי, איזה פורמט, מה לצלם ועד מתי, והבריף של מאיה כשנכתב."""
    post, box = t["post"], t["inbox"]
    head = " ".join(x for x in (t["weekday"], t["dm"]) if x) + (f", {t['time']}" if t["time"] else "")
    chips = "".join(f'<li><b>{esc(k)}</b>{esc(v)}</li>' for k, v in
                    (("קהל", t["aud"]), ("זווית", t["angle"]), ("פורמט", t["fmt"]), ("מוצר", t["product"])) if v)
    rows = []
    if post:
        st = post.get("state") or "הפוסט מוכן"
        link = f' · <a href="{esc(post["link"])}" target="_blank" rel="noopener">לפוסט שפורסם</a>' if post.get("link") else ""
        rows.append(("מצב", f"{esc(st)}{link}"))
    if t["shoot"]:
        shoot_lab = "מה לצלם" if t["src"].get("kind") in ("need", "maybe") and not post else "התמונה"
        rows.append((shoot_lab, md_inline(t["shoot"])))
    if t["due"] and not post:
        late = t["date"] and _due_passed(t)
        rows.append(("עד מתי", f'{"עבר היעד, " if late else ""}יום רביעי {esc(t["due"])}' if not late else f"עבר היעד ({esc(t['due'])})"))
    got = box["files"] if box and box.get("files") else None
    if got:
        rows.append(("חומר", esc("הגיע קובץ אחד" if got == 1 else f"הגיעו {got} קבצים")))
    elif t.get("week_files") is not None:
        n = t["week_files"]
        rows.append(("בדרייב", esc("עוד אין קבצים בתיקייה של השבוע" if not n else
                                   (f"בתיקייה של השבוע יש {heb_count(n, 'קובץ אחד', 'קבצים')}"))))
    dl = "".join(f"<dt>{esc(k)}</dt><dd>{v}</dd>" for k, v in rows)
    drive = (f'<a class="btn" href="{esc(t["drive"])}" target="_blank" rel="noopener">'
             f'<svg class="i" aria-hidden="true"><use href="#ic-cam"/></svg>לתיקייה בדרייב</a>') if t.get("drive") and not post else ""
    if share:
        brief = ""
    elif t.get("brief"):
        b = t["brief"]
        brief = (f'<section class="brief"><h4>הבריף של מאיה</h4>{brief_html(b["body"])}'
                 f'<p class="from"><code dir="ltr">{esc(b["file"])}</code></p></section>')
    else:
        brief = '<p class="nobrief">הבריף המלא נכתב בשבוע של הפוסט, אחרי שהחומרים מגיעים.</p>'
    pic = f'<img class="pic" src="{esc(img)}" alt="" loading="lazy">' if img else ""
    return (f'<dialog class="pd" id="{did}" aria-labelledby="{did}-h"><div class="pd-in">'
            f'<form method="dialog"><button class="x" aria-label="סגירה">&times;</button></form>'
            f'<p class="pd-when">{esc(head)}</p><h3 id="{did}-h">{esc(t["topic"] or t["short"])}</h3>'
            f'{pic}<ul class="chips">{chips}</ul><dl>{dl}</dl>{drive}{brief}</div></dialog>')


def tile_html(t, hub_dir, ym, share=False):
    did = f"pd-{ym}-{t['dm'].replace('/', '-')}"
    if share:   # הדף של הלקוחה: בלי הערות פנימיות, בלי תמונות (הנתיבים היחסיים לא עובדים מהקישור הסודי)
        t = dict(t, topic=share_clean(t["topic"]), product=share_clean(t["product"]), shoot=share_clean(t["shoot"]),
                 post=dict(t["post"], image=None, link=None) if t["post"] else None)
        if t["src"].get("kind") == "old":
            t["src"] = {"kind": "", "label": ""}
    li = _tile_html(t, hub_dir, ym)
    img = None if share else re.search(r'<img src="([^"]+)"', li)
    hit = f'<button class="hit" type="button" data-dlg="{did}" aria-haspopup="dialog" aria-label="הפרטים של {esc(t["short"])}"></button>'
    return li[:-5] + hit + post_dialog(t, did, hub_dir, img.group(1) if img else None, share) + "</li>"


def share_clean(s):
    """הערות פנימיות בסוגריים (לאמת, שאלה 3, שמות הצוות) לא נכנסות לדף של הלקוחה."""
    s = re.sub(r"\s*\([^()]*(?:לאמת|שאלה\s*\d|מאיה|יעל|עומר|נועה|איתן|מתן|רועי|טל|דניאל)[^()]*\)", "", s or "")
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    return s.strip()


def _tile_html(t, hub_dir, ym):
    """ריבוע של פוסט. סדר העדיפות: פוסט שכבר נבנה (תמונה + תזמון) > חומר שהגיע לתיבה > מקור התמונה בתוכנית."""
    src, post, box = t["src"], t["post"], t["inbox"]
    when = f'<span class="when">{esc(t["weekday"])} {esc(t["dm"])}</span>'
    aud = (f'<span class="aud"><svg class="g" aria-hidden="true"><use href="#{aud_glyph(t["aud"])}"/></svg>'
           f'{esc(t["aud"])}</span>') if t["aud"] else ""
    sr = f'<span class="sr">. {esc(t["topic"])}</span>' if t["topic"] and t["topic"] != t["short"] else ""

    def what(href=None):
        if href:
            return f'<a class="what" href="{esc(href)}">{esc(t["short"])}{sr}</a>'
        return f'<p class="what">{esc(t["short"])}{sr}</p>'

    def label(icon, text, extra=""):
        return f'<span class="src"><svg class="i" aria-hidden="true"><use href="#ic-{icon}"/></svg>{esc(text)}</span>{extra}'

    name = f"plan-{ym}-{t['dm'].replace('/', '-')}"
    if post:
        img = make_thumb(post["image"], hub_dir, name, 480) if post.get("image") else None
        href = None   # הקישור לפוסט שפורסם - בחלון הפרטים
        st = post.get("state") or "הפוסט מוכן"
        st_html = f'<span class="st{" warn" if post.get("state_warn") else ""}"{live_attrs(post, label=True)}>{esc(st)}</span>'
        if img:
            return (f'<li class="tile img"><img src="{esc(img)}" alt="{esc(post.get("alt") or "")}" loading="lazy">'
                    f'<div class="over">{when}<div>{what(href)}{aud}{st_html}</div></div></li>')
        return f'<li class="tile got">{when}<div>{what(href)}{aud}{st_html}</div></li>'
    if box and box["files"]:
        n = heb_count(box["files"], "קובץ אחד", "קבצים")
        return (f'<li class="tile got">{when}<div>{label("check", "הגיע חומר")}<span class="aud">{esc(n)}</span>'
                f'{what()}{aud}</div></li>')
    kind = src.get("kind")
    if kind == "need":
        late = t["date"] and t["due"] and _due_passed(t)
        due = f'<span class="due">{"עבר היעד, " if late else ""}עד {esc(t["due"])}</span>' if t["due"] else ""
        return f'<li class="tile need">{when}<div>{label("cam", src["label"], due)}{what()}{aud}</div></li>'
    if kind == "old" and src.get("image"):
        img = make_thumb(src["image"], hub_dir, name, 480)
        return (f'<li class="tile img"><img src="{esc(img)}" alt="" loading="lazy"><div class="over">{when}'
                f'<div>{label("image", src["label"])}{what()}{aud}</div></div></li>')
    icon = {"maybe": src.get("icon", "cam"), "art": "brush", "old": "image", "reel": "play"}.get(kind)
    cls = " maybe" if kind == "maybe" else ""
    lab = label(icon, src["label"]) if icon else ""
    return f'<li class="tile{cls}">{when}<div>{lab}{what()}{aud}</div></li>'


def _due_passed(t):
    m = re.match(r"(\d{1,2})/(\d{1,2})", t["due"] or "")
    if not m:
        return False
    try:
        d = t["date"].replace(month=int(m.group(2)), day=int(m.group(1)))
    except ValueError:
        return False
    if d > t["date"]:
        d = d.replace(year=d.year - 1)
    return dt.date.today() > d


HE_M = ("", "אחד", "שניים", "שלושה", "ארבעה", "חמישה", "שישה", "שבעה", "שמונה", "תשעה", "עשרה")
HE_F = ("", "אחת", "שתי", "שלוש", "ארבע", "חמש", "שש", "שבע", "שמונה", "תשע", "עשר")


def he_m(n):
    return HE_M[n] if 0 < n < len(HE_M) else str(n)


def plan_summary(pl):
    """משפט מתחת לכותרת: כמה פוסטים ומתי, ומה מחכה למתן."""
    tiles = pl["tiles"]
    if not pl["has_table"]:
        return ""
    n = len(tiles)
    head = heb_count(n, "פוסט אחד", "פוסטים")
    if pl["first"]:
        head += f" מ-{dm_txt(pl['first'])} עד {dm_txt(pl['last'])}"
    built = sum(1 for t in tiles if t["post"])
    got = sum(1 for t in tiles if t["inbox"] and t["inbox"]["files"] and not t["post"])
    need = sum(1 for t in tiles if t["src"].get("kind") == "need" and not t["post"]
               and not (t["inbox"] and t["inbox"]["files"]))
    rest = []
    if built:
        rest.append("אחד מהם כבר נבנה" if built == 1 else f"{he_m(built)} מהם כבר נבנו")
    if got:
        rest.append(f"ל{he_m(got)} מהם הגיע חומר")
    if need:
        drive = sum(1 for t in tiles if t["src"].get("label") == "צילום מהדרייב")
        who = "לחומר מהדרייב" if drive and drive >= need else "לצילום ממך"
        rest.append(f"אחד מהם מחכה {who}" if need == 1 else f"{he_m(need)} מהם מחכים {who}")
    q = len(pl["questions"])
    if q and pl["status"] != "approved":
        rest.append("למאיה יש שאלה אחת" if q == 1 else
                    f"למאיה יש {HE_F[q] if q < len(HE_F) else q} שאלות")
    text = head + "."
    if rest:
        body = rest[0] if len(rest) == 1 else ", ".join(rest[:-1]) + " ו" + rest[-1]
        text += " " + body + "."
    return text


PD_JS = ("<script>document.addEventListener('click',function(e){var b=e.target.closest('[data-dlg]');"
         "if(b){var d=document.getElementById(b.dataset.dlg);if(d&&d.showModal)d.showModal();return}"
         "if(e.target.classList&&e.target.classList.contains('pd'))e.target.close()});</script>")


def render_organic(data, hub_dir):
    desk = data["desk"]
    plans = desk["plans"]
    inbox_txt = f'{desk["inbox"]} {"חומר מחכה" if desk["inbox"] == 1 else "חומרים מחכים"}' if desk["inbox"] else "ריקה"
    if desk["refs"]:
        inbox_txt += ", " + heb_count(desk["refs"], "רפרנס אחד", "רפרנסים")
    inbox_link = f'<span>תיבת החומרים: {esc(inbox_txt)}</span>' if desk["inbox_dir"].exists() else ""
    radar = data.get("radar")
    radar_link = ""
    if radar:
        d = dt.date.fromisoformat(radar["date"])
        title = f' title="{esc(radar["line"])}"' if radar["line"] else ""
        radar_link = ""  # הכרעת מתן 06/11/2026: בלי קישורים לדפים אחרים בתוך התוכן - המעבר רק דרך הדף הראשי


    today = dt.date.today()
    queued_html = ""
    if desk["queued"]:
        q = desk["queued"]
        items = ""
        for i, p in enumerate(q):
            img = make_thumb(p["image"], hub_dir, f"queued-{p['date']}-{i}", 200) if p.get("image") else None
            pic = f'<img src="{esc(img)}" alt="{esc(p.get("alt") or p["title"])}" loading="lazy">' if img else ""
            href = p.get("link")   # רק הפוסט שפורסם; בלי posts.md
            warn = ' class="warn"' if p.get("state_warn") else ""
            inner = (f'{pic}<span{warn}{live_attrs(p)}>{esc(p["dm"])}</span>'
                     f'{"" if img else "<span>" + esc(p["title"]) + "</span>"}')
            items += (f'<li><a href="{esc(href)}">{inner}</a></li>' if href else f'<li><span class="q">{inner}</span></li>')
        fb = sum(1 for p in q if "פייסבוק מתוזמן" in (p.get("state") or ""))
        ig = sum(1 for p in q if "אינסטגרם בתור" in (p.get("state") or ""))
        bits = [span_txt(q[0]["date"], q[-1]["date"])]
        if fb:
            bits.append(f"פייסבוק מתוזמן ל-{fb}" if fb < len(q) else "פייסבוק מתוזמן")
        if ig:
            bits.append(f"אינסטגרם בתור ל-{ig}" if ig < len(q) else "אינסטגרם בתור")
        queued_html = (f'<div class="queued"><h3>כבר בתור <span data-range="{esc(bits[0])}">{esc(", ".join(bits))}</span></h3>'
                       f'<ul class="mini">{items}</ul></div>')
    # סטוריז ורילים של השבועות הכלליים (לא של קמפיין) שעוד לפניהם - מ-schedule.json, עם המצב החי
    upcoming = [e for e in data["extras"] if not e["slug"] and e["date"] >= today]
    if upcoming:
        queued_html += (f'<div class="queued"><h3>סטוריז ורילים <span>{len(upcoming)} דרך המכונה, בלי סטיקר</span></h3>'
                        f'{extras_html(upcoming, hub_dir, "סטוריז ורילים")}</div>')

    missing_html = ""
    if desk["missing"]:
        m = desk["missing"]
        missing_html = (f'<p class="note">התוכנית ל{esc(m)} עוד לא מוכנה. '
                        f'מבקשים ממאיה: "תכיני תוכנית ל{esc(m)}".</p>')

    if not plans:
        links = f'<p class="links">{inbox_link}{radar_link}</p>' if (inbox_link or radar_link) else ""
        return (f'<section class="plan" aria-labelledby="plan-none"><div class="wrap"><div class="panel band"><div>'
                f'<h2 id="plan-none">התוכנית האורגנית</h2>{missing_html}</div>{links}</div></div>'
                f'<div class="wrap">{queued_html}</div></section>')

    out = ""
    hot_used = False
    for i, pl in enumerate(plans):
        pid = f"plan-{pl['ym']}"
        mname = pl["month_name"]
        hot = pl["status"] == "pending" and not hot_used
        hot_used = hot_used or hot
        if pl["status"] == "approved":
            title = f'<svg aria-hidden="true"><use href="#ok"/></svg>{esc(mname)} אושר'
        elif pl["status"] == "pending":
            title = f'{esc(mname)} מחכה ל"כן" שלך'
        else:
            title = f"התוכנית ל{esc(mname)}, טיוטה"
        links = [f'<a href="#plan-{o["ym"]}">{esc(o["month_name"])}</a>' for o in plans if o is not pl]
        if i == 0 and inbox_link:
            links.append(inbox_link)
        if i == 0 and radar_link:
            links.append(radar_link)
        summary = plan_summary(pl)
        summary = f"<p>{esc(summary)}</p>" if summary else ""
        band = (f'<div class="wrap"><div class="panel band{" hot" if hot else ""}"><div>'
                f'<h2 id="{pid}-t">{title}</h2>{summary}</div>'
                f'<p class="links">{"".join(links)}</p></div></div>')

        if pl["has_table"]:
            feed = "" if i else PD_JS
            for w in pl["weeks"]:
                lab = f' <span>{esc(w["label"])}</span>' if w["label"] else ""
                feed += (f'<div class="week"><h3>{esc(w["range"])}{lab}</h3><ol class="tiles">'
                         + "".join(tile_html(t, hub_dir, pl["ym"]) for t in w["tiles"]) + "</ol></div>")
        else:
            feed = ('<p class="note">לא מצאתי בתוכנית טבלה בשם "לוח החודש". '
                    'הפוסטים יופיעו כאן כשמאיה תוסיף אותה.</p>')

        counts = {}
        for t in pl["tiles"]:
            if t["aud"]:
                counts[t["aud"]] = counts.get(t["aud"], 0) + 1
        key = ""
        if counts:
            key = ('<p class="split"><b>למי מדברים:</b></p><ul class="key">' + "".join(
                f'<li><svg class="g" aria-hidden="true"><use href="#{aud_glyph(a)}"/></svg>{esc(a)} {c}</li>'
                for a, c in counts.items()) + "</ul>")
        qs = ""
        if pl["questions"]:
            n = len(pl["questions"])
            qs = (f'<details><summary>השאלות של מאיה <span>{esc(heb_count(n, "שאלה אחת", "שאלות"))}</span></summary><ol>'
                  + "".join(f"<li>{md_inline(x)}</li>" for x in pl["questions"]) + "</ol></details>")
        mats = ""
        if pl["materials"]:
            lis = ""
            for m in pl["materials"]:
                wk = re.sub(r"^\s*\d+\s*", "", m["week"]).strip("() ") or m["week"]
                due = (", עד " + esc(m["due"])) if m["due"] else ""
                lis += f'<li><b>{esc(wk)}{due}:</b> {md_inline(m["what"])}</li>'
            mats = f'<details><summary>חומרים לבקש מהסדנה <span>לפי שבוע</span></summary><ul>{lis}</ul></details>'

        aside = (queued_html if i == 0 else "") + key + qs + mats + (missing_html if i == len(plans) - 1 else "")
        out += (f'<section class="plan" id="{pid}" aria-labelledby="{pid}-t">{band}'
                f'<div class="wrap body"><div class="panel feed">{feed}</div>'
                f'<aside class="panel side" aria-label="פרטי התוכנית ל{esc(mname)}">{aside}</aside></div></section>')
    return out


def ads_box(c, data):
    """הפס "ב-Meta עכשיו" עם כפתורי השהיה ותאריך סיום (docs/ads-control.md). ריק בדף, ADS_JS ממלא אחרי כניסה."""
    if not data.get("has_meta") or not c.get("meta_campaigns"):
        return ""
    return f'<div class="ads" data-folder="{esc(c["slug"])}" hidden></div>'


def render(data, hub_dir):
    active = [c for c in data["campaigns"] if c.get("status") in ACTIVE]
    off = [c for c in data["campaigns"] if c.get("status") not in ACTIVE]

    now_html = ""
    for i, c in enumerate(active):
        img = make_thumb(c["thumb_src"], hub_dir, f"{c['slug']}-hero", 1200)
        alt = c["final_creatives"][0]["label"] if c.get("final_creatives") else ""
        dates = c.get("dates") or {}
        span = " עד ".join(x for x in (fmt_dm(dates.get("start")), fmt_dm(dates.get("end"))) if x)
        posts = [p for p in data["organic"] if p["slug"] == c["slug"]]
        posts_html = ""
        if posts:
            items = "".join(f'<li><b>{esc(p["dm"])}</b><span>{esc(p["weekday"])} {esc(p["time"])}<br>{esc(p["title"])}</span>'
                            f'{state_html(p)}</li>' for p in posts)
            posts_html = f'<ol class="posts" aria-label="לוח הפוסטים">{items}</ol>'
        posts_html += extras_html([e for e in data["extras"] if e["slug"] == c["slug"]], hub_dir, "סטוריז ורילים")
        hid = f"now-{i}"
        shot = f'<div class="now-shot"><img src="{esc(img)}" alt="{esc(alt)}"></div>' if img else ""
        now_html += f"""
<div class="wrap sec"><section class="panel now" aria-labelledby="{hid}">{shot}
<div class="now-body">
<span class="status on">{esc(c.get('status_label'))}</span>
<h2 id="{hid}">{esc(c.get('name'))}</h2>
<p class="meta">{esc(c.get('destination_label'))}{(', ' + esc(span)) if span else ''}. {esc(c.get('budget'))}.</p>
{posts_html}
<p class="next"><strong>הצעד הבא:</strong> {esc(c.get('next_step'))}</p>
{ads_box(c, data)}
<p class="links">{campaign_links(c, hub_dir)}</p>
</div></section></div>"""
    if not active:
        now_html = '<div class="wrap sec"><section class="panel now"><div class="now-body"><h2>אין קמפיין פעיל כרגע</h2></div></section></div>'

    rows = ""
    for c in off:
        img = make_thumb(c["thumb_src"], hub_dir, f"{c['slug']}-row", 240)
        focus = f' style="object-position:{esc(c["thumb_focus"])}"' if c.get("thumb_focus") else ""
        pic = f'<img src="{esc(img)}" alt=""{focus}>' if img else "<span></span>"
        rows += (f'<li>{pic}'
                 f'<div><h3>{esc(c.get("name"))}</h3><p>{esc(c.get("results"))}</p>'
                 f'<p class="links">{campaign_links(c, hub_dir, compact=True)}</p>{ads_box(c, data)}</div></li>')
    week_html = render_organic(data, hub_dir)

    off_html = (f'<div class="wrap sec"><section class="panel off" aria-labelledby="off-title">'
                f'<h2 id="off-title">כבויים - מוכנים להדלקה</h2>'
                f'<p>ההדלקה ידנית ב-Ads Manager. השהיה ותאריך סיום - גם מהכפתורים בכרטיס. הפרטים והצעד הבא - בקובץ campaign.json של כל קמפיין.</p>'
                f'<ul class="rows">{rows}</ul></section></div>') if off else ""

    rep = "".join(f'<li><a href="../reports/{esc(r["file"])}">{esc(r["title"])}</a><span>{esc(r["date"])}</span></li>'
                  for r in data["reports"]) or "<li><span>אין דוחות עדיין</span></li>"

    named = {c["slug"]: c["name"] for c in data["campaigns"]}
    grouped, other = {}, 0.0
    for k, v in sorted(data["costs"].items(), key=lambda kv: -kv[1]):
        if k in named:
            grouped[named[k]] = v
        else:
            other += v  # ספריות תמונות וארכיון - לא קמפיינים, אבל העלות נספרת
    if other:
        grouped["ספריות תמונות וארכיון"] = other
    total = sum(data["costs"].values())
    cost = "".join(f'<li><span>{esc(k)}</span><span dir="ltr">${v:.2f}</span></li>' for k, v in grouped.items() if v > 0)
    cost += f'<li class="total"><span>סה"כ תמונות ווידאו AI</span><span dir="ltr">${total:.2f}</span></li>'

    s = data["safety"]
    credits = ""
    for key, label, cap in (("runway", "Runway", s.get("maxRunwayCreditsPerMonth")),
                            ("elevenlabs", "ElevenLabs", s.get("maxElevenLabsCreditsPerMonth"))):
        used = data["credits"].get(key, 0)
        pct = min(100, round(100 * used / cap)) if cap else 0
        credits += (f'<div class="credit"><b>{label}</b> · <span dir="ltr">{used:,.0f} / {cap:,}</span> קרדיטים החודש'
                    f'<div class="bar" aria-hidden="true"><span style="inline-size:{pct}%"></span></div></div>')
    credits += (f'<div class="credit"><b>תקציב</b> · עד <bdi>{esc(s.get("maxDailyBudgetIls"))} ₪</bdi> ליום לאד-סט · '
                f'עד {esc(s.get("maxImagesPerRun"))} תמונות להרצה</div>')

    team = "".join(f'<li><b>{esc(t["hebrew"])}</b> - {esc(t["desc"])}</li>' for t in data["team"])
    archive = "".join(f"<li>{esc(a)}</li>" for a in data["archive"])
    u = data["updated"]
    import control_page
    import hub_theme
    desk = data["desk"]
    kpis = (f'<div class="kpis">'
            f'<div class="panel kpi"><span class="l">קמפיינים פעילים</span><span class="v num">{len(active)}</span>'
            f'<span class="note" style="margin:0">{len(off)} כבויים, מוכנים להדלקה</span></div>'
            f'<div class="panel kpi"><span class="l">פוסטים בתור</span><span class="v num">{len(desk["queued"])}</span>'
            f'<span class="note" style="margin:0">מתוזמנים לפרסום</span></div>'
            f'<div class="panel kpi{" hot" if desk["inbox"] else ""}"><span class="l">חומרים בתיבה</span><span class="v num">{desk["inbox"]}</span>'
            f'<span class="note" style="margin:0">{"מחכים לטיפול" if desk["inbox"] else "התיבה ריקה"}</span></div>'
            f'<div class="panel kpi"><span class="l">תמונות ווידאו AI</span><span class="v num">${total:.2f}</span>'
            f'<span class="note" style="margin:0">מההתחלה</span></div></div>')

    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow">
<title>מכונת הקמפיינים - מדפסה</title>
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700;800;900&display=swap" rel="stylesheet">
<style>{hub_theme.BASE_CSS}{control_page.CSS}{CSS}{PLAN_CSS}{ADS_CSS if data.get('has_meta') else ''}</style>
</head>
<body>
{ICONS}
<a class="skip-link" href="#main">דלג לתוכן הראשי</a>
{hub_theme.bg_html("image")}
{hub_theme.nav_html("campaigns", u, control_page.logo_src(hub_dir.parent))}
<header class="wrap head"><h1>קמפיינים</h1><span class="muted" style="font-size:14px">הקמפיין הפעיל, הלוח האורגני, הדוחות וההוצאות</span></header>
<main id="main">
<div class="wrap">{kpis}</div>
{now_html}
{week_html}
{off_html}
<div class="wrap cols">
<section class="panel block" aria-labelledby="rep-title"><h2 id="rep-title">דוחות</h2>
<p>דוח חדש: לבקש מקלוד "תכין דוח".</p><ul class="list">{rep}</ul></section>
<section class="panel block" aria-labelledby="cost-title"><h2 id="cost-title">הוצאות ותקרות</h2>
<p>מחושב מקבצי העלות של כל קריאייטיב.</p><ul class="list">{cost}</ul>{credits}</section>
<section class="panel block" aria-labelledby="team-title"><h2 id="team-title">הצוות</h2>
<p>מבקשים בעברית - קלוד מנתב לסוכן הנכון. מה כל אחד עושה עכשיו, ותיבה לכתוב להם - בחדר הצוות.</p><ul class="team">{team}</ul>
<p class="asks">"קמפיין חדש ל...", "תכין דוח", "תעדכן את דף הבית". בדיקת חיבורים: <code dir="ltr">npm run doctor</code></p></section>
</div>
<div class="wrap"><details class="panel arch"><summary>ארכיון ({len(data['archive'])})</summary><ul>{archive}</ul></details></div>
</main>
<footer class="wrap">דף פנימי - לא לפרסום. נבנה ע"י build_hub.py מתוך campaign.json בכל קמפיין.</footer>
{LIVE_JS}
{ADS_HTML + ADS_JS if data.get('has_meta') else ''}
</body>
</html>
"""


# ---------- כפתורי הקמפיינים (docs/ads-control.md, מ-18/11/2026, שלב 1) ----------
# הפס "ב-Meta עכשיו" בכל כרטיס עם meta_campaigns: מצב, תקציב, תאריכים והוצאה - קריאה בלבד מתמונת המצב שהמק מסנכרן.
# "להשהות" ו"תאריך סיום" (רק להקדים) ← POST /api/ads/request ← המק מריץ את tools/meta-ads-control.py. הפעלה - לא מכאן.
ADS_CSS = """
.ads{margin-block:14px 4px;display:grid;gap:10px}
.ads .ad{padding:12px 14px;border-radius:14px;background:rgba(255,255,255,.035);border:1px solid var(--line);display:grid;gap:8px}
.ads .ad-h{display:flex;flex-wrap:wrap;align-items:center;gap:8px 10px}
.ads .ad-h b{font-size:15.5px;font-weight:700}
.ads .pill{font-size:13px;font-weight:700;padding:3px 10px;border-radius:999px;border:1px solid var(--edge);color:var(--soft)}
.ads .pill.on{color:#0B1418;background:var(--brand);border-color:var(--brand)}
.ads .pill.warn{color:var(--on-accent);background:var(--accent);border-color:var(--accent)}
.ads .ad-m{font-size:14px;color:var(--soft);line-height:1.5}.ads .ad-m span{white-space:nowrap}
.ads .ad-b{display:flex;flex-wrap:wrap;gap:8px}
.ads button{min-block-size:44px;padding:0 16px;border-radius:999px;font:inherit;font-size:14.5px;font-weight:700;cursor:pointer;
background:transparent;color:var(--ink);border:1.5px solid rgba(46,196,201,.55)}
.ads button:hover{background:rgba(46,196,201,.12)}
.ads button.stop{border-color:rgba(255,159,28,.7)}.ads button.stop:hover{background:rgba(255,159,28,.12)}
.ads button:disabled{opacity:.45;cursor:not-allowed;background:transparent}
.ads .ad-l{font-size:13.5px;color:var(--muted)}.ads .ad-l.bad{color:var(--a700)}
.ads .ad-f{font-size:13px;color:var(--muted)}.ads .ad-f.bad{color:var(--a700);font-weight:700}
.ads .ad-f a{color:var(--brand)}
#ads-dlg{margin:auto;max-inline-size:420px;inline-size:calc(100% - 32px);border:1px solid var(--edge);border-radius:18px;padding:22px;
background:var(--bg2);color:var(--ink);box-shadow:0 20px 50px rgba(0,0,0,.5)}
#ads-dlg::backdrop{background:rgba(0,0,0,.6)}
#ads-dlg h2{font-size:20px;margin-block-end:8px}
#ads-dlg p{color:var(--soft);line-height:1.55;font-size:15px;margin-block-end:12px}
#ads-dlg label{display:block;font-weight:700;margin-block-end:6px}
#ads-dlg input{inline-size:100%;min-block-size:44px;border-radius:12px;border:1px solid var(--edge);background:var(--bg);color:var(--ink);
font:inherit;padding:0 12px;color-scheme:dark;margin-block-end:12px}
#ads-dlg .row{display:flex;gap:8px;justify-content:flex-start;margin-block-start:6px}
#ads-dlg button{min-block-size:44px;padding:0 18px;border-radius:999px;font:inherit;font-weight:700;cursor:pointer;border:1.5px solid rgba(46,196,201,.55);
background:transparent;color:var(--ink)}
#ads-dlg button.go{background:var(--brand);color:#0B1418;border-color:var(--brand)}
#ads-dlg button.go.stop{background:var(--accent);border-color:var(--accent);color:var(--on-accent)}
#ads-dlg .err{color:var(--a700);font-weight:700;min-block-size:1em}
"""

ADS_HTML = """<dialog id="ads-dlg" aria-labelledby="ads-dlg-t"><form method="dialog" id="ads-form">
<h2 id="ads-dlg-t"></h2><p id="ads-dlg-p"></p>
<div id="ads-dlg-date" hidden><label for="ads-end">תאריך סיום חדש</label><input type="date" id="ads-end" dir="ltr"></div>
<p class="err" id="ads-dlg-e" role="alert"></p>
<div class="row"><button type="button" class="go" id="ads-go"></button><button type="button" id="ads-no">ביטול</button></div>
</form></dialog>"""

ADS_JS = """<script>
(function(){
if(location.protocol.indexOf('http')!==0)return;
var boxes=document.querySelectorAll('.ads[data-folder]');if(!boxes.length)return;
var ST={ACTIVE:'פעיל',PAUSED:'מושהה',CAMPAIGN_PAUSED:'מושהה',ADSET_PAUSED:'מושהה',IN_PROCESS:'בעיבוד',WITH_ISSUES:'עם בעיות',
PENDING_REVIEW:'בבדיקה של Meta',DISAPPROVED:'נדחה',PREAPPROVED:'אושר מראש',PENDING_BILLING_INFO:'מחכה לתשלום',DELETED:'נמחק',ARCHIVED:'בארכיון'};
var AS={requested:'נשלח למק',working:'המק מבצע עכשיו',done:'בוצע',failed:'נכשל',refused:'נחסם',expired:'פג - ללחוץ שוב'};
var AL={pause:'השהיה',set_end:'תאריך סיום'};
var D=null,timer=null,cur=null;
function e(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
function dm(d){if(!d)return'';var p=d.split('-');return (+p[2])+'/'+(+p[1])}
function ago(iso){if(!iso)return'';var m=Math.round((Date.now()-Date.parse(iso))/60000);return m<1?'עכשיו':m<60?'לפני '+m+' דק׳':m<1440?'לפני '+Math.round(m/60)+' שע׳':'לפני '+Math.round(m/1440)+' ימים'}
function today(){return new Date().toLocaleDateString('en-CA',{timeZone:'Asia/Jerusalem'})}
function minus1(d){var t=new Date(d+'T12:00:00Z');t.setUTCDate(t.getUTCDate()-1);return t.toISOString().slice(0,10)}
function load(){fetch('/api/ads',{credentials:'same-origin',cache:'no-store'}).then(function(r){return r.ok?r.json():null}).then(function(d){
 if(!d||!d.enabled)return;D=d;draw();
 var open=(d.actions||[]).some(function(a){return a.status==='requested'||a.status==='working'});
 clearTimeout(timer);timer=setTimeout(load,open?4000:60000);
}).catch(function(){clearTimeout(timer);timer=setTimeout(load,60000)})}
function snapOf(id){var c=((D.snapshot||{}).campaigns||[]);for(var i=0;i<c.length;i++)if(c[i].id===id)return c[i];return null}
function lastOf(id){var a=D.actions||[];for(var i=0;i<a.length;i++)if(a[i].campaign_id===id)return a[i];return null}
function macDown(){var r=D.runner;return !r||!r.updated_at||Date.now()-Date.parse(r.updated_at)>120000||r.status==='offline'}
function draw(){
 boxes.forEach(function(box){
  var f=box.getAttribute('data-folder'),list=(D.registry||[]).filter(function(x){return x.folder===f});
  if(!list.length){box.hidden=true;return}
  var h='';
  list.forEach(function(x){
   var s=snapOf(x.id),la=lastOf(x.id),open=la&&(la.status==='requested'||la.status==='working');
   var ad=(s&&s.adset)||{},probs=(s&&s.problems)||[],err=s&&s.error;
   var st=s?(ST[s.effective_status]||s.effective_status||'?'):'אין עדיין מצב מהמק';
   var on=s&&s.effective_status==='ACTIVE',warn=s&&(s.effective_status==='DISAPPROVED'||s.effective_status==='WITH_ISSUES');
   var meta=[];
   if(ad.daily_ils)meta.push(ad.daily_ils+' ₪ ליום');
   if(ad.start_day||ad.end_day)meta.push((dm(ad.start_day)||'?')+' עד '+(ad.end_day?dm(ad.end_day):'בלי תאריך סיום'));
   if(s&&s.spend_ils!=null)meta.push('הוצא עד היום '+Math.round(s.spend_ils)+' ₪');
   var lock=!D.table||open||!s||err||probs.length;
   h+='<div class="ad"><div class="ad-h"><b>'+e(x.label)+'</b><span class="pill'+(on?' on':warn?' warn':'')+'">'+e(st)+'</span></div>';
   if(meta.length)h+='<div class="ad-m">'+meta.map(function(m){return'<span>'+e(m)+'</span>'}).join(' · ')+'</div>';
   if(err)h+='<div class="ad-l bad">לא הצלחתי לקרוא מ-Meta: '+e(err)+'</div>';
   if(probs.length)h+='<div class="ad-l bad">הכפתורים כבויים: '+e(probs[0])+'</div>';
   h+='<div class="ad-b">';
   if(s&&s.status==='ACTIVE')h+='<button type="button" class="stop" data-act="pause" data-id="'+e(x.id)+'"'+(lock?' disabled':'')+'>להשהות</button>';
   if(ad.id)h+='<button type="button" data-act="set_end" data-id="'+e(x.id)+'"'+(lock?' disabled':'')+'>'+(ad.end_day?'להקדים את הסיום':'לקבוע תאריך סיום')+'</button>';
   h+='</div>';
   if(la){var bad=la.status==='failed'||la.status==='refused'||la.status==='expired';
    var what=AL[la.action]+(la.action==='set_end'&&la.params&&la.params.end?' ל-'+dm(la.params.end):'');
    h+='<div class="ad-l'+(bad?' bad':'')+'" aria-live="polite">'+e(what)+': '+e(AS[la.status]||la.status)+(la.status==='done'?' ✓':'')+
       (la.error&&bad?' - '+e(la.error):'')+' · '+e(ago(la.done_at||la.created_at))+'</div>'}
   h+='</div>';
  });
  var snapAt=(D.snapshot||{}).at;
  h+='<div class="ad-f">'+(snapAt?'עודכן מ-Meta '+e(ago(snapAt)):'עוד אין מצב מ-Meta')+'. ההפעלה עצמה - ב-Ads Manager.</div>';
  if(!D.table)h+='<div class="ad-f bad">הכפתורים עוד לא מחוברים: צריך להריץ את live/schema_ads.sql ב-Supabase.</div>';
  else if(macDown())h+='<div class="ad-f bad">המק לא מחובר עכשיו, אז לחיצה תחכה לו. לעצירה דחופה: <a href="https://adsmanager.facebook.com/" target="_blank" rel="noopener">Ads Manager</a></div>';
  box.innerHTML=h;box.hidden=false;
 });
}
var dlg=document.getElementById('ads-dlg'),go=document.getElementById('ads-go'),inp=document.getElementById('ads-end'),er=document.getElementById('ads-dlg-e');
document.addEventListener('click',function(ev){
 var b=ev.target.closest&&ev.target.closest('.ads button[data-act]');if(!b||!D)return;
 var id=b.getAttribute('data-id'),act=b.getAttribute('data-act'),x=(D.registry||[]).filter(function(r){return r.id===id})[0],s=snapOf(id)||{},ad=s.adset||{};
 cur={id:id,act:act,end_before:ad.end_day||null};er.textContent='';
 document.getElementById('ads-dlg-date').hidden=act!=='set_end';
 if(act==='pause'){
  document.getElementById('ads-dlg-t').textContent='להשהות את הקמפיין?';
  document.getElementById('ads-dlg-p').textContent='הקמפיין "'+x.label+'" ייעצר תוך דקה-שתיים, וההוצאה תיעצר. להדליק שוב אפשר רק ב-Ads Manager.';
  go.textContent='כן, להשהות';go.className='go stop';
 }else{
  document.getElementById('ads-dlg-t').textContent='תאריך סיום';
  document.getElementById('ads-dlg-p').textContent='הקמפיין "'+x.label+'" יסתיים בתאריך שתבחר, ב-23:59. '+(ad.end_day?'כרגע הוא מסתיים ב-'+dm(ad.end_day)+'. מכאן אפשר רק להקדים, להאריך אפשר רק ב-Ads Manager.':'כרגע אין לו תאריך סיום.');
  inp.min=today();inp.value='';if(ad.end_day)inp.max=minus1(ad.end_day);else inp.removeAttribute('max');
  go.textContent='לקבוע את התאריך';go.className='go';
 }
 dlg.showModal();
});
document.getElementById('ads-no').addEventListener('click',function(){dlg.close()});
go.addEventListener('click',function(){
 if(!cur)return;var body={campaign_id:cur.id,action:cur.act};
 if(cur.act==='set_end'){if(!inp.value){er.textContent='לבחור תאריך';return}
  if(inp.max&&inp.value>inp.max){er.textContent='אפשר רק להקדים את הסיום';return}
  if(inp.value<inp.min){er.textContent='התאריך כבר עבר';return}
  body.end=inp.value;body.end_before=cur.end_before}
 go.disabled=true;
 fetch('/api/ads/request',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
 .then(function(r){return r.json().then(function(j){return{ok:r.ok,j:j}})}).then(function(r){
  go.disabled=false;if(!r.ok){er.textContent=r.j.error||'לא נשלח';return}dlg.close();load();
 }).catch(function(){go.disabled=false;er.textContent='אין חיבור - לנסות שוב'});
});
load();
})();
</script>"""


MACHINE_HUB = ROOT / "machine" / "hub"     # הדפים המשותפים (מ-17/11/2026): /machine/* ושער המכונה /
CLIENT_FILES = ["index.html", "leads.html", "studio.html", "radar.html", "landings.html", "approvals.html", "portal.html", "board.html"]


def brandify(hub_dir, client):
    """הדפים נכתבו עם "- מדפסה" בכותרת ו-madpesa כשם החשבון בתצוגת הפוסט - מחליפים לשם של הלקוח."""
    if client.slug == "madpesa":
        return
    for name in CLIENT_FILES:
        f = hub_dir / name
        if not f.exists():
            continue
        t = f.read_text(encoding="utf-8")
        t2 = re.sub(r"(<title>[^<]*?) - מדפסה</title>", rf"\1 - {client.name}</title>", t)
        t2 = t2.replace("<b>madpesa</b>", f"<b>{esc(client.handle)}</b>")
        if t2 != t:
            f.write_text(t2, encoding="utf-8")


def build_client(client):
    """כל הדפים של לקוח אחד: clients/<לקוח>/hub/ (אונליין: /c/<slug>/hub/)."""
    import hub_theme
    hub_theme.set_client(client.slug, client.name)
    cdir = client.dir
    data = collect(client.dirname)
    data["has_meta"] = client.has_meta     # כפתורי הקמפיינים (docs/ads-control.md) - רק ללקוח עם חיבור Meta
    hub_dir = client.hub_dir
    hub_dir.mkdir(parents=True, exist_ok=True)
    out = hub_dir / "index.html"
    out.write_text(render(data, hub_dir), encoding="utf-8")
    print(f"\n— {client.name} ({client.slug}) —")
    print(f"✅ {out.relative_to(ROOT)} · {len(data['campaigns'])} קמפיינים · {len(data['organic'])} פוסטים · "
          f"{len(data['reports'])} דוחות · עלות AI ${sum(data['costs'].values()):.2f}")
    # הלידים (leads_page.py) - הנתונים חיים מ-/api/leads?client=<slug> אחרי כניסה.
    import leads_page
    print(f"✅ {leads_page.build(cdir, hub_dir).relative_to(ROOT)} · הלידים (חי רק אונליין)")
    # הסטודיו (studio_page.py) - מעטפת סטטית; הנתונים חיים מ-/api/studio?client=<slug>.
    import studio_page
    print(f"✅ {studio_page.build(hub_dir).relative_to(ROOT)} · הסטודיו (חי רק אונליין)")
    # הרדאר (radar_page.py) - הבריף השבועי של רועי ללקוח הזה.
    import radar_page
    rout, rd = radar_page.build(cdir, hub_dir)
    print(f"✅ {rout.relative_to(ROOT)} · " + (f"רדאר של {rd['cur']['date']}, {len(rd['weeks'])} שבועות" if rd else "אין עדיין בריף"))
    # דפי הנחיתה (landings_page.py) - public/ משותף; ללקוח שאינו מדפסה רק הדפים של הקמפיינים שלו.
    import landings_page
    lout, ld = landings_page.build(cdir, hub_dir, data["campaigns"], make_thumb, PUBLIC, TEMP_BASE,
                                   only_matched=client.slug != "madpesa")
    print(f"✅ {lout.relative_to(ROOT)} · {len(ld['live']) + len(ld['general'])} דפים באוויר, {len(ld['drafts'])} בעבודה")
    # מרכז האישורים (approvals_page.py) - מעטפת; הנתונים חיים מ-/api/approvals?client=<slug>.
    import approvals_page
    print(f"✅ {approvals_page.build(cdir, hub_dir).relative_to(ROOT)} · מרכז האישורים (חי רק אונליין)")
    # לוח התוכן (board_page.py) - רק ללקוח עם "board" ב-client.json (ערוץ אורגני, למשל תדר 118).
    import board_page
    bout, bd = board_page.build(client, hub_dir)
    if bout:
        print(f"✅ {bout.relative_to(ROOT)} · לוח התוכן, {len(bd['tiles'])} פוסטים בתוכנית")
    # השער של הלקוח (portal_page.py) - /c/<slug>/, הכרטיסים נעולים עד הכניסה.
    import portal_page
    print(f"✅ {portal_page.build_client(client).relative_to(ROOT)} · השער של {client.name}")
    brandify(hub_dir, client)
    # הדף של הלקוח עם קישור סודי (share_page.py) - רק ללקוח עם share_token ב-client.json
    import share_page
    sout = share_page.build(client, data, hub_dir)
    if sout:
        print(f"✅ {sout.relative_to(ROOT)} · הדף של {client.name} (קישור סודי: /s/<token>)")


def build_machine(all_clients):
    """הדפים המשותפים: machine/hub/ (אונליין: /machine/*), ושער המכונה (/). הלוגו - של מדפסה."""
    import hub_theme
    hub_theme.set_client(None, "מדפסה")
    home = next(c for c in all_clients if c.slug == "madpesa")
    MACHINE_HUB.mkdir(parents=True, exist_ok=True)
    print("\n— המכונה (דפים משותפים) —")
    # חדר הצוות (team_page.py) - צוות אחד לכל הלקוחות; גם אוסף משימות ממתן מתיקיית ההורדות לתיבה.
    import team_page
    tout, td = team_page.build(home.dir, MACHINE_HUB, make_thumb)
    opened = sum(1 for t in td["tasks"] if t.get("status") != "done")
    print(f"✅ {tout.relative_to(ROOT)} · {len(td['agents'])} סוכנים · {len(td['waiting'])} מחכים למתן · "
          f"{opened} משימות פתוחות בתיבה" + (f" (הועברו {td['moved']} מההורדות)" if td["moved"] else ""))
    # מרכז הבקרה (control_page.py) - עלויות ותקלות מכל הלקוחות.
    import control_page
    cout, cd = control_page.build(home.dir, MACHINE_HUB)
    probs = sum(1 for i in cd["incidents"] if i["severity"] == "problem")
    print(f"✅ {cout.relative_to(ROOT)} · AI החודש ${cd['month']['total']:.2f} · {probs} תקלות פתוחות")
    # המנויים (subscriptions_page.py) - קורא את תמונת המצב שכבר נשלפה; לא קורא את .env.
    import subscriptions_page
    sout, sd = subscriptions_page.build(home.dir, MACHINE_HUB)
    age = "אין נתונים חיים" if sd["live_age"] is None else f"נתונים חיים לפני {sd['live_age']:.0f} שעות"
    print(f"✅ {sout.relative_to(ROOT)} · {len(sd['services'])} שירותים · {age}")
    # שער המכונה (portal_page.py) - / : כרטיס לכל לקוח + שלושת הדפים המשותפים.
    import portal_page
    print(f"✅ {portal_page.build_machine(all_clients, MACHINE_HUB, home.dir).relative_to(ROOT)} · שער המכונה")


def main():
    ap = argparse.ArgumentParser(description="בונה את דפי ההאב: כל לקוח בתיקייה שלו + הדפים המשותפים של המכונה")
    ap.add_argument("--client", help="slug או שם תיקייה - רק הלקוח הזה (והדפים המשותפים). בלי - כל הלקוחות")
    ap.add_argument("--no-machine", action="store_true", help="בלי הדפים המשותפים")
    a = ap.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(ROOT / "live"))
    import clients as reg
    all_clients = reg.all_clients()
    targets = [reg.resolve(a.client)] if a.client else all_clients
    for c in targets:
        build_client(c)
    if not a.no_machine:
        build_machine(all_clients)


if __name__ == "__main__":
    main()
