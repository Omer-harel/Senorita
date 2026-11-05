# דף השער - clients/<לקוח>/hub/portal.html. נבנה מ-build_hub.py לצד שאר דפי ההאב, ומוגש בשורש (/) של hub.madpesa.co.il
# *בלי* שער: זו מעטפת סטטית בלי שום נתון - רק שם המערכת, תמונת רקע וכרטיסי ניווט לכל דף. הכרטיסים נעולים
# (מובילים ל-/login?next=<הדף>) עד שהשרת עונה 200 ל-GET /api/me, ואז הם נפתחים לקישור ישיר.
# עיצוב (הכרעת מתן 05/11/2026, לפי שני רפרנסים): דף כהה מלא - החריגה היחידה מהמאסטר הבהיר (docs/design-skills.md,
# סעיף "דף השער"). צבעי המותג בלבד על כהה, Heebo, אייקוני SVG בסגנון Lucide, בלי מילה צבועה בכותרת.
# שלוש סקיצות (א׳/ב׳/ג׳) יושבות באותו קובץ כדי שהמנצחת תהפוך לדף בלי שכתוב: python3 portal_page.py --sketches
# תמונות הרקע: hub/assets/portal-hero-desktop.jpg (צוות הרובוטים - תמונה של מתן, הוגדלה פי 2 ב-Runway 05/11/2026,
# המקור ב-campaigns/agents-explainer/footage/ai/) ו-portal-hero-mobile.jpg (חיתוך של אותה תמונה סביב הרובוטים, כמעט ריבועי).
# הרובוט הבודד שנוצר ב-generate-image (05/11/2026, ~$0.08 כל תמונה) נשאר ב-campaigns/agents-explainer/creatives/ כגיבוי.

import argparse
import base64
import sys
from pathlib import Path

TITLE = "סטודיו השיווק של מדפסה"
TITLE_2L = "סטודיו השיווק<br>של מדפסה"      # שבירה מכוונת בכותרת גדולה (א׳, ג׳) - לא "של" לבד בשורה
SUB = "קמפיינים, סושיאל, לידים ותוצאות - הכל ממקום אחד"
EYEBROW = "MADPESA MARKETING STUDIO"
MINI = ["קמפיינים", "סושיאל", "לידים", "תוצאות"]

# שבעת הדפים: (מזהה, שם, דף, אייקון, שורת הסבר קצרה)
CARDS = [
    ("campaigns", "קמפיינים", "/hub/index.html", "calendar", "הקמפיין הפעיל, הלוח האורגני, הדוחות וההוצאות"),
    ("team", "חדר הצוות", "/hub/team.html", "bot", "מי עושה מה עכשיו, משימות ושאלות לצוות"),
    ("leads", "לידים", "/hub/team.html#leads", "funnel", "הפניות מדפי הנחיתה - חדש, נענה, עסקה"),
    ("studio", "הסטודיו", "/hub/studio.html", "layers", "הפוסטים שלך לפייסבוק ולאינסטגרם, מהטלפון"),
    ("control", "מרכז הבקרה", "/hub/control.html", "chart", "עלויות AI, תקרות ותקלות"),
    ("subscriptions", "המנויים", "/hub/subscriptions.html", "card", "כל השירותים, היתרות והטוקנים"),
    ("radar", "הרדאר", "/hub/radar.html", "radar", "מה המתחרים מריצים ומה מתקרב בלוח"),
]

ICONS = {
    "calendar": '<rect x="3" y="4" width="18" height="18" rx="3"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    "bot": '<rect x="4" y="7" width="16" height="13" rx="5"/><path d="M12 7V3M9 3h6"/><circle cx="9" cy="13" r="1" fill="currentColor"/>'
           '<circle cx="15" cy="13" r="1" fill="currentColor"/><path d="M9.5 16.5q2.5 1.6 5 0"/>',
    "funnel": '<path d="M3 4h18l-7 8.5V20l-4-2v-5.5L3 4z"/>',
    "layers": '<path d="m12 3 9 5-9 5-9-5 9-5z"/><path d="m3 12.5 9 5 9-5"/><path d="m3 17 9 5 9-5"/>',
    "chart": '<path d="M4 20h16M7 20v-7M12 20V8M17 20V4"/>',
    "card": '<rect x="2" y="5" width="20" height="14" rx="3"/><path d="M2 10h20M6 15h4"/>',
    "radar": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4.5"/><path d="M12 12 18.5 5.5M12 3v2M3 12h2"/>'
             '<circle cx="12" cy="12" r="1" fill="currentColor"/>',
    "lock": '<rect x="4" y="11" width="16" height="10" rx="2.5"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    "unlock": '<rect x="4" y="11" width="16" height="10" rx="2.5"/><path d="M8 11V7a4 4 0 0 1 7.5-2"/>',
    "arrow": '<path d="M19 12H5M12 19l-7-7 7-7"/>',
    "home": '<path d="m3 11 9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1v-9z"/>',
    "fb": '<path d="M14 8h3V4h-3a4 4 0 0 0-4 4v3H7v4h3v6h4v-6h3l1-4h-4V8z"/>',
    "ig": '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor"/>',
    "wa": '<path d="M12 3a9 9 0 0 0-7.8 13.5L3 21l4.6-1.2A9 9 0 1 0 12 3z"/><path d="M9 9.5c0 3 2.5 5.5 5.5 5.5l1.3-1.3-1.8-1.1-1 .8a4 4 0 0 1-2.4-2.4l.8-1L10.3 8.2 9 9.5z"/>',
}


def icon(name, cls="i"):
    return f'<svg class="{cls}" viewBox="0 0 24 24" aria-hidden="true">{ICONS[name]}</svg>'


def logo_data(client_dir):
    try:
        return "data:image/png;base64," + base64.b64encode((client_dir / "assets" / "logo.png").read_bytes()).decode("ascii")
    except OSError:
        return ""


def card_html(c, with_desc=False):
    cid, name, page, ic, desc = c
    login = "/login?next=" + page.replace("#", "%23")
    d = f'<span class="d">{desc}</span>' if with_desc else ""
    return (f'<a class="card c-{cid}" href="{login}" data-page="{page}">{icon(ic, "ic")}<span class="n">{name}</span>{d}'
            f'<span class="lk" aria-label="נעול עד הכניסה">{icon("lock", "lki")}</span></a>')


def hud():
    bars = "".join(f'<i style="--h:{h}%"></i>' for h in (28, 42, 36, 58, 72, 92))
    return (f'<div class="hud" aria-hidden="true"><div class="bars">{bars}</div>'
            f'<div class="soc">{icon("fb")}{icon("ig")}{icon("wa")}</div></div>')


BASE_CSS = """
:root{--brand:#13ABBD;--b700:#007D8C;--accent:#EA591B;--a700:#C44000;--bg:#0F1316;--bg2:#181B1E;--ink:#F5F7F8;--soft:#C9D1D6;--muted:#8B959C;
--glass:rgba(24,27,30,.68);--edge:rgba(19,171,189,.32);--edge2:rgba(234,89,27,.35)}
*{box-sizing:border-box;margin:0;padding:0}html{color-scheme:dark;scroll-behavior:smooth}
body{font-family:"Heebo","Assistant",-apple-system,"Segoe UI",Arial,sans-serif;font-size:16px;line-height:1.55;color:var(--ink);background:var(--bg);-webkit-font-smoothing:antialiased;min-height:100dvh}
a{color:inherit}
svg.i,svg.ic,svg.lki{fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;flex:none}
svg.i{inline-size:20px;block-size:20px}svg.ic{inline-size:34px;block-size:34px}svg.lki{inline-size:13px;block-size:13px}
:focus-visible{outline:3px solid var(--accent);outline-offset:3px}
.skip{position:absolute;inline-size:1px;block-size:1px;overflow:hidden;clip-path:inset(50%)}
.skip:focus{inline-size:auto;block-size:auto;clip-path:none;inset-inline-start:16px;inset-block-start:12px;background:var(--accent);color:#fff;padding:8px 14px;border-radius:8px;z-index:50}
body{overflow-x:clip}
.wrap{max-inline-size:1240px;margin-inline:auto;padding-inline:20px}
.logo{display:block;block-size:auto}
.eyebrow{font-size:12px;letter-spacing:.32em;color:var(--soft);font-weight:500;margin-inline-start:.32em}
h1{font-weight:900;line-height:1.08;letter-spacing:-.01em;font-size:clamp(34px,7.2vw,72px)}
.sub{color:var(--soft);font-size:clamp(16px,2vw,19px);max-inline-size:36ch}
.mini{display:flex;flex-wrap:wrap;gap:6px 14px;color:var(--soft);font-size:15px;font-weight:500}
.mini span+span::before{content:"";display:inline-block;inline-size:1px;block-size:14px;background:var(--muted);margin-inline-end:14px;vertical-align:-2px}
.cta{display:inline-flex;align-items:center;justify-content:center;gap:12px;min-block-size:56px;padding:0 30px;border-radius:999px;background:var(--accent);color:#fff;
font-weight:800;font-size:18px;text-decoration:none;box-shadow:0 0 0 1px rgba(255,255,255,.08),0 10px 40px rgba(234,89,27,.35);transition:background .18s,transform .18s}
.cta:hover{background:#F0682B;transform:translateY(-1px)}.cta.sm{min-block-size:44px;padding:0 18px;font-size:15px;box-shadow:none;gap:8px}
.cta.ghost{background:transparent;box-shadow:inset 0 0 0 1.5px rgba(255,255,255,.25)}.cta.ghost:hover{background:rgba(255,255,255,.08)}
.card{position:relative;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;text-align:center;text-decoration:none;
min-block-size:118px;padding:18px 12px;border-radius:16px;background:var(--glass);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);
box-shadow:inset 0 0 0 1px var(--edge);transition:box-shadow .2s,transform .2s,background .2s}
.card .ic{color:var(--brand)}.card:nth-child(2n) .ic{color:var(--accent)}
.card .n{font-weight:700;font-size:17px}.card .d{font-size:13.5px;color:var(--soft);line-height:1.4}
.card .lk{position:absolute;inset-block-start:9px;inset-inline-start:9px;color:var(--muted);display:grid;place-items:center;inline-size:22px;block-size:22px;border-radius:50%;background:rgba(255,255,255,.07)}
.card:hover{background:rgba(24,27,30,.9);box-shadow:inset 0 0 0 1px var(--brand);transform:translateY(-3px)}
.card:nth-child(2n):hover{box-shadow:inset 0 0 0 1px var(--accent)}
html.open .card .lk{display:none}
html.open .card{box-shadow:inset 0 0 0 1px rgba(255,255,255,.12)}
/* לפני הכניסה הכרטיסים "כבויים": אפורים, בלי צבע באייקון, עם מנעול */
html:not(.open) .card{background:rgba(24,27,30,.5);box-shadow:inset 0 0 0 1px rgba(255,255,255,.07)}
html:not(.open) .card .ic,html:not(.open) .card:nth-child(2n) .ic{color:#55606A}
html:not(.open) .card .n{color:var(--muted)}html:not(.open) .card .d{color:#6C767E}
html:not(.open) .card:hover{box-shadow:inset 0 0 0 1px rgba(255,255,255,.2);transform:none}
html:not(.open) .card:hover .lk{color:var(--accent)}
.out{display:none;color:var(--soft);font-size:14px;text-decoration:underline;text-underline-offset:3px}
html.open .out{display:inline}
.hud{position:absolute;display:grid;gap:10px;padding:12px 14px;border-radius:14px;background:rgba(16,22,26,.55);backdrop-filter:blur(8px);
box-shadow:inset 0 0 0 1px rgba(19,171,189,.55),0 0 36px rgba(19,171,189,.25);inline-size:clamp(150px,20vw,230px)}
.hud .bars{display:flex;align-items:flex-end;gap:7px;block-size:56px;padding-block-end:2px;border-block-end:1px solid rgba(255,255,255,.14)}
.hud .bars i{flex:1;block-size:var(--h);border-radius:4px 4px 1px 1px;background:linear-gradient(180deg,var(--accent),#F9A066)}
.hud .bars i:nth-child(odd){background:linear-gradient(180deg,var(--brand),#5FD9E6)}
.hud .soc{display:flex;gap:8px}.hud .soc svg{inline-size:28px;block-size:28px;padding:5px;border-radius:7px;background:rgba(255,255,255,.1);color:var(--ink)}
.foot{color:var(--muted);font-size:13px;text-align:center;padding-block:20px 28px}
@media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
"""

# ---------- א׳ - נאמן לרפרנס: תפריט עליון, התמונה ברקע, הכותרת בצד הכהה, שורת 7 כרטיסים למטה ----------
CSS_A = """
.top{position:absolute;inset:0 0 auto 0;z-index:3}
.top .wrap{display:flex;align-items:center;gap:22px;padding-block:20px}
.top .logo{inline-size:132px}
.top .cta{margin-inline-start:auto}
.hero{position:relative;display:grid;align-content:start;overflow:hidden;isolation:isolate}
.hero>.wrap{inline-size:100%}
.hero::before{content:"";position:absolute;inset:0;z-index:-1;background:url(__ASSETS__portal-hero-mobile.jpg) center 110px/100% auto no-repeat}
.hero::after{content:"";position:absolute;inset:0;z-index:-1;background:linear-gradient(180deg,rgba(15,19,22,.7) 0%,rgba(15,19,22,.25) 30%,rgba(15,19,22,0) 45%,rgba(15,19,22,0) 60%,var(--bg) 80%)}
.text{display:grid;gap:12px;padding-block:84px 0;justify-items:center;text-align:center}
.text .sub{max-inline-size:30ch}.text .mini{display:none}.text .cta{margin-block-start:8px}
.hud{inset-block-start:calc(110px + 50vw);inset-inline-start:auto;right:2%;inline-size:124px}
.cards{display:grid;grid-template-columns:repeat(2,1fr);gap:12px;padding-block:0 28px;margin-block-start:calc(104vw - 135px)}
.dock{display:flex;justify-content:center;gap:4px;margin:18px auto 0;padding:8px 12px;border-radius:999px;background:var(--glass);box-shadow:inset 0 0 0 1px rgba(255,255,255,.12);inline-size:max-content}
.dock a{display:grid;place-items:center;inline-size:40px;block-size:40px;border-radius:50%;color:var(--soft)}
.dock a:hover{background:rgba(255,255,255,.08);color:var(--ink)}
@media (min-width:760px){.cards{grid-template-columns:repeat(4,1fr)}.text .mini{display:flex}
.hero::before{background-size:cover;background-position:center 30%}.cards{margin-block-start:min(42vw,420px)}}
@media (min-width:1060px){
.hero{min-block-size:100dvh;align-content:stretch;grid-template-rows:1fr auto}
.hero>.text{align-self:center}
.hero::before{background-image:url(__ASSETS__portal-hero-desktop.jpg);background-size:cover;background-position:left 20% center}
.hero::after{background:linear-gradient(270deg,rgba(15,19,22,.55) 0%,rgba(15,19,22,.1) 45%,rgba(15,19,22,0) 60%),linear-gradient(180deg,rgba(15,19,22,.35),rgba(15,19,22,0) 30%,rgba(15,19,22,0) 70%,var(--bg) 100%)}
.text{padding-block:96px 24px;gap:16px;grid-template-columns:38%;justify-content:start;justify-items:center;text-align:center}
.text h1{font-size:clamp(40px,4.5vw,66px)}
.text .mini{justify-content:center}.text .cta{display:none}
.hud{inset-block-start:14%;right:auto;left:27%;inline-size:300px;padding:16px 18px;gap:14px;transform:perspective(900px) rotateY(-9deg)}
.hud .bars{block-size:84px;gap:9px}.hud .soc{gap:10px}.hud .soc svg{inline-size:34px;block-size:34px;padding:7px}
.hero>.wide{max-inline-size:1400px}
.cards{grid-template-columns:repeat(7,1fr);gap:18px;padding-block:56px 44px;margin-block-start:0}
.card{min-block-size:150px;gap:14px}.card .ic{inline-size:40px;block-size:40px}.card .n{font-size:18px}
.dock{display:none}
}
"""


def body_a(ctx):
    cards = "".join(card_html(c) for c in CARDS)
    dock = "".join(f'<a href="/login?next={c[2].replace("#", "%23")}" data-page="{c[2]}" aria-label="{c[1]}">{icon(c[3])}</a>' for c in CARDS)
    return f"""<header class="top"><div class="wrap"><img class="logo" src="{ctx['logo']}" alt="מדפסה" width="1461" height="430">{ctx['cta']}</div></header>
<main id="main" class="hero"><div class="wrap text"><p class="eyebrow">{EYEBROW}</p><h1>{TITLE_2L}</h1><p class="sub">{SUB}</p>
<p class="mini">{"".join(f"<span>{m}</span>" for m in MINI)}</p>{ctx['out']}</div>
{hud()}<div class="wrap wide"><nav class="cards" aria-label="דפי המערכת">{cards}</nav><nav class="dock" aria-label="קיצורים">{dock}</nav></div></main>
<p class="foot">למורשים בלבד</p>"""


# ---------- ב׳ - הכרטיסים הם הגיבור: רקע מלא מוחשך, כותרת קטנה, רשת בנטו עם שורת הסבר בכל כרטיס ----------
CSS_B = """
body{background:var(--bg) url(__ASSETS__portal-hero-mobile.jpg) center top/100% auto no-repeat}
body::before{content:"";position:fixed;inset:0;z-index:-1;background:linear-gradient(180deg,rgba(15,19,22,.55),rgba(15,19,22,.86) 55%,var(--bg) 100%)}
.top .wrap{display:flex;align-items:center;gap:16px;padding-block:18px}
.top .logo{inline-size:120px}.top .cta{margin-inline-start:auto}
.head{display:grid;gap:10px;padding-block:28px 22px;justify-items:start}
.head h1{font-size:clamp(30px,5vw,48px)}
.hud{position:static;inline-size:auto;grid-auto-flow:column;align-items:center;gap:14px;padding:10px 14px;margin-block-start:8px}
.hud .bars{block-size:34px;inline-size:110px;border:0}
.cards{display:grid;grid-template-columns:repeat(2,1fr);gap:12px;padding-block:6px 20px}
.card{align-items:flex-start;text-align:start;justify-content:flex-start;min-block-size:150px;padding:20px 18px}
.card .lk{inset-inline-start:auto;inset-inline-end:12px;inset-block-start:12px}
.c-campaigns{grid-column:1/-1;min-block-size:170px;background:linear-gradient(135deg,rgba(234,89,27,.25),var(--glass) 60%)}
.c-campaigns .ic{color:var(--accent)}.c-campaigns .n{font-size:22px}
@media (min-width:760px){
body{background-image:url(__ASSETS__portal-hero-desktop.jpg);background-size:cover;background-attachment:fixed;background-position:left top}
.cards{grid-template-columns:repeat(4,1fr);gap:16px}
.c-campaigns{grid-column:span 2}
}
"""


def body_b(ctx):
    cards = "".join(card_html(c, with_desc=True) for c in CARDS)
    return f"""<header class="top"><div class="wrap"><img class="logo" src="{ctx['logo']}" alt="מדפסה" width="1461" height="430">{ctx['cta']}</div></header>
<main id="main"><div class="wrap head"><p class="eyebrow">{EYEBROW}</p><h1>{TITLE}</h1><p class="sub">{SUB}</p>{hud()}{ctx['out']}</div>
<div class="wrap"><nav class="cards" aria-label="דפי המערכת">{cards}</nav></div></main>
<p class="foot">למורשים בלבד</p>"""


# ---------- ג׳ - השולחן: כותרת במרכז מעל התמונה, "דוק" צף של 7 אייקונים, ומתחת אריחים גדולים ----------
CSS_C = """
.hero{position:relative;min-block-size:88dvh;display:grid;align-content:start;text-align:center;overflow:hidden;isolation:isolate}
.hero::before{content:"";position:absolute;inset:0;z-index:-1;background:url(__ASSETS__portal-hero-mobile.jpg) center 30%/cover no-repeat}
.hero::after{content:"";position:absolute;inset:0;z-index:-1;background:linear-gradient(180deg,rgba(15,19,22,.9) 0%,rgba(15,19,22,.55) 30%,rgba(15,19,22,0) 55%,var(--bg) 100%)}
.hero .logo{inline-size:150px;margin:26px auto 0}
.text{display:grid;gap:12px;justify-items:center;padding-block:30px 0}
.text .cta{margin-block-start:6px}
.hud{inset-block-start:58%;right:4%}
.dock{position:relative;z-index:2;display:flex;gap:6px;margin:-34px auto 0;padding:10px;border-radius:999px;background:var(--glass);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);
box-shadow:inset 0 0 0 1px var(--edge),0 20px 50px rgba(0,0,0,.5);inline-size:max-content;max-inline-size:calc(100% - 40px);overflow-x:auto;scrollbar-width:none}
.dock a{display:grid;place-items:center;gap:3px;inline-size:64px;padding-block:8px;border-radius:999px;text-decoration:none;color:var(--soft);font-size:12px;font-weight:700;flex:none}
.dock a svg{inline-size:24px;block-size:24px}
.dock a:hover,.dock a.on{background:rgba(255,255,255,.1);color:var(--ink)}
.cards{display:grid;grid-template-columns:1fr;gap:14px;padding-block:40px 20px}
.card{flex-direction:row;justify-content:flex-start;text-align:start;gap:16px;padding:20px 22px;min-block-size:0}
.card .ic{inline-size:40px;block-size:40px}.card .n{display:block;font-size:19px}.card .d{display:block}
.card .lk{inset-inline-start:auto;inset-inline-end:14px}
.card .tx{display:grid;gap:2px}
@media (min-width:700px){.cards{grid-template-columns:repeat(2,1fr)}}
@media (min-width:1060px){
.hero::before{background-image:url(__ASSETS__portal-hero-desktop.jpg);background-position:left 35%}
.hero::after{background:linear-gradient(180deg,rgba(15,19,22,.82) 0%,rgba(15,19,22,.35) 40%,rgba(15,19,22,0) 60%,var(--bg) 100%)}
.text{padding-block:40px 0}.hud{inset-block-start:62%;right:auto;left:47%;inline-size:240px}
.cards{grid-template-columns:repeat(3,1fr);gap:16px}.c-campaigns{grid-column:span 2}
}
"""


def body_c(ctx):
    cards = "".join(
        f'<a class="card c-{cid}" href="/login?next={page.replace("#", "%23")}" data-page="{page}">{icon(ic, "ic")}'
        f'<span class="tx"><span class="n">{name}</span><span class="d">{desc}</span></span>'
        f'<span class="lk" aria-label="נעול עד הכניסה">{icon("lock", "lki")}</span></a>' for cid, name, page, ic, desc in CARDS)
    dock = "".join(f'<a href="/login?next={c[2].replace("#", "%23")}" data-page="{c[2]}">{icon(c[3])}{c[1]}</a>' for c in CARDS)
    return f"""<main id="main"><div class="hero"><img class="logo" src="{ctx['logo']}" alt="מדפסה" width="1461" height="430">
<div class="wrap text"><p class="eyebrow">{EYEBROW}</p><h1>{TITLE_2L}</h1><p class="sub">{SUB}</p>{ctx['cta_big']}{ctx['out']}</div>{hud()}</div>
<nav class="dock" aria-label="קיצורים">{dock}</nav>
<div class="wrap"><nav class="cards" aria-label="דפי המערכת">{cards}</nav></div></main>
<p class="foot">למורשים בלבד</p>"""


VARIANTS = {"a": (CSS_A, body_a), "b": (CSS_B, body_b), "c": (CSS_C, body_c)}

JS = """
(function(){var h=document.documentElement;function open(){h.classList.add('open');
document.querySelectorAll('[data-page]').forEach(function(a){a.href=a.dataset.page});
document.querySelectorAll('.cta.in').forEach(function(a){a.href='/hub/';a.lastChild.textContent='לדף הבית'});}
if(location.search.indexOf('open=1')>-1){open();return;}
fetch('/api/me',{credentials:'same-origin',cache:'no-store'}).then(function(r){if(r.ok)open();}).catch(function(){});})();
"""


def render(variant, logo, assets="assets/"):
    css, body = VARIANTS[variant]
    cta = f'<a class="cta sm in" href="/login?next=/">{icon("unlock")}<span>כניסה למערכת</span></a>'
    cta_big = f'<a class="cta in" href="/login?next=/">{icon("unlock")}<span>כניסה למערכת</span></a>'
    out = '<a class="out" href="/logout">יציאה מהמערכת</a>'
    html = body({"logo": logo, "cta": cta, "cta_big": cta_big, "out": out})
    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow"><title>{TITLE}</title>
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700;800;900&display=swap" rel="stylesheet">
<style>{BASE_CSS}{css.replace("__ASSETS__", assets)}</style></head>
<body><a class="skip" href="#main">דילוג לתוכן</a>
{html}
<script>{JS}</script></body></html>"""


def build(client_dir, hub_dir, variant="a"):
    out = hub_dir / "portal.html"
    # הדף מוגש בשורש (/), לכן הנתיב לתמונות מוחלט - /hub/assets/ (ציבורי בשרת, בלי שער)
    out.write_text(render(variant, logo_data(client_dir), assets="/hub/assets/"), encoding="utf-8")
    return out


SKETCH_NOTES = {
    "a": ("א׳ - נאמן לרפרנס", "תפריט עליון, הרובוט ברקע, הכותרת בצד הכהה, ושורת שבעה כרטיסים למטה. במובייל: סרגל קיצורים עגול."),
    "b": ("ב׳ - הכרטיסים הם הגיבור", "התמונה מוחשכת מאחור, כותרת קטנה, ורשת בנטו: קמפיינים רחב, חדר הצוות גבוה, ושורת הסבר בכל כרטיס."),
    "c": ("ג׳ - השולחן", "כותרת במרכז מעל הרובוט, \"דוק\" צף של שבעת האייקונים על קצה התמונה, ומתחת אריחים גדולים עם הסבר."),
}


def build_sketches(client_dir, hub_dir):
    sk = hub_dir / "sketches"
    sk.mkdir(exist_ok=True)
    logo = logo_data(client_dir)
    for v in VARIANTS:
        (sk / f"portal-{v}.html").write_text(render(v, logo, assets="../assets/"), encoding="utf-8")
    head = """<!DOCTYPE html><html lang="he" dir="rtl"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow"><title>דף השער - שלוש סקיצות</title>
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;700;900&display=swap" rel="stylesheet">
<style>*{box-sizing:border-box;margin:0;padding:0}body{font-family:Heebo,Arial,sans-serif;background:#ECEFF1;color:#181B1E;padding:16px}
h1{font-size:22px;font-weight:900;margin-block-end:4px}p.hint{color:#687077;margin-block-end:16px;font-size:14px}
.row{display:flex;gap:16px;justify-content:center;flex-wrap:wrap}
.phone{inline-size:375px;block-size:812px;overflow:hidden;border-radius:24px;box-shadow:0 0 0 1px #DDE3E6;background:#0F1316;position:relative}
.phone iframe{position:absolute;top:0;right:0;inline-size:375px;block-size:812px;border:0}
.desk{display:grid;gap:22px;margin-block-start:28px}.desk img{inline-size:100%;display:block;border-radius:10px;box-shadow:0 0 0 1px #DDE3E6}
figcaption{inline-size:375px;margin-block-start:8px;font-size:14px;line-height:1.45}figcaption b{display:block;font-size:16px}
.desk figcaption{inline-size:auto}a{color:inherit}</style></head><body>"""
    phones = "".join(f'<figure><div class="phone"><iframe src="portal-{v}.html" title="{name}"></iframe></div><figcaption><b>{name}</b>{note}</figcaption></figure>'
                     for v, (name, note) in SKETCH_NOTES.items())
    desk = "".join(f'<figure><a href="portal-{v}.html" target="_blank"><img src="portal-{v}-desktop.jpg" alt="{name} - מחשב"></a><figcaption><b>{name} - במחשב</b></figcaption></figure>'
                   for v, (name, _) in SKETCH_NOTES.items())
    # דף הטלפונים לבד - לצילום מסך של שלושת המובייל זה לצד זה (Chrome לא יורד מתחת לרוחב 500, אז iframe ברוחב 375)
    (sk / "portal-phones.html").write_text(head + f'<div class="row">{phones}</div></body></html>', encoding="utf-8")
    (sk / "portal-index.html").write_text(head + f"""<h1>דף השער - שלוש סקיצות</h1><p class="hint">למעלה: המובייל חי (אפשר לגלול בתוך כל טלפון). למטה: המחשב. לחיצה על תמונת מחשב פותחת את הסקיצה. הוסיפו <code dir="ltr">?open=1</code> לכתובת כדי לראות את המצב הפתוח (אחרי כניסה).</p>
<div class="row">{phones}</div><div class="desk">{desk}</div></body></html>""", encoding="utf-8")
    return sk


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="בונה את דף השער (או את שלוש הסקיצות שלו)")
    ap.add_argument("--client", default="Madpesa")
    ap.add_argument("--variant", default="a", choices=sorted(VARIANTS))
    ap.add_argument("--sketches", action="store_true", help="לכתוב את portal-a/b/c.html + portal-index.html ב-hub/sketches/")
    a = ap.parse_args()
    root = Path(__file__).resolve().parents[3]
    cdir = root / "clients" / a.client
    hub = cdir / "hub"
    if a.sketches:
        print("✅", build_sketches(cdir, hub).relative_to(root))
    else:
        print("✅", build(cdir, hub, a.variant).relative_to(root))
    sys.exit(0)
