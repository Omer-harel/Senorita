#!/usr/bin/env python3
"""
build_team.py - בונה את video/hf-team/index.html של סרטון "הצוות" (16:9, גרסה 2 - 90 שניות) מתוך שעון הקריינות.

הקריינות היא השעון: כל סצנה מתחילה רגע לפני שהשורה שלה נאמרת, והכתוביות מתפזרות על זמני השורה.
הזמנים ב-team-timings.json (הערכה, ואחרי יצירת הקריינות - הזמנים האמיתיים). כל טקסט על המסך מ-copy.md.
ארבע מערכות: פתיחה ומפת הצוות, הצוות בעבודה, חדר הצוות (צילומים אמיתיים מ-capture_ui.py), בלם החירום וסיום.

    python3 clients/Madpesa/campaigns/agents-explainer/video/build_team.py
"""
import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJ = HERE / "hf-team"
sys.path.insert(0, str(HERE.parents[4] / ".claude" / "skills" / "campaign-hub"))
from team_art import AVATARS  # הדמויות של חדר הצוות - אותן דמויות בסרטון
TIMINGS = json.loads((HERE / "team-timings.json").read_text(encoding="utf-8"))

LEAD = 0.4      # הסצנה נכנסת לפני שהשורה מתחילה
OVERLAP = 0.55  # הסצנה הקודמת נשארת מתחת לוויפ
NO_CAPTIONS = {"open", "end"}  # שם הטקסט על המסך הוא הקריינות עצמה

lines = TIMINGS["lines"]
order = [l["scene"] for l in lines]
starts = [0.0] + [round(l["start"] - LEAD, 2) for l in lines[1:]]
total = round(lines[-1]["end"] + TIMINGS["tail"], 2)
assert total <= 90, f"הסרטון ארוך מ-90 שניות ({total})"
S = dict(zip(order, starts))
L = {l["scene"]: l for l in lines}


def scene_end(name):
    i = order.index(name)
    return total if i == len(order) - 1 else round(starts[i + 1] + OVERLAP, 2)


def r(x):
    return round(x, 2)


js = []  # שורות ה-timeline


def tw(sel, frm, to, at):
    js.append(f'tl.fromTo("{sel}", {json.dumps(frm)}, {json.dumps(to)}, {r(at)});')


def to(sel, vars_, at):
    js.append(f'tl.to("{sel}", {json.dumps(vars_)}, {r(at)});')


def blur_in(sel, at, dur=0.5, y=0, x=0):
    tw(sel, {"opacity": 0, "filter": "blur(14px)", "y": y, "x": x},
       {"opacity": 1, "filter": "blur(0px)", "y": 0, "x": 0, "duration": dur, "ease": "power4.out"}, at)


# ---------- סצנות ----------

AGENTS = [  # מזהה סצנה, שם, תפקיד, דמות מחדר הצוות (copy.md)
    ("noa", "נועה", "קופירייטרית", "copywriter"), ("yael", "יעל", "קריאייטיבית", "creative"),
    ("omer", "עומר", "מפיק וידאו", "video"), ("tal", "טל", "דפי נחיתה", "landing-builder"),
    ("daniel", "דניאל", "קמפיינר", "campaigner"), ("roi", "רועי", "אנליסט", "analyst"),
    ("maya", "מאיה", "סושיאל", "social"),
]
HEAD = {
    "noa": ["תמיד", "שתי גרסאות"],
    "yael": ["רק מוצרים", "אמיתיים", "מהקטלוג"],
    "omer": ["רילים,", "מושן-גרפיקס", "וקריינות"],
    "tal": ["דף נחיתה", "לכל קמפיין"],
    "daniel": ["מתוכנית", "לקמפיין", "ב-Meta"],
    "roi": ["מי ניצח,", "ומה הלאה"],
    "maya": ["פייסבוק", "ואינסטגרם,", "כל שבוע"],
}
TONE = {  # רקע לכל סצנה - מתחלפים כדי שלא ייראו כמו כרטיסים זהים
    "open": "dark", "map": "dark", "noa": "dark", "yael": "teal", "omer": "dark", "tal": "light",
    "daniel": "dark", "roi": "light", "maya": "teal", "office": "dark", "compose": "light", "asks": "teal",
    "boardline": "dark", "brake": "dark", "end": "dark",
}


def text_col(name, kicker_html):
    head = "".join(f'<span id="{name}-h{i}">{html.escape(t)}</span>' for i, t in enumerate(HEAD[name]))
    return f'<div class="col"><div class="kicker" id="{name}-k">{kicker_html}</div><div class="head">{head}</div></div>'


def text_anim(name):
    t0, ls = S[name], L[name]["start"]
    tw(f"#{name}-k", {"opacity": 0, "x": -40}, {"opacity": 1, "x": 0, "duration": 0.45, "ease": "expo.out"}, t0 + 0.3)
    for i, _ in enumerate(HEAD[name]):
        blur_in(f"#{name}-h{i}", max(t0 + 0.45, ls - 0.05) + i * 0.12, y=18)


def kicker(name, role):
    return f'<i></i><b>{html.escape(name)}</b><em>{html.escape(role)}</em>'


def browser(inner, url=""):
    u = f'<div class="url" dir="ltr">{html.escape(url)}</div>' if url else ""
    return f'<div class="bar"><span></span><span></span><span></span>{u}</div><div class="view">{inner}</div>'


def avatar(agent_id, cls="av"):
    return f'<svg class="{cls}" viewBox="0 0 80 80">{AVATARS.get(agent_id, AVATARS["default"])}</svg>'


def words_in(sel_prefix, n, at, gap=0.067):
    """כותרת נכנסת מילה אחרי מילה מטשטוש (motion.md - 'per word blur')."""
    for i in range(n):
        tw(f"{sel_prefix}{i}", {"opacity": 0, "filter": "blur(6px)"},
           {"opacity": 1, "filter": "blur(0px)", "duration": 0.13, "ease": "power2.out"}, at + i * gap)


def count(sel, to, at, dur=1.3, step=1):
    tw(sel, {"textContent": 0}, {"textContent": to, "duration": dur, "ease": "power2.out", "snap": {"textContent": step}}, at)


CURSOR = ('<svg class="cursor" id="{id}" viewBox="0 0 24 24"><path d="M4 2l16 10-7 1.6 4 7.4-3 1.6-4-7.4L5 20z" '
          'fill="#181b1e" stroke="#fff" stroke-width="1.4" stroke-linejoin="round"/></svg>')
CHECK = '<svg viewBox="0 0 24 24"><path d="M5 12.5l4.2 4.2L19 7" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg>'

body = {}

# ===== מערכה 1 =====

# 1. פתיחה - חדר הסוכנים האמיתי (המשרד מ-team.html), מעומעם ברקע, וההוק מעליו כבר בפריים 0
body["open"] = """
  <div id="open-room"><img src="assets/ui-office-floor.png" alt="" /></div>
  <div class="dim"></div>
  <div class="hook hook-c"><span id="open-l1">מה אם לעסק היה</span><span id="open-l2">צוות שיווק שלם?</span></div>
"""
t, te = S["open"], scene_end("open")
tw("#open-room", {"scale": 1.08, "x": 40}, {"scale": 1.0, "x": -50, "duration": r(te - t), "ease": "power2.inOut"}, t)
blur_in("#open-l2", 0.55, dur=0.45, y=24)
to("#open-room", {"filter": "brightness(0.62) saturate(0.75) blur(1px)", "duration": 0.8, "ease": "power2.inOut"}, te - 1.3)  # החדר "מתעורר" רגע לפני המפה

# 2. מפת הצוות - איתן במרכז, שבעה סוכנים מתחברים אליו בסדר שבו הם יוצגו
MAP_C = (960, 430)
MAP_POS = [(1214, 190), (1542, 380), (1440, 630), (960, 745), (480, 630), (374, 380), (697, 190)]  # בכיוון השעון מימין-למעלה
lines_svg, nodes, MAP_LEN = "", "", []
for i, ((k, name, role, aid), (x, y)) in enumerate(zip(AGENTS, MAP_POS)):
    ln = round(((x - MAP_C[0]) ** 2 + (y - MAP_C[1]) ** 2) ** 0.5)
    MAP_LEN.append(ln)
    lines_svg += (f'<line id="map-l{i}" x1="{MAP_C[0]}" y1="{MAP_C[1]}" x2="{x}" y2="{y}" '
                  f'stroke-dasharray="{ln}" stroke-dashoffset="{ln}" />')
    nodes += (f'<div class="mnode" id="map-n{i}" style="left:{x - 70}px;top:{y - 70}px">{avatar(aid)}'
              f'<b>{html.escape(name)}</b><em>{html.escape(role)}</em></div>')
body["map"] = f"""
  <div id="map-world">
    <svg class="mlines" viewBox="0 0 1920 1080">{lines_svg}</svg>
    {nodes}
    <div class="mcenter" id="map-c" style="left:{MAP_C[0] - 110}px;top:{MAP_C[1] - 110}px">{avatar("manager")}<b>איתן</b><em>מנכ"ל</em></div>
  </div>
  <div class="mcount" id="map-count"><b id="map-num">0</b><span>סוכנים</span></div>
"""
t, ls, te = S["map"], L["map"]["start"], scene_end("map")
tw("#map-c", {"opacity": 0, "scale": 0.6, "filter": "blur(10px)"}, {"opacity": 1, "scale": 1, "filter": "blur(0px)", "duration": 0.7, "ease": "expo.out"}, t + 0.3)
for i, (x, y) in enumerate(MAP_POS):
    at = ls + 2.0 + i * 0.32  # "ומחלק אותה לשבעה סוכנים"
    tw(f"#map-l{i}", {"strokeDashoffset": MAP_LEN[i]}, {"strokeDashoffset": 0, "duration": 0.45, "ease": "power2.inOut"}, at)
    tw(f"#map-n{i}", {"opacity": 0, "scale": 0.5}, {"opacity": 1, "scale": 1, "duration": 0.5, "ease": "back.out(1.6)"}, at + 0.3)
tw("#map-count", {"opacity": 0, "x": -30}, {"opacity": 1, "x": 0, "duration": 0.5, "ease": "expo.out"}, ls + 1.6)
count("#map-num", 8, ls + 1.7, dur=2.4)
# מעבר: המצלמה צוללת לתוך הצומת של נועה, והסצנה שלה נפתחת ממנו
nx, ny = MAP_POS[0]
js.append(f'tl.set("#map-world", {{"transformOrigin": "{nx}px {ny}px"}}, {r(t)});')
to("#map-world", {"scale": 3.2, "filter": "blur(8px)", "duration": 0.6, "ease": "power3.in"}, te - 0.75)

# ===== מערכה 2 =====

# 3. נועה - שתי גרסאות נכתבות זו מול זו
body["noa"] = f"""
  {text_col("noa", kicker("נועה", "קופירייטרית"))}
  <div class="vis ab">
    <div class="abcard" id="noa-a"><div class="tag" dir="ltr">A</div><div class="type" id="noa-ta">לא חולצת חברה. מותג.</div></div>
    <div class="vs" id="noa-vs">מול</div>
    <div class="abcard" id="noa-b"><div class="tag" dir="ltr">B</div><div class="type" id="noa-tb">לא עוד חולצה למגירה</div></div>
    <div class="src" id="noa-src">מתוך קמפיין חולצות ההייטק</div>
  </div>
"""
text_anim("noa")
t = S["noa"]
tw("#noa-a", {"opacity": 0, "x": -60}, {"opacity": 1, "x": 0, "duration": 0.5, "ease": "expo.out"}, t + 0.35)
tw("#noa-ta", {"clipPath": "inset(0 0 0 100%)"}, {"clipPath": "inset(0 0 0 0%)", "duration": 1.1, "ease": "steps(19)"}, t + 0.8)
tw("#noa-vs", {"opacity": 0, "scale": 0.6}, {"opacity": 1, "scale": 1, "duration": 0.35, "ease": "back.out(2)"}, t + 1.9)
tw("#noa-b", {"opacity": 0, "x": -60}, {"opacity": 1, "x": 0, "duration": 0.5, "ease": "expo.out"}, t + 2.1)
tw("#noa-tb", {"clipPath": "inset(0 0 0 100%)"}, {"clipPath": "inset(0 0 0 0%)", "duration": 1.1, "ease": "steps(19)"}, t + 2.5)
tw("#noa-src", {"opacity": 0}, {"opacity": 1, "duration": 0.4, "ease": "power2.out"}, t + 3.4)

# 4. יעל - קריאייטיבים אמיתיים נוחתים ברשת
CR = ["cr-hook-a-feed-1.png", "cr-cap-hero-1.png", "cr-hook-b-feed-1.png",
      "cr-beanie-hero-1.png", "cr-bucket-v2-1.png", "cr-life-team-1.png"]
cells = "".join(f'<div class="cell" id="yael-c{i}"><img src="assets/{f}" alt="" /></div>' for i, f in enumerate(CR))
body["yael"] = f"""
  {text_col("yael", kicker("יעל", "קריאייטיבית"))}
  <div class="vis grid">{cells}</div>
"""
text_anim("yael")
t = S["yael"]
for i in range(len(CR)):
    tw(f"#yael-c{i}", {"opacity": 0, "scale": 0.82, "filter": "blur(12px)", "rotation": (-4 if i % 2 else 4)},
       {"opacity": 1, "scale": 1, "filter": "blur(0px)", "rotation": 0, "duration": 0.5, "ease": "expo.out"}, t + 0.45 + i * 0.32)

# 5. עומר - ריל אמיתי מתנגן בטלפון, ושני רילים נוספים מאחוריו
body["omer"] = f"""
  {text_col("omer", kicker("עומר", "מפיק וידאו"))}
  <div class="vis reels">
    <div class="poster" id="omer-p1"><img src="assets/poster-drop.jpg" alt="" /></div>
    <div class="poster" id="omer-p2"><img src="assets/poster-hook-a.jpg" alt="" /></div>
    <div class="phone" id="omer-phone"></div>
  </div>
  <div class="wink" id="omer-wink">את הסרטון הזה הפיק עומר</div>
"""
text_anim("omer")
t, ls = S["omer"], L["omer"]["start"]
tw("#omer-phone", {"opacity": 0, "y": 60}, {"opacity": 1, "y": 0, "duration": 0.6, "ease": "expo.out"}, t + 0.25)
tw("#omer-p1", {"opacity": 0, "x": 120, "rotation": 0}, {"opacity": 1, "x": 0, "rotation": 7, "duration": 0.6, "ease": "expo.out"}, t + 0.75)
tw("#omer-p2", {"opacity": 0, "x": -120, "rotation": 0}, {"opacity": 1, "x": 0, "rotation": -7, "duration": 0.6, "ease": "expo.out"}, t + 0.9)
tw("#reel", {"opacity": 0, "scale": 0.96}, {"opacity": 1, "scale": 1, "duration": 0.4, "ease": "power2.out"}, t + 0.5)
tw("#omer-wink", {"opacity": 0, "y": 16}, {"opacity": 1, "y": 0, "duration": 0.4, "ease": "expo.out"}, L["omer"]["end"] - 1.4)

# 6. טל - גלילה בדף נחיתה חי
body["tal"] = f"""
  {text_col("tal", kicker("טל", "דפי נחיתה"))}
  <div class="vis browser" id="tal-win">{browser('<img id="tal-page" src="assets/landing-strip.jpg" alt="" />', "go.madpesa.co.il")}</div>
  <div class="live" id="tal-live"><i></i>באוויר</div>
"""
text_anim("tal")
t, te = S["tal"], scene_end("tal")
tw("#tal-win", {"opacity": 0, "y": 40}, {"opacity": 1, "y": 0, "duration": 0.6, "ease": "expo.out"}, t + 0.2)
tw("#tal-page", {"y": 0}, {"y": -2234, "duration": r(te - t - 2.2), "ease": "power2.inOut"}, t + 1.3)
tw("#tal-live", {"opacity": 0, "scale": 0.7}, {"opacity": 1, "scale": 1, "duration": 0.4, "ease": "back.out(2)"}, L["tal"]["end"] - 1.2)

# 7. דניאל - שרשרת קמפיין ← קבוצת מודעות ← מודעות, והמודעות נוצרות מושהות
ROWS = [("קמפיין", "hitech-tshirts"), ("קבוצת מודעות", "קהל · תקציב"), ("מודעות", "גרסה A · גרסה B")]
rows = "".join(
    f'<div class="row" id="dan-r{i}" style="margin-inline-start:{i * 70}px"><div class="ico">{i + 1}</div>'
    f'<div class="rt"><b>{html.escape(a)}</b><em>{html.escape(b)}</em></div><div class="ok" id="dan-ok{i}">{CHECK}</div></div>'
    for i, (a, b) in enumerate(ROWS))
body["daniel"] = f"""
  {text_col("daniel", kicker("דניאל", "קמפיינר"))}
  <div class="vis tree"><div class="pill" dir="ltr" id="dan-meta">Meta Ads Manager</div>{rows}
    <div class="paused" id="dan-paused"><span></span><span></span>נוצרת מושהית</div></div>
"""
text_anim("daniel")
t = S["daniel"]
tw("#dan-meta", {"opacity": 0, "y": -20}, {"opacity": 1, "y": 0, "duration": 0.4, "ease": "expo.out"}, t + 0.35)
for i in range(3):
    tw(f"#dan-r{i}", {"opacity": 0, "x": -80}, {"opacity": 1, "x": 0, "duration": 0.5, "ease": "expo.out"}, t + 0.75 + i * 0.75)
    tw(f"#dan-ok{i}", {"opacity": 0, "scale": 0.3}, {"opacity": 1, "scale": 1, "duration": 0.35, "ease": "back.out(2.2)"}, t + 1.3 + i * 0.75)
tw("#dan-paused", {"opacity": 0, "x": -30}, {"opacity": 1, "x": 0, "duration": 0.45, "ease": "expo.out"}, t + 3.3)

# 8. רועי - גרף אמיתי: CTR בקמפיין כובעי הרקמה (בלי סכומים)
CTR_A, CTR_B, BAR_MAX = 0.81, 2.86, 220
body["roi"] = f"""
  {text_col("roi", kicker("רועי", "אנליסט"))}
  <div class="vis chart">
    <div class="ctitle" id="roi-title">שיעור הקלקה <span dir="ltr">(CTR)</span> · כובעי רקמה</div>
    <div class="bars">
      <div class="barcol"><div class="win" id="roi-win">גרסה B ניצחה</div>
        <div class="val" id="roi-vb" dir="ltr"><b id="roi-nb">0</b>%</div>
        <div class="bar b" id="roi-b" style="height:{BAR_MAX}px"></div><span dir="ltr">B</span></div>
      <div class="barcol"><div class="val" id="roi-va" dir="ltr"><b id="roi-na">0</b>%</div>
        <div class="bar a" id="roi-a" style="height:{round(BAR_MAX * CTR_A / CTR_B)}px"></div><span dir="ltr">A</span></div>
    </div>
    <div class="cnote" id="roi-note"><b>21</b> שיחות וואטסאפ בשבוע אחד</div>
    <div class="csrc" id="roi-src">מקור: <span dir="ltr">Meta Ads</span>, אוקטובר 2026</div>
  </div>
"""
text_anim("roi")
t, ls = S["roi"], L["roi"]["start"]
tw("#roi-title", {"opacity": 0, "y": -14}, {"opacity": 1, "y": 0, "duration": 0.45, "ease": "expo.out"}, t + 0.35)
tw("#roi-a", {"scaleY": 0}, {"scaleY": 1, "duration": 1.0, "ease": "power3.out"}, t + 0.8)
tw("#roi-va", {"opacity": 0}, {"opacity": 1, "duration": 0.2}, t + 0.8)
count("#roi-na", CTR_A, t + 0.8, dur=1.0, step=0.01)
at_b = ls + 2.4  # "גרסה B ניצחה"
tw("#roi-b", {"scaleY": 0}, {"scaleY": 1, "duration": 1.3, "ease": "power3.out"}, at_b)
tw("#roi-vb", {"opacity": 0}, {"opacity": 1, "duration": 0.2}, at_b)
count("#roi-nb", CTR_B, at_b, dur=1.3, step=0.01)
tw("#roi-b", {"backgroundColor": "#13ABBD"}, {"backgroundColor": "#EA591B", "duration": 0.3, "ease": "power2.out"}, at_b + 1.35)
tw("#roi-win", {"opacity": 0, "scale": 0.6, "y": 20}, {"opacity": 1, "scale": 1, "y": 0, "duration": 0.45, "ease": "back.out(2)"}, at_b + 1.4)
tw("#roi-note", {"opacity": 0, "y": 12}, {"opacity": 1, "y": 0, "duration": 0.4, "ease": "expo.out"}, at_b + 1.9)
tw("#roi-src", {"opacity": 0}, {"opacity": 1, "duration": 0.4}, at_b + 2.1)

# 9. מאיה - השבוע האורגני האמיתי (א׳-ה׳, 8-12/11)
DAYS = ["א׳", "ב׳", "ג׳", "ד׳", "ה׳"]
POSTS = {0: ("org-post-workshop.jpg", "08:30"), 2: ("org-post-beanie.jpg", "12:30"), 4: ("org-post-colors.jpg", "12:30")}
days = ""
for i, d in enumerate(DAYS):
    post = ""
    if i in POSTS:
        f, hhmm = POSTS[i]
        post = (f'<div class="post" id="maya-p{i}"><img src="assets/{f}" alt="" />'
                f'<div class="when" dir="ltr">{hhmm}</div></div>')
    days += f'<div class="day"><div class="dh"><b>{d}</b><em>{8 + i}/11</em></div>{post}</div>'
body["maya"] = f"""
  {text_col("maya", kicker("מאיה", "סושיאל"))}
  <div class="vis week">{days}</div>
"""
text_anim("maya")
t = S["maya"]
for k, i in enumerate(POSTS):
    tw(f"#maya-p{i}", {"opacity": 0, "y": -90, "rotation": -5}, {"opacity": 1, "y": 0, "rotation": 0, "duration": 0.55, "ease": "back.out(1.5)"}, t + 0.6 + k * 0.55)

# ===== מערכה 3 - חדר הצוות (צילומים אמיתיים, capture_ui.py) =====

# 10. המשרד - הדפדפן מסתובב פנימה (סקיצה א׳), הסטטוסים נדלקים עם הקריינות
STATUS = [("עובד עכשיו", "work"), ("סיים", "done"), ("מחכה לך", "wait")]
pills = "".join(f'<div class="spill {c}" id="off-s{i}"><i></i>{html.escape(x)}</div>' for i, (x, c) in enumerate(STATUS))
OFF_HEAD = ["רואים", "מי", "עובד.", "עכשיו."]
body["office"] = f"""
  <div class="glow"></div>
  <div class="stage3d"><div class="browser dev" id="off-dev">{browser('<img src="assets/ui-office.png" alt="" />', "hub.madpesa.co.il")}</div></div>
  <div class="popcard" id="off-pop"><img src="assets/ui-task-state-2.png" alt="" /></div>
  <div class="col3"><div class="kicker" id="off-k"><i></i><b>חדר הצוות</b></div>
    <div class="head3">{"".join(f'<span id="off-w{i}">{w}</span> ' for i, w in enumerate(OFF_HEAD))}</div>
    <div class="spills">{pills}</div>
    <div class="note" id="off-note">דף פנימי - רק לבעל העסק</div></div>
"""
t, ls, te = S["office"], L["office"]["start"], scene_end("office")
tw("#off-dev", {"opacity": 0, "rotationY": 48, "x": -260, "filter": "blur(10px)"},
   {"opacity": 1, "rotationY": 18, "x": 0, "filter": "blur(0px)", "duration": 1.0, "ease": "expo.out"}, t + 0.15)
to("#off-dev", {"rotationY": 9, "duration": r(te - t - 1.3), "ease": "power1.inOut"}, t + 1.15)
tw("#off-k", {"opacity": 0, "x": -40}, {"opacity": 1, "x": 0, "duration": 0.45, "ease": "expo.out"}, t + 0.4)
words_in("#off-w", len(OFF_HEAD), ls + 0.5, gap=0.09)
for i, at in enumerate([ls + 2.4, ls + 3.3, ls + 4.2]):  # "מי עובד, מי סיים ומי מחכה לכם"
    tw(f"#off-s{i}", {"opacity": 0, "x": -40, "scale": 0.9}, {"opacity": 1, "x": 0, "scale": 1, "duration": 0.4, "ease": "expo.out"}, at)
tw("#off-pop", {"opacity": 0, "scale": 0.7, "y": 40, "rotation": 0}, {"opacity": 1, "scale": 1, "y": 0, "rotation": -2, "duration": 0.6, "ease": "back.out(1.4)"}, ls + 2.5)
tw("#off-note", {"opacity": 0}, {"opacity": 0.75, "duration": 0.4}, ls + 4.8)

# 11. כתיבה לצוות - המצלמה בתוך המשרד (סקיצה ב׳), המשימה האמיתית לנועה מוקלדת ונשלחת
CMP_HEAD = ["כותבים", "משימה.", "התשובה", "חוזרת."]
body["compose"] = f"""
  <div id="cmp-world"><img src="assets/ui-office-noa-2.png" alt="" /></div>
  <div class="vig"></div>
  <div class="capbox" id="cmp-cap"><div class="kicker"><i></i><b>כתיבה לצוות</b></div>
    <div class="head4">{"".join(f'<span id="cmp-w{i}">{w}</span> ' for i, w in enumerate(CMP_HEAD))}</div></div>
  <div class="ccard" id="cmp-card"><img src="assets/ui-composer.png" alt="" /><img class="over" id="cmp-typed" src="assets/ui-task-typed.png" alt="" /></div>
  {CURSOR.format(id="cmp-cur")}
  <div class="states">
    <img id="cmp-s0" src="assets/ui-task-state-1.png" alt="" />
    <img id="cmp-s1" src="assets/ui-task-state-2.png" alt="" />
    <img id="cmp-s2" src="assets/ui-task-done.png" alt="" />
    <div class="clock" id="cmp-clock">כדקה</div>
  </div>
  <div class="answer" id="cmp-ans"><img src="assets/ui-task-answer.png" alt="" /></div>
"""
t, ls, te = S["compose"], L["compose"]["start"], scene_end("compose")
tw("#cmp-world", {"x": 0}, {"x": -70, "duration": r(te - t), "ease": "power2.inOut"}, t)
tw("#cmp-cap", {"opacity": 0, "y": -24}, {"opacity": 1, "y": 0, "duration": 0.5, "ease": "expo.out"}, t + 0.3)
words_in("#cmp-w", len(CMP_HEAD), t + 0.45, gap=0.08)
tw("#cmp-card", {"opacity": 0, "y": 60, "scale": 0.94}, {"opacity": 1, "y": 0, "scale": 1, "duration": 0.6, "ease": "expo.out"}, t + 0.2)
tw("#cmp-typed", {"clipPath": "inset(25% 4% 48% 96%)"}, {"clipPath": "inset(25% 4% 48% 4%)", "duration": 1.3, "ease": "steps(16)"}, ls)
js.append(f'tl.set("#cmp-typed", {{"clipPath": "inset(0% 0% 0% 0%)"}}, {r(ls + 1.6)});')  # "בוחרים סוכן" - נועה נבחרת
tw("#cmp-cur", {"opacity": 0, "x": 420, "y": 120}, {"opacity": 1, "x": 0, "y": 0, "duration": 0.6, "ease": "power2.inOut"}, ls + 1.5)
to("#cmp-card", {"scale": 0.985, "duration": 0.08}, ls + 2.2)
to("#cmp-card", {"scale": 1, "duration": 0.22, "ease": "power2.out"}, ls + 2.28)  # "ושולחים"
to("#cmp-cur", {"opacity": 0, "duration": 0.2}, ls + 2.6)
for i, at in enumerate([ls + 2.5, ls + 3.2, ls + 4.0]):  # בתור ← רץ עכשיו ← בוצע
    tw(f"#cmp-s{i}", {"opacity": 0, "filter": "blur(8px)", "scale": 0.96}, {"opacity": 1, "filter": "blur(0px)", "scale": 1, "duration": 0.18, "ease": "power2.out"}, at)
    if i < 2:
        to(f"#cmp-s{i}", {"opacity": 0, "filter": "blur(8px)", "duration": 0.16, "ease": "power2.in"}, at + 0.62)
tw("#cmp-clock", {"opacity": 0, "scale": 0.7}, {"opacity": 1, "scale": 1, "duration": 0.35, "ease": "back.out(2)"}, ls + 4.2)
to(".states", {"opacity": 0, "y": -30, "duration": 0.25, "ease": "power2.in"}, ls + 4.7)
tw("#cmp-ans", {"opacity": 0, "y": 80}, {"opacity": 1, "y": 0, "duration": 0.6, "ease": "expo.out"}, ls + 4.8)

# 12. מחכה לתשובה שלך - הסוכנים שואלים את מתן (כרטיס השאלות האמיתי של מאיה)
ASK_HEAD = ["הסוכנים", "שואלים", "אתכם."]
body["asks"] = f"""
  <div class="askwin" id="ask-win"><div id="ask-scroll"><img src="assets/ui-asks.png" alt="" /></div></div>
  <div class="col3"><div class="kicker" id="ask-k"><i></i><b>מחכה לתשובה שלך</b></div>
    <div class="head3">{"".join(f'<span id="ask-w{i}">{w}</span> ' for i, w in enumerate(ASK_HEAD))}</div>
    <div class="yesno"><span class="yn" id="ask-yes">כן</span><span class="yn" id="ask-no">לא</span></div>
    <div class="inwork" id="ask-in">{CHECK}נכנס לעבודה</div></div>
  {CURSOR.format(id="ask-cur")}
"""
t, ls, te = S["asks"], L["asks"]["start"], scene_end("asks")
tw("#ask-win", {"opacity": 0, "y": 80, "rotation": 3}, {"opacity": 1, "y": 0, "rotation": 0, "duration": 0.7, "ease": "expo.out"}, t + 0.15)
tw("#ask-scroll", {"y": 0}, {"y": -330, "duration": r(te - t - 1.4), "ease": "power2.inOut"}, t + 1.1)
tw("#ask-k", {"opacity": 0, "x": -40}, {"opacity": 1, "x": 0, "duration": 0.45, "ease": "expo.out"}, t + 0.4)
words_in("#ask-w", len(ASK_HEAD), ls + 0.2, gap=0.09)
tw(".yesno", {"opacity": 0, "y": 20}, {"opacity": 1, "y": 0, "duration": 0.4, "ease": "expo.out"}, ls + 2.2)  # "כן או לא בלחיצה"
tw("#ask-cur", {"opacity": 0, "x": -260, "y": 200}, {"opacity": 1, "x": 0, "y": 0, "duration": 0.55, "ease": "power2.inOut"}, ls + 2.5)
tw("#ask-yes", {"backgroundColor": "rgba(255,255,255,0)", "color": "#181b1e"}, {"backgroundColor": "#181B1E", "color": "#FFFFFF", "duration": 0.15}, ls + 3.15)
to("#ask-cur", {"opacity": 0, "duration": 0.2}, ls + 3.6)
tw("#ask-in", {"opacity": 0, "x": -30}, {"opacity": 1, "x": 0, "duration": 0.45, "ease": "expo.out"}, ls + 3.5)  # "וזה נכנס ישר לעבודה"

# 13. הלוח וקו הייצור - אותו דפדפן, וויפ מהלוח לקו הייצור, ו"אצלך" נדלק בסוף
BL_A = ["מה", "כל סוכן", "עשה."]
BL_HEAD = ["מיד ליד,", "עד שזה", "אצלכם."]
body["boardline"] = f"""
  <div class="glow"></div>
  <div class="stage3d wide"><div class="browser dev dev2" id="bl-dev">{browser('<img id="bl-board" src="assets/ui-board.png" alt="" /><img class="over" id="bl-line" src="assets/ui-line.png" alt="" /><div class="hl" id="bl-hl"></div>', "hub.madpesa.co.il")}</div></div>
  <div class="col3"><div class="kicker" id="bl-k"><i></i><b id="bl-k1">הלוח</b><b class="k2" id="bl-k2">קו הייצור</b></div>
    <div class="head3 stack"><div id="bl-ha">{"".join(f'<span id="bl-a{i}">{w}</span> ' for i, w in enumerate(BL_A))}</div>
      <div id="bl-hb">{"".join(f'<span id="bl-w{i}">{w}</span> ' for i, w in enumerate(BL_HEAD))}</div></div></div>
"""
t, ls, te = S["boardline"], L["boardline"]["start"], scene_end("boardline")
mid = ls + 2.2  # "ובקו הייצור"
tw("#bl-dev", {"opacity": 0, "rotationY": 40, "y": 60, "filter": "blur(10px)"},
   {"opacity": 1, "rotationY": 10, "y": 0, "filter": "blur(0px)", "duration": 0.9, "ease": "expo.out"}, t + 0.15)
to("#bl-dev", {"rotationY": 5, "duration": r(te - t - 1.2), "ease": "power1.inOut"}, t + 1.05)
tw("#bl-k", {"opacity": 0, "x": -40}, {"opacity": 1, "x": 0, "duration": 0.45, "ease": "expo.out"}, t + 0.4)
tw("#bl-line", {"opacity": 0, "x": 120, "filter": "blur(14px)"}, {"opacity": 1, "x": 0, "filter": "blur(0px)", "duration": 0.3, "ease": "power3.out"}, mid)
to("#bl-board", {"x": -120, "filter": "blur(14px)", "duration": 0.3, "ease": "power3.in"}, mid - 0.05)
to("#bl-k1", {"opacity": 0, "duration": 0.15}, mid)
tw("#bl-k2", {"opacity": 0}, {"opacity": 1, "duration": 0.2}, mid + 0.1)
words_in("#bl-a", len(BL_A), ls + 0.3, gap=0.1)
to("#bl-ha", {"opacity": 0, "filter": "blur(8px)", "duration": 0.18, "ease": "power2.in"}, mid)
words_in("#bl-w", len(BL_HEAD), mid + 1.2, gap=0.1)
tw("#bl-hl", {"opacity": 0, "scale": 1.15}, {"opacity": 1, "scale": 1, "duration": 0.45, "ease": "expo.out"}, L["boardline"]["end"] - 1.0)  # "עד שהיא אצלכם"

# ===== מערכה 4 =====

# 14. בלם החירום - המפה חוזרת, והפעם כל הקווים מתכנסים לשער אחד: האישור שלכם
BR_C = (820, 520)
BR_POS = [(1250, 300), (1340, 560), (1150, 790), (720, 820), (360, 640), (330, 380), (620, 230), (1000, 200)]
BR_IDS = [a[3] for a in AGENTS] + ["manager"]
br_lines, br_nodes, BR_LEN = "", "", []
for i, ((x, y), aid) in enumerate(zip(BR_POS, BR_IDS)):
    ln = round(((x - BR_C[0]) ** 2 + (y - BR_C[1]) ** 2) ** 0.5)
    BR_LEN.append(ln)
    br_lines += f'<line id="br-l{i}" x1="{x}" y1="{y}" x2="{BR_C[0]}" y2="{BR_C[1]}" stroke-dasharray="{ln}" stroke-dashoffset="{ln}" />'
    br_nodes += f'<div class="bnode" id="br-n{i}" style="left:{x - 46}px;top:{y - 46}px">{avatar(aid)}</div>'
BTAGS = ["כל מודעה נוצרת מושהית", "פוסט מתוזמן רק אחרי \"כן\"", "סוכן שצריך אישור - עוצר ומחכה"]
btags = "".join(f'<div class="btag" id="brake-t{i}">{html.escape(x)}</div>' for i, x in enumerate(BTAGS))
body["brake"] = f"""
  <svg class="blines" viewBox="0 0 1920 1080">{br_lines}</svg>
  {br_nodes}
  <div class="gate" id="br-gate" style="left:{BR_C[0] - 120}px;top:{BR_C[1] - 120}px"><div class="ring2"><span></span><span></span></div><b>האישור שלכם</b></div>
  <div class="col4"><div class="kicker" id="brake-k"><i></i><b>בלם חירום</b></div>
    <div class="head"><span id="brake-h0">אף הוצאה</span><span id="brake-h1">ואף פרסום</span><span id="brake-h2">בלי אישור</span></div>
    <div class="btags">{btags}</div></div>
"""
t, ls = S["brake"], L["brake"]["start"]
tw("#brake-k", {"opacity": 0, "x": -40}, {"opacity": 1, "x": 0, "duration": 0.45, "ease": "expo.out"}, t + 0.3)
for i in range(3):
    blur_in(f"#brake-h{i}", t + 0.5 + i * 0.12, y=18)
for i in range(len(BR_POS)):
    tw(f"#br-n{i}", {"opacity": 0, "scale": 0.5}, {"opacity": 1, "scale": 1, "duration": 0.4, "ease": "back.out(1.6)"}, t + 0.3 + i * 0.07)
    tw(f"#br-l{i}", {"strokeDashoffset": BR_LEN[i]}, {"strokeDashoffset": 0, "duration": 0.55, "ease": "power2.in"}, ls + 1.6 + i * 0.08)
tw("#br-gate", {"opacity": 0, "scale": 1.5}, {"opacity": 1, "scale": 1, "duration": 0.55, "ease": "power4.out"}, ls + 2.5)  # "עוברים דרך האישור שלכם"
for i in range(3):
    tw(f"#brake-t{i}", {"opacity": 0, "x": -50}, {"opacity": 1, "x": 0, "duration": 0.45, "ease": "expo.out"}, ls + 2.9 + i * 0.7)

# 15. סיום
body["end"] = """
  <div class="endbox">
    <img id="end-logo" src="assets/logo.png" alt="" />
    <div class="endline"><span id="end-l1">שמונה סוכנים עושים.</span><span id="end-l2">אדם אחד מאשר.</span></div>
    <div class="sign" id="end-sign">מכונת הקמפיינים · מדפסה</div>
  </div>
"""
t, ls = S["end"], L["end"]["start"]
tw("#end-logo", {"opacity": 0, "y": -20}, {"opacity": 1, "y": 0, "duration": 0.5, "ease": "expo.out"}, t + 0.3)
blur_in("#end-l1", ls, y=20)
blur_in("#end-l2", ls + 1.6, y=20)
tw("#end-sign", {"opacity": 0}, {"opacity": 1, "duration": 0.5, "ease": "power2.out"}, ls + 2.4)

# ---------- המעברים: וויפ מימין לשמאל (כיוון הקריאה) ----------
for i, name in enumerate(order[1:], start=1):
    tw(f"#{name}-in", {"clipPath": "inset(0% 0% 0% 100%)"}, {"clipPath": "inset(0% 0% 0% 0%)", "duration": 0.55, "ease": "power3.inOut"}, S[name])
    tw(f"#{name}-edge", {"x": 0, "opacity": 1}, {"x": -1960, "opacity": 1, "duration": 0.55, "ease": "power3.inOut"}, S[name])

# ---------- פס הצוות למעלה - מי עובד עכשיו (מערכה 2) ----------
strip_start, strip_end = S["noa"], r(S["office"] + OVERLAP)
chips = "".join(f'<span class="chip" id="chip-{k}">{html.escape(n)}</span>' for k, n, _, _ in AGENTS)
tw("#strip-in", {"opacity": 0, "y": -16}, {"opacity": 1, "y": 0, "duration": 0.5, "ease": "expo.out"}, strip_start + 0.2)
for k, _, _, _ in AGENTS:
    on, off = S[k], S[order[order.index(k) + 1]]
    js.append(f'tl.to("#chip-{k}", {{"backgroundColor": "#EA591B", "color": "#FFFFFF", "duration": 0.25}}, {r(on + 0.2)});')
    js.append(f'tl.to("#chip-{k}", {{"backgroundColor": "rgba(255,255,255,0)", "color": "#8A9399", "duration": 0.25}}, {r(off + 0.2)});')


# ---------- כתוביות: קבוצות של 3-5 מילים על זמני השורה ----------
def groups(text):
    """מקף באמצע משפט = שבירה (והמקף לא מוצג). פסיק שובר מ-3 מילים, סוף משפט תמיד, ומקסימום 4 מילים."""
    out = []
    for seg in text.split(" - "):
        cur = []
        for w in seg.split():
            cur.append(w)
            end = bool(re.search(r"[.:?]$", w))
            comma = w.endswith(",")
            if end or (comma and len(cur) >= 3) or len(cur) >= 4:
                out.append(cur)
                cur = []
        if cur:
            if out and len(cur) == 1 and len(out[-1]) <= 4:
                out[-1] += cur
            else:
                out.append(cur)
    merged = []  # מילה בודדת נצמדת לקבוצה שלפניה (עד 5 מילים)
    for g in out:
        if merged and len(g) == 1 and len(merged[-1]) <= 4:
            merged[-1] = merged[-1] + g
        else:
            merged.append(g)
    return [" ".join(g) for g in merged]


caps, ci = [], 0
for l in lines:
    if l["scene"] in NO_CAPTIONS:
        continue
    gs = groups(l["text"])
    weights = [len(g.replace(" ", "")) for g in gs]
    span, t = l["end"] - l["start"], l["start"]
    for g, wgt in zip(gs, weights):
        d = span * wgt / sum(weights)
        a, b = r(t), r(t + d)
        caps.append(f'<div class="clip cap" id="cap{ci}" data-start="{a}" data-duration="{r(b - a)}" data-track-index="30"><span id="cap{ci}-t">{html.escape(g)}</span></div>')
        tw(f"#cap{ci}-t", {"opacity": 0, "y": 10}, {"opacity": 1, "y": 0, "duration": 0.16, "ease": "power2.out"}, a)
        js.append(f'tl.to("#cap{ci}-t", {{"opacity": 0, "duration": 0.1, "ease": "power2.in"}}, {r(b - 0.1)});')
        t += d
        ci += 1

# ---------- הרכבה ----------
scenes_html = []
for i, name in enumerate(order):
    a, b = S[name], scene_end(name)
    edge = f'<div class="edge" id="{name}-edge"></div>' if i else ""
    scenes_html.append(
        f'<div id="{name}" class="clip scene {TONE[name]}" data-start="{a}" data-duration="{r(b - a)}" data-track-index="{i + 1}" style="z-index:{10 + i * 2}">'
        f'<div class="in" id="{name}-in">{body[name]}</div>{edge}</div>')

# הריל של עומר - הווידאו מתוזמן ברמת השורש (העטיפה רק ממקמת ומונפשת), מעל הסצנה שלו ומתחת לסצנה הבאה
oi = order.index("omer")
reel = (f'<div id="reel" style="z-index:{10 + oi * 2 + 1}"><video id="reel-v" class="clip" src="assets/reel.mp4" muted playsinline '
        f'data-start="{S["omer"]}" data-duration="{r(scene_end("omer") - S["omer"])}" data-track-index="20"></video></div>')

strip = (f'<div id="strip" class="clip" data-start="{strip_start}" data-duration="{r(strip_end - strip_start)}" '
         f'data-track-index="21" style="z-index:90"><div id="strip-in">{chips}</div></div>')

CSS = (HERE / "team.css").read_text(encoding="utf-8")
page = f"""<!doctype html>
<html lang="he" dir="rtl" data-resolution="landscape">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1920, height=1080" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
    <!-- נבנה אוטומטית ע"י video/build_team.py מתוך team-timings.json ו-team.css. לא לערוך ידנית. -->
    <style>
{CSS}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="1920" data-height="1080">
      {chr(10).join("      " + s for s in scenes_html).strip()}
      {reel}
      {strip}
      <div id="captions" data-track-kind="captions">
        {chr(10).join("        " + c for c in caps).strip()}
      </div>
    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
      {chr(10).join("      " + j for j in js).strip()}
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""
(PROJ / "index.html").write_text(page, encoding="utf-8")
print(f"✅ index.html נבנה: {total} שניות, {len(order)} סצנות, {ci} קבוצות כתוביות ({TIMINGS['source']})")
for name in order:
    print(f"   {S[name]:6.2f} - {scene_end(name):6.2f}  {name}")
