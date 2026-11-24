# חדר הצוות - clients/<לקוח>/hub/team.html. נבנה מ-build_hub.py, לצד דף הבית. מקומי בלבד, לעולם לא ב-public/.
# שלוש תצוגות בטאבים על אותם נתונים (team.py): המשרד, הלוח, קו הייצור. מתן בחר בכולן ב-02/11/2026.
# כלל: כל מה שמוצג נגזר מנתון אמיתי. מסלול בין סוכנים מצויר רק כשיש תוצרים שלהם לאותה חבילה באותו יום.
# הטאב האחרון נזכר בדפדפן (localStorage, אם זמין), ואפשר לפתוח ישר: team.html#board.
# שכבה חיה (04/11/2026, live/): כשהדף מוגש משרת ה-hub, LIVE_JS שואל את /api/live כל 3 שניות ומעדכן במקום את
# הסטטוס, "עכשיו: ..." והפיד, ושולח משימות לביצוע ל-/api/commands (ה-runner במק). בלי השרת - הדף נשאר סטטי כמו קודם.

import datetime as dt
import sys
import html
import json
import os
from pathlib import Path

import control_page
import hub_theme
import team
import team_art

esc = lambda s: html.escape(str(s or ""), quote=True)
NB = " "
IMG = (".jpg", ".jpeg", ".png", ".webp")
LINE = ["social", "linkedin", "copywriter", "creative", "video", "landing-builder", "campaigner", "analyst"]
ACTIVE = ("running", "organic", "paused", "draft")


def chip(state, label=None, small=False):
    return (f'<span class="st st-{state}{" sm" if small else ""}"><svg aria-hidden="true"><use href="#i-{state}"/></svg>'
            f'{esc(label or team.STATE_LABELS[state])}</span>')


def avatar(aid, size, cls="av"):
    return f'<svg class="{cls}" width="{size}" height="{size}" aria-hidden="true"><use href="#av-{aid}"/></svg>'


# =====================================================================
# המשרד
# =====================================================================
# תשע עמדות בחמישה טורים: שורה אחורית = תוכן והפקה (אורי, לינקדאין, נוסף 08/11/2026 ליד מאיה),
# שורה קדמית = הנהלה, השקה ומדידה (העמדה החמישית שם פנויה - עציץ). סוכן חדש בלי עמדה מופיע ברשימה שמתחת.
SLOTS = {"social": (0, 0), "linkedin": (1, 0), "copywriter": (2, 0), "creative": (3, 0), "video": (4, 0),
         "manager": (0, 1), "landing-builder": (1, 1), "campaigner": (2, 1), "analyst": (3, 1)}
COLS = 5
ZONES = [((0, 2), 0, "#E6F9FB"), ((3, 4), 0, "#FFF3EB"), ((0, 0), 1, "#EEF1F3"), ((1, 2), 1, "#E6F9FB"), ((3, 3), 1, "#FFF3EB")]
# OY/VH הוגדלו ב-20 כדי לפנות מקום לתפקיד מתחת לשם (03/11); OX/VW/VH גדלו ב-200/200/100 לטור החמישי (08/11).
# VW/VH מופיעים גם ב-CSS (.o-fit/.o-office/.floor) וב-JS (fitOffice) - לשנות יחד.
S, OX, OY, VW, VH = 200, 912, 162, 1320, 810


def P(a, b, lift=30):
    return OX - S * a + S * b, OY + S / 2 * a + S / 2 * b + lift


def poly(pts):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def find_trail(d):
    """החבילה האחרונה שעברה בין כמה סוכנים באותו יום (לפי הקבצים) - או None."""
    best = None
    for s in d["signals"]:
        if s["agent"] not in LINE or ("שבוע" not in s["what"] and "תוכנית" not in s["what"]):
            continue
        key = s["what"].split(" ל", 1)[-1] if " ל" in s["what"] else s["what"]
        day = s["at"].astimezone(team.TZ).date()
        hits = {}
        for x in d["signals"]:
            if x["agent"] in SLOTS and key in x["what"] and x["at"].astimezone(team.TZ).date() == day:
                if x["agent"] not in hits or x["at"] > hits[x["agent"]]["at"]:
                    hits[x["agent"]] = x
        if len(hits) >= 2 and (best is None or day > best["day"]):
            chain = sorted(hits.values(), key=lambda x: LINE.index(x["agent"]) if x["agent"] in LINE else 99)
            best = {"key": key, "day": day, "chain": chain}
    if best and (team.now().date() - best["day"]).days > 2:
        return None
    return best


def office_svg(d, selected, trail):
    ag = {a["id"]: a for a in d["agents"]}
    m, r = .5, .42
    last = COLS - 1
    svg = [f'<polygon points="{poly([P(-m, -m), P(-m, 1 + m), P(last + m, 1 + m), P(last + m, -m)])}" fill="#F5F7F8" stroke="#DDE3E6" stroke-width="1.5"/>']
    for k in range(1, COLS):
        (x1, y1), (x2, y2) = P(k - .5, -m), P(k - .5, 1 + m)
        svg.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#E7ECEE"/>')
    (x1, y1), (x2, y2) = P(-m, .5), P(last + m, .5)
    svg.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#E7ECEE"/>')
    for (a0, a1), b, fill in ZONES:
        svg.append(f'<polygon points="{poly([P(a0 - r, b - r), P(a0 - r, b + r), P(a1 + r, b + r), P(a1 + r, b - r)])}" fill="{fill}"/>')
    q = .3
    for aid, (a, b) in SLOTS.items():
        hide = "" if aid == selected else ' style="display:none"'
        svg.append(f'<polygon class="rug" data-for="{aid}"{hide} points="{poly([P(a - q, b - q), P(a - q, b + q), P(a + q, b + q), P(a + q, b - q)])}" '
                   f'fill="#EA591B" fill-opacity=".10" stroke="#EA591B" stroke-width="2"/>')
    for (a, b) in ((-.35, 1.35), (last + .35, -.35), (last, 1)):
        x, y = P(a, b)
        svg.append(f'<g transform="translate({x:.0f},{y:.0f})"><path d="M-12 -2h24l-4 18h-16z" fill="#C2C9CE"/>'
                   f'<circle cx="-8" cy="-14" r="11" fill="#066573"/><circle cx="7" cy="-18" r="12" fill="#007D8C"/>'
                   f'<circle cx="0" cy="-30" r="10" fill="#0098A8"/></g>')
    if trail:
        pts = [P(*SLOTS[x["agent"]], 58) for x in trail["chain"]]
        svg.append(f'<polyline points="{poly(pts)}" fill="none" stroke="#13ABBD" stroke-width="3" stroke-linecap="round" stroke-dasharray="2 9"/>')
        svg += [f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="#fff" stroke="#13ABBD" stroke-width="2.5"/>' for x, y in pts]
    for aid, (a, b) in sorted(SLOTS.items(), key=lambda kv: (kv[1][0] + kv[1][1], kv[1][1])):
        if aid not in ag:
            continue
        x, y = P(a, b, 0)
        dim = ' opacity=".55"' if ag[aid]["state"] == "unknown" else ""
        svg.append(f'<g transform="translate({x:.1f},{y:.1f})">'
                   f'<ellipse cx="0" cy="52" rx="62" ry="20" fill="#000" opacity=".06"/>'
                   f'<use href="#av-{aid}" x="-36" y="-92" width="72" height="72"/>'
                   f'<polygon points="-58,-11 0,18 0,44 -58,15" fill="#DDE3E6"/>'
                   f'<polygon points="0,18 58,-11 58,15 0,44" fill="#C9D1D5"/>'
                   f'<polygon points="0,-40 58,-11 0,18 -58,-11" fill="#fff" stroke="#DDE3E6"/>'
                   f'<polygon points="-24,-4 8,12 8,-10 -24,-26" fill="#3B4146"/>'
                   f'<polygon points="-24,-4 8,12 14,9 -18,-7" fill="#687077"/>'
                   f'<circle cx="-8" cy="-7" r="2.2" fill="#13ABBD"{dim}/>'
                   f'<rect x="22" y="-14" width="14" height="10" rx="2" fill="#EAF0F2" transform="skewY(-26)"/></g>')
    return (f'<svg class="floor" viewBox="0 0 {VW} {VH}" role="img" aria-label="המשרד: כל סוכן ליד השולחן שלו, עם המצב מעל הראש">'
            f'{"".join(svg)}</svg>')


DARK = [  # מה שה-SVG מצייר בבהיר -> בכהה (הכרעת מתן 06/11/2026: הסגנון הקיים, רק כהה)
    ('fill="#F5F7F8" stroke="#DDE3E6" stroke-width="1.5"', 'fill="url(#floor)" stroke="#1E3238" stroke-width="1.5"'),
    ('stroke="#E7ECEE"', 'stroke="rgba(46,196,201,.12)"'),
    ('fill="#E6F9FB"', 'fill="rgba(46,196,201,.07)"'), ('fill="#FFF3EB"', 'fill="rgba(255,159,28,.07)"'), ('fill="#EEF1F3"', 'fill="rgba(255,255,255,.035)"'),
    ('fill="#EA591B" fill-opacity=".10" stroke="#EA591B" stroke-width="2"', 'fill="#FF9F1C" fill-opacity=".10" stroke="#FF9F1C" stroke-width="2" filter="url(#glow-o)"'),
    ('fill="#C2C9CE"', 'fill="#1F2A30"'),
    ('fill="#000" opacity=".06"', 'fill="#000" opacity=".45" filter="url(#soft)"'),
    ('fill="#DDE3E6"/>', 'fill="#121B20"/>'), ('fill="#C9D1D5"/>', 'fill="#0C1317"/>'),
    ('fill="#fff" stroke="#DDE3E6"/>', 'fill="url(#desk)" stroke="#34464E" stroke-width=".8"/><polyline points="-58,-11 0,18 58,-11" fill="none" stroke="#FF9F1C" stroke-width="2.4" stroke-linecap="round" filter="url(#glow-o)"/>'),
    ('fill="#3B4146"/>', 'fill="#0F171B"/>'), ('fill="#687077"/>', 'fill="#243137"/>'),
    ('r="2.2" fill="#13ABBD"', 'r="2.6" fill="#2EC4C9" filter="url(#glow-t)"'),
    ('fill="#EAF0F2" transform', 'fill="#2A3940" transform'),
    ('stroke="#13ABBD" stroke-width="3" stroke-linecap="round" stroke-dasharray="2 9"', 'stroke="#2EC4C9" stroke-width="3" stroke-linecap="round" stroke-dasharray="2 9" filter="url(#glow-t)"'),
    ('fill="#fff" stroke="#13ABBD" stroke-width="2.5"', 'fill="#0B1418" stroke="#2EC4C9" stroke-width="2.5"'),
    ('fill="#066573"', 'fill="#1E7B72"'), ('fill="#007D8C"', 'fill="#27A08D"'), ('fill="#0098A8"', 'fill="#35C4A6"'),
    ('x="-36" y="-92" width="72" height="72"', 'x="-41" y="-108" width="82" height="82"'),   # הדמות גדולה וגבוהה יותר
]
DEFS = """<defs>
<filter id="glow-t" x="-80%" y="-80%" width="260%" height="260%"><feGaussianBlur stdDeviation="3" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<filter id="glow-o" x="-40%" y="-80%" width="180%" height="260%"><feGaussianBlur stdDeviation="3.5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
<filter id="soft" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="8"/></filter>
<linearGradient id="floor" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#17282E"/><stop offset="1" stop-color="#0C171B"/></linearGradient>
<linearGradient id="desk" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2C3D45"/><stop offset="1" stop-color="#18232A"/></linearGradient>
</defs>"""


def dark_office(d, selected, trail):
    svg = office_svg(d, selected, trail)
    for a, b in DARK:
        svg = svg.replace(a, b)
    return svg.replace('עם המצב מעל הראש">', 'עם המצב ליד הראש">' + DEFS, 1)


def office_tags(d, selected):
    """המצב ליד הראש (מימין, בגובה העיניים); השם והתפקיד מתחת לשולחן - כדי שהדמות תהיה גלויה
    ושתגית של סוכן לא תסתיר את השם של מי שמאחוריו באלכסון (הכרעת מתן 06/11/2026)."""
    out = ""
    for a in d["agents"]:
        if a["id"] not in SLOTS:
            continue
        x, y = P(*SLOTS[a["id"]], 0)
        sel = a["id"] == selected
        out += (f'<button type="button" class="tag{" sel" if sel else ""}" data-agent="{a["id"]}" aria-pressed="{str(sel).lower()}" '
                f'aria-label="{esc(a["name"])}, {esc(a["title"])}: {esc(a["state_label"])}" '
                f'style="left:{(x + 42) / VW * 100:.2f}%;top:{(y - 92) / VH * 100:.2f}%">{chip(a["state"], small=True)}</button>'
                f'<button type="button" class="tag nm{" sel" if sel else ""}" data-agent="{a["id"]}" tabindex="-1" aria-hidden="true" '
                f'style="left:{x / VW * 100:.2f}%;top:{(y + 46) / VH * 100:.2f}%"><b>{esc(a["name"])}</b><small>{esc(a["role"])}</small></button>')
    return out


def panel(a, selected):
    waits = "".join(f'<li><b>{esc(w["what"])}</b><span>{esc(w["how"])}</span></li>' for w in a["waiting"])
    waits = f'<h3>מחכה לך</h3><ul class="waits">{waits}</ul>' if waits else ""
    note = f'<p class="note">{esc(a["state_note"])}</p>' if a["state_note"] and not a["waiting"] else ""
    camp = f'<p class="camp">עובד על: <b>{esc(a["campaign_name"])}</b></p>' if a.get("campaign_name") else ""
    rec = ""
    for r in a["recent"]:
        cnt = f' ({r["count"]})' if r.get("count", 1) > 1 else ""
        rec += (f'<li><span>{esc(r["what"])}{cnt}</span>'
                f'<time datetime="{r["at"].isoformat()}">{esc(team.ago(r["at"]))}</time></li>')
    rec = f'<h3>פעילות אחרונה</h3><ul class="rec">{rec}</ul>' if rec else '<p class="note">עוד אין תוצרים מהסוכן הזה.</p>'
    hide = "" if a["id"] == selected else " hidden"
    return (f'<section class="o-panel" data-agent="{a["id"]}" aria-labelledby="pn-{a["id"]}"{hide}>'
            f'<div class="who">{avatar(a["id"], 76, "big")}<div><h2 id="pn-{a["id"]}">{esc(a["name"])}</h2>'
            f'<p>{esc(a["role"])}</p>{chip(a["state"])}<p class="now" data-now hidden></p></div></div>'
            f'<button type="button" class="btn p-asks" data-open-asks="{a["id"]}" data-agent-asks="{a["id"]}"{"" if a["waiting"] else " hidden"}>'
            f'<svg aria-hidden="true"><use href="#i-waiting"/></svg><span>{need_label(len(a["waiting"]), a["name"])}</span></button>'
            f'<button type="button" class="btn ghost p-chat" data-chat="{a["id"]}" data-live-only hidden>'
            f'<svg aria-hidden="true"><use href="#i-send"/></svg>שיחה עם {esc(a["name"])}</button>'
            f'{note}{camp}{waits}{rec}'
            f'<p class="desc">{esc(a["desc"])}</p></section>')


def view_office(d):
    waiting_first = next((a["id"] for a in d["agents"] if a["state"] == "waiting"), None)
    selected = waiting_first or (d["agents"][0]["id"] if d["agents"] else "")
    trail = find_trail(d)
    legend = ""
    if trail:
        ag = {a["id"]: a["name"] for a in d["agents"]}
        steps = " ל".join(f'{ag[x["agent"]]} ({x["what"].split(" ל")[0]})' for x in trail["chain"])
        when = "היום" if trail["day"] == team.now().date() else "אתמול" if (team.now().date() - trail["day"]).days == 1 else f"ב-{trail['day'].day}/{trail['day'].month}"
        legend = f'<p class="o-legend"><i></i>המסלול המנוקד: {esc(trail["key"])} עבר {when} מ{esc(steps)}.</p>'
    roster = "".join(f'<li><button type="button" data-agent="{a["id"]}">{avatar(a["id"], 40)}<b>{esc(a["name"])}'
                     f'<span>{esc(a["role"])}</span></b>{chip(a["state"], small=True)}</button></li>' for a in d["agents"])
    panels = "".join(panel(a, selected) for a in d["agents"])
    return (f'<div class="o-grid"><div class="panel o-stage"><div class="o-fit" id="o-fit"><div class="o-office">'
            f'{dark_office(d, selected, trail)}{office_tags(d, selected)}</div></div>{legend}'
            f'<p class="o-help">לוחצים על דמות כדי לראות מה היא עשתה ומה מחכה לך.</p>'
            f'<ul class="o-roster" aria-label="הצוות">{roster}</ul></div>'
            f'<aside class="panel o-side" aria-label="הסוכן שנבחר">{panels}</aside></div>')


# =====================================================================
# הלוח
# =====================================================================
def days_strip(d, aid, n=14):
    days = {}
    for s in d["signals"]:
        if s["agent"] == aid:
            k = s["at"].astimezone(team.TZ).date()
            days[k] = days.get(k, 0) + s.get("count", 1)
    today = team.now().date()
    cells = ""
    for i in range(n - 1, -1, -1):
        day = today - dt.timedelta(days=i)
        v = days.get(day, 0)
        lvl = 0 if not v else (1 if v < 3 else (2 if v < 8 else 3))
        cells += f'<i class="l{lvl}" title="{day.day}/{day.month}: {v} תוצרים"></i>'
    active = sum(1 for i in range(n) if days.get(today - dt.timedelta(days=i)))
    return f'<span class="strip" role="img" aria-label="תוצרים ב-{active} מתוך {n} הימים האחרונים">{cells}</span>'


def view_board(d, hub_dir, thumb):
    w = len(d["waiting"])
    t = today_count(d)
    say = (("דבר אחד מחכה לך." if w == 1 else f"{w}{NB}דברים מחכים לך.") if w else "שום דבר לא מחכה לך.")
    say += " " + ("אף אחד מהצוות לא עבד היום." if not t else ("אחד מהצוות עבד היום." if t == 1 else f"{t}{NB}מהצוות עבדו היום."))
    names = {a["id"]: a["name"] for a in d["agents"]}
    roles = {a["id"]: a["role"] for a in d["agents"]}
    need = "".join(f'<li>{avatar(x["agent"], 40)}<div><b>{esc(x["what"])}</b><span>{esc(names.get(x["agent"], ""))} ({esc(roles.get(x["agent"], ""))}): {esc(x["how"])}</span>'
                   f'<button type="button" class="linkbtn" data-open-asks="{x["agent"]}">לענות</button></div></li>'
                   for x in d["waiting"])
    need = (f'<section class="b-need" aria-labelledby="b-nd"><h2 id="b-nd">מחכה לך</h2><ul>{need}</ul></section>' if need else "")
    rows = ""
    for a in d["agents"]:
        last = a["last"]
        img = ""
        if last and last.get("path") and str(last["path"]).lower().endswith(IMG):
            src = thumb(last["path"], hub_dir, f"team-{a['id']}", 120)
            img = f'<img src="{esc(src)}" alt="" width="40" height="50" loading="lazy">' if src else ""
        last_html = (f'{img}<span>{esc(last["what"])}</span><time datetime="{last["at"].isoformat()}">{esc(team.ago(last["at"]))}</time>'
                     if last else '<span class="muted">עוד אין תוצרים</span>')
        rows += (f'<tr class="{a["state"]}" data-agent="{a["id"]}"><td><div class="person">{avatar(a["id"], 52)}<div><b>{esc(a["name"])}</b>'
                 f'<span>{esc(a["role"])}</span><span class="now" data-now hidden></span></div></div></td><td>{chip(a["state"])}</td>'
                 f'<td class="lastc"><div class="last">{last_html}</div></td><td class="stripc">{days_strip(d, a["id"])}</td></tr>')
    return (f'<div class="wrap b-body panel-wrap"><p class="b-say">{esc(say)}</p>{need}'
            f'<section class="b-roster" aria-labelledby="b-rs"><h2 id="b-rs">הצוות</h2>'
            f'<table><thead><tr><th scope="col">מי</th><th scope="col">מצב</th><th scope="col">תוצר אחרון</th>'
            f'<th scope="col">14 ימים אחרונים</th></tr></thead><tbody>{rows}</tbody></table>'
            f'<p class="note">"בהפסקת קפה" = הסוכן עוד לא דיווח מצב ישיר. התוצר האחרון והימים נלקחים מהקבצים שהוא ייצר.</p></section></div>')


# =====================================================================
# קו הייצור
# =====================================================================
def work_items(d, client_dir):
    """קו הייצור - מכל הלקוחות (חדר הצוות משותף, מ-17/11/2026). פריט של לקוח שאינו מדפסה מקבל את שמו בכותרת."""
    sys.path.insert(0, str(team.ROOT / "live"))
    import clients
    items = []
    for c in clients.all_clients():
        part = _work_items(d, c.dir)
        if c.slug != clients.DEFAULT_SLUG:
            for it in part:
                it["title"] = f"{c.name} · {it['title']}"
        items += part
    return items


def _work_items(d, client_dir):
    items, today = [], team.now().date()
    for folder in sorted((client_dir / "organic").glob("2*")):
        try:
            start = dt.date.fromisoformat(folder.name)
        except ValueError:
            continue
        if start + dt.timedelta(days=6) < today:
            continue
        lbl = team.week_label(folder.name)
        wait = next((w for w in d["waiting"] if lbl in w["what"]), None)
        sched = (folder / "schedule.json").exists()
        mgr = max((s for s in d["signals"] if s["agent"] == "manager" and lbl in s["what"]), key=lambda s: s["at"], default=None)
        end = ("waiting", "לבחור גרסאות") if wait else (("done", "מתוזמן") if sched else ("idle", "עוד לא מוכן"))
        items.append({"title": f"פוסטים ל{lbl}", "key": lbl, "end": end, "mgr": mgr})
    for f in sorted((client_dir / "organic").glob("plan-*.md")):
        lbl = team.plan_label(f)
        if any(lbl in w["what"] for w in d["waiting"]):
            items.append({"title": lbl, "key": lbl, "end": ("waiting", "לאשר את התוכנית"), "mgr": None, "only": ["social"]})
    for f in sorted((client_dir / "campaigns").glob("*/campaign.json")):
        c = team.read_json(f) or {}
        if c.get("status") in ACTIVE:
            items.append({"title": c.get("name"), "key": c.get("name"), "end": ("done", c.get("status_label") or ""),
                          "mgr": None, "camp": f.parent.name})
    return items


def line_cell(d, item, aid, who):
    na = f'<td class="na" data-who="{esc(who)}"><span aria-label="לא רלוונטי">-</span></td>'
    if item.get("only") and aid not in item["only"]:
        return na
    hits = [s for s in d["signals"] if s["agent"] == aid and (item["key"] in s["what"] or (item.get("camp") and s.get("campaign") == item["camp"]))]
    if not hits:
        return na
    s = max(hits, key=lambda s: s["at"])
    cnt = f' ({s["count"]})' if s.get("count", 1) > 1 else ""
    what = s["what"].split(" ל")[0] if " ל" in s["what"] else s["what"]
    return (f'<td class="ok" data-who="{esc(who)}"><svg aria-hidden="true"><use href="#i-done"/></svg><span>{esc(what)}{cnt}</span>'
            f'<time datetime="{s["at"].isoformat()}">{esc(team.ago(s["at"]))}</time></td>')


def view_line(d, client_dir):
    ag = {a["id"]: a for a in d["agents"]}
    line = [a for a in LINE if a in ag]
    mgr = ag.get("manager")
    boss = ""
    if mgr:
        ml = mgr["last"]
        last = f'{esc(ml["what"])}, {esc(team.ago(ml["at"]))}' if ml else "עוד אין תוצרים"
        boss = (f'<div class="l-boss" data-agent="manager">{avatar("manager", 56)}<div><b>{esc(mgr["name"])} מנתב</b><span>{last}</span>'
                f'{chip(mgr["state"], small=True)}</div></div>')
    heads = '<th class="item" scope="col">מה בעבודה</th>' + "".join(
        f'<th scope="col"><div class="station" data-agent="{a}">{avatar(a, 44)}<b>{esc(ag[a]["name"])}</b><small>{esc(ag[a]["role"])}</small>'
        f'{chip(ag[a]["state"], small=True)}</div></th>' for a in line) + \
        ('<th scope="col" class="you"><div class="station"><span class="inbox"><svg aria-hidden="true"><use href="#i-inbox"/></svg></span>'
         '<b>אצלך</b><small>מתן</small></div></th>')
    rows = ""
    items = work_items(d, client_dir)
    for it in items:
        cells = "".join(line_cell(d, it, a, ag[a]["name"]) for a in line)
        st, lbl = it["end"]
        mnote = (f'<small>{esc(mgr["name"] if mgr else "")}: {esc(it["mgr"]["what"].split(" ל")[0])} {esc(team.ago(it["mgr"]["at"]))}</small>'
                 if it.get("mgr") else "")
        rows += (f'<tr><th scope="row">{esc(it["title"])}{mnote}</th>{cells}'
                 f'<td class="end{" calm" if st != "waiting" else ""}" data-who="אצלך">{chip(st, lbl, small=True)}</td></tr>')
    if not items:
        rows = f'<tr><td colspan="{len(line) + 2}" class="empty">אין כרגע שום דבר בעבודה.</td></tr>'
    order = ", ".join(ag[a]["name"] for a in line)
    return (f'<div class="wrap l-body"><div class="l-head"><p>כל מה שבעבודה עובר מימין לשמאל, בסדר העבודה: {esc(order)}. '
            f'בסוף - אתה.</p>{boss}</div>'
            f'<div class="l-line"><table><thead><tr>{heads}</tr></thead><tbody>{rows}</tbody></table></div>'
            f'<p class="note">וי = יש תוצר מהסוכן הזה, עם הזמן מה-git או מהקובץ. מקף = הסוכן לא נגע בזה.</p></div>')


# =====================================================================
# משותף: פיד ותיבת כתיבה
# =====================================================================
def today_count(d):
    today = team.now().date()
    return len({e["agent"] for e in d["feed"] if e.get("agent") and e["at"].astimezone(team.TZ).date() == today})


def feed_html(d, n=10):
    names = {a["id"]: a["name"] for a in d["agents"]}
    roles = {a["id"]: a["role"] for a in d["agents"]}
    lis = ""
    for e in d["feed"][:n]:
        aid = e.get("agent")
        who = names.get(aid) if aid else ("אתה" if e.get("from") == "matan" else "המערכת")
        cnt = f' ({e["count"]})' if e.get("count", 1) > 1 else ""
        role = f' <small class="role">{esc(roles[aid])}</small>' if aid in roles else ""
        av = avatar(aid, 28) if aid in names else f'<span class="sys{" me" if e.get("from") == "matan" else ""}"><svg aria-hidden="true"><use href="#i-{"inbox" if e.get("from") == "matan" else "alert"}"/></svg></span>'
        lis += (f'<li class="ev{" alert" if e.get("alert") else ""}">{av}<div><p><b>{esc(who)}</b>{role} {esc(e["what"])}{cnt}</p>'
                f'<time datetime="{e["at"].isoformat()}">{esc(team.ago(e["at"]))}</time></div></li>')
    return f'<ol class="feed">{lis or "<li class=ev><p>עוד אין פעילות.</p></li>"}</ol>'


def need_label(n, name):
    return f"{name} מחכה לתשובה שלך" if n == 1 else f"{n}{NB}דברים מחכים לתשובה שלך"


def drawer(d):
    """החלון הצף "מחכה לך": בקשות עם כפתורים (מהשכבה החיה) + מה שמחכה מהקבצים, עם "לענות ל..." שפותח את הכתיבה לסוכן."""
    names = {a["id"]: a["name"] for a in d["agents"]}
    static = "".join(
        f'<li data-for-agent="{esc(x["agent"])}">{avatar(x["agent"], 40)}<div><b>{esc(x["what"])}</b>'
        f'<span>{esc(names.get(x["agent"], ""))}: {esc(x["how"])}</span>'
        f'<button type="button" class="btn ghost" data-reply-agent="{esc(x["agent"])}"><svg aria-hidden="true"><use href="#i-send"/></svg>'
        f'לענות ל{esc(names.get(x["agent"], "סוכן"))}</button></div></li>' for x in d["waiting"])
    static = f'<section class="d-sec" id="d-static"{"" if static else " hidden"}><h3>מהקבצים</h3><ul class="d-list">{static}</ul></section>'
    return f"""<button type="button" class="need-fab" id="need-fab" data-open-asks=""{"" if d["waiting"] else " hidden"}>
<svg aria-hidden="true"><use href="#i-waiting"/></svg><span id="need-fab-n">{len(d["waiting"])}</span> מחכים לך</button>
<div class="d-scrim" id="d-scrim" hidden></div>
<aside class="drawer" id="asks-drawer" role="dialog" aria-modal="true" aria-labelledby="dr-t" hidden>
<div class="d-head"><h2 id="dr-t">מחכה לך</h2><p class="d-filter" id="d-filter" hidden>רק מ<b id="d-fname"></b> · <button type="button" class="linkbtn" id="d-all">להציג הכל</button></p>
<button type="button" class="d-close" id="d-close" aria-label="סגירה"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg></button></div>
<div class="d-body">
<section class="d-sec" id="live-asks-wrap" hidden><h3>לענות כאן</h3><div class="asks-grid" id="live-asks"></div><div class="asks-done" id="live-asks-done"></div></section>
{static}
<p class="d-empty" id="d-empty" hidden>אין כרגע שום דבר שמחכה לך.</p>
</div></aside>
<div class="d-scrim" id="f-scrim" hidden></div>
<aside class="drawer fd" id="feed-drawer" role="dialog" aria-modal="true" aria-labelledby="fd-t" hidden>
<div class="d-head"><h2 id="fd-t">מה קרה לאחרונה</h2>
<button type="button" class="d-close" id="f-close" aria-label="סגירה"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg></button></div>
<div class="d-body"><div id="live-feed-wrap" hidden><h3>בזמן אמת</h3><ol class="feed" id="live-feed"></ol><h3>מהקבצים</h3></div>{feed_html(d)}</div></aside>
<div class="d-scrim" id="c-scrim" hidden></div>
<section class="chat" id="chat" role="dialog" aria-modal="true" aria-labelledby="c-name" hidden>
<header class="c-head"><svg class="av" width="42" height="42" aria-hidden="true"><use id="c-av" href=""/></svg>
<div><b id="c-name"></b><span id="c-role"></span></div>
<button type="button" class="d-close" id="c-close" aria-label="סגירת השיחה"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg></button></header>
<ol class="c-body" id="c-body" aria-live="polite"></ol>
<form class="c-foot" id="c-form"><label class="sr" for="c-text">הודעה</label>
<textarea id="c-text" rows="1" placeholder="כתיבת הודעה"></textarea>
<button type="submit" class="btn c-send" aria-label="שליחה"><svg aria-hidden="true"><use href="#i-send"/></svg></button></form>
<p class="c-hint" id="c-hint">ממשיך את אותה שיחה. בלי פעולות בתשלום או בפרסום - אלה רק בסשן במק.</p>
</section>"""


def client_options():
    """בורר הלקוח של המשימות (חדר הצוות משותף, מ-17/11/2026) - הלקוח נכנס לשורת המשימה, וה-runner מוסיף אותו לפרומפט."""
    sys.path.insert(0, str(team.ROOT / "live"))
    import clients
    return "".join(f'<option value="{esc(c.slug)}">{esc(c.name)}</option>' for c in clients.all_clients())


def post_box(d):
    """פנייה חדשה לאיתן - שורה כמו "מה חדש?" ברשתות (מתן ביקש 04/11). רק כשהשכבה החיה עובדת; בלעדיה - התיבה שלמטה.
    מעליה שורת הסוכנים (מתן, 04/11): אייקון לכל סוכן, מונה אדום למי שמחכה לתשובה, לחיצה פותחת את חלון השיחה איתו."""
    agents = "".join(
        f'<button type="button" class="ag" role="listitem" data-chat="{a["id"]}" aria-label="שיחה עם {esc(a["name"])}">{avatar(a["id"], 72)}'
        f'<span class="badge" data-need-agent="{a["id"]}" hidden></span><b>{esc(a["name"])}</b><small>{esc(a["role"])}</small></button>' for a in d["agents"])
    return f"""<section class="wrap post" id="post" aria-labelledby="post-t" data-live-only hidden>
<h2 class="sr" id="post-t">פנייה חדשה לאיתן</h2>
<div class="ag-row" role="list" aria-label="הצוות - לחיצה פותחת שיחה">{agents}</div>
<form class="post-row" id="post-form">{avatar("manager", 48)}
<label class="sr" for="post-text">מה צריך מאיתן</label>
<textarea id="post-text" rows="1" placeholder="מה צריך מאיתן היום?"></textarea>
<button type="submit" class="btn"><svg aria-hidden="true"><use href="#i-send"/></svg>שליחה</button></form>
<div class="post-foot"><label class="to cl-pick">לקוח <select id="client-pick">{client_options()}</select></label><p class="hint" id="post-st" role="status">איתן ינתב לצוות. כל פנייה כאן פותחת שיחה חדשה. בלי פעולות בתשלום או בפרסום - אלה רק בסשן במק.</p>
<button type="button" class="btn ghost" data-chat="manager"><svg aria-hidden="true"><use href="#i-chat"/></svg>להמשך השיחה עם איתן</button></div>
</section>"""


def composer(d):
    opts = '<option value="manager">איתן - הוא ינתב</option>' + "".join(
        f'<option value="{a["id"]}">{esc(a["name"])} - {esc(a["role"])}</option>' for a in d["agents"] if a["id"] != "manager")
    open_n = sum(1 for t in d["tasks"] if t.get("status") != "done")
    box = f'<p class="hint">בתיבה עכשיו: {open_n} {"משימה פתוחה" if open_n == 1 else "משימות פתוחות"}.</p>' if open_n else ""
    return f"""<form class="composer" id="composer">
<h2 id="cmp-t">כתיבה לצוות</h2>
<div class="kind" role="radiogroup" aria-labelledby="cmp-t">
<label><input type="radio" name="kind" value="task" checked> משימה</label>
<label><input type="radio" name="kind" value="question"> שאלה</label></div>
<label class="sr" for="task-text">מה צריך</label>
<textarea id="task-text" rows="3" placeholder="למשל: תכינו פוסט על הכובעים החדשים לשבוע הבא"></textarea>
<div class="actions"><label class="to">אל <select id="task-to">{opts}</select></label>
<button type="submit" class="btn"><svg aria-hidden="true"><use href="#i-send"/></svg>שליחה לאיתן</button>
<button type="button" class="btn ghost" id="task-copy"><svg aria-hidden="true"><use href="#i-copy"/></svg>העתקה</button></div>
<label class="resume" id="task-resume-wrap" hidden><input type="checkbox" id="task-resume"> המשך מהשיחה הקודמת עם הסוכן הזה</label>
<p class="hint" id="task-status" role="status">הקובץ יורד לתיקיית ההורדות, ואיתן אוסף אותו בתחילת הסשן הבא. משימה היא בקשה - כל הוצאה עדיין באישור שלך.</p>{box}
<div id="live-cmds-wrap" hidden><h3>משימות ששלחת</h3><ol class="cmds" id="live-cmds"></ol></div>
</form>"""




# =====================================================================
CSS = """
:root{--b600:#21A9AE;--b50:rgba(46,196,201,.12);--b100:rgba(46,196,201,.4);--b800:#7FE3E6;
--a50:rgba(255,159,28,.1);--surface:rgba(255,255,255,.05);--white:#111E23;--card:rgba(17,30,35,.85);--border-o:rgba(255,159,28,.45);--input:rgba(255,255,255,.2)}
/* הדף על השכבה המשותפת (hub_theme): --brand/--b700/--accent/--a700/--ink/--soft/--muted/--line/--edge/--glass. כאן רק מה שהדף הזה מוסיף */
button,select,textarea,input{font:inherit;color:inherit}[hidden]{display:none!important}
select{color-scheme:dark}
.sr{position:absolute;inline-size:1px;block-size:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.wrap{max-inline-size:1360px;margin-inline:auto;padding-inline:24px}
.st{display:inline-flex;align-items:center;gap:6px;font-size:14px;font-weight:500;line-height:1;padding:6px 10px 6px 12px;border-radius:999px;white-space:nowrap;border:1px solid transparent}
.st svg{inline-size:15px;block-size:15px;flex:none}.st.sm{font-size:13px;padding:4px 8px 4px 10px}
.st{background:rgba(11,20,24,.75)}
.st-working{color:#7FE3E6;border-color:rgba(46,196,201,.55);box-shadow:0 0 12px rgba(46,196,201,.3)}
.st-waiting{color:#FFC170;border-color:rgba(255,159,28,.6);box-shadow:0 0 12px rgba(255,159,28,.3)}
.st-done{color:#8FE7B7;border-color:rgba(95,211,154,.4)}
.st-failed{background:#FF6B5B;color:#0B1418;border-color:#FF6B5B}
.st-idle{color:#A3B0B5;border-color:rgba(255,255,255,.14)}
.st-unknown{color:#8B959C;border:1px dashed rgba(255,255,255,.3)}
.note{font-size:13px;color:var(--muted);margin-block-start:10px}
/* ---- כותרת וטאבים ---- */
.hq-top{display:flex;flex-wrap:wrap;align-items:center;gap:10px 28px;padding-block:24px 10px}
.hq-top h1{font-size:30px;font-weight:900;letter-spacing:-.01em}
.pulse{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:15px;color:var(--soft)}.pulse b{font-size:19px;color:var(--ink);margin-inline-end:4px}
.pulse .w b{color:var(--accent)}.hq-top .pulse{margin-inline-start:auto}
.tabs{display:flex;gap:4px;border-block-end:1px solid var(--line);margin-block-end:16px}
.tabs button{display:inline-flex;align-items:center;gap:8px;min-block-size:48px;padding:0 16px;border:0;background:none;cursor:pointer;
font-size:16px;font-weight:500;color:var(--soft);border-block-end:3px solid transparent;margin-block-end:-1px;transition:color .15s,border-color .15s}
.tabs button svg{inline-size:20px;block-size:20px}.tabs button:hover{color:var(--ink)}
.tabs button[aria-selected=true]{color:var(--ink);font-weight:800;border-color:var(--accent)}
/* ---- המשרד ---- */
.o-grid{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:16px;align-items:start;max-inline-size:1360px;margin-inline:auto}
.o-stage{padding:12px 12px 14px;overflow:hidden}
.o-fit{position:relative;overflow:hidden;inline-size:100%;block-size:calc(810px * var(--k,1))}
.o-office{position:absolute;top:0;left:var(--x,0);inline-size:1320px;block-size:810px;transform:scale(var(--k,1));transform-origin:0 0}
.floor{display:block;inline-size:1320px;block-size:810px}
.tag{position:absolute;transform:translate(0,-50%);background:none;border:0;cursor:pointer;padding:0;font:inherit;color:var(--ink)}
.tag.nm{transform:translate(-50%,0);display:flex;flex-direction:column;align-items:center;line-height:1.15;text-shadow:0 1px 10px #000,0 0 2px #000}
.tag.nm b{font-size:15px;font-weight:800}.tag.nm small{font-size:12.5px;color:var(--soft);font-weight:500}
.tag.nm.sel b{color:var(--accent)}
.tag .st{box-shadow:0 2px 10px rgba(0,0,0,.5)}
.tag.sel .st{border-color:var(--accent);color:#FFC170;box-shadow:0 0 16px rgba(255,159,28,.45)}
.tag:hover .st{border-color:rgba(46,196,201,.7)}
.feed .role{font-size:12px;color:var(--muted);font-weight:500}
.o-legend{margin:10px auto 0;font-size:14px;color:var(--soft);display:flex;gap:10px;align-items:center}
.o-legend i{inline-size:34px;border-block-start:3px dotted var(--brand);flex:none}
.o-help{margin:8px auto 0;font-size:13px;color:var(--muted)}
.o-roster{display:none;list-style:none;margin-block-start:10px}
.o-roster button{display:flex;gap:10px;align-items:center;inline-size:100%;padding-block:8px;border:0;border-block-end:1px solid var(--line);background:none;cursor:pointer;text-align:start}
.o-roster .av{border-radius:12px;background:rgba(255,255,255,.9);flex:none}.o-roster b{font-size:16px;font-weight:800;margin-inline-end:auto}
.o-roster b span{font-size:13px;color:var(--muted);display:block;font-weight:400}
.o-side{position:sticky;top:84px}
.o-panel .who{display:flex;gap:14px;align-items:center}.o-panel .big{border-radius:20px;background:rgba(255,255,255,.92);flex:none}
.o-panel h2{font-size:26px;font-weight:900;line-height:1.1}.o-panel .who p{color:var(--muted);font-size:15px;margin-block:2px 8px}
.o-panel h3{font-size:15px;font-weight:700;margin-block:18px 6px}.o-panel .camp{font-size:15px;margin-block-start:14px}
.o-panel .desc{font-size:14px;color:var(--soft);margin-block-start:18px;padding-block-start:12px;border-block-start:1px solid var(--line)}
.waits{list-style:none;display:grid;gap:8px}.waits li{padding:8px 12px;background:var(--a50);border:1px solid var(--border-o);border-radius:12px}
.waits b{display:block;font-size:15px}.waits span{font-size:14px;color:var(--soft)}
.rec{list-style:none}.rec li{display:flex;justify-content:space-between;gap:10px;font-size:15px;padding-block:6px;border-block-end:1px solid var(--line)}
.rec time{color:var(--muted);font-size:13px;white-space:nowrap}
/* ---- הלוח ---- */
.b-body{padding-block:6px 8px}
.b-roster,.l-head>p,.ld-live{background:var(--glass);border:1px solid var(--edge);border-radius:20px;padding:18px 22px;-webkit-backdrop-filter:blur(18px) saturate(150%);backdrop-filter:blur(18px) saturate(150%);box-shadow:inset 0 1px 0 rgba(255,255,255,.08),0 14px 40px rgba(0,0,0,.35)}
.l-head>p{padding:14px 18px}
.b-say{font-size:32px;font-weight:900;line-height:1.15;letter-spacing:-.015em;max-inline-size:24ch;margin-block-end:24px}
.b-need{margin-block-end:28px}.b-need h2,.b-roster h2,.hq-bottom h2{font-size:18px;font-weight:800;margin-block-end:10px}
.b-need ul{list-style:none;display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px}
.b-need li{display:flex;gap:12px;align-items:flex-start;padding:14px 16px;border:1px solid var(--border-o);background:var(--a50);border-radius:14px}
.b-need .av{flex:none;border-radius:50%;background:rgba(255,255,255,.92)}.b-need b{display:block;font-size:16px}.b-need span{font-size:14px;color:var(--soft)}
.b-roster table{inline-size:100%;border-collapse:collapse}
.b-roster th{font-size:13px;font-weight:500;color:var(--muted);text-align:start;padding:0 10px 8px;border-block-end:1px solid var(--line)}
.b-roster td{padding:12px 10px;border-block-end:1px solid var(--line);vertical-align:middle}
.b-roster tr.waiting td:first-child{box-shadow:inset -3px 0 0 var(--accent)}
.person{display:flex;gap:12px;align-items:center}.person .av{flex:none;border-radius:14px;background:rgba(255,255,255,.9)}
.person b{display:block;font-size:17px;font-weight:800;line-height:1.2}.person span{font-size:14px;color:var(--muted)}
.last{display:grid;grid-template-columns:auto 1fr;column-gap:10px;align-items:center;font-size:15px}
.last img{grid-row:span 2;inline-size:40px;block-size:50px;object-fit:cover;border-radius:6px}
.last time{font-size:13px;color:var(--muted)}.last span,.last time{grid-column:2}.muted{color:var(--muted)}
.strip{display:inline-grid;grid-auto-flow:column;gap:3px}.strip i{inline-size:10px;block-size:22px;border-radius:3px;background:rgba(255,255,255,.08)}
.strip .l1{background:rgba(46,196,201,.35)}.strip .l2{background:var(--b600)}.strip .l3{background:var(--brand);box-shadow:0 0 8px rgba(46,196,201,.6)}
/* ---- קו הייצור ---- */
.l-body{padding-block:6px 8px}
.l-head{display:flex;flex-wrap:wrap;gap:16px 32px;align-items:center;justify-content:space-between;margin-block-end:18px}
.l-head>p{color:var(--soft);max-inline-size:56ch}
.l-boss{display:flex;gap:14px;align-items:center;padding:12px 16px;border-radius:16px;background:var(--b50);border:1px solid var(--b100)}
.l-boss .av{border-radius:14px;background:rgba(255,255,255,.9);flex:none}.l-boss b{font-size:18px;font-weight:800;display:block}
.l-boss span{font-size:14px;color:var(--soft);display:block;margin-block-end:6px}
.l-line{border:1px solid var(--edge);border-radius:20px;background:var(--card);overflow:hidden}
.l-line table{inline-size:100%;border-collapse:separate;border-spacing:0;table-layout:fixed}
.l-line thead th{padding:16px 8px 14px;vertical-align:bottom;border-block-end:1px solid var(--line);background:var(--surface)}
.l-line thead th.you{inline-size:190px;background:var(--a50)}
.station{display:grid;justify-items:center;gap:4px;text-align:center}.station .av{border-radius:50%;background:rgba(255,255,255,.92)}
.station b{font-size:15px;font-weight:800;line-height:1.1}.station small{font-size:13px;color:var(--muted)}
.station .inbox{inline-size:44px;block-size:44px;border-radius:50%;display:grid;place-items:center;background:var(--a50);color:var(--a700);box-shadow:0 0 0 1px var(--border-o)}
.station .inbox svg{inline-size:22px;block-size:22px}
.l-line th.item{inline-size:210px;text-align:start;font-size:13px;font-weight:500;color:var(--muted);padding-inline:16px}
.l-line tbody th{text-align:start;padding:14px 16px;font-size:16px;font-weight:800;line-height:1.25;border-block-end:1px solid var(--line)}
.l-line tbody th small{display:block;font-weight:400;color:var(--muted);font-size:13px;margin-block-start:2px}
.l-line td{padding:12px 8px;text-align:center;border-block-end:1px solid var(--line);position:relative;font-size:14px;line-height:1.3}
.l-line tbody tr:last-child>*{border-block-end:0}
.l-line td.ok svg{inline-size:18px;block-size:18px;color:var(--b700);display:block;margin:0 auto 4px}
.l-line td.ok time{display:block;font-size:12.5px;color:var(--muted);margin-block-start:2px}
.l-line td.na span{color:#5F6E74}
.l-line td.na::before,.l-line td.ok::before{content:"";position:absolute;inset-block-start:50%;inset-inline:0;border-block-start:2px solid rgba(255,255,255,.08)}
.l-line td>*{position:relative}.l-line td.ok>*{background:#15262C;padding-inline:4px}
.l-line td.end{background:var(--a50)}.l-line td.end.calm{background:transparent}.l-line td.end .st{white-space:normal;line-height:1.25;text-align:start}
.l-line td.empty{padding:28px;color:var(--muted)}
/* ---- פיד ותיבה ---- */
.hq-bottom{display:grid;grid-template-columns:minmax(0,720px);justify-content:center;gap:40px;padding-block:32px 40px;margin-block-start:16px}
body[data-tab=leads] .hq-bottom{display:none}
.bell{position:relative;inline-size:44px;block-size:44px;border-radius:12px;border:1px solid rgba(46,196,201,.45);background:rgba(11,20,24,.5);cursor:pointer;display:grid;place-items:center;color:var(--soft)}
.bell:hover{background:var(--surface)}.bell svg{inline-size:20px;block-size:20px}.bell .badge{position:absolute;inset-block-start:-7px;inset-inline-end:-7px;margin:0;border:2px solid var(--bg)}
.drawer.fd{inset-inline-start:auto;inset-inline-end:0}
.ag-row{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:10px;padding:4px 0 14px}  /* כל הצוות בשורה אחת, כמה שלא יהיו (מתן 08/11/2026) */
/* שורת הסוכנים (מתן 06/11/2026): מצד לצד, גדולים, שם ותפקיד מתחת - כל סוכן כרטיס זכוכית קטן */
.ag-row .ag{min-inline-size:0;gap:5px;padding:12px 6px 10px;border-radius:16px;background:var(--glass);border:1px solid var(--edge);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);box-shadow:inset 0 1px 0 rgba(255,255,255,.08),0 10px 28px rgba(0,0,0,.3);transition:border-color .2s,box-shadow .2s,transform .2s}
.ag-row .ag:hover,.ag-row .ag:focus-visible{background:var(--glass);border-color:var(--brand);box-shadow:0 0 0 1px rgba(46,196,201,.3),0 0 26px rgba(46,196,201,.35);transform:translateY(-2px)}
.ag-row .ag .av{inline-size:58px;block-size:58px;box-shadow:0 0 0 3px rgba(46,196,201,.35),0 0 22px rgba(46,196,201,.25)}
.ag-row .ag b{font-size:15px;font-weight:800;color:var(--ink);line-height:1.2}
.ag-row .ag small{font-size:12px;font-weight:500;color:var(--soft);white-space:normal;text-align:center;line-height:1.3}
.ag-row .ag .badge{inset-block-start:8px;inset-inline-end:calc(50% - 39px)}
@media (max-width:980px){.ag-row{grid-auto-flow:row;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}}
@media (max-width:520px){.ag-row{gap:8px}.ag-row .ag{padding:10px 4px}.ag-row .ag .av{inline-size:56px;block-size:56px}.ag-row .ag b{font-size:14px}.ag-row .ag small{font-size:11.5px}.ag-row .ag .badge{inset-inline-end:calc(50% - 36px)}}.ag-row::-webkit-scrollbar{display:none}
.ag{position:relative;display:grid;justify-items:center;gap:2px;background:none;border:0;cursor:pointer;padding:6px;border-radius:12px;min-inline-size:66px;color:var(--soft);font:inherit}
.ag:hover{background:var(--surface)}.ag .av{border-radius:50%;background:rgba(255,255,255,.9)}.ag small{font-size:12.5px;font-weight:700;white-space:nowrap}
.ag .badge{position:absolute;inset-block-start:2px;inset-inline-end:8px;margin:0;border:2px solid var(--bg)}
.feed{list-style:none}.ev{display:flex;gap:10px;align-items:flex-start;padding-block:10px;border-block-end:1px solid var(--line)}
.ev:last-child{border:0}.ev .av{flex:none;border-radius:50%;background:rgba(255,255,255,.9)}.ev p{font-size:15px;line-height:1.45}
.ev time{font-size:13px;color:var(--muted)}.ev.alert p b{color:var(--a700)}
.sys{inline-size:28px;block-size:28px;border-radius:50%;display:grid;place-items:center;background:var(--a50);color:var(--a700);flex:none}.sys svg{inline-size:16px;block-size:16px}
.sys.me{background:var(--b50);color:var(--b700)}
.composer{display:grid;gap:10px;background:var(--glass);border:1px solid var(--edge);border-radius:20px;padding:20px;align-self:start;-webkit-backdrop-filter:blur(18px);backdrop-filter:blur(18px)}
.composer h2{margin:0}.kind{display:flex;gap:16px;font-size:15px}.kind input{accent-color:var(--b700);margin-inline-end:4px}
.composer textarea{inline-size:100%;border:1px solid var(--input);border-radius:10px;padding:10px 12px;resize:vertical;min-block-size:80px;background:rgba(11,20,24,.7)}
.composer textarea:focus{border-color:var(--b700)}
.actions{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.to{font-size:15px;color:var(--soft);margin-inline-end:auto}
.to select{border:1px solid var(--input);border-radius:8px;padding:8px;background:rgba(11,20,24,.7);margin-inline-start:6px;min-block-size:44px}
.btn{display:inline-flex;align-items:center;gap:8px;min-block-size:44px;padding:0 18px;border-radius:999px;border:1.5px solid transparent;background:var(--brand);color:#0B1418;font-weight:700;cursor:pointer;transition:box-shadow .18s}
.btn:hover{box-shadow:0 0 18px rgba(46,196,201,.45)}.btn svg{inline-size:18px;block-size:18px}
.btn.ghost{background:transparent;color:var(--ink);border-color:rgba(46,196,201,.55)}.btn.ghost:hover{background:var(--b50);box-shadow:none}
.hint{font-size:13px;color:var(--muted)}
footer{font-size:13px;color:var(--muted);padding-block:0 28px}
/* ---- מחכה לך: חלון צף (מתן ביקש 04/11 - לא בראש הדף) + כרטיסים לפי סקיצה א׳ ---- */
.need-open{background:none;border:0;cursor:pointer;padding:4px 8px;margin:-4px -8px;border-radius:10px;color:inherit;font-size:inherit}
.need-open:hover{background:var(--a50)}.need-open b{text-decoration:underline;text-underline-offset:3px;text-decoration-thickness:2px}
.need-fab{position:fixed;inset-block-end:20px;inset-inline-end:20px;z-index:20;display:inline-flex;align-items:center;gap:8px;min-block-size:48px;padding:0 18px;
border-radius:999px;border:0;background:var(--accent);color:#0B1418;font-weight:800;font-size:16px;cursor:pointer;box-shadow:0 8px 26px rgba(255,159,28,.35)}
.need-fab:hover{box-shadow:0 8px 30px rgba(255,159,28,.55)}.need-fab svg{inline-size:20px;block-size:20px}
.d-scrim{position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:30}
.drawer{position:fixed;inset-block:0;inset-inline-start:0;inline-size:min(480px,100%);background:#0F1A1F;border-inline-end:1px solid var(--line);z-index:31;display:flex;flex-direction:column;box-shadow:0 0 40px rgba(0,0,0,.5)}
.d-head{display:flex;flex-wrap:wrap;align-items:center;gap:4px 12px;padding:18px 20px 14px;border-block-end:1px solid var(--line)}
.d-head h2{font-size:22px;font-weight:900}.d-filter{font-size:14px;color:var(--soft);flex-basis:100%;order:3}
.d-close{margin-inline-start:auto;inline-size:44px;block-size:44px;border-radius:12px;border:1px solid var(--line);background:var(--surface);cursor:pointer;display:grid;place-items:center}
.d-close svg{inline-size:20px;block-size:20px}.d-close:hover{background:var(--surface)}
.d-body{overflow-y:auto;padding:16px 20px 28px;display:grid;gap:18px;align-content:start;overscroll-behavior:contain}
.d-sec h3{font-size:15px;font-weight:700;margin-block-end:8px;color:var(--soft)}
.d-list{list-style:none;display:grid;gap:10px}.d-list li{display:flex;gap:12px;align-items:flex-start;padding:14px;border:1px solid var(--border-o);background:var(--a50);border-radius:14px}
.d-list .av{border-radius:50%;background:rgba(255,255,255,.92);flex:none}.d-list b{display:block;font-size:16px}.d-list span{display:block;font-size:14px;color:var(--soft);margin-block-end:10px}
.d-empty{color:var(--muted);text-align:center;padding-block:30px}
.linkbtn{background:none;border:0;color:var(--b700);font-weight:700;cursor:pointer;padding:2px 0;text-decoration:underline;text-underline-offset:3px}
.b-need .linkbtn{display:block;margin-block-start:6px;min-block-size:32px}
.p-asks{margin-block-start:14px;inline-size:100%;justify-content:center;background:var(--accent)}.p-asks:hover{box-shadow:0 0 18px rgba(255,159,28,.5)}
body.noscroll{overflow:hidden}
.p-chat{margin-block-start:10px;inline-size:100%;justify-content:center}
/* ---- פנייה חדשה לאיתן (04/11) ---- */
.post{margin-block:6px 14px}
.post-row{display:flex;gap:12px;align-items:center;padding:12px 14px;background:var(--glass);border:1px solid var(--edge);border-radius:16px;-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px)}
.post-row:focus-within{border-color:var(--b700)}
.post-row .av{flex:none;border-radius:50%;background:rgba(255,255,255,.9)}
.post-row textarea{flex:1;min-inline-size:0;border:0;background:rgba(11,20,24,.7);border-radius:999px;padding:12px 18px;font:inherit;font-size:16px;resize:none;line-height:1.45;max-block-size:160px}
.post-row textarea:focus{outline:2px solid var(--b700);outline-offset:1px}
.post-row textarea.multi{border-radius:14px}
.post-foot{display:flex;flex-wrap:wrap;align-items:center;gap:8px 16px;padding:8px 6px 0}
.cl-pick{display:inline-flex;align-items:center;gap:6px;font-weight:700}.cl-pick select{min-height:40px}
.post-foot .hint{flex:1;min-inline-size:220px}.post-foot .hint.ok{color:var(--b800)}.post-foot .hint.err{color:var(--a700)}
.post-foot .btn{min-block-size:40px}
@media (max-width:620px){.post-row{flex-wrap:wrap}.post-row textarea{flex-basis:calc(100% - 64px)}.post-row .btn{inline-size:100%;justify-content:center}}
/* ---- חלון שיחה (כמו וואטסאפ, 04/11) ---- */
.chat{position:fixed;inset-block-end:20px;inset-inline-end:20px;z-index:33;inline-size:min(440px,calc(100% - 40px));block-size:min(660px,calc(100% - 40px));
display:flex;flex-direction:column;background:#0F1A1F;border:1px solid var(--edge);border-radius:18px;overflow:hidden;box-shadow:0 12px 40px rgba(0,0,0,.6)}
#c-scrim{z-index:32}
.c-head{display:flex;gap:12px;align-items:center;padding:12px 14px;background:#15262C;border-block-end:1px solid var(--line)}
.c-head .av{border-radius:50%;background:rgba(255,255,255,.92);flex:none}.c-head b{display:block;font-size:17px;line-height:1.2}.c-head span{font-size:13px;color:var(--soft)}
.c-head .d-close{background:transparent;border-color:rgba(255,255,255,.2)}.c-head .d-close:hover{background:rgba(255,255,255,.12)}
.c-body{list-style:none;flex:1;overflow-y:auto;padding:16px 14px;display:flex;flex-direction:column;gap:8px;background:#0B1418;overscroll-behavior:contain}
.c-body li{max-inline-size:84%;padding:8px 12px 6px;border-radius:14px;font-size:15px;line-height:1.5;white-space:pre-wrap;overflow-wrap:anywhere}
.c-body .ag{align-self:flex-start;background:#1A2A30;border-start-start-radius:4px}
.c-body .me{align-self:flex-end;background:var(--b50);border:1px solid var(--b100);border-start-end-radius:4px}
.c-body .ag.wait{border-inline-start:3px solid var(--accent)}.c-body .ag.bad{background:var(--a50);color:var(--a700)}
.c-body time{display:block;font-size:11.5px;color:var(--muted);margin-block-start:2px;text-align:end}
.c-body .sys{align-self:center;inline-size:auto;block-size:auto;display:block;text-align:center;max-inline-size:none;background:none;box-shadow:none;font-size:13px;color:var(--muted);padding:2px 8px}
.c-body .typing{align-self:flex-start;background:#1A2A30;color:var(--b700);font-weight:700}
.c-foot{display:flex;gap:8px;align-items:flex-end;padding:10px 12px;border-block-start:1px solid var(--line);background:#0F1A1F}
.c-foot textarea{flex:1;border:1px solid var(--input);border-radius:20px;padding:10px 14px;resize:none;max-block-size:140px;background:rgba(11,20,24,.7);line-height:1.4}
.c-foot textarea:focus{border-color:var(--b700);outline:none}.c-send{inline-size:44px;padding:0;border-radius:50%;justify-content:center;flex:none}
.c-hint{font-size:12px;color:var(--muted);padding:0 14px 10px;background:#0F1A1F}
@media (max-width:620px){.chat{inset:0;inline-size:100%;block-size:100%;border-radius:0}}
.asks-grid{display:grid;gap:14px}
.ask{border:1px solid var(--border-o);border-radius:16px;background:var(--card);overflow:hidden}
.ask .hd{display:flex;gap:12px;align-items:center;padding:14px 16px;background:var(--a50)}.ask .hd .av{border-radius:50%;background:rgba(255,255,255,.92);flex:none}
.ask .hd b{display:block;font-size:16px;line-height:1.25}.ask .hd span{font-size:13px;color:var(--soft)}
.ask .hd time{margin-inline-start:auto;font-size:12.5px;color:var(--muted);white-space:nowrap;align-self:flex-start}
.ask .bd{padding:14px 16px;display:grid;gap:12px}.ask .bd>p{font-size:15px;color:var(--soft);white-space:pre-line}
.ask .src{font-size:13px;color:var(--muted)}
.ask .row{display:flex;gap:8px;flex-wrap:wrap}.ask .row .btn{flex:1;justify-content:center}
.ask .btn.no{background:transparent;color:var(--a700);border:1.5px solid var(--border-o)}.ask .btn.no:hover{background:var(--a50);box-shadow:none}
.ask .btn.dark{background:#0B1418;color:var(--ink);border-color:var(--line)}.ask .btn.dark:hover{background:#15262C;box-shadow:none}
.ask .q{display:grid;gap:8px;padding-block:12px;border-block-start:1px solid var(--line)}.ask .q:first-child{border:0;padding-block-start:0}
.ask .q b{font-size:15px}.ask .q p{font-size:14px;color:var(--soft)}.ask .q .n{color:var(--muted);font-weight:500;margin-inline-end:6px}
.ask .q.got{opacity:.75}.ask .q.got .val{font-size:14px;color:var(--b800);font-weight:700}
.ask input[type=text],.ask textarea{inline-size:100%;border:1px solid var(--input);border-radius:10px;padding:9px 12px;background:rgba(11,20,24,.7);resize:vertical}
.ask input[type=text]:focus,.ask textarea:focus{border-color:var(--b700);outline:none}
.chips{display:flex;flex-wrap:wrap;gap:8px}.chip{min-block-size:40px;padding:0 14px;border-radius:999px;border:1px solid var(--line);background:var(--surface);cursor:pointer;font-size:15px}
.chip[aria-pressed=true]{background:var(--b50);border-color:var(--b700);color:var(--b800);font-weight:700}
.ask .foot{display:flex;align-items:center;gap:12px;padding:12px 16px;border-block-start:1px solid var(--line);background:var(--surface)}
.ask .foot .hint{margin-inline-end:auto}.ask .msg{font-size:14px;color:var(--b700)}.ask .msg.err{color:var(--a700)}
.paidnote{display:flex;gap:8px;align-items:flex-start;font-size:14px;color:var(--a700)}.paidnote svg{inline-size:18px;block-size:18px;flex:none;margin-block-start:2px}
.asks-done{display:flex;flex-wrap:wrap;gap:8px;margin-block-start:12px}.asks-done span{font-size:13px;color:var(--soft);background:var(--surface);border-radius:999px;padding:5px 12px}
/* ---- שכבה חיה ---- */
.live-bar{display:flex;align-items:center;gap:8px;font-size:14px;color:var(--soft);padding-block:0 10px}
.live-bar i{inline-size:9px;block-size:9px;border-radius:50%;background:var(--brand);flex:none}
.live-bar.off{color:var(--a700)}.live-bar.off i{background:var(--accent)}
.now{font-size:13px;color:var(--b700);margin-block-start:6px;line-height:1.35;overflow-wrap:anywhere}.o-panel .who>div{min-inline-size:0}.person .now{display:block;margin:2px 0 0}
.hq-bottom h3{font-size:15px;font-weight:700;margin-block:10px 4px}
.resume{font-size:14px;color:var(--soft);display:flex;gap:6px;align-items:center}.resume input{accent-color:var(--b700)}
.cmds{list-style:none;display:grid;gap:8px}
.cmds li{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:10px 12px;display:grid;gap:6px}
.cmds .hd{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.cmds .hd b{font-size:15px}
.cmds .hd time{font-size:12.5px;color:var(--muted);margin-inline-start:auto}.cmds .av{border-radius:50%;background:rgba(255,255,255,.9)}
.cmds .pr{font-size:14px;color:var(--soft)}.cmds details summary{cursor:pointer;font-size:14px;color:var(--b700)}
.cmds pre{white-space:pre-wrap;font:inherit;font-size:14px;margin-block-start:6px}
.cmds .more{justify-self:start;background:none;border:0;color:var(--b700);font-weight:700;cursor:pointer;padding:4px 0;min-block-size:36px}
/* ---- לידים (04/11, docs/leads.md) ---- */
.ld-body{padding-block:6px 8px;display:grid;gap:14px}.ld-live{min-inline-size:0}   /* שהלוח הרחב לא ימתח את הדף */.ld-body .note{font-size:14px;color:var(--muted)}
.ld-add-wrap{border:1px solid var(--edge);border-radius:14px;padding:12px 16px;background:var(--glass)}
.ld-add-wrap summary{cursor:pointer;font-weight:700;color:var(--b800);min-block-size:32px;display:flex;align-items:center}
.ld-add{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;align-items:end;margin-block-start:12px}
.ld-add label{display:grid;gap:4px;font-size:14px;color:var(--soft)}
.ld-add input{border:1px solid var(--input);border-radius:10px;padding:9px 12px;min-block-size:44px;background:rgba(11,20,24,.7);font:inherit}.ld-add input:focus{border-color:var(--b700);outline:none}
.ld-filters{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center}.ld-sum{font-size:15px;color:var(--soft);min-block-size:1.5em}
.ld-list{display:grid;gap:12px;grid-template-columns:repeat(auto-fill,minmax(300px,1fr))}.ld-empty{color:var(--muted);grid-column:1/-1;padding-block:20px;text-align:center}
.lead{border:1px solid var(--edge);border-radius:12px;background:var(--card);padding:10px 12px 9px;display:grid;gap:4px;align-content:start;font-size:14px;line-height:1.4}
.lead.st-new{border-color:var(--border-o)}.lead.st-won{border-color:var(--b100)}.lead.st-lost{opacity:.6}
.lead .hd{display:flex;gap:8px;align-items:baseline}.lead .hd b{flex:1;min-inline-size:0;font-size:15px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.lead .hd time{font-size:12px;color:var(--muted);white-space:nowrap}
.lead .meta{display:flex;flex-wrap:wrap;gap:2px 8px;font-size:12.5px;color:var(--muted)}.lead code{font:inherit;font-weight:800;color:var(--b800);letter-spacing:.03em}
.lead .ct{font-size:14px}.lead .ct a{color:var(--b800);font-weight:600;text-decoration:none}.lead .ct a:hover{text-decoration:underline}
.lead .ms{font-size:13.5px;color:var(--soft);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.lead .nt{font-size:13px;color:var(--soft);border-inline-start:2px solid var(--line);padding-inline-start:8px}.lead .nt b{color:var(--ink);font-weight:700}
.lead .ft{display:flex;align-items:center;gap:10px;margin-block-start:4px}.lead .ft .ld-edit{margin-inline-start:auto;font-size:12.5px;color:var(--muted);text-decoration:none;font-weight:600}.lead .ft .ld-edit:hover{color:var(--b700)}
.stsel{appearance:none;-webkit-appearance:none;min-block-size:30px;padding:0 10px 0 26px;border:1px solid var(--line);border-radius:999px;background:rgba(11,20,24,.7) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23C9D1D6' stroke-width='2.5' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E") no-repeat left 8px center/14px;font-size:13px;font-weight:700;color:var(--soft);cursor:pointer;max-inline-size:100%}
.stsel:focus{border-color:var(--b700);outline:none}.st-new .stsel{border-color:var(--border-o);color:var(--a700)}.st-won .stsel{border-color:var(--b100);color:var(--b700)}
.lead .row{display:flex;gap:6px;flex-wrap:wrap}.lead input{flex:1;min-inline-size:110px;border:1px solid var(--input);border-radius:8px;padding:6px 10px;min-block-size:38px;background:rgba(11,20,24,.7);font:inherit;font-size:14px}.lead input:focus{border-color:var(--b700);outline:none}
.lead .row .btn{min-block-size:38px;padding:0 14px}.lead .msg{font-size:13px;color:var(--b700)}.lead .msg.err{color:var(--a700)}
.ld-more{justify-self:center;margin-block-start:4px}.hint.ok{color:var(--b800)}.hint.err{color:var(--a700)}
.badge{min-inline-size:22px;block-size:22px;padding:0 7px;border-radius:999px;background:var(--accent);color:#0B1418;font-size:13px;font-weight:800;display:inline-grid;place-items:center;margin-inline-start:6px}
.seg{display:inline-flex;border:1px solid var(--line);border-radius:999px;padding:3px;background:var(--surface)}.seg button{display:inline-flex;align-items:center;gap:6px;min-block-size:34px;padding:0 14px;border:0;border-radius:999px;background:none;cursor:pointer;font-size:14.5px;font-weight:600;color:var(--soft)}.seg button svg{inline-size:16px;block-size:16px}.seg button[aria-pressed=true]{background:var(--brand);color:#0B1418}
.ld-list.kb{display:grid;grid-template-columns:none;grid-auto-flow:column;grid-auto-columns:max(230px,calc((100% - 48px) / 5));gap:12px;overflow-x:auto;overscroll-behavior-x:contain;scroll-snap-type:x proximity;padding-block-end:8px;align-items:start}
.kb-col{min-inline-size:0;background:rgba(255,255,255,.04);border:1px solid var(--line);border-radius:16px;padding:10px;display:grid;gap:10px;align-content:start;min-block-size:220px;scroll-snap-align:start;transition:box-shadow .15s,background .15s}
.kb-col.c-new{background:var(--a50)}.kb-col.c-won{background:var(--b50)}.kb-col.over{box-shadow:inset 0 0 0 2px var(--brand);background:var(--b50)}
.kb-h{display:flex;align-items:center;gap:8px;font-size:15px;font-weight:800;padding-inline:4px}.kb-h .n{margin-inline-start:auto;font-size:13px;font-weight:700;color:var(--soft);background:var(--surface);border-radius:999px;padding:1px 9px;border:1px solid var(--line)}
.kb .lead{min-inline-size:0;cursor:grab}.kb .lead .meta,.kb .lead .ct{overflow-wrap:anywhere}.kb .lead.dragging{opacity:.4}
.kb-empty{font-size:13.5px;color:var(--muted);text-align:center;padding-block:14px}.kb-more{justify-self:center;min-block-size:40px}
@media (max-width:980px){.ld-list{grid-template-columns:1fr}.ld-list.kb{grid-auto-columns:86vw;scroll-snap-type:x mandatory;margin-inline:-24px;padding-inline:24px;scroll-padding-inline:24px}.kb .lead{cursor:default}}
/* ---- מסכים צרים ---- */
@media (max-width:980px){
.o-grid{grid-template-columns:minmax(0,1fr)}.o-stage{padding:8px 8px 14px}.o-side{position:static}.o-roster{display:block}.o-help{display:none}
.hq-bottom{grid-template-columns:1fr}.b-say{font-size:26px}
.b-roster thead{display:none}.b-roster tr{display:grid;grid-template-columns:1fr auto;gap:8px 10px;padding-block:12px;border-block-end:1px solid var(--line)}
.b-roster td{border:0;padding:0}.b-roster td.lastc{grid-column:1/-1}.b-roster td.stripc{display:none}.b-roster tr.waiting td:first-child{box-shadow:none}
.l-line table,.l-line tbody,.l-line tr,.l-line th,.l-line td{display:block}.l-line thead{display:none}
.l-line tbody tr{padding:14px 16px;border-block-end:1px solid var(--line)}.l-line tbody th{padding:0 0 8px;border:0}
.l-line td{display:flex;gap:8px;align-items:center;text-align:start;padding:4px 0;border:0}.l-line td.na{display:none}
.l-line td::before{display:none}.l-line td.ok svg{margin:0}.l-line td.ok>*{padding:0}
.l-line td[data-who]::after{content:attr(data-who);order:-1;font-weight:700;min-inline-size:56px}.l-line td.end{background:none}
.tabs button{padding:0 10px;font-size:15px}}
@media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
"""

JS = """<script>
(function(){
var tabs=[].slice.call(document.querySelectorAll('[role=tab]'));
function fitOffice(){var f=document.getElementById('o-fit');if(!f||!f.clientWidth)return;var w=f.clientWidth,k=Math.min(1,w/1320);
f.style.setProperty('--k',k.toFixed(4));f.style.setProperty('--x',((w-1320*k)/2).toFixed(1)+'px');}
function show(id,focus){document.body.dataset.tab=id;tabs.forEach(function(t){var on=t.id==='t-'+id;t.setAttribute('aria-selected',on);t.tabIndex=on?0:-1;
document.getElementById(t.getAttribute('aria-controls')).hidden=!on;if(on&&focus)t.focus();});
try{localStorage.setItem('team-tab',id);}catch(e){}if(history.replaceState)history.replaceState(null,'','#'+id);fitOffice();}
tabs.forEach(function(t,i){t.addEventListener('click',function(){show(t.id.slice(2));});
t.addEventListener('keydown',function(e){var n=null;if(e.key==='ArrowLeft')n=(i+1)%tabs.length;if(e.key==='ArrowRight')n=(i-1+tabs.length)%tabs.length;
if(e.key==='Home')n=0;if(e.key==='End')n=tabs.length-1;if(n!==null){e.preventDefault();show(tabs[n].id.slice(2),true);}});});
var start=(location.hash||'').slice(1);if(!document.getElementById('t-'+start)){try{start=localStorage.getItem('team-tab')||'';}catch(e){start='';}}
show(document.getElementById('t-'+start)?start:'office');addEventListener('resize',fitOffice);
addEventListener('hashchange',function(){var h=(location.hash||'').slice(1);if(document.getElementById('t-'+h))show(h);});
function pick(id){document.querySelectorAll('.o-panel').forEach(function(p){p.hidden=p.dataset.agent!==id;});
document.querySelectorAll('.tag').forEach(function(b){var on=b.dataset.agent===id;b.classList.toggle('sel',on);b.setAttribute('aria-pressed',on);});
document.querySelectorAll('.rug').forEach(function(r){r.style.display=r.dataset.for===id?'':'none';});}
document.querySelectorAll('.tag,.o-roster button').forEach(function(b){b.addEventListener('click',function(){pick(b.dataset.agent);
if(b.closest('.o-roster')){var p=document.querySelector('.o-panel[data-agent="'+b.dataset.agent+'"]');if(p)p.scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});}});});
var st=document.getElementById('task-status'),tx=document.getElementById('task-text');
function payload(){var t=tx.value.trim();if(!t){st.textContent='כתבו קודם מה צריך.';tx.focus();return null;}
var d=new Date(),id=d.toISOString().replace(/[-:T.Z]/g,'').slice(0,14);
return {id:id,created:d.toISOString(),kind:document.querySelector('input[name=kind]:checked').value,to:document.getElementById('task-to').value,text:t,status:'open'};}
var online=location.protocol==='https:'&&/(^|\\.)madpesa\\.co\\.il$|\\.ondigitalocean\\.app$/.test(location.hostname);
if(online)st.textContent='נשלח ישר לתיבה של איתן, והוא יציג את זה בתחילת הסשן הבא. משימה היא בקשה - כל הוצאה עדיין באישור שלך.';
var send=document.querySelector('#composer button[type=submit]');
function download(p){var a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(p,null,2)],{type:'application/json'}));
a.download='madpesa-task-'+p.id+'.json';document.body.appendChild(a);a.click();a.remove();
st.textContent='נשלח לתיבה. איתן יציג את זה בתחילת הסשן הבא.';tx.value='';}
document.getElementById('composer').addEventListener('submit',function(e){e.preventDefault();var p=payload();if(!p)return;
if(window.teamSendCommand&&window.teamLive)return window.teamSendCommand(p,send);
if(!online)return download(p);
send.disabled=true;st.textContent='שולח...';
fetch('/api/tasks',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify(p)})
.then(function(r){return r.json().catch(function(){return {};}).then(function(j){return {ok:r.ok,status:r.status,j:j};});})
.then(function(res){send.disabled=false;
if(res.ok){st.textContent='נשלח לאיתן (מספר '+res.j.number+'). הוא יציג את זה בתחילת הסשן הבא.';tx.value='';}
else if(res.status===401){st.textContent='צריך להתחבר מחדש - רעננו את הדף.';}
else{st.textContent='לא נשלח: '+(res.j.error||('שגיאה '+res.status))+'. אפשר ללחוץ "העתקה" ולהדביק בשיחה.';}})
.catch(function(){send.disabled=false;st.textContent='אין חיבור. אפשר ללחוץ "העתקה" ולהדביק בשיחה.';});});
function fallback(t){var x=document.createElement('textarea');x.value=t;document.body.appendChild(x);x.select();try{document.execCommand('copy');}catch(e){}x.remove();}
document.getElementById('task-copy').addEventListener('click',function(){var p=payload();if(!p)return;
var txt=(p.kind==='question'?'שאלה':'משימה')+' לאיתן: '+p.text,done=function(){st.textContent='הועתק. אפשר להדביק ישר בשיחה עם קלוד.';};
if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(txt).then(done,function(){fallback(txt);done();});}else{fallback(txt);done();}});
var DD=JSON.parse(document.getElementById('team-data').textContent),NM={},ST={},dr=document.getElementById('asks-drawer'),sc=document.getElementById('d-scrim'),back=null;
DD.agents.forEach(function(a){NM[a.id]=a.name;});DD.waiting.forEach(function(w){ST[w]=(ST[w]||0)+1;});
function filterAsks(){var ag=dr.dataset.agent||'',n=0;dr.querySelectorAll('[data-for-agent]').forEach(function(x){var on=!ag||x.dataset.forAgent===ag;x.hidden=!on;if(on)n++;});
['d-static','live-asks-wrap'].forEach(function(id){var sec=document.getElementById(id);if(!sec||sec.dataset.empty==='1')return;
sec.hidden=!sec.querySelector('[data-for-agent]:not([hidden])');});
document.getElementById('d-filter').hidden=!ag;document.getElementById('d-fname').textContent=NM[ag]||ag;document.getElementById('d-empty').hidden=n>0;}
function openAsks(ag){back=document.activeElement;dr.dataset.agent=ag||'';filterAsks();dr.hidden=false;sc.hidden=false;document.body.classList.add('noscroll');document.getElementById('d-close').focus();}
function closeAsks(){dr.hidden=true;sc.hidden=true;document.body.classList.remove('noscroll');if(back&&back.focus)back.focus();}
window.teamFilterAsks=filterAsks;
window.teamNeed=function(live){var by={},tot=0;Object.keys(ST).forEach(function(k){by[k]=(by[k]||0)+ST[k];});Object.keys(live||{}).forEach(function(k){by[k]=(by[k]||0)+live[k];});
Object.keys(by).forEach(function(k){tot+=by[k];});var pw=document.getElementById('pulse-w');if(pw)pw.textContent=tot;
var f=document.getElementById('need-fab');f.hidden=!tot;document.getElementById('need-fab-n').textContent=tot;
document.querySelectorAll('[data-agent-asks]').forEach(function(b){var n=by[b.dataset.agentAsks]||0;b.hidden=!n;
b.querySelector('span').textContent=n===1?(NM[b.dataset.agentAsks]+' מחכה לתשובה שלך'):(n+' דברים מחכים לתשובה שלך');});
document.querySelectorAll('[data-need-agent]').forEach(function(b){var n=by[b.dataset.needAgent]||0;b.hidden=!n;b.textContent=n;});};
var fd=document.getElementById('feed-drawer'),fs=document.getElementById('f-scrim'),fback=null;
function openFeed(){fback=document.activeElement;fd.hidden=false;fs.hidden=false;document.body.classList.add('noscroll');
try{localStorage.setItem('team-bell-seen',String(Date.now()));}catch(e){}var n=document.getElementById('bell-n');if(n)n.hidden=true;document.getElementById('f-close').focus();}
function closeFeed(){fd.hidden=true;fs.hidden=true;if(dr.hidden)document.body.classList.remove('noscroll');if(fback&&fback.focus)fback.focus();}
document.getElementById('bell').addEventListener('click',openFeed);document.getElementById('f-close').addEventListener('click',closeFeed);fs.addEventListener('click',closeFeed);
document.addEventListener('click',function(e){var o=e.target.closest('[data-open-asks]');if(o){e.preventDefault();openAsks(o.dataset.openAsks);return;}
var r=e.target.closest('[data-reply-agent]');if(r){var ag=r.dataset.replyAgent,it=r.closest('li');closeAsks();document.getElementById('task-to').value=ag;
var t=document.getElementById('task-text');t.placeholder='מה לענות ל'+(NM[ag]||'סוכן')+' על: '+(it?it.querySelector('b').textContent:'')+'?';
document.getElementById('composer').scrollIntoView({block:'center'});t.focus();}});
document.getElementById('d-close').addEventListener('click',closeAsks);sc.addEventListener('click',closeAsks);document.getElementById('d-all').addEventListener('click',function(){dr.dataset.agent='';filterAsks();});
document.addEventListener('keydown',function(e){if(e.key==='Escape'&&!dr.hidden)closeAsks();if(e.key==='Escape'&&!fd.hidden)closeFeed();});
window.teamNeed({});
})();
</script>"""


# שכבה חיה: רק כשהדף מוגש משרת ה-hub (/api/live עונה). 404/503 = אין שרת או ש-Supabase לא מחובר - נשאר סטטי.
LIVE_JS = """<script>
function CL(){var s=document.getElementById('client-pick');return s?s.value:'madpesa'}
(function(){
if(!/^https?:$/.test(location.protocol))return;
var D=JSON.parse(document.getElementById('team-data').textContent),A={};D.agents.forEach(function(a){A[a.id]=a;});
var LBL={working:'עובד עכשיו',waiting:'מחכה לך',done:'סיים',failed:'נתקע',idle:'פנוי',unknown:'בהפסקת קפה'};
var CMD={pending:['idle','בתור'],running:['working','רץ עכשיו'],done:['done','בוצע'],failed:['failed','נכשל']};
var bar=document.getElementById('live-bar'),feed=document.getElementById('live-feed'),fw=document.getElementById('live-feed-wrap'),
cl=document.getElementById('live-cmds'),cw=document.getElementById('live-cmds-wrap'),rw=document.getElementById('task-resume-wrap'),
rs=document.getElementById('task-resume'),st=document.getElementById('task-status'),tx=document.getElementById('task-text'),
to=document.getElementById('task-to'),send=document.querySelector('#composer button[type=submit]'),upd=document.querySelector('.topbar .upd');
var TOOL={Bash:'מריץ פקודה',Read:'קורא קובץ',Edit:'כותב בקובץ',Write:'כותב קובץ',Grep:'מחפש',Glob:'מחפש קבצים',
Agent:'מעביר משימה לצוות',Task:'מעביר משימה לצוות',Skill:'משתמש בסקיל',WebSearch:'מחפש ברשת',WebFetch:'קורא דף באינטרנט',
AskUserQuestion:'שואל אותך',TodoWrite:'מעדכן רשימת משימות',NotebookEdit:'כותב בקובץ'};
function tool(t){return !t?'':(TOOL[t]||(t.indexOf('mcp__')===0?'כלי חיצוני':'כלי'));}
function heb(m){m=String(m||'');if(m.indexOf('Claude needs your permission')===0)return 'מבקש את האישור שלך בסשן במק';if(m.indexOf('Claude is waiting for your input')===0)return 'מחכה לתשובה שלך';return m;}
function cut(s,n){s=String(s||'');return s.length>n?s.slice(0,n-1)+'…':s;}
var STALE=20*60*1000,timer=null,fails=0,runnerOn=false,stopped=false,last=null;
function e(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
function T(s){s=String(s||'');var i=s.indexOf('.');if(i>0){var j=i+1;while(j<s.length&&s[j]>='0'&&s[j]<='9')j++;s=s.slice(0,Math.min(j,i+4))+s.slice(j);}return new Date(s);}
function ago(t,now){var s=Math.max(0,(now-T(t))/1000);if(s<60)return 'עכשיו';if(s<3600)return 'לפני '+Math.round(s/60)+' דק׳';
if(s<86400)return 'לפני '+Math.round(s/3600)+' שע׳';var d=T(t);return d.getDate()+'/'+(d.getMonth()+1);}
function chip(stt,lbl,sm){return '<span class="st st-'+stt+(sm?' sm':'')+'"><svg aria-hidden="true"><use href="#i-'+stt+'"/></svg>'+e(lbl||LBL[stt])+'</span>';}
function av(id,n){return A[id]?'<svg class="av" width="'+n+'" height="'+n+'" aria-hidden="true"><use href="#av-'+id+'"/></svg>':'';}
function origOf(c){if(!c.dataset.orig){var k=[].filter.call(c.classList,function(x){return x.indexOf('st-')===0;})[0]||'st-unknown';
c.dataset.orig=k.slice(3);c.dataset.html=c.innerHTML;}return c.dataset.orig;}
function setChip(c,stt){var o=origOf(c),sm=c.classList.contains('sm');c.className='st st-'+stt+(sm?' sm':'');
c.innerHTML=stt===o?c.dataset.html:'<svg aria-hidden="true"><use href="#i-'+stt+'"/></svg>'+e(LBL[stt]);}
function live(a,now){if(a.status==='working')return now-T(a.updated_at)<STALE?'working':'';
if(a.status==='waiting_approval')return 'waiting';if(a.status==='error')return 'failed';return 'idle';}
function apply(d){var now=T(d.now);runnerOn=!!(d.runner&&d.runner.online);var by=renderAsks(d,now),rows={};postStatus(d);
d.agents.forEach(function(r){rows[r.name]=r;});
D.agents.map(function(x){return rows[x.id]||{name:x.id,status:'',updated_at:d.now};}).forEach(function(a){if(!A[a.name])return;var s=a.status?live(a,now):'';
if(by[a.name]&&s!=='working')s='waiting';
document.querySelectorAll('[data-agent="'+a.name+'"]').forEach(function(n){var c=n.querySelector('.st');if(c){var o=origOf(c);
var t=s==='idle'?(o==='working'?'idle':o):(s||o);if(!c.classList.contains('st-'+t)||t===o)setChip(c,t);
if(n.classList.contains('tag'))n.setAttribute('aria-label',A[a.name].name+', '+A[a.name].role+': '+(t===o?c.textContent:LBL[t]));}
var nw=n.querySelector('[data-now]');if(nw){var txt=(s==='working'||s==='waiting')?(a.current_task||a.current_tool||''):'';nw.hidden=!txt;
if(txt)nw.textContent=(s==='waiting'?'מחכה: ':'עכשיו: ')+cut(a.current_task,90)+(a.current_tool?(a.current_task?' · ':'')+tool(a.current_tool):'')+' · '+ago(a.updated_at,now);}});});
var pk=document.getElementById('pulse-k');if(pk)pk.textContent=document.querySelectorAll('.b-roster tr[data-agent] .st-working').length;
bar.hidden=false;bar.className='wrap live-bar'+(runnerOn?'':' off');
bar.innerHTML='<i></i>'+(runnerOn?'חי - הסטטוסים מתעדכנים כל כמה שניות, והמק מחובר ומריץ משימות.'
:'חי - הסטטוסים מתעדכנים, אבל המק לא מחובר כרגע. משימה שתשלח תחכה בתור ותרוץ כשהמק יתעורר.');
if(upd)upd.textContent='עודכן עכשיו';
var evs=d.events.filter(function(x){return x.event==='Runner'||x.event==='SubagentStop'||(x.event==='Notification'&&x.message)||
(x.event==='PreToolUse'&&x.tool_name==='Agent'&&x.agent_name!=='manager')||(x.event==='UserPromptSubmit'&&x.agent_name!=='manager');}).slice(0,8);
fw.hidden=!evs.length;feed.innerHTML=evs.map(function(x){var n=A[x.agent_name];return '<li class="ev">'+av(x.agent_name,28)+'<div><p><b>'+
e(n?n.name:x.agent_name)+'</b>'+(n?' <small class="role">'+e(n.role)+'</small>':'')+' '+e(heb(x.message))+'</p><time datetime="'+e(x.created_at)+'">'+
ago(x.created_at,now)+'</time></div></li>';}).join('');
var seen=0;try{seen=+localStorage.getItem('team-bell-seen')||0;}catch(err){}var bn=document.getElementById('bell-n'),nn=evs.filter(function(x){return T(x.created_at)>seen;}).length;
if(bn&&document.getElementById('feed-drawer').hidden){bn.hidden=!nn;bn.textContent=nn;}
cw.hidden=!d.commands.length;var csg=d.commands.map(function(c){return c.id+c.status+(c.result||'').length;}).join('|');
if(csg!==cl.dataset.sig){cl.dataset.sig=csg;cl.innerHTML=d.commands.map(function(c){var m=CMD[c.status]||['unknown',c.status],r=c.result||'';
if(c.status==='done'&&r.indexOf('מחכה לאישור')===0)m=['waiting','מחכה לאישור שלך'];var n=A[c.agent_name];
return '<li><div class="hd">'+av(c.agent_name,26)+'<b>'+e(n?n.name:c.agent_name)+'</b>'+chip(m[0],m[1],true)+'<time datetime="'+e(c.created_at)+'">'+
ago(c.created_at,now)+'</time></div><p class="pr">'+e(c.prompt.length>140?c.prompt.slice(0,139)+'…':c.prompt)+'</p>'+
(r?'<p class="pr ans">'+e(cut(r.split('**').join('').split(String.fromCharCode(10)).join(' '),170))+'</p>':'')+
'<button type="button" class="more" data-chat="'+e(c.agent_name)+'">'+(r?'לפתוח את השיחה':'לפתוח שיחה')+'</button></li>';}).join('');}}
var aw=document.getElementById('live-asks-wrap'),ag=document.getElementById('live-asks'),ad=document.getElementById('live-asks-done'),sig={},lastBy={};
function ic(n){return '<svg aria-hidden="true"><use href="#i-'+n+'"/></svg>';}
function askHead(k,now){var n=A[k.agent_name]||{name:k.agent_name,role:''};return '<div class="hd">'+av(k.agent_name,40)+'<div><b>'+e(k.title)+'</b><span>'+
e(n.name)+(n.role?' · '+e(n.role):'')+'</span></div><time datetime="'+e(k.created_at)+'">'+ago(k.created_at,now)+'</time></div>';}
function askCard(k,now){var h='<article class="ask" data-ask="'+k.id+'" data-kind="'+e(k.kind)+'" data-for-agent="'+e(k.agent_name)+'">'+askHead(k,now)+'<div class="bd">';
if(k.body)h+='<p>'+e(k.body)+'</p>';if(k.source)h+='<span class="src">'+e(k.source)+'</span>';
if(k.kind==='approve')h+='<input type="text" data-note placeholder="הערה (לא חובה)"><div class="row"><button type="button" class="btn" data-decide="approve">'+ic('done')+'מאשר</button>'+
'<button type="button" class="btn no" data-decide="reject">'+ic('failed')+'לא מאשר</button></div>';
else if(k.kind==='reply')h+='<textarea rows="3" data-note placeholder="התשובה שלך"></textarea><div class="row"><button type="button" class="btn" data-decide="reply">'+ic('send')+'שליחה ל'+e((A[k.agent_name]||{}).name||'סוכן')+'</button></div>';
else if(k.kind==='paid')h+='<p class="paidnote">'+ic('alert')+'זה עולה כסף או מפרסם, ולכן מאשרים רק בסשן במק.</p><div class="row"><button type="button" class="btn dark" data-decide="forward">'+ic('inbox')+'להעביר לאיתן במק</button>'+
'<button type="button" class="btn no" data-decide="later">'+ic('failed')+'לא עכשיו</button></div>';
else{var got=((k.answer||{}).items)||{},items=k.items||[],done=0;items.forEach(function(it){if(got[it.id])done++;});
items.forEach(function(it,i){var g=got[it.id];h+='<div class="q'+(g?' got':'')+'" data-item="'+e(it.id)+'"><b><span class="n">'+(i+1)+'.</span>'+e(it.title)+'</b>'+(it.text?'<p>'+e(it.text)+'</p>':'');
if(g){h+='<span class="val">'+e([g.choice,g.text].filter(Boolean).join(' - '))+'</span>';}
else{if(it.options&&it.options.length)h+='<div class="chips">'+it.options.map(function(o){return '<button type="button" class="chip" aria-pressed="false">'+e(o)+'</button>';}).join('')+'</div>';
h+=(it.options&&it.options.length)?'<input type="text" data-text placeholder="הערה (לא חובה)">':'<textarea rows="2" data-text placeholder="התשובה שלך"></textarea>';}h+='</div>';});
h+='</div><div class="foot"><span class="hint" data-count>'+done+' מתוך '+items.length+' נענו. מה שלא ענית - נשאר פתוח.</span><button type="button" class="btn" data-decide="multi">'+ic('send')+'שליחה ל'+e((A[k.agent_name]||{}).name||'סוכן')+'</button></div><p class="msg" data-msg hidden></p></article>';return h;}
return h+'<p class="msg" data-msg hidden></p></div></article>';}
var DONE={approve:'אישרת',reject:'לא אישרת',forward:'הועבר לאיתן במק',later:'נדחה לאחר כך',reply:'ענית',multi:'ענית'};
function renderAsks(d,now){var open=(d.asks||[]).filter(function(k){return k.status==='open';}),rest=(d.asks||[]).filter(function(k){return k.status!=='open';});
aw.hidden=!(open.length||rest.length);var keep={};
open.forEach(function(k){var sg=k.status+JSON.stringify((k.answer||{}).items||{});keep[k.id]=1;var el=ag.querySelector('[data-ask="'+k.id+'"]');
if(el&&sig[k.id]===sg){var t=el.querySelector('.hd time');if(t)t.textContent=ago(k.created_at,now);return;}
var x=document.createElement('div');x.innerHTML=askCard(k,now);var c=x.firstChild;if(el)ag.replaceChild(c,el);else ag.appendChild(c);sig[k.id]=sg;});
[].slice.call(ag.children).forEach(function(c){if(!keep[c.dataset.ask])c.remove();});
ad.innerHTML=rest.slice(0,4).map(function(k){var n=A[k.agent_name];return '<span>'+e(n?n.name:k.agent_name)+': '+e(k.title)+' - '+e(DONE[(k.answer||{}).decision]||'ענית')+'</span>';}).join('');
var by={};open.forEach(function(k){by[k.agent_name]=(by[k.agent_name]||0)+1;});lastBy=by;aw.dataset.empty=open.length?'':'1';
if(!open.length)aw.hidden=!rest.length;if(window.teamNeed)window.teamNeed(by);if(window.teamFilterAsks)window.teamFilterAsks();return by;}
ag.addEventListener('click',function(ev){var ch=ev.target.closest('.chip');if(ch){var on=ch.getAttribute('aria-pressed')!=='true';
ch.parentNode.querySelectorAll('.chip').forEach(function(x){x.setAttribute('aria-pressed','false');});ch.setAttribute('aria-pressed',on?'true':'false');return;}
var b=ev.target.closest('[data-decide]');if(!b)return;var card=b.closest('.ask'),msg=card.querySelector('[data-msg]'),nt=card.querySelector('[data-note]'),
body={id:+card.dataset.ask,decision:b.dataset.decide,note:nt?nt.value.trim():'',answers:{}};
card.querySelectorAll('[data-item]').forEach(function(q){var c=q.querySelector('.chip[aria-pressed=true]'),t=q.querySelector('[data-text]');
var v={choice:c?c.textContent:'',text:t?t.value.trim():''};if(v.choice||v.text)body.answers[q.dataset.item]=v;});
if(body.decision==='multi'&&!Object.keys(body.answers).length){msg.hidden=false;msg.className='msg err';msg.textContent='עוד לא בחרת תשובה לאף סעיף.';return;}
if(body.decision==='reply'&&!body.note){msg.hidden=false;msg.className='msg err';msg.textContent='כתבו קודם תשובה.';return;}
card.querySelectorAll('button').forEach(function(x){x.disabled=true;});msg.hidden=false;msg.className='msg';msg.textContent='שולח...';
fetch('/api/asks',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
.then(function(r){return r.json().catch(function(){return {};}).then(function(j){return {ok:r.ok,status:r.status,j:j};});})
.then(function(res){if(res.ok){msg.textContent=body.decision==='forward'?'הועבר לאיתן. הוא יציג את זה בסשן הבא במק.':
body.decision==='later'?'נסגר.':'נשלח. '+(runnerOn?'זה רץ עכשיו, והתשובה תופיע ב"משימות ששלחת".':'המק לא מחובר - זה ירוץ כשהוא יתעורר.');delete sig[card.dataset.ask];poll();}
else{card.querySelectorAll('button').forEach(function(x){x.disabled=false;});msg.className='msg err';msg.textContent='לא נשלח: '+(res.j.error||('שגיאה '+res.status));}})
.catch(function(){card.querySelectorAll('button').forEach(function(x){x.disabled=false;});msg.className='msg err';msg.textContent='אין חיבור. נסו שוב.';});});
function ready(){if(window.teamLive)return;window.teamLive=true;rw.hidden=false;
document.querySelectorAll('[data-live-only]').forEach(function(x){x.hidden=false;});
document.querySelectorAll('[data-live-off]').forEach(function(x){x.hidden=true;});
send.lastChild.textContent='שליחה לביצוע';
st.textContent='המשימה נשלחת לסוכן ורצה במק. סוכן שמופעל מכאן לא מבצע שום דבר שעולה כסף או מפרסם - כשצריך אישור, הוא עוצר ומחכה לך בסשן במק.';}
function poll(){if(stopped)return;clearTimeout(timer);
fetch('/api/live',{credentials:'same-origin',cache:'no-store'}).then(function(r){
if(r.status===404||r.status===503){stopped=true;return null;}
if(r.status===401){bar.hidden=false;bar.className='wrap live-bar off';bar.innerHTML='<i></i>צריך להתחבר מחדש - רעננו את הדף.';return null;}
if(!r.ok)throw new Error(r.status);return r.json();}).then(function(d){if(!d)return;fails=0;last=d;ready();apply(d);})
.catch(function(){fails++;if(fails>2&&bar){bar.hidden=false;bar.className='wrap live-bar off';bar.innerHTML='<i></i>אין חיבור לשרת - מנסה שוב.';}})
.then(function(){if(!stopped&&document.visibilityState!=='hidden')timer=setTimeout(poll,fails?Math.min(30000,3000*(fails+1)):3000);});}
document.addEventListener('visibilitychange',function(){if(document.visibilityState==='visible')poll();});
var chat=document.getElementById('chat'),cs=document.getElementById('c-scrim'),cb=document.getElementById('c-body'),ct=document.getElementById('c-text'),
cf=document.getElementById('c-form'),cAg='',cSig='',cTimer=null,cHas=false,cBack=null,coarse=matchMedia('(pointer: coarse)').matches;
function tm(t){var d=T(t);return ('0'+d.getHours()).slice(-2)+':'+('0'+d.getMinutes()).slice(-2)+' · '+d.getDate()+'/'+(d.getMonth()+1);}
function clean(x){return String(x||'').split('**').join('');}
function thread(d){var n=(A[cAg]||{}).name||'הסוכן',h='';cHas=false;
if(lastBy[cAg])h+='<li class="sys"><button type="button" class="linkbtn" data-open-asks="'+e(cAg)+'">'+lastBy[cAg]+(lastBy[cAg]===1?' בקשה מחכה':' בקשות מחכות')+' לתשובה שלך - לפתוח</button></li>';
if(!d.items.length)return h+'<li class="sys">עוד לא דיברתם. אפשר לכתוב כאן למטה.</li>';
d.items.forEach(function(c){h+='<li class="me">'+e(clean(c.prompt))+'<time datetime="'+e(c.created_at)+'">'+tm(c.created_at)+'</time></li>';
if(c.status==='pending')h+='<li class="sys">'+(runnerOn?'בתור - עוד רגע מתחיל':'בתור - ירוץ כשהמק יתעורר')+'</li>';
else if(c.status==='running')h+='<li class="typing">'+e(n)+' עונה…</li>';
else{var r=c.result||'',w=r.indexOf('מחכה לאישור')===0;if(c.status==='done')cHas=true;
h+='<li class="ag'+(c.status==='failed'?' bad':'')+(w?' wait':'')+'">'+e(clean(r)||(c.status==='failed'?'נכשל בלי הסבר.':''))+
'<time datetime="'+e(c.finished_at||c.created_at)+'">'+tm(c.finished_at||c.created_at)+'</time></li>';}});return h;}
function loadThread(first){if(!cAg||chat.hidden)return;clearTimeout(cTimer);
fetch('/api/thread?agent='+encodeURIComponent(cAg),{credentials:'same-origin',cache:'no-store'}).then(function(r){return r.ok?r.json():null;})
.then(function(d){if(!d||d.agent!==cAg)return;var sg=d.items.map(function(c){return c.id+c.status+(c.result||'').length;}).join('|')+runnerOn;
if(sg!==cSig){var bottom=first||cb.scrollHeight-cb.scrollTop-cb.clientHeight<90;cSig=sg;cb.innerHTML=thread(d);if(bottom)cb.scrollTop=cb.scrollHeight;}})
.catch(function(){}).then(function(){if(!chat.hidden)cTimer=setTimeout(loadThread,3000);});}
function openChat(ag){if(!A[ag])return;cBack=document.activeElement;cAg=ag;cSig='';document.getElementById('c-av').setAttribute('href','#av-'+ag);
document.getElementById('c-name').textContent=A[ag].name;document.getElementById('c-role').textContent=A[ag].role;cb.innerHTML='<li class="sys">טוען…</li>';
chat.hidden=false;cs.hidden=false;document.body.classList.add('noscroll');ct.value='';ct.focus();loadThread(true);}
function closeChat(){chat.hidden=true;cs.hidden=true;clearTimeout(cTimer);cAg='';if(document.getElementById('asks-drawer').hidden)document.body.classList.remove('noscroll');
if(cBack&&cBack.focus)cBack.focus();}
document.addEventListener('click',function(ev){var b=ev.target.closest('[data-chat]');if(b){ev.preventDefault();openChat(b.dataset.chat);}
if(ev.target.closest('#chat [data-open-asks]'))closeChat();});
document.getElementById('c-close').addEventListener('click',closeChat);cs.addEventListener('click',closeChat);
document.addEventListener('keydown',function(ev){if(ev.key==='Escape'&&!chat.hidden){ev.stopPropagation();closeChat();}},true);
ct.addEventListener('input',function(){ct.style.height='auto';ct.style.height=Math.min(140,ct.scrollHeight)+'px';});
ct.addEventListener('keydown',function(ev){if(ev.key==='Enter'&&!ev.shiftKey&&!coarse){ev.preventDefault();cf.requestSubmit();}});
cf.addEventListener('submit',function(ev){ev.preventDefault();var t=ct.value.trim();if(!t||!cAg)return;var btn=cf.querySelector('button');btn.disabled=true;
fetch('/api/commands',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({agent:cAg,prompt:t,resume:cHas,client:CL()})})
.then(function(r){return r.json().catch(function(){return {};}).then(function(j){return {ok:r.ok,j:j};});})
.then(function(res){btn.disabled=false;if(res.ok){ct.value='';ct.style.height='auto';cSig='';loadThread(true);poll();}
else{cb.insertAdjacentHTML('beforeend','<li class="sys">לא נשלח: '+e(res.j.error||'שגיאה')+'</li>');cb.scrollTop=cb.scrollHeight;}})
.catch(function(){btn.disabled=false;cb.insertAdjacentHTML('beforeend','<li class="sys">אין חיבור. נסו שוב.</li>');});});
var pf=document.getElementById('post-form'),pt=document.getElementById('post-text'),pst=document.getElementById('post-st'),pid=0;
function postSay(t,k){pst.textContent=t;pst.className='hint'+(k?' '+k:'');}
function postStatus(d){if(!pid)return;var c=(d.commands||[]).filter(function(x){return x.id===pid;})[0];if(!c)return;var r=clean(c.result).split(String.fromCharCode(10)).join(' ');
if(c.status==='pending')postSay(runnerOn?'נשלח לאיתן - בתור, עוד רגע מתחיל.':'נשלח לאיתן - ירוץ כשהמק יתעורר.','ok');
else if(c.status==='running')postSay('איתן עובד על זה…','ok');
else if(c.status==='done')postSay('איתן ענה: '+cut(r,160),'ok');else postSay('לא הצליח: '+cut(r||'בלי הסבר',140),'err');}
pt.addEventListener('input',function(){pt.style.height='auto';pt.style.height=Math.min(160,pt.scrollHeight)+'px';pt.classList.toggle('multi',pt.scrollHeight>52);});
pt.addEventListener('keydown',function(ev){if(ev.key==='Enter'&&!ev.shiftKey&&!coarse){ev.preventDefault();pf.requestSubmit();}});
pf.addEventListener('submit',function(ev){ev.preventDefault();var t=pt.value.trim();if(!t)return;var b=pf.querySelector('button');b.disabled=true;postSay('שולח...');
fetch('/api/commands',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({agent:'manager',prompt:t,resume:false,client:CL()})})
.then(function(r){return r.json().catch(function(){return {};}).then(function(j){return {ok:r.ok,status:r.status,j:j};});})
.then(function(res){b.disabled=false;if(res.ok){pid=res.j.id;pt.value='';pt.style.height='auto';pt.classList.remove('multi');
postSay(runnerOn?'נשלח לאיתן - עוד רגע מתחיל. אפשר להמשיך איתו בשיחה.':'נשלח לאיתן - ירוץ כשהמק יתעורר.','ok');poll();}
else postSay(res.status===401?'צריך להתחבר מחדש - רעננו את הדף.':'לא נשלח: '+(res.j.error||('שגיאה '+res.status))+'.','err');})
.catch(function(){b.disabled=false;postSay('אין חיבור. נסו שוב בעוד רגע.','err');});});
window.teamSendCommand=function(p,btn){btn.disabled=true;st.textContent='שולח...';
fetch('/api/commands',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},
body:JSON.stringify({agent:p.to,prompt:(p.kind==='question'?'שאלה ממתן: ':'')+p.text,resume:rs.checked,client:CL()})})
.then(function(r){return r.json().catch(function(){return {};}).then(function(j){return {ok:r.ok,status:r.status,j:j};});})
.then(function(res){btn.disabled=false;
if(res.ok){var n=A[p.to];st.textContent='נשלח ל'+(n?n.name:'סוכן')+' (משימה '+res.j.id+'). '+(runnerOn?'זה רץ עכשיו - התשובה תופיע למטה.':'המק לא מחובר - זה ירוץ כשהוא יתעורר.');
tx.value='';rs.checked=false;tx.placeholder='למשל: תכינו פוסט על הכובעים החדשים לשבוע הבא';poll();}
else if(res.status===401){st.textContent='צריך להתחבר מחדש - רעננו את הדף.';}
else{st.textContent='לא נשלח: '+(res.j.error||('שגיאה '+res.status))+'.';}})
.catch(function(){btn.disabled=false;st.textContent='אין חיבור. נסו שוב בעוד רגע.';});};
poll();
})();
</script>"""

def agents_json(d):
    rows = [{"id": a["id"], "name": a["name"], "role": a["role"]} for a in d["agents"]]
    return json.dumps({"agents": rows, "waiting": [w["agent"] for w in d["waiting"]]}, ensure_ascii=False).replace("</", "<\\/")


def render(d, client_dir, hub_dir, thumb):
    w, k, t = len(d["waiting"]), sum(a["state"] == "working" for a in d["agents"]), today_count(d)
    u = d["updated"]
    tab = lambda key, label, extra="": (f'<button type="button" role="tab" id="t-{key}" aria-controls="p-{key}" aria-selected="false" tabindex="-1">'
                                        f'<svg aria-hidden="true"><use href="#i-{key}"/></svg>{label}{extra}</button>')
    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow">
<title>חדר הצוות - מדפסה</title>
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700;800;900&display=swap" rel="stylesheet">
<style>{hub_theme.BASE_CSS}{CSS}</style>
</head>
<body>
<script>(function(){{function go(){{if(location.hash==='#leads')location.replace('leads.html');}}go();addEventListener('hashchange',go);}})();</script>
{team_art.sprite([a["id"] for a in d["agents"]])}
<a class="skip-link" href="#main">דלג לתוכן הראשי</a>
{hub_theme.bg_html("image")}
{hub_theme.nav_html("team", u, control_page.logo_src(client_dir))}
<header class="wrap hq-top"><h1>חדר הצוות</h1>
<p class="pulse"><button type="button" class="w need-open" data-open-asks=""><b id="pulse-w">{w}</b>מחכים לך</button><span><b id="pulse-k">{k}</b>עובדים עכשיו</span><span><b>{t}</b>עבדו היום</span></p>
<button type="button" class="bell" id="bell" aria-label="מה קרה לאחרונה"><svg aria-hidden="true"><use href="#i-waiting"/></svg><span class="badge" id="bell-n" hidden></span></button></header>
<p class="wrap live-bar" id="live-bar" role="status" hidden></p>
{post_box(d)}
<nav class="wrap tabs" role="tablist" aria-label="תצוגות של חדר הצוות">{tab("office", "המשרד")}{tab("board", "הלוח")}{tab("line", "קו הייצור")}</nav>
<main id="main">
<section id="p-office" role="tabpanel" aria-labelledby="t-office">{view_office(d)}</section>
<section id="p-board" role="tabpanel" aria-labelledby="t-board" hidden>{view_board(d, hub_dir, thumb)}</section>
<section id="p-line" role="tabpanel" aria-labelledby="t-line" hidden>{view_line(d, client_dir)}
<div class="wrap hq-bottom">{composer(d)}</div></section>
</main>
{drawer(d)}
<footer class="wrap">דף פנימי - לא לפרסום. נבנה ע"י build_hub.py מתוך team.py: דיווחי הסוכנים, היומנים והקבצים שהם ייצרו.</footer>
<script type="application/json" id="team-data">{agents_json(d)}</script>
{JS}
{LIVE_JS}
</body>
</html>
"""


def build(client_dir, hub_dir, thumb):
    d = team.collect(client_dir)
    out = hub_dir / "team.html"
    out.write_text(render(d, client_dir, hub_dir, thumb), encoding="utf-8")
    return out, d
