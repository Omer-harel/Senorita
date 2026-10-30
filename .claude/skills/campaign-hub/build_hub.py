#!/usr/bin/env python3
# בונה את דף הבית של מכונת הקמפיינים: clients/<לקוח>/hub/index.html - מקומי בלבד, לעולם לא ב-public/.
# עיצוב: סקיצה א׳ "עכשיו" (hub/sketches/a-now.html), שמתן בחר ב-30/10/2026.
#
# קורא: campaigns/*/campaign.json (רק קמפיין עם הקובץ הזה מוצג), public/<slug>/ (מה חי),
# reports/*.html, organic/posts.md, קבצי ה-JSON שליד הקריאייטיבים (עלויות), logs/media-ledger.jsonl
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
TEMP_BASE = "https://madpesa-go-8mwnt.ondigitalocean.app"
ACTIVE = ("running", "organic", "paused", "draft")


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
    order = {"running": 0, "organic": 1, "paused": 2, "draft": 3, "off": 4}
    return sorted(out, key=lambda c: (order.get(c.get("status"), 9), -int((c.get("dates") or {}).get("end", "0").replace("-", "") or 0)))


def parse_posts(md, slug):
    """posts.md בפורמט של הסקיל social-post: טבלת 'לוח פרסום מוצע' + '**תמונה:**' בכל '## פוסט N'."""
    text = md.read_text(encoding="utf-8")
    images = {}
    for m in re.finditer(r"^## פוסט (\d+).*?(?=^## |\Z)", text, re.S | re.M):
        im = re.search(r"\*\*תמונה:\*\*\s*`([^`]+)`", m.group(0))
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


IG_LABELS = {"pending": "אינסטגרם בתור", "published": "אינסטגרם פורסם", "missed": "אינסטגרם פוספס",
             "cancelled": "אינסטגרם בוטל", "blocked": "אינסטגרם נחסם"}


def schedule_states(client_dir):
    """מצב התזמון לפי מפתח פוסט (<שבוע>#<id>): פייסבוק מהיומן של tools/meta-organic.py, אינסטגרם מהתור."""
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
    for it in (read_json(client_dir / "organic" / "queue.json") or {}).get("items", []):
        states.setdefault(it["key"], {}).update(ig=it.get("status"), link=it.get("permalink"))
    return states


def attach_states(posts, client_dir):
    """מצמיד לכל פוסט את מצב התזמון שלו, לפי השעה ב-schedule.json שבתיקיית השבוע."""
    states = schedule_states(client_dir)
    for p in posts:
        sched = read_json(p["dir"] / "schedule.json") or {}
        week = p["dir"].relative_to(client_dir).as_posix()
        when = f"{p['date']:%Y-%m-%d}T{int(p['time'].split(':')[0]):02d}:{p['time'].split(':')[1]}" \
            if p["date"] and p["time"] else None
        sp = next((s for s in sched.get("posts", []) if s.get("time") == when), None)
        st = states.get(f"{week}#{sp['id']}", {}) if sp else {}
        parts = (["פייסבוק מתוזמן"] if st.get("fb") else []) + ([IG_LABELS.get(st["ig"], st["ig"])] if st.get("ig") else [])
        p["state"] = " · ".join(parts) if parts else ("מוכן לתזמון" if sp else "")
        p["state_warn"] = st.get("ig") in ("missed", "blocked")
        p["link"] = st.get("link")


def collect_organic(client_dir, campaigns):
    posts = []
    for c in campaigns:   # שבוע של קמפיין: campaign.json -> "organic"
        if c.get("organic") and (client_dir / "campaigns" / c["slug"] / c["organic"]).exists():
            posts += parse_posts(client_dir / "campaigns" / c["slug"] / c["organic"], c["slug"])
    for md in sorted(glob.glob(str(client_dir / "organic" / "*" / "posts.md"))):   # שבועות כלליים של מאיה
        posts += parse_posts(Path(md), None)
    attach_states(posts, client_dir)
    return sorted(posts, key=lambda p: p["date"] or dt.date.max)


def collect_organic_desk(client_dir):
    """שולחן העבודה של מאיה: התוכניות החודשיות (החודש והבא) ומה מחכה בתיבת החומרים."""
    today = dt.date.today()
    nxt = (today.replace(day=1) + dt.timedelta(days=32)).replace(day=1)
    plans = []
    for d in (today, nxt):
        f = client_dir / "organic" / f"plan-{d:%Y-%m}.md"
        if f.exists():
            approved = "✅ אושר" in f.read_text(encoding="utf-8")[:400]
            plans.append({"path": f, "month": f"{d.month}/{d.year}", "approved": approved})
    inbox = client_dir / "inbox"
    files = [x for x in inbox.rglob("*") if x.is_file() and not x.name.startswith(".")
             and x.name not in ("README.md", "מה-צריך.txt")
             and "used" not in x.relative_to(inbox).parts] if inbox.exists() else []
    refs = [x for x in files if "references" in x.relative_to(inbox).parts or x.name.lower().startswith("reference")]
    return {"plans": plans, "inbox": len(files) - len(refs), "refs": len(refs), "inbox_dir": inbox}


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


def collect(client):
    client_dir = CLIENTS / client
    campaigns = collect_campaigns(client_dir)
    return {
        "client": client,
        "updated": dt.datetime.now(),
        "campaigns": campaigns,
        "organic": collect_organic(client_dir, campaigns),
        "desk": collect_organic_desk(client_dir),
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


# ---------- תצוגה (סקיצה א׳ - "עכשיו") ----------

CSS = """
:root{--brand:#13ABBD;--brand-700:#007D8C;--brand-50:#E6F9FB;--accent:#EA591B;--ink:#181B1E;--ink-soft:#3B4146;
--muted:#687077;--line:#DDE3E6;--surface:#F5F7F8;--white:#FFFFFF;--gutter:20px}
*{box-sizing:border-box;margin:0;padding:0}html{color-scheme:light}
body{font-family:"Heebo","Assistant",-apple-system,"Segoe UI",Arial,sans-serif;font-size:16px;line-height:1.6;color:var(--ink);background:var(--white);-webkit-font-smoothing:antialiased}
img{display:block;max-inline-size:100%}
a{color:var(--brand-700);font-weight:700;text-underline-offset:3px}
a:focus-visible,summary:focus-visible{outline:3px solid var(--accent);outline-offset:2px;border-radius:3px}
.skip-link{position:absolute;inset-inline-start:0;inset-block-start:0;transform:translateY(-200%);background:var(--ink);color:var(--white);padding:8px 14px}
.skip-link:focus{transform:none}
.wrap{max-inline-size:1120px;margin-inline:auto;padding-inline:var(--gutter)}
.top{display:flex;align-items:center;justify-content:space-between;gap:12px;padding-block:14px;border-block-end:1px solid var(--line)}
.top h1{font-size:17px;font-weight:900;letter-spacing:-.2px}
.top p{font-size:14px;color:var(--muted);white-space:nowrap}
.now-shot{margin-inline:calc(-1*var(--gutter))}
.now-shot img{inline-size:100%;aspect-ratio:16/10;object-fit:cover;object-position:50% 45%}
.now-body{padding-block:18px 8px}
.now+.now{border-block-start:1px solid var(--line)}
.status{display:inline-flex;align-items:center;gap:8px;font-size:15px;font-weight:700;color:var(--ink-soft)}
.status::before{content:"";inline-size:10px;block-size:10px;border-radius:50%;background:var(--muted)}
.status.on{color:var(--brand-700)}.status.on::before{background:var(--brand)}
.now-body h2{margin-block-start:4px;font-size:30px;line-height:1.08;font-weight:900;letter-spacing:-.6px;max-inline-size:14ch}
.meta{margin-block-start:6px;font-size:15px;color:var(--ink-soft)}
.posts{display:grid;grid-template-columns:repeat(3,1fr);margin-block-start:16px;border-block:1px solid var(--line)}
.posts li{list-style:none;padding-block:10px;padding-inline-end:8px}
.posts li+li{border-inline-start:1px solid var(--line);padding-inline-start:10px}
.posts b{display:block;font-size:22px;font-weight:900;line-height:1.1;font-variant-numeric:tabular-nums}
.posts span{display:block;font-size:13.5px;color:var(--ink-soft);line-height:1.35}
.state,.posts .state{display:block;font-size:12.5px;font-weight:700;color:var(--brand-700);margin-block-start:4px}
.state.warn,.posts .state.warn{color:var(--accent)}
.next{margin-block-start:14px;font-size:15.5px}.next strong{font-weight:700}
.links{display:flex;flex-wrap:wrap;gap:6px 18px;margin-block-start:10px;font-size:15px}
.links a,.links span{padding-block:6px}.links span{color:var(--muted)}
.off{margin-block-start:28px;padding-block:20px 32px;background:var(--surface)}
.block h2,.off h2{font-size:20px;font-weight:900}
.block h2+p,.off h2+p{font-size:14.5px;color:var(--muted)}
.rows{list-style:none;margin-block-start:12px}
.rows li{display:grid;grid-template-columns:72px 1fr;gap:12px;padding-block:12px;border-block-start:1px solid var(--line)}
.rows img{inline-size:72px;block-size:72px;object-fit:cover;border-radius:8px}
.rows h3{font-size:16.5px;font-weight:700;line-height:1.3}
.rows p{font-size:14.5px;line-height:1.45;color:var(--ink-soft)}
.rows .links{margin-block-start:2px;font-size:14px;gap:0 14px}
.rows .links a,.rows .links span{padding-block:4px}
.block{padding-block:28px 8px}
.list{list-style:none;margin-block-start:10px}
.list li{display:flex;justify-content:space-between;gap:16px;padding-block:10px;border-block-start:1px solid var(--line);font-size:15px}
.list li span:last-child{color:var(--ink-soft);white-space:nowrap;font-variant-numeric:tabular-nums}
.list li.total{font-weight:900}
.bar{block-size:6px;background:var(--line);border-radius:999px;overflow:hidden;margin-block-start:6px}
.bar span{display:block;block-size:100%;background:var(--brand)}
.credit{padding-block:10px;border-block-start:1px solid var(--line);font-size:15px}
.team{list-style:none;margin-block-start:10px}
.team li{padding-block:8px;border-block-start:1px solid var(--line);font-size:15px;color:var(--ink-soft)}
.team b{color:var(--ink)}
.asks{margin-block-start:12px;font-size:15px;color:var(--ink-soft)}
code{font-size:14px;background:var(--surface);padding:1px 6px;border-radius:4px}
details{margin-block:28px 8px;border-block:1px solid var(--line);padding-block:12px}
summary{cursor:pointer;font-weight:700}
details ul{margin-block-start:8px;padding-inline-start:20px;color:var(--ink-soft)}
footer{padding-block:28px 40px;font-size:13.5px;color:var(--muted)}
@media(min-width:900px){
.top h1{font-size:20px}
.now{display:grid;grid-template-columns:1.1fr 1fr;gap:40px;align-items:center;padding-block:32px}
.now-shot{margin-inline:0}.now-shot img{aspect-ratio:1/1;border-radius:16px}
.now-body h2{font-size:44px}
.off{margin-block-start:0}
.rows{display:grid;grid-template-columns:repeat(3,1fr);gap:24px}.rows li{border:0}
.cols{display:grid;grid-template-columns:repeat(3,1fr);gap:40px}
}
@media(prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
"""


def fmt_dm(iso):
    try:
        d = dt.date.fromisoformat(iso)
        return f"{d.day}/{d.month}"
    except (TypeError, ValueError):
        return ""


def state_html(p):
    """שורת מצב התזמון של פוסט: מתוזמן / בתור / פורסם (עם קישור) / פוספס."""
    if not p.get("state"):
        return ""
    cls = "state warn" if p.get("state_warn") else "state"
    if p.get("link"):
        return f'<a class="{cls}" href="{esc(p["link"])}">{esc(p["state"])}</a>'
    return f'<span class="{cls}">{esc(p["state"])}</span>'


def campaign_links(c, hub_dir, compact=False):
    rel = os.path.relpath(c["dir"], hub_dir)
    out = []
    if c.get("live_url"):
        out.append(f'<a href="{esc(c["live_url"])}" target="_blank" rel="noopener">דף נחיתה</a>')
    elif c.get("has_draft_landing"):
        out.append(f'<a href="{esc(rel)}/landing/index.html">דף נחיתה (טיוטה)</a>')
    elif c.get("destination") == "whatsapp":
        out.append("<span>יעד וואטסאפ</span>")
    out.append(f'<a href="{esc(rel)}/{esc(c.get("copy", "copy.md"))}">קופי</a>')
    if c.get("organic"):
        out.append(f'<a href="{esc(rel)}/{esc(c["organic"])}">פוסטים</a>')
    if c.get("organic_guide") and not compact:
        out.append(f'<a href="{esc(rel)}/{esc(c["organic_guide"])}">מדריך פרסום</a>')
    video = next((x.get("video") for x in c.get("final_creatives", []) if x.get("video")), None)
    if video:
        out.append(f'<a href="{esc(rel)}/{esc(video)}">ריל</a>')
    else:
        out.append(f'<a href="{esc(rel)}/creatives/">קריאייטיב</a>')
    return "".join(out)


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
        hid = f"now-{i}"
        shot = f'<div class="now-shot"><img src="{esc(img)}" alt="{esc(alt)}"></div>' if img else ""
        now_html += f"""
<section class="wrap now" aria-labelledby="{hid}">{shot}
<div class="now-body">
<span class="status on">{esc(c.get('status_label'))}</span>
<h2 id="{hid}">{esc(c.get('name'))}</h2>
<p class="meta">{esc(c.get('destination_label'))}{(', ' + esc(span)) if span else ''}. {esc(c.get('budget'))}.</p>
{posts_html}
<p class="next"><strong>הצעד הבא:</strong> {esc(c.get('next_step'))}</p>
<p class="links">{campaign_links(c, hub_dir)}</p>
</div></section>"""
    if not active:
        now_html = '<section class="wrap now"><div class="now-body"><h2>אין קמפיין פעיל כרגע</h2></div></section>'

    rows = ""
    for c in off:
        img = make_thumb(c["thumb_src"], hub_dir, f"{c['slug']}-row", 240)
        focus = f' style="object-position:{esc(c["thumb_focus"])}"' if c.get("thumb_focus") else ""
        pic = f'<img src="{esc(img)}" alt=""{focus}>' if img else "<span></span>"
        rows += (f'<li>{pic}'
                 f'<div><h3>{esc(c.get("name"))}</h3><p>{esc(c.get("results"))}</p>'
                 f'<p class="links">{campaign_links(c, hub_dir, compact=True)}</p></div></li>')
    # שבועות אורגניים כלליים (של מאיה, לא שייכים לקמפיין) - מה שעוד לא עבר
    week_rows = ""
    today = dt.date.today()
    for i, p in enumerate(x for x in data["organic"] if x["slug"] is None and (x["date"] or today) >= today):
        img = make_thumb(p["image"], hub_dir, f"organic-{p['date']}-{i}", 240) if p.get("image") else None
        pic = f'<img src="{esc(img)}" alt="">' if img else "<span></span>"
        rel = os.path.relpath(p["dir"], hub_dir)
        week_rows += (f'<li>{pic}<div><h3>{esc(p["weekday"])} {esc(p["dm"])}, {esc(p["time"])}</h3>'
                      f'<p>{esc(p["title"])}</p>{state_html(p)}<p class="links"><a href="{esc(rel)}/publish-guide.md">מדריך פרסום</a>'
                      f'<a href="{esc(rel)}/posts.md">פוסטים</a></p></div></li>')
    desk = data["desk"]
    desk_items = "".join(
        f'<a href="{esc(os.path.relpath(pl["path"], hub_dir))}">תוכנית {esc(pl["month"])} - '
        f'{"אושרה" if pl["approved"] else "ממתינה לאישור שלך"}</a>' for pl in desk["plans"])
    refs_txt = f" · {desk['refs']} רפרנסים" if desk["refs"] else ""
    if desk["inbox"] or desk["inbox_dir"].exists():
        desk_items += (f'<a href="{esc(os.path.relpath(desk["inbox_dir"], hub_dir))}">תיבת חומרים - '
                       f'{desk["inbox"]} {"חומר מחכה" if desk["inbox"] == 1 else "חומרים מחכים"}{refs_txt}</a>')
    desk_html = f'<p class="links">{desk_items}</p>' if desk_items else ""
    week_html = (f'<section class="wrap block" aria-labelledby="org-title"><h2 id="org-title">פוסטים אורגניים</h2>'
                 f'<p>מאיה מציעה תוכנית חודשית, מתן מאשר נושאים ומוצרים ושולח חומרים מהסדנה. '
                 f'המכונה מתזמנת אחרי "כן" של מתן; המדריך נשאר כגיבוי.</p>{desk_html}'
                 f'<ul class="rows">{week_rows}</ul></section>') if (week_rows or desk_items) else ""

    off_html = (f'<section class="off" aria-labelledby="off-title"><div class="wrap">'
                f'<h2 id="off-title">כבויים - מוכנים להדלקה</h2>'
                f'<p>ההדלקה ידנית ב-Ads Manager. הפרטים והצעד הבא - בקובץ campaign.json של כל קמפיין.</p>'
                f'<ul class="rows">{rows}</ul></div></section>') if off else ""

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

    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow">
<title>מכונת הקמפיינים - מדפסה</title>
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700;900&display=swap" rel="stylesheet">
<style>{CSS}</style>
</head>
<body>
<a class="skip-link" href="#main">דלג לתוכן הראשי</a>
<header class="wrap top"><h1>מכונת הקמפיינים - מדפסה</h1><p>עודכן: {u.day}/{u.month}/{u.year} {u:%H:%M}</p></header>
<main id="main">
{now_html}
{week_html}
{off_html}
<div class="wrap cols">
<section class="block" aria-labelledby="rep-title"><h2 id="rep-title">דוחות</h2>
<p>דוח חדש: לבקש מקלוד "תכין דוח".</p><ul class="list">{rep}</ul></section>
<section class="block" aria-labelledby="cost-title"><h2 id="cost-title">הוצאות ותקרות</h2>
<p>מחושב מקבצי העלות של כל קריאייטיב.</p><ul class="list">{cost}</ul>{credits}</section>
<section class="block" aria-labelledby="team-title"><h2 id="team-title">הצוות</h2>
<p>מבקשים בעברית - קלוד מנתב לסוכן הנכון.</p><ul class="team">{team}</ul>
<p class="asks">"קמפיין חדש ל...", "תכין דוח", "תעדכן את דף הבית". בדיקת חיבורים: <code dir="ltr">npm run doctor</code></p></section>
</div>
<div class="wrap"><details><summary>ארכיון ({len(data['archive'])})</summary><ul>{archive}</ul></details></div>
</main>
<footer class="wrap">דף פנימי - לא לפרסום. נבנה ע"י build_hub.py מתוך campaign.json בכל קמפיין.</footer>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser(description="בונה את דף הבית של מכונת הקמפיינים")
    ap.add_argument("--client", help="שם תיקיית הלקוח (ברירת מחדל: הלקוח היחיד)")
    a = ap.parse_args()
    clients = [p.name for p in CLIENTS.iterdir() if p.is_dir() and not p.name.startswith("_")]
    client = a.client or (clients[0] if len(clients) == 1 else None)
    if not client:
        sys.exit(f"יש כמה לקוחות ({', '.join(clients)}) - ציינו --client")
    data = collect(client)
    hub_dir = CLIENTS / client / "hub"
    hub_dir.mkdir(parents=True, exist_ok=True)
    out = hub_dir / "index.html"
    out.write_text(render(data, hub_dir), encoding="utf-8")
    print(f"✅ {out.relative_to(ROOT)} · {len(data['campaigns'])} קמפיינים · {len(data['organic'])} פוסטים · "
          f"{len(data['reports'])} דוחות · עלות AI ${sum(data['costs'].values()):.2f}")


if __name__ == "__main__":
    main()
