# חדר הצוות - clients/<לקוח>/hub/team.html. נבנה מ-build_hub.py, לצד דף הבית. מקומי בלבד, לעולם לא ב-public/.
# שלוש תצוגות בטאבים על אותם נתונים (team.py): המשרד, הלוח, קו הייצור. מתן בחר בכולן ב-02/11/2026.
# כלל: כל מה שמוצג נגזר מנתון אמיתי. מסלול בין סוכנים מצויר רק כשיש תוצרים שלהם לאותה חבילה באותו יום.
# הטאב האחרון נזכר בדפדפן (localStorage, אם זמין), ואפשר לפתוח ישר: team.html#board.
# שכבה חיה (04/11/2026, live/): כשהדף מוגש משרת ה-hub, LIVE_JS שואל את /api/live כל 3 שניות ומעדכן במקום את
# הסטטוס, "עכשיו: ..." והפיד, ושולח משימות לביצוע ל-/api/commands (ה-runner במק). בלי השרת - הדף נשאר סטטי כמו קודם.

import datetime as dt
import html
import json
import os
from pathlib import Path

import team
import team_art

esc = lambda s: html.escape(str(s or ""), quote=True)
NB = " "
IMG = (".jpg", ".jpeg", ".png", ".webp")
LINE = ["social", "copywriter", "creative", "video", "landing-builder", "campaigner", "analyst"]
ACTIVE = ("running", "organic", "paused", "draft")


def chip(state, label=None, small=False):
    return (f'<span class="st st-{state}{" sm" if small else ""}"><svg aria-hidden="true"><use href="#i-{state}"/></svg>'
            f'{esc(label or team.STATE_LABELS[state])}</span>')


def avatar(aid, size, cls="av"):
    return f'<svg class="{cls}" width="{size}" height="{size}" aria-hidden="true"><use href="#av-{aid}"/></svg>'


# =====================================================================
# המשרד
# =====================================================================
# שמונה עמדות: שורה אחורית = תוכן והפקה, שורה קדמית = הנהלה, השקה ומדידה. סוכן חדש בלי עמדה מופיע ברשימה שמתחת.
SLOTS = {"social": (0, 0), "copywriter": (1, 0), "creative": (2, 0), "video": (3, 0),
         "manager": (0, 1), "landing-builder": (1, 1), "campaigner": (2, 1), "analyst": (3, 1)}
ZONES = [((0, 1), 0, "#E6F9FB"), ((2, 3), 0, "#FFF3EB"), ((0, 0), 1, "#EEF1F3"), ((1, 2), 1, "#E6F9FB"), ((3, 3), 1, "#FFF3EB")]
S, OX, OY, VW, VH = 200, 712, 162, 1120, 710   # OY/VH הוגדלו ב-20 כדי לפנות מקום לתפקיד מתחת לשם (03/11)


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
    svg = [f'<polygon points="{poly([P(-m, -m), P(-m, 1 + m), P(3 + m, 1 + m), P(3 + m, -m)])}" fill="#F5F7F8" stroke="#DDE3E6" stroke-width="1.5"/>']
    for k in range(1, 4):
        (x1, y1), (x2, y2) = P(k - .5, -m), P(k - .5, 1 + m)
        svg.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#E7ECEE"/>')
    (x1, y1), (x2, y2) = P(-m, .5), P(3 + m, .5)
    svg.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#E7ECEE"/>')
    for (a0, a1), b, fill in ZONES:
        svg.append(f'<polygon points="{poly([P(a0 - r, b - r), P(a0 - r, b + r), P(a1 + r, b + r), P(a1 + r, b - r)])}" fill="{fill}"/>')
    q = .3
    for aid, (a, b) in SLOTS.items():
        hide = "" if aid == selected else ' style="display:none"'
        svg.append(f'<polygon class="rug" data-for="{aid}"{hide} points="{poly([P(a - q, b - q), P(a - q, b + q), P(a + q, b + q), P(a + q, b - q)])}" '
                   f'fill="#EA591B" fill-opacity=".10" stroke="#EA591B" stroke-width="2"/>')
    for (a, b) in ((-.35, 1.35), (3.35, -.35)):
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


def office_tags(d, selected):
    out = ""
    for a in d["agents"]:
        if a["id"] not in SLOTS:
            continue
        x, y = P(*SLOTS[a["id"]], 0)
        sel = a["id"] == selected
        out += (f'<button type="button" class="tag{" sel" if sel else ""}" data-agent="{a["id"]}" aria-pressed="{str(sel).lower()}" '
                f'aria-label="{esc(a["name"])}, {esc(a["title"])}: {esc(a["state_label"])}" '
                f'style="left:{x / VW * 100:.2f}%;top:{(y - 148) / VH * 100:.2f}%">'
                f'<span class="nm"><b>{esc(a["name"])}</b><small>{esc(a["role"])}</small></span>'
                f'{chip(a["state"], small=True)}</button>')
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
    return (f'<div class="o-grid"><div class="o-stage"><div class="o-fit" id="o-fit"><div class="o-office">'
            f'{office_svg(d, selected, trail)}{office_tags(d, selected)}</div></div>{legend}'
            f'<p class="o-help">לוחצים על דמות כדי לראות מה היא עשתה ומה מחכה לך.</p>'
            f'<ul class="o-roster" aria-label="הצוות">{roster}</ul></div>'
            f'<aside class="o-side" aria-label="הסוכן שנבחר">{panels}</aside></div>')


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
    return (f'<div class="wrap b-body"><p class="b-say">{esc(say)}</p>{need}'
            f'<section class="b-roster" aria-labelledby="b-rs"><h2 id="b-rs">הצוות</h2>'
            f'<table><thead><tr><th scope="col">מי</th><th scope="col">מצב</th><th scope="col">תוצר אחרון</th>'
            f'<th scope="col">14 ימים אחרונים</th></tr></thead><tbody>{rows}</tbody></table>'
            f'<p class="note">"בהפסקת קפה" = הסוכן עוד לא דיווח מצב ישיר. התוצר האחרון והימים נלקחים מהקבצים שהוא ייצר.</p></section></div>')


# =====================================================================
# קו הייצור
# =====================================================================
def work_items(d, client_dir):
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


def post_box(d):
    """פנייה חדשה לאיתן - שורה כמו "מה חדש?" ברשתות (מתן ביקש 04/11). רק כשהשכבה החיה עובדת; בלעדיה - התיבה שלמטה.
    מעליה שורת הסוכנים (מתן, 04/11): אייקון לכל סוכן, מונה אדום למי שמחכה לתשובה, לחיצה פותחת את חלון השיחה איתו."""
    agents = "".join(
        f'<button type="button" class="ag" role="listitem" data-chat="{a["id"]}" aria-label="שיחה עם {esc(a["name"])}">{avatar(a["id"], 48)}'
        f'<span class="badge" data-need-agent="{a["id"]}" hidden></span><small>{esc(a["name"])}</small></button>' for a in d["agents"])
    return f"""<section class="wrap post" id="post" aria-labelledby="post-t" data-live-only hidden>
<h2 class="sr" id="post-t">פנייה חדשה לאיתן</h2>
<div class="ag-row" role="list" aria-label="הצוות - לחיצה פותחת שיחה">{agents}</div>
<form class="post-row" id="post-form">{avatar("manager", 48)}
<label class="sr" for="post-text">מה צריך מאיתן</label>
<textarea id="post-text" rows="1" placeholder="מה צריך מאיתן היום?"></textarea>
<button type="submit" class="btn"><svg aria-hidden="true"><use href="#i-send"/></svg>שליחה</button></form>
<div class="post-foot"><p class="hint" id="post-st" role="status">איתן ינתב לצוות. כל פנייה כאן פותחת שיחה חדשה. בלי פעולות בתשלום או בפרסום - אלה רק בסשן במק.</p>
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


LEAD_STATUS = {"new": "חדש", "replied": "נענה", "quote": "הצעה", "won": "נסגר", "lost": "לא רלוונטי"}


def view_leads():
    """טאב "לידים" (docs/leads.md): פניות מדפי הנחיתה ומהזנה ידנית. המילוי מהשכבה החיה (GET /api/leads) - מהקובץ אין מה להראות."""
    chips = '<button type="button" class="chip" data-status="open" aria-pressed="true">פתוחים</button>' + "".join(
        f'<button type="button" class="chip" data-status="{k}" aria-pressed="false">{v}</button>' for k, v in LEAD_STATUS.items()
    ) + '<button type="button" class="chip" data-status="" aria-pressed="false">הכל</button>'
    return f"""<div class="wrap ld-body">
<p class="note" data-live-off>הלידים מוצגים רק אונליין (hub.madpesa.co.il), אחרי כניסה. כאן, מהקובץ, אין מה להראות.</p>
<div class="ld-live" data-live-only hidden>
<details class="ld-add-wrap"><summary>להוסיף פנייה ידנית (הגיעה ישר לוואטסאפ או לטלפון, בלי דף נחיתה)</summary>
<form class="ld-add" id="ld-add"><label>שם<input type="text" id="ld-name" autocomplete="off"></label>
<label>טלפון<input type="tel" id="ld-phone" dir="ltr" inputmode="tel" autocomplete="off"></label>
<label>קמפיין<input type="text" id="ld-camp" list="ld-camps" dir="ltr" placeholder="למשל hitech-tshirts-a" autocomplete="off"><datalist id="ld-camps"></datalist></label>
<label>הערה<input type="text" id="ld-note"></label><button type="submit" class="btn"><svg aria-hidden="true"><use href="#i-leads"/></svg>הוספה</button></form>
<p class="hint" id="ld-add-msg" role="status"></p></details>
<div class="ld-filters"><div class="seg" id="ld-view" role="group" aria-label="תצוגה"><button type="button" data-view="board" aria-pressed="false"><svg aria-hidden="true"><use href="#i-board"/></svg>לוח</button><button type="button" data-view="list" aria-pressed="true"><svg aria-hidden="true"><use href="#i-list"/></svg>רשימה</button></div><div class="chips" id="ld-status" role="group" aria-label="סינון לפי מצב">{chips}</div>
<label class="to">קמפיין <select id="ld-campaign"><option value="">כל הקמפיינים</option></select></label></div>
<p class="ld-sum" id="ld-sum" role="status"></p>
<div class="ld-list" id="ld-list" aria-live="polite"></div>
<button type="button" class="btn ghost ld-more" id="ld-more" hidden>להציג עוד</button>
<p class="note">המצב משתנה בבורר שבכרטיס; בלוח במחשב אפשר גם לגרור כרטיס לעמודה, ובטלפון מחליקים בין העמודות. קוד הפנייה מופיע בסוף הודעת הוואטסאפ של הלקוח - ככה מתאימים שיחה לכרטיס. סכומי עסקאות נשארים כאן בלבד, מאחורי הכניסה.</p>
</div></div>"""


# =====================================================================
CSS = """
:root{--brand:#13ABBD;--b600:#0098A8;--b700:#007D8C;--b800:#066573;--b50:#E6F9FB;--b100:#C2F0F4;
--accent:#EA591B;--a700:#C44000;--a50:#FFF3EB;--ink:#181B1E;--soft:#3B4146;--muted:#687077;--line:#DDE3E6;--surface:#F5F7F8;--white:#fff}
*{box-sizing:border-box;margin:0;padding:0}html{color-scheme:light}
body{font-family:"Heebo","Assistant",-apple-system,"Segoe UI",Arial,sans-serif;font-size:16px;line-height:1.55;color:var(--ink);background:var(--white);-webkit-font-smoothing:antialiased}
a{color:var(--b700)}button,select,textarea,input{font:inherit;color:inherit}[hidden]{display:none!important}
:focus-visible{outline:3px solid var(--b700);outline-offset:2px;border-radius:6px}
.sr{position:absolute;inline-size:1px;block-size:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.skip-link{position:absolute;inset-inline-start:16px;top:-60px;background:#fff;padding:8px 12px;z-index:9;border-radius:8px}.skip-link:focus{top:12px}
.wrap{max-inline-size:1360px;margin-inline:auto;padding-inline:24px}
.st{display:inline-flex;align-items:center;gap:6px;font-size:14px;font-weight:500;line-height:1;padding:6px 10px 6px 12px;border-radius:999px;white-space:nowrap;border:1px solid transparent}
.st svg{inline-size:15px;block-size:15px;flex:none}.st.sm{font-size:13px;padding:4px 8px 4px 10px}
.st-working{background:var(--b50);color:var(--b700);border-color:var(--b100)}
.st-waiting{background:var(--a50);color:var(--a700);border-color:#F8C9B0}
.st-done{background:#fff;color:var(--b700);border-color:var(--line)}
.st-failed{background:var(--a700);color:#fff}
.st-idle{background:var(--surface);color:var(--soft)}
.st-unknown{background:#fff;color:var(--muted);border:1px dashed #AEB7BD}
.note{font-size:13px;color:var(--muted);margin-block-start:10px}
/* ---- כותרת וטאבים ---- */
.hq-top{display:flex;flex-wrap:wrap;align-items:center;gap:10px 28px;padding-block:20px 14px}
.hq-top h1{font-size:26px;font-weight:900;letter-spacing:-.01em}
.pulse{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:15px;color:var(--soft)}.pulse b{font-size:19px;color:var(--ink);margin-inline-end:4px}
.pulse .w b{color:var(--a700)}.hq-top .home{font-size:15px;margin-inline-start:14px}.hq-top .upd+.home{margin-inline-start:auto}.hq-top .upd{font-size:13px;color:var(--muted)}
.tabs{display:flex;gap:4px;border-block-end:1px solid var(--line)}
.tabs button{display:inline-flex;align-items:center;gap:8px;min-block-size:48px;padding:0 16px;border:0;background:none;cursor:pointer;
font-size:16px;font-weight:500;color:var(--soft);border-block-end:3px solid transparent;margin-block-end:-1px;transition:color .15s,border-color .15s}
.tabs button svg{inline-size:20px;block-size:20px}.tabs button:hover{color:var(--ink)}
.tabs button[aria-selected=true]{color:var(--ink);font-weight:800;border-color:var(--accent)}
/* ---- המשרד ---- */
.o-grid{display:grid;grid-template-columns:minmax(0,1fr) 360px;max-inline-size:1360px;margin-inline:auto}
.o-stage{background:linear-gradient(#FBFCFC,#F0F4F5);padding:16px 16px 18px;border-inline-end:1px solid var(--line)}
.o-fit{position:relative;overflow:hidden;inline-size:100%;block-size:calc(710px * var(--k,1))}
.o-office{position:absolute;top:0;left:var(--x,0);inline-size:1120px;block-size:710px;transform:scale(var(--k,1));transform-origin:0 0}
.floor{display:block;inline-size:1120px;block-size:710px}
.tag{position:absolute;transform:translateX(-50%);display:flex;flex-direction:column;align-items:center;gap:4px;background:none;border:0;cursor:pointer;padding:4px;border-radius:12px}
.tag .nm{display:flex;flex-direction:column;align-items:center;background:#fff;padding:3px 12px 4px;border-radius:12px;
box-shadow:0 1px 0 var(--line),0 0 0 1px var(--line);transition:background .15s,color .15s}
.tag .nm b{font-size:15px;font-weight:800;line-height:1.2}.tag .nm small{font-size:12.5px;line-height:1.25;color:var(--muted);font-weight:500}
.tag.sel .nm{background:var(--ink);color:#fff;box-shadow:none}.tag.sel .nm small{color:#C9D1D5}
.tag:hover .nm{box-shadow:0 0 0 2px var(--b100)}
.feed .role{font-size:12px;color:var(--muted);font-weight:500}
.o-legend{max-inline-size:1120px;margin:4px auto 0;font-size:14px;color:var(--soft);display:flex;gap:10px;align-items:center}
.o-legend i{inline-size:34px;border-block-start:3px dotted var(--brand);flex:none}
.o-help{max-inline-size:1120px;margin:4px auto 0;font-size:13px;color:var(--muted)}
.o-roster{display:none;list-style:none;margin-block-start:10px}
.o-roster button{display:flex;gap:10px;align-items:center;inline-size:100%;padding-block:8px;border:0;border-block-end:1px solid var(--line);background:none;cursor:pointer;text-align:start}
.o-roster .av{border-radius:12px;background:#fff;flex:none}.o-roster b{font-size:16px;font-weight:800;margin-inline-end:auto}
.o-roster b span{font-size:13px;color:var(--muted);display:block;font-weight:400}
.o-side{padding:22px;background:#fff}
.o-panel .who{display:flex;gap:14px;align-items:center}.o-panel .big{border-radius:20px;background:var(--surface);flex:none}
.o-panel h2{font-size:26px;font-weight:900;line-height:1.1}.o-panel .who p{color:var(--muted);font-size:15px;margin-block:2px 8px}
.o-panel h3{font-size:15px;font-weight:700;margin-block:18px 6px}.o-panel .camp{font-size:15px;margin-block-start:14px}
.o-panel .desc{font-size:14px;color:var(--soft);margin-block-start:18px;padding-block-start:12px;border-block-start:1px solid var(--line)}
.waits{list-style:none;display:grid;gap:8px}.waits li{border-inline-start:3px solid var(--accent);padding:6px 12px;background:var(--a50);border-radius:0 8px 8px 0}
.waits b{display:block;font-size:15px}.waits span{font-size:14px;color:var(--soft)}
.rec{list-style:none}.rec li{display:flex;justify-content:space-between;gap:10px;font-size:15px;padding-block:6px;border-block-end:1px solid var(--line)}
.rec time{color:var(--muted);font-size:13px;white-space:nowrap}
/* ---- הלוח ---- */
.b-body{padding-block:26px 8px}
.b-say{font-size:32px;font-weight:900;line-height:1.15;letter-spacing:-.015em;max-inline-size:24ch;margin-block-end:24px}
.b-need{margin-block-end:28px}.b-need h2,.b-roster h2,.hq-bottom h2{font-size:18px;font-weight:800;margin-block-end:10px}
.b-need ul{list-style:none;display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px}
.b-need li{display:flex;gap:12px;align-items:flex-start;padding:14px 16px;border:1px solid #F8C9B0;background:var(--a50);border-radius:12px}
.b-need .av{flex:none;border-radius:50%;background:#fff}.b-need b{display:block;font-size:16px}.b-need span{font-size:14px;color:var(--soft)}
.b-roster table{inline-size:100%;border-collapse:collapse}
.b-roster th{font-size:13px;font-weight:500;color:var(--muted);text-align:start;padding:0 10px 8px;border-block-end:1px solid var(--line)}
.b-roster td{padding:12px 10px;border-block-end:1px solid var(--line);vertical-align:middle}
.b-roster tr.waiting td:first-child{box-shadow:inset -3px 0 0 var(--accent)}
.person{display:flex;gap:12px;align-items:center}.person .av{flex:none;border-radius:14px;background:var(--surface)}
.person b{display:block;font-size:17px;font-weight:800;line-height:1.2}.person span{font-size:14px;color:var(--muted)}
.last{display:grid;grid-template-columns:auto 1fr;column-gap:10px;align-items:center;font-size:15px}
.last img{grid-row:span 2;inline-size:40px;block-size:50px;object-fit:cover;border-radius:6px}
.last time{font-size:13px;color:var(--muted)}.last span,.last time{grid-column:2}.muted{color:var(--muted)}
.strip{display:inline-grid;grid-auto-flow:column;gap:3px}.strip i{inline-size:10px;block-size:22px;border-radius:3px;background:#EDF1F2}
.strip .l1{background:var(--b100)}.strip .l2{background:var(--brand)}.strip .l3{background:var(--b800)}
/* ---- קו הייצור ---- */
.l-body{padding-block:22px 8px}
.l-head{display:flex;flex-wrap:wrap;gap:16px 32px;align-items:center;justify-content:space-between;margin-block-end:18px}
.l-head>p{color:var(--soft);max-inline-size:56ch}
.l-boss{display:flex;gap:14px;align-items:center;padding:12px 16px;border-radius:16px;background:var(--ink);color:#fff}
.l-boss .av{border-radius:14px;background:#2A2F33;flex:none}.l-boss b{font-size:18px;font-weight:800;display:block}
.l-boss span{font-size:14px;color:#C9D1D5;display:block;margin-block-end:6px}
.l-boss .st-unknown{background:transparent;color:#C9D1D5;border-color:#687077}
.l-line{border:1px solid var(--line);border-radius:20px;background:#fff;overflow:hidden}
.l-line table{inline-size:100%;border-collapse:separate;border-spacing:0;table-layout:fixed}
.l-line thead th{padding:16px 8px 14px;vertical-align:bottom;border-block-end:1px solid var(--line);background:var(--surface)}
.l-line thead th.you{inline-size:190px;background:var(--a50)}
.station{display:grid;justify-items:center;gap:4px;text-align:center}.station .av{border-radius:50%;background:#fff;box-shadow:0 0 0 1px var(--line)}
.station b{font-size:15px;font-weight:800;line-height:1.1}.station small{font-size:13px;color:var(--muted)}
.station .inbox{inline-size:44px;block-size:44px;border-radius:50%;display:grid;place-items:center;background:#fff;color:var(--a700);box-shadow:0 0 0 1px #F8C9B0}
.station .inbox svg{inline-size:22px;block-size:22px}
.l-line th.item{inline-size:210px;text-align:start;font-size:13px;font-weight:500;color:var(--muted);padding-inline:16px}
.l-line tbody th{text-align:start;padding:14px 16px;font-size:16px;font-weight:800;line-height:1.25;border-block-end:1px solid var(--line)}
.l-line tbody th small{display:block;font-weight:400;color:var(--muted);font-size:13px;margin-block-start:2px}
.l-line td{padding:12px 8px;text-align:center;border-block-end:1px solid var(--line);position:relative;font-size:14px;line-height:1.3}
.l-line tbody tr:last-child>*{border-block-end:0}
.l-line td.ok svg{inline-size:18px;block-size:18px;color:var(--b700);display:block;margin:0 auto 4px}
.l-line td.ok time{display:block;font-size:12.5px;color:var(--muted);margin-block-start:2px}
.l-line td.na span{color:#B5BDC3}
.l-line td.na::before,.l-line td.ok::before{content:"";position:absolute;inset-block-start:50%;inset-inline:0;border-block-start:2px solid #EDF1F2}
.l-line td>*{position:relative}.l-line td.ok>*{background:#fff;padding-inline:4px}
.l-line td.end{background:var(--a50)}.l-line td.end.calm{background:#fff}.l-line td.end .st{white-space:normal;line-height:1.25;text-align:start}
.l-line td.empty{padding:28px;color:var(--muted)}
/* ---- פיד ותיבה ---- */
.hq-bottom{display:grid;grid-template-columns:minmax(0,680px);justify-content:center;gap:40px;padding-block:32px 40px;border-block-start:1px solid var(--line);margin-block-start:28px}
body[data-tab=leads] .hq-bottom{display:none}
.bell{position:relative;inline-size:44px;block-size:44px;border-radius:12px;border:1px solid var(--line);background:#fff;cursor:pointer;display:grid;place-items:center;color:var(--soft)}
.bell:hover{background:var(--surface)}.bell svg{inline-size:20px;block-size:20px}.bell .badge{position:absolute;inset-block-start:-7px;inset-inline-end:-7px;margin:0;border:2px solid #fff}
.drawer.fd{inset-inline-start:auto;inset-inline-end:0}
.ag-row{display:flex;gap:4px;overflow-x:auto;padding:4px 2px 10px;scrollbar-width:none}.ag-row::-webkit-scrollbar{display:none}
.ag{position:relative;display:grid;justify-items:center;gap:2px;background:none;border:0;cursor:pointer;padding:6px;border-radius:12px;min-inline-size:66px;color:var(--soft);font:inherit}
.ag:hover{background:var(--surface)}.ag .av{border-radius:50%;background:var(--surface)}.ag small{font-size:12.5px;font-weight:700;white-space:nowrap}
.ag .badge{position:absolute;inset-block-start:2px;inset-inline-end:8px;margin:0;border:2px solid #fff}
.feed{list-style:none}.ev{display:flex;gap:10px;align-items:flex-start;padding-block:10px;border-block-end:1px solid var(--line)}
.ev:last-child{border:0}.ev .av{flex:none;border-radius:50%;background:var(--surface)}.ev p{font-size:15px;line-height:1.45}
.ev time{font-size:13px;color:var(--muted)}.ev.alert p b{color:var(--a700)}
.sys{inline-size:28px;block-size:28px;border-radius:50%;display:grid;place-items:center;background:var(--a50);color:var(--a700);flex:none}.sys svg{inline-size:16px;block-size:16px}
.sys.me{background:var(--b50);color:var(--b700)}
.composer{display:grid;gap:10px;background:var(--surface);border-radius:16px;padding:18px;align-self:start}
.composer h2{margin:0}.kind{display:flex;gap:16px;font-size:15px}.kind input{accent-color:var(--b700);margin-inline-end:4px}
.composer textarea{inline-size:100%;border:1px solid #AEB7BD;border-radius:10px;padding:10px 12px;resize:vertical;min-block-size:80px;background:#fff}
.composer textarea:focus{border-color:var(--b700)}
.actions{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.to{font-size:15px;color:var(--soft);margin-inline-end:auto}
.to select{border:1px solid var(--line);border-radius:8px;padding:8px;background:#fff;margin-inline-start:6px;min-block-size:44px}
.btn{display:inline-flex;align-items:center;gap:8px;min-block-size:44px;padding:0 18px;border-radius:10px;border:0;background:var(--b700);color:#fff;font-weight:700;cursor:pointer;transition:background .18s}
.btn:hover{background:var(--b800)}.btn svg{inline-size:18px;block-size:18px}
.btn.ghost{background:#fff;color:var(--b700);border:1px solid var(--line)}.btn.ghost:hover{background:var(--b50)}
.hint{font-size:13px;color:var(--muted)}
footer{font-size:13px;color:var(--muted);padding-block:0 28px}
/* ---- מחכה לך: חלון צף (מתן ביקש 04/11 - לא בראש הדף) + כרטיסים לפי סקיצה א׳ ---- */
.need-open{background:none;border:0;cursor:pointer;padding:4px 8px;margin:-4px -8px;border-radius:10px;color:inherit;font-size:inherit}
.need-open:hover{background:var(--a50)}.need-open b{text-decoration:underline;text-underline-offset:3px;text-decoration-thickness:2px}
.need-fab{position:fixed;inset-block-end:20px;inset-inline-end:20px;z-index:20;display:inline-flex;align-items:center;gap:8px;min-block-size:48px;padding:0 18px;
border-radius:999px;border:0;background:var(--accent);color:#fff;font-weight:800;font-size:16px;cursor:pointer;box-shadow:0 6px 18px rgba(24,27,30,.22)}
.need-fab:hover{background:var(--a700)}.need-fab svg{inline-size:20px;block-size:20px}
.d-scrim{position:fixed;inset:0;background:rgba(24,27,30,.38);z-index:30}
.drawer{position:fixed;inset-block:0;inset-inline-start:0;inline-size:min(480px,100%);background:#fff;z-index:31;display:flex;flex-direction:column;box-shadow:0 0 40px rgba(24,27,30,.25)}
.d-head{display:flex;flex-wrap:wrap;align-items:center;gap:4px 12px;padding:18px 20px 14px;border-block-end:1px solid var(--line)}
.d-head h2{font-size:22px;font-weight:900}.d-filter{font-size:14px;color:var(--soft);flex-basis:100%;order:3}
.d-close{margin-inline-start:auto;inline-size:44px;block-size:44px;border-radius:12px;border:1px solid var(--line);background:#fff;cursor:pointer;display:grid;place-items:center}
.d-close svg{inline-size:20px;block-size:20px}.d-close:hover{background:var(--surface)}
.d-body{overflow-y:auto;padding:16px 20px 28px;display:grid;gap:18px;align-content:start;overscroll-behavior:contain}
.d-sec h3{font-size:15px;font-weight:700;margin-block-end:8px;color:var(--soft)}
.d-list{list-style:none;display:grid;gap:10px}.d-list li{display:flex;gap:12px;align-items:flex-start;padding:14px;border:1px solid #F8C9B0;background:var(--a50);border-radius:14px}
.d-list .av{border-radius:50%;background:#fff;flex:none}.d-list b{display:block;font-size:16px}.d-list span{display:block;font-size:14px;color:var(--soft);margin-block-end:10px}
.d-empty{color:var(--muted);text-align:center;padding-block:30px}
.linkbtn{background:none;border:0;color:var(--b700);font-weight:700;cursor:pointer;padding:2px 0;text-decoration:underline;text-underline-offset:3px}
.b-need .linkbtn{display:block;margin-block-start:6px;min-block-size:32px}
.p-asks{margin-block-start:14px;inline-size:100%;justify-content:center;background:var(--accent)}.p-asks:hover{background:var(--a700)}
body.noscroll{overflow:hidden}
.p-chat{margin-block-start:10px;inline-size:100%;justify-content:center}
/* ---- פנייה חדשה לאיתן (04/11) ---- */
.post{margin-block:6px 14px}
.post-row{display:flex;gap:12px;align-items:center;padding:12px 14px;background:#fff;border:1px solid var(--line);border-radius:16px;box-shadow:0 2px 10px rgba(24,27,30,.06)}
.post-row:focus-within{border-color:var(--b700)}
.post-row .av{flex:none;border-radius:50%;background:var(--surface)}
.post-row textarea{flex:1;min-inline-size:0;border:0;background:var(--surface);border-radius:999px;padding:12px 18px;font:inherit;font-size:16px;resize:none;line-height:1.45;max-block-size:160px}
.post-row textarea:focus{outline:2px solid var(--b700);outline-offset:1px}
.post-row textarea.multi{border-radius:14px}
.post-foot{display:flex;flex-wrap:wrap;align-items:center;gap:8px 16px;padding:8px 6px 0}
.post-foot .hint{flex:1;min-inline-size:220px}.post-foot .hint.ok{color:var(--b800)}.post-foot .hint.err{color:var(--a700)}
.post-foot .btn{min-block-size:40px}
@media (max-width:620px){.post-row{flex-wrap:wrap}.post-row textarea{flex-basis:calc(100% - 64px)}.post-row .btn{inline-size:100%;justify-content:center}}
/* ---- חלון שיחה (כמו וואטסאפ, 04/11) ---- */
.chat{position:fixed;inset-block-end:20px;inset-inline-end:20px;z-index:33;inline-size:min(440px,calc(100% - 40px));block-size:min(660px,calc(100% - 40px));
display:flex;flex-direction:column;background:#fff;border-radius:18px;overflow:hidden;box-shadow:0 12px 40px rgba(24,27,30,.28)}
#c-scrim{z-index:32}
.c-head{display:flex;gap:12px;align-items:center;padding:12px 14px;background:var(--b800);color:#fff}
.c-head .av{border-radius:50%;background:#fff;flex:none}.c-head b{display:block;font-size:17px;line-height:1.2}.c-head span{font-size:13px;color:var(--b100)}
.c-head .d-close{background:transparent;border-color:rgba(255,255,255,.35);color:#fff}.c-head .d-close:hover{background:rgba(255,255,255,.12)}
.c-body{list-style:none;flex:1;overflow-y:auto;padding:16px 14px;display:flex;flex-direction:column;gap:8px;background:var(--surface);overscroll-behavior:contain}
.c-body li{max-inline-size:84%;padding:8px 12px 6px;border-radius:14px;font-size:15px;line-height:1.5;white-space:pre-wrap;overflow-wrap:anywhere;box-shadow:0 1px 0 rgba(24,27,30,.06)}
.c-body .ag{align-self:flex-start;background:#fff;border-start-start-radius:4px}
.c-body .me{align-self:flex-end;background:var(--b50);border:1px solid var(--b100);border-start-end-radius:4px}
.c-body .ag.wait{border-inline-start:3px solid var(--accent)}.c-body .ag.bad{background:var(--a50);color:var(--a700)}
.c-body time{display:block;font-size:11.5px;color:var(--muted);margin-block-start:2px;text-align:end}
.c-body .sys{align-self:center;inline-size:auto;block-size:auto;display:block;text-align:center;max-inline-size:none;background:none;box-shadow:none;font-size:13px;color:var(--muted);padding:2px 8px}
.c-body .typing{align-self:flex-start;background:#fff;color:var(--b700);font-weight:700}
.c-foot{display:flex;gap:8px;align-items:flex-end;padding:10px 12px;border-block-start:1px solid var(--line);background:#fff}
.c-foot textarea{flex:1;border:1px solid #AEB7BD;border-radius:20px;padding:10px 14px;resize:none;max-block-size:140px;background:#fff;line-height:1.4}
.c-foot textarea:focus{border-color:var(--b700);outline:none}.c-send{inline-size:44px;padding:0;border-radius:50%;justify-content:center;flex:none}
.c-hint{font-size:12px;color:var(--muted);padding:0 14px 10px;background:#fff}
@media (max-width:620px){.chat{inset:0;inline-size:100%;block-size:100%;border-radius:0}}
.asks-grid{display:grid;gap:14px}
.ask{border:1px solid #F8C9B0;border-radius:16px;background:#fff;overflow:hidden}
.ask .hd{display:flex;gap:12px;align-items:center;padding:14px 16px;background:var(--a50)}.ask .hd .av{border-radius:50%;background:#fff;flex:none}
.ask .hd b{display:block;font-size:16px;line-height:1.25}.ask .hd span{font-size:13px;color:var(--soft)}
.ask .hd time{margin-inline-start:auto;font-size:12.5px;color:var(--muted);white-space:nowrap;align-self:flex-start}
.ask .bd{padding:14px 16px;display:grid;gap:12px}.ask .bd>p{font-size:15px;color:var(--soft);white-space:pre-line}
.ask .src{font-size:13px;color:var(--muted)}
.ask .row{display:flex;gap:8px;flex-wrap:wrap}.ask .row .btn{flex:1;justify-content:center}
.ask .btn.no{background:#fff;color:var(--a700);border:1px solid #F8C9B0}.ask .btn.no:hover{background:var(--a50)}
.ask .btn.dark{background:var(--ink)}.ask .btn.dark:hover{background:#000}
.ask .q{display:grid;gap:8px;padding-block:12px;border-block-start:1px solid var(--line)}.ask .q:first-child{border:0;padding-block-start:0}
.ask .q b{font-size:15px}.ask .q p{font-size:14px;color:var(--soft)}.ask .q .n{color:var(--muted);font-weight:500;margin-inline-end:6px}
.ask .q.got{opacity:.75}.ask .q.got .val{font-size:14px;color:var(--b800);font-weight:700}
.ask input[type=text],.ask textarea{inline-size:100%;border:1px solid #AEB7BD;border-radius:10px;padding:9px 12px;background:#fff;resize:vertical}
.ask input[type=text]:focus,.ask textarea:focus{border-color:var(--b700);outline:none}
.chips{display:flex;flex-wrap:wrap;gap:8px}.chip{min-block-size:40px;padding:0 14px;border-radius:999px;border:1px solid var(--line);background:#fff;cursor:pointer;font-size:15px}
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
.cmds li{background:#fff;border:1px solid var(--line);border-radius:12px;padding:10px 12px;display:grid;gap:6px}
.cmds .hd{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.cmds .hd b{font-size:15px}
.cmds .hd time{font-size:12.5px;color:var(--muted);margin-inline-start:auto}.cmds .av{border-radius:50%;background:var(--surface)}
.cmds .pr{font-size:14px;color:var(--soft)}.cmds details summary{cursor:pointer;font-size:14px;color:var(--b700)}
.cmds pre{white-space:pre-wrap;font:inherit;font-size:14px;margin-block-start:6px}
.cmds .more{justify-self:start;background:none;border:0;color:var(--b700);font-weight:700;cursor:pointer;padding:4px 0;min-block-size:36px}
/* ---- לידים (04/11, docs/leads.md) ---- */
.ld-body{padding-block:22px 8px;display:grid;gap:14px}.ld-live{min-inline-size:0}   /* שהלוח הרחב לא ימתח את הדף */.ld-body .note{font-size:14px;color:var(--muted)}
.ld-add-wrap{border:1px solid var(--line);border-radius:14px;padding:12px 16px;background:var(--surface)}
.ld-add-wrap summary{cursor:pointer;font-weight:700;color:var(--b800);min-block-size:32px;display:flex;align-items:center}
.ld-add{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;align-items:end;margin-block-start:12px}
.ld-add label{display:grid;gap:4px;font-size:14px;color:var(--soft)}
.ld-add input{border:1px solid #AEB7BD;border-radius:10px;padding:9px 12px;min-block-size:44px;background:#fff;font:inherit}.ld-add input:focus{border-color:var(--b700);outline:none}
.ld-filters{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center}.ld-sum{font-size:15px;color:var(--soft);min-block-size:1.5em}
.ld-list{display:grid;gap:12px;grid-template-columns:repeat(auto-fill,minmax(300px,1fr))}.ld-empty{color:var(--muted);grid-column:1/-1;padding-block:20px;text-align:center}
.lead{border:1px solid var(--line);border-radius:12px;background:#fff;padding:10px 12px 9px;display:grid;gap:4px;align-content:start;font-size:14px;line-height:1.4}
.lead.st-new{border-color:#F8C9B0;background:var(--a50)}.lead.st-won{border-color:var(--b100);background:var(--b50)}.lead.st-lost{opacity:.6}
.lead .hd{display:flex;gap:8px;align-items:baseline}.lead .hd b{flex:1;min-inline-size:0;font-size:15px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.lead .hd time{font-size:12px;color:var(--muted);white-space:nowrap}
.lead .meta{display:flex;flex-wrap:wrap;gap:2px 8px;font-size:12.5px;color:var(--muted)}.lead code{font:inherit;font-weight:800;color:var(--b800);letter-spacing:.03em}
.lead .ct{font-size:14px}.lead .ct a{color:var(--b800);font-weight:600;text-decoration:none}.lead .ct a:hover{text-decoration:underline}
.lead .ms{font-size:13.5px;color:var(--soft);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.lead .nt{font-size:13px;color:var(--soft);border-inline-start:2px solid var(--line);padding-inline-start:8px}.lead .nt b{color:var(--ink);font-weight:700}
.lead .ft{display:flex;align-items:center;gap:10px;margin-block-start:4px}.lead .ft .ld-edit{margin-inline-start:auto;font-size:12.5px;color:var(--muted);text-decoration:none;font-weight:600}.lead .ft .ld-edit:hover{color:var(--b700)}
.stsel{appearance:none;-webkit-appearance:none;min-block-size:30px;padding:0 10px 0 26px;border:1px solid var(--line);border-radius:999px;background:#fff url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%233B4146' stroke-width='2.5' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E") no-repeat left 8px center/14px;font-size:13px;font-weight:700;color:var(--soft);cursor:pointer;max-inline-size:100%}
.stsel:focus{border-color:var(--b700);outline:none}.st-new .stsel{border-color:#F8C9B0;color:var(--a700)}.st-won .stsel{border-color:var(--b100);color:var(--b700)}
.lead .row{display:flex;gap:6px;flex-wrap:wrap}.lead input{flex:1;min-inline-size:110px;border:1px solid #AEB7BD;border-radius:8px;padding:6px 10px;min-block-size:38px;background:#fff;font:inherit;font-size:14px}.lead input:focus{border-color:var(--b700);outline:none}
.lead .row .btn{min-block-size:38px;padding:0 14px}.lead .msg{font-size:13px;color:var(--b700)}.lead .msg.err{color:var(--a700)}
.ld-more{justify-self:center;margin-block-start:4px}.hint.ok{color:var(--b800)}.hint.err{color:var(--a700)}
.badge{min-inline-size:22px;block-size:22px;padding:0 7px;border-radius:999px;background:var(--accent);color:#fff;font-size:13px;font-weight:800;display:inline-grid;place-items:center;margin-inline-start:6px}
.seg{display:inline-flex;border:1px solid var(--line);border-radius:999px;padding:3px;background:#fff}.seg button{display:inline-flex;align-items:center;gap:6px;min-block-size:34px;padding:0 14px;border:0;border-radius:999px;background:none;cursor:pointer;font-size:14.5px;font-weight:600;color:var(--soft)}.seg button svg{inline-size:16px;block-size:16px}.seg button[aria-pressed=true]{background:var(--ink);color:#fff}
.ld-list.kb{display:grid;grid-template-columns:none;grid-auto-flow:column;grid-auto-columns:max(230px,calc((100% - 48px) / 5));gap:12px;overflow-x:auto;overscroll-behavior-x:contain;scroll-snap-type:x proximity;padding-block-end:8px;align-items:start}
.kb-col{min-inline-size:0;background:var(--surface);border-radius:16px;padding:10px;display:grid;gap:10px;align-content:start;min-block-size:220px;scroll-snap-align:start;transition:box-shadow .15s,background .15s}
.kb-col.c-new{background:var(--a50)}.kb-col.c-won{background:var(--b50)}.kb-col.over{box-shadow:inset 0 0 0 2px var(--b700);background:var(--b100)}
.kb-h{display:flex;align-items:center;gap:8px;font-size:15px;font-weight:800;padding-inline:4px}.kb-h .n{margin-inline-start:auto;font-size:13px;font-weight:700;color:var(--soft);background:#fff;border-radius:999px;padding:1px 9px;border:1px solid var(--line)}
.kb .lead{min-inline-size:0;cursor:grab}.kb .lead .meta,.kb .lead .ct{overflow-wrap:anywhere}.kb .lead.st-new,.kb .lead.st-won{background:#fff}.kb .lead.dragging{opacity:.4}
.kb-empty{font-size:13.5px;color:var(--muted);text-align:center;padding-block:14px}.kb-more{justify-self:center;min-block-size:40px}
@media (max-width:980px){.ld-list{grid-template-columns:1fr}.ld-list.kb{grid-auto-columns:86vw;scroll-snap-type:x mandatory;margin-inline:-24px;padding-inline:24px;scroll-padding-inline:24px}.kb .lead{cursor:default}}
/* ---- מסכים צרים ---- */
@media (max-width:980px){
.o-grid{grid-template-columns:1fr}.o-stage{border:0;padding:8px 8px 14px}.o-roster{display:block}.o-help{display:none}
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
function fitOffice(){var f=document.getElementById('o-fit');if(!f||!f.clientWidth)return;var w=f.clientWidth,k=Math.min(1,w/1120);
f.style.setProperty('--k',k.toFixed(4));f.style.setProperty('--x',((w-1120*k)/2).toFixed(1)+'px');}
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
(function(){
if(!/^https?:$/.test(location.protocol))return;
var D=JSON.parse(document.getElementById('team-data').textContent),A={};D.agents.forEach(function(a){A[a.id]=a;});
var LBL={working:'עובד עכשיו',waiting:'מחכה לך',done:'סיים',failed:'נתקע',idle:'פנוי',unknown:'בהפסקת קפה'};
var CMD={pending:['idle','בתור'],running:['working','רץ עכשיו'],done:['done','בוצע'],failed:['failed','נכשל']};
var bar=document.getElementById('live-bar'),feed=document.getElementById('live-feed'),fw=document.getElementById('live-feed-wrap'),
cl=document.getElementById('live-cmds'),cw=document.getElementById('live-cmds-wrap'),rw=document.getElementById('task-resume-wrap'),
rs=document.getElementById('task-resume'),st=document.getElementById('task-status'),tx=document.getElementById('task-text'),
to=document.getElementById('task-to'),send=document.querySelector('#composer button[type=submit]'),upd=document.querySelector('.hq-top .upd');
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
function apply(d){var now=T(d.now);runnerOn=!!(d.runner&&d.runner.online);leadsTick(d);var by=renderAsks(d,now),rows={};postStatus(d);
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
if(upd)upd.textContent='עודכן: עכשיו';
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
fetch('/api/commands',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({agent:cAg,prompt:t,resume:cHas})})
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
fetch('/api/commands',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({agent:'manager',prompt:t,resume:false})})
.then(function(r){return r.json().catch(function(){return {};}).then(function(j){return {ok:r.ok,status:r.status,j:j};});})
.then(function(res){b.disabled=false;if(res.ok){pid=res.j.id;pt.value='';pt.style.height='auto';pt.classList.remove('multi');
postSay(runnerOn?'נשלח לאיתן - עוד רגע מתחיל. אפשר להמשיך איתו בשיחה.':'נשלח לאיתן - ירוץ כשהמק יתעורר.','ok');poll();}
else postSay(res.status===401?'צריך להתחבר מחדש - רעננו את הדף.':'לא נשלח: '+(res.j.error||('שגיאה '+res.status))+'.','err');})
.catch(function(){b.disabled=false;postSay('אין חיבור. נסו שוב בעוד רגע.','err');});});
window.teamSendCommand=function(p,btn){btn.disabled=true;st.textContent='שולח...';
fetch('/api/commands',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},
body:JSON.stringify({agent:p.to,prompt:(p.kind==='question'?'שאלה ממתן: ':'')+p.text,resume:rs.checked})})
.then(function(r){return r.json().catch(function(){return {};}).then(function(j){return {ok:r.ok,status:r.status,j:j};});})
.then(function(res){btn.disabled=false;
if(res.ok){var n=A[p.to];st.textContent='נשלח ל'+(n?n.name:'סוכן')+' (משימה '+res.j.id+'). '+(runnerOn?'זה רץ עכשיו - התשובה תופיע למטה.':'המק לא מחובר - זה ירוץ כשהוא יתעורר.');
tx.value='';rs.checked=false;tx.placeholder='למשל: תכינו פוסט על הכובעים החדשים לשבוע הבא';poll();}
else if(res.status===401){st.textContent='צריך להתחבר מחדש - רעננו את הדף.';}
else{st.textContent='לא נשלח: '+(res.j.error||('שגיאה '+res.status))+'.';}})
.catch(function(){btn.disabled=false;st.textContent='אין חיבור. נסו שוב בעוד רגע.';});};
/* ---- לידים (docs/leads.md): נטען כשהטאב נבחר, ואז כל 15 שניות כל עוד הוא גלוי; התג מ-/api/live ---- */
var LST={new:'חדש',replied:'נענה',quote:'הצעה',won:'נסגר',lost:'לא רלוונטי'},LKD={form:'טופס',whatsapp:'וואטסאפ',phone:'טלפון',manual:'ידני'},
ldL=document.getElementById('ld-list'),ldSum=document.getElementById('ld-sum'),ldSel=document.getElementById('ld-campaign'),ldSt=document.getElementById('ld-status'),
ldP=document.getElementById('p-leads'),ldB=document.getElementById('leads-badge'),ldAdd=document.getElementById('ld-add'),ldMore=document.getElementById('ld-more'),
ldF={status:'open',campaign:''},ldSig='',ldTimer=null,ldNew=null,ldPage=1,ldLast=null,LD_PAGE=30,LD_OPEN=['new','replied','quote'],
ldViewEl=document.getElementById('ld-view'),ldColPage={},LD_COL=25,ldDrag=null,
ldView=(function(){try{var v=localStorage.getItem('ld-view');if(v==='board'||v==='list')return v;}catch(x){}return window.matchMedia&&matchMedia('(min-width:981px)').matches?'board':'list';})();   /* ברירת מחדל: לוח במחשב, רשימה בטלפון; הבחירה נשמרת */
function ldVis(){return !!ldP&&!ldP.hidden&&document.visibilityState!=='hidden';}
function leadCard(l,now){var who=l.name||('פנייה ב'+(LKD[l.kind]||l.kind)),src=[l.slug!=='manual'?l.slug:'',l.campaign,l.utm_content].filter(Boolean);
var h='<article class="lead st-'+e(l.status)+'" data-lead="'+l.id+'" data-status="'+e(l.status)+'" draggable="true"><div class="hd"><b>'+e(who)+'</b><time datetime="'+e(l.created_at)+'">'+ago(l.created_at,now)+'</time></div>';
h+='<p class="meta"><code dir="ltr">'+e(l.code)+'</code><span>'+e(LKD[l.kind]||l.kind)+'</span>'+src.map(function(x){return '<span dir="ltr">'+e(x)+'</span>';}).join('')+'</p>';
var c=[];if(l.phone)c.push('<a href="tel:'+e(l.phone)+'" dir="ltr">'+e(l.phone)+'</a>');if(l.email)c.push('<a href="mailto:'+e(l.email)+'" dir="ltr">'+e(l.email)+'</a>');
if(c.length)h+='<p class="ct">'+c.join(' · ')+'</p>';if(l.message)h+='<p class="ms">'+e(l.message)+'</p>';
var money=l.status==='quote'||l.status==='won',has=l.note||l.deal_value_ils!=null,nt=[];
if(l.note)nt.push(e(l.note));if(l.deal_value_ils!=null)nt.push('<b>'+e(Number(l.deal_value_ils).toLocaleString('he-IL'))+' ₪</b>');
if(nt.length)h+='<p class="nt">'+nt.join(' · ')+'</p>';
h+='<div class="ft"><select class="stsel" data-move aria-label="מצב הפנייה">'+Object.keys(LST).map(function(k){return '<option value="'+k+'"'+(k===l.status?' selected':'')+'>'+LST[k]+'</option>';}).join('')+'</select>';
h+='<button type="button" class="linkbtn ld-edit" data-edit>'+(has?'עריכה':'הערה')+(money?' וסכום':'')+'</button></div>';
h+='<div class="row" data-fields hidden><input type="text" data-note value="'+e(l.note||'')+'" placeholder="הערה"><input type="number" inputmode="decimal" min="0" step="1" data-value value="'+e(l.deal_value_ils==null?'':l.deal_value_ils)+'" placeholder="סכום העסקה (₪)"'+(money?'':' hidden')+'><button type="button" class="btn ghost" data-save>שמירה</button></div><p class="msg" data-msg hidden></p></article>';return h;}
function ldBoard(items,now){var h='';Object.keys(LST).forEach(function(k){var col=items.filter(function(l){return l.status===k;}),shown=col.slice(0,LD_COL*(ldColPage[k]||1));
h+='<section class="kb-col c-'+k+'" data-status="'+k+'" aria-label="'+LST[k]+'"><h3 class="kb-h">'+LST[k]+'<span class="n">'+col.length+'</span></h3>'+(shown.length?shown.map(function(l){return leadCard(l,now);}).join(''):'<p class="kb-empty">ריק</p>')+(shown.length<col.length?'<button type="button" class="btn ghost kb-more" data-col="'+k+'">עוד '+(col.length-shown.length)+'</button>':'')+'</section>';});
ldL.innerHTML=h;ldMore.hidden=true;}
function ldRender(items,now){var sg=items.map(function(l){return l.id+l.status+(l.updated_at||'');}).join('|')+'#'+ldView+ldF.status+ldF.campaign+ldPage+JSON.stringify(ldColPage);if(sg===ldSig)return;ldSig=sg;
if(ldView==='board'){ldBoard(items,now);return;}
var shown=items.slice(0,LD_PAGE*ldPage);
ldL.innerHTML=shown.length?shown.map(function(l){return leadCard(l,now);}).join(''):'<p class="ld-empty">אין לידים '+(ldF.status==='open'?'פתוחים':ldF.status||ldF.campaign?'בסינון הזה':'עדיין')+'.</p>';
ldMore.hidden=shown.length>=items.length;ldMore.textContent='להציג עוד ('+(items.length-shown.length)+' נוספים)';}
function ldMatch(l){var st=ldView==='board'?'':ldF.status;   /* בלוח כל העמודות - הסינון לפי מצב לא רלוונטי */
return (st===''||(st==='open'?LD_OPEN.indexOf(l.status)>=0:l.status===st))&&(!ldF.campaign||l.campaign===ldF.campaign);}
function ldSetView(v,save){ldView=v;if(save){try{localStorage.setItem('ld-view',v);}catch(x){}}if(ldViewEl)ldViewEl.querySelectorAll('button').forEach(function(b){b.setAttribute('aria-pressed',String(b.dataset.view===v));});
if(ldSt)ldSt.hidden=v==='board';if(ldL)ldL.classList.toggle('kb',v==='board');ldSig='';ldDraw();}
if(ldViewEl)ldViewEl.addEventListener('click',function(ev){var b=ev.target.closest('button[data-view]');if(b&&b.dataset.view!==ldView)ldSetView(b.dataset.view,true);});
function ldDraw(){if(!ldLast)return;var now=T(ldLast.now),all=ldLast.items||[];ldCampaigns(all);var items=all.filter(ldMatch),nw=0,won=0;
all.forEach(function(l){if(l.status==='new')nw++;if(l.status==='won')won++;});
ldSum.textContent=all.length?items.length+' מוצגים · '+nw+' חדשים · '+won+' נסגרו · '+all.length+' סה"כ ב-90 הימים האחרונים':'עוד אין לידים.';ldRender(items,now);}
function ldCampaigns(all){var seen={};all.forEach(function(l){if(l.campaign)seen[l.campaign]=1;});var ks=Object.keys(seen).sort(),sg=ks.join('|');
if(sg===ldSel.dataset.sig)return;ldSel.dataset.sig=sg;var cur=ldSel.value;
ldSel.innerHTML='<option value="">כל הקמפיינים</option>'+ks.map(function(k){return '<option value="'+e(k)+'">'+e(k)+'</option>';}).join('');ldSel.value=cur;
var dl=document.getElementById('ld-camps');if(dl)dl.innerHTML=ks.map(function(k){return '<option value="'+e(k)+'">';}).join('');}
function loadLeads(){clearTimeout(ldTimer);if(!ldVis())return;
fetch('/api/leads?since=90&limit=300',{credentials:'same-origin',cache:'no-store'}).then(function(r){
if(r.status===401){ldSum.textContent='צריך להתחבר מחדש - רעננו את הדף.';return null;}
return r.json().catch(function(){return {};}).then(function(j){return r.ok?j:{error:j.error||('שגיאה '+r.status)};});})
.then(function(d){if(!d)return;if(d.error){ldSum.textContent=d.error;return;}ldLast=d;ldDraw();})
.catch(function(){ldSum.textContent='אין חיבור לשרת - מנסה שוב.';}).then(function(){if(ldVis())ldTimer=setTimeout(loadLeads,15000);});}
function leadsTick(d){if(ldB){ldB.hidden=!d.leads_new;ldB.textContent=d.leads_new||'';}if(d.leads_new!==ldNew){ldNew=d.leads_new;loadLeads();}}
var ldTab=document.getElementById('t-leads');if(ldTab)ldTab.addEventListener('click',function(){setTimeout(loadLeads,0);});
document.addEventListener('visibilitychange',function(){if(document.visibilityState==='visible')loadLeads();});
if(ldSt)ldSt.addEventListener('click',function(ev){var c=ev.target.closest('.chip');if(!c)return;ldSt.querySelectorAll('.chip').forEach(function(x){x.setAttribute('aria-pressed','false');});
c.setAttribute('aria-pressed','true');ldF.status=c.dataset.status||'';ldPage=1;ldDraw();});
if(ldSel)ldSel.addEventListener('change',function(){ldF.campaign=ldSel.value;ldPage=1;ldDraw();});
if(ldMore)ldMore.addEventListener('click',function(){ldPage++;ldDraw();});
if(ldL)ldSetView(ldView);
function ldSay(card,t,err){var m=card.querySelector('[data-msg]');m.hidden=!t;m.className='msg'+(err?' err':'');m.textContent=t;}
function saveLead(card,body){body.id=+card.dataset.lead;card.querySelectorAll('button').forEach(function(x){x.disabled=true;});ldSay(card,'שומר...');
fetch('/api/leads/update',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
.then(function(r){return r.json().catch(function(){return {};}).then(function(j){return {ok:r.ok,status:r.status,j:j};});})
.then(function(res){if(res.ok){var it=res.j.item;if(ldLast&&ldLast.items){var k=-1;ldLast.items.forEach(function(x,i){if(x.id===it.id)k=i;});if(k>=0)ldLast.items[k]=it;else ldLast.items.unshift(it);ldSig='';ldDraw();}
else{var x=document.createElement('div');x.innerHTML=leadCard(it,new Date());card.parentNode.replaceChild(x.firstChild,card);ldSig='';}loadLeads();poll();}
else{ldFail(card,res.status===401?'צריך להתחבר מחדש - רעננו את הדף.':'לא נשמר: '+(res.j.error||('שגיאה '+res.status)));}})
.catch(function(){ldFail(card,'אין חיבור. נסו שוב.');});}
function ldFail(card,t){card.querySelectorAll('button').forEach(function(x){x.disabled=false;});ldSay(card,t,true);if(ldView==='board')setTimeout(function(){ldSig='';ldDraw();},4000);}   /* בלוח: הכרטיס חוזר לעמודה שלו */
if(ldL)ldL.addEventListener('click',function(ev){var mr=ev.target.closest('.kb-more');if(mr){ldColPage[mr.dataset.col]=(ldColPage[mr.dataset.col]||1)+1;ldDraw();return;}
var card=ev.target.closest('.lead');if(!card)return;
var ed=ev.target.closest('[data-edit]');if(ed){var f=card.querySelector('[data-fields]');f.hidden=!f.hidden;if(!f.hidden)f.querySelector('input').focus();return;}
if(ev.target.closest('[data-save]')){var v=card.querySelector('[data-value]').value.trim();saveLead(card,{note:card.querySelector('[data-note]').value,deal_value_ils:v===''?null:v});}});
if(ldL){ldL.addEventListener('change',function(ev){var s=ev.target.closest('[data-move]');if(!s||!s.value)return;var cd=s.closest('.lead');if(s.value===cd.dataset.status)return;saveLead(cd,{status:s.value});});
/* גרירה בין עמודות (עכבר במחשב) */
ldL.addEventListener('dragstart',function(ev){var c=ev.target.closest('.lead');if(!c||ldView!=='board'){ev.preventDefault();return;}ldDrag=c;c.classList.add('dragging');try{ev.dataTransfer.setData('text/plain',c.dataset.lead);ev.dataTransfer.effectAllowed='move';}catch(x){}});
ldL.addEventListener('dragend',function(){if(ldDrag)ldDrag.classList.remove('dragging');ldDrag=null;ldL.querySelectorAll('.kb-col.over').forEach(function(c){c.classList.remove('over');});});
ldL.addEventListener('dragover',function(ev){var col=ev.target.closest('.kb-col');if(!col||!ldDrag)return;ev.preventDefault();try{ev.dataTransfer.dropEffect='move';}catch(x){}
if(!col.classList.contains('over')){ldL.querySelectorAll('.kb-col.over').forEach(function(c){c.classList.remove('over');});col.classList.add('over');}});
ldL.addEventListener('dragleave',function(ev){var col=ev.target.closest('.kb-col');if(col&&!col.contains(ev.relatedTarget))col.classList.remove('over');});
ldL.addEventListener('drop',function(ev){var col=ev.target.closest('.kb-col');if(!col||!ldDrag)return;ev.preventDefault();var card=ldDrag;ldDrag=null;col.classList.remove('over');card.classList.remove('dragging');
if(card.closest('.kb-col')===col)return;col.querySelector('.kb-h').insertAdjacentElement('afterend',card);saveLead(card,{status:col.dataset.status});});}
if(ldAdd)ldAdd.addEventListener('submit',function(ev){ev.preventDefault();var b=ldAdd.querySelector('button[type=submit]'),m=document.getElementById('ld-add-msg'),g=function(i){return document.getElementById(i).value.trim();};
var body={name:g('ld-name'),phone:g('ld-phone'),campaign:g('ld-camp'),note:g('ld-note')};
if(!body.name&&!body.phone){m.textContent='צריך לפחות שם או טלפון.';m.className='hint err';return;}b.disabled=true;m.textContent='שומר...';m.className='hint';
fetch('/api/leads/add',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
.then(function(r){return r.json().catch(function(){return {};}).then(function(j){return {ok:r.ok,status:r.status,j:j};});})
.then(function(res){b.disabled=false;if(res.ok){ldAdd.reset();m.textContent='נוסף. קוד הפנייה: '+res.j.item.code;m.className='hint ok';ldSig='';loadLeads();poll();}
else{m.textContent=res.status===401?'צריך להתחבר מחדש - רעננו את הדף.':'לא נשמר: '+(res.j.error||('שגיאה '+res.status))+'.';m.className='hint err';}})
.catch(function(){b.disabled=false;m.textContent='אין חיבור. נסו שוב.';m.className='hint err';});});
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
<style>{CSS}</style>
</head>
<body>
{team_art.sprite([a["id"] for a in d["agents"]])}
<a class="skip-link" href="#main">דלג לתוכן הראשי</a>
<header class="wrap hq-top"><h1>חדר הצוות</h1>
<p class="pulse"><button type="button" class="w need-open" data-open-asks=""><b id="pulse-w">{w}</b>מחכים לך</button><span><b id="pulse-k">{k}</b>עובדים עכשיו</span><span><b>{t}</b>עבדו היום</span></p>
<span class="upd">עודכן: {u.day}/{u.month} {u:%H:%M}</span><a class="home" href="/">דף השער</a><a class="home" href="studio.html">הסטודיו</a><a class="home" href="index.html">דף הבית</a>
<button type="button" class="bell" id="bell" aria-label="מה קרה לאחרונה"><svg aria-hidden="true"><use href="#i-waiting"/></svg><span class="badge" id="bell-n" hidden></span></button></header>
<p class="wrap live-bar" id="live-bar" role="status" hidden></p>
{post_box(d)}
<nav class="wrap tabs" role="tablist" aria-label="תצוגות של חדר הצוות">{tab("office", "המשרד")}{tab("board", "הלוח")}{tab("line", "קו הייצור")}{tab("leads", "לידים", '<span class="badge" id="leads-badge" hidden></span>')}</nav>
<main id="main">
<section id="p-office" role="tabpanel" aria-labelledby="t-office">{view_office(d)}</section>
<section id="p-board" role="tabpanel" aria-labelledby="t-board" hidden>{view_board(d, hub_dir, thumb)}</section>
<section id="p-line" role="tabpanel" aria-labelledby="t-line" hidden>{view_line(d, client_dir)}</section>
<section id="p-leads" role="tabpanel" aria-labelledby="t-leads" hidden>{view_leads()}</section>
<div class="wrap hq-bottom">{composer(d)}</div>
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
