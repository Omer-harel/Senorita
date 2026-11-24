# השכבה העיצובית המשותפת של דפי ההאב (מ-05/11/2026, בקשת מתן: כל הדפים בסגנון דף השער - כהה, זכוכית, צבעי המותג).
# כל דף בונה את ה-HTML שלו כרגיל, ולוקח מכאן: הטוקנים והבסיס (BASE_CSS), שכבת הרקע (bg_html), והפס העליון (nav_html) - רק חזרה לדף הראשי.
# כל דפי ההאב משתמשים בזה (מ-06/11/2026). המאסטר של העיצוב: clients/<לקוח>/landing-shared/hub-design-system.md.
# צבעים: טורקיז #2EC4C9, כתום #FF9F1C, רקע #0B1418 - בהירים מצבעי הלוגו (#13ABBD / #EA591B) כדי לזהור ולעבור AA על כהה. הכרעה סופית.
# הקובץ עצמאי בכוונה (לא מייבא את portal_page) כדי שעבודה על דף השער לא תשבור את שאר הדפים.

# תשעת הדפים - אותו סדר, שמות ואייקונים כמו הכרטיסים בדף השער, כקישורים יחסיים בתוך hub/
PAGES = [
    ("campaigns", "קמפיינים", "index.html", "calendar"),
    ("team", "חדר הצוות", "team.html", "bot"),
    ("leads", "לידים", "leads.html", "funnel"),
    ("studio", "הסטודיו", "studio.html", "layers"),
    ("control", "מרכז הבקרה", "control.html", "bars"),
    ("subscriptions", "המנויים", "subscriptions.html", "card"),
    ("radar", "הרדאר", "radar.html", "radar"),
    ("landings", "דפי הנחיתה", "landings.html", "link"),
    ("approvals", "מרכז האישורים", "approvals.html", "check"),
    ("board", "לוח התוכן", "board.html", "instagram"),   # רק ללקוח עם "board" ב-client.json (board_page.py)
]

ICONS = {
    "instagram": '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.3" cy="6.7" r="0.6" fill="currentColor"/>',
    "calendar": '<rect x="3" y="4" width="18" height="17" rx="2.5"/><path d="M3 9h18M8 2v4M16 2v4"/>',
    "bot": '<rect x="4" y="7" width="16" height="13" rx="4"/><path d="M12 3v4M10 3h4"/><circle cx="9" cy="12.5" r="1.3" fill="currentColor"/>'
           '<circle cx="15" cy="12.5" r="1.3" fill="currentColor"/><path d="M9.5 16.2c1.4 1 3.6 1 5 0"/>',
    "funnel": '<path d="M3 4h18l-7 8.5V19l-4 2v-8.5Z"/>',
    "layers": '<path d="m12 3 9 5-9 5-9-5 9-5ZM3 13l9 5 9-5M3 17l9 5 9-5"/>',
    "bars": '<path d="M4 21h16M7 21v-6M12 21V9M17 21V4"/>',
    "card": '<rect x="2" y="5" width="20" height="14" rx="2.5"/><path d="M2 10h20M6 15h4"/>',
    "link": '<path d="M10 14a4.5 4.5 0 0 0 6.4 0l3.2-3.2a4.5 4.5 0 0 0-6.4-6.4L12 5.6"/><path d="M14 10a4.5 4.5 0 0 0-6.4 0l-3.2 3.2a4.5 4.5 0 0 0 6.4 6.4L12 18.4"/>',
    "check": '<path d="M9 11l3 3 8-8"/><path d="M20 12v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h9"/>',
    "back": '<path d="M19 12H5M11 6l-6 6 6 6"/>',   # חץ שמאלה, כמו בדף השער (מתן 06/11/2026)
    "radar": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.3" fill="currentColor"/><path d="m12 12 5.5-5.5"/>',
}

BASE_CSS = """
:root{--brand:#2EC4C9;--b600:#21A9AE;--b700:#7FE3E6;--accent:#FF9F1C;--a700:#FFC170;--on-accent:#1B1206;
--bg:#0B1418;--bg2:#111E23;--ink:#F5F7F8;--soft:#C9D1D6;--muted:#8B959C;--line:rgba(255,255,255,.09);
--edge:rgba(255,255,255,.12);
/* הכרעת מתן 05/11/2026: כרטיסים בשקיפות 15% (אטימות .85) כדי שהרקע ייראה מעט, ורקע הסוכנים מטושטש */
--panel-a:.85;--bg-o:.7;--bg-blur:7px;
--glass:linear-gradient(160deg,rgba(255,255,255,.07),rgba(255,255,255,0) 55%),rgba(17,30,35,var(--panel-a))}
*{box-sizing:border-box;margin:0;padding:0}html{color-scheme:dark}
body{font-family:"Heebo","Assistant",-apple-system,"Segoe UI",Arial,sans-serif;font-size:16px;line-height:1.55;color:var(--ink);background:var(--bg);-webkit-font-smoothing:antialiased;overflow-x:clip}
a{color:var(--brand)}a:hover{color:#7FE3E6}
:focus-visible{outline:3px solid var(--accent);outline-offset:3px;border-radius:6px}
.skip-link{position:absolute;inset-inline-start:16px;top:-60px;background:var(--accent);color:#fff;padding:8px 12px;z-index:30;border-radius:8px}.skip-link:focus{top:12px}
.num{font-variant-numeric:tabular-nums}.muted{color:var(--muted)}
svg.ni{inline-size:20px;block-size:20px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;flex:none}
/* זכוכית */
.panel{position:relative;background:var(--glass);-webkit-backdrop-filter:blur(18px) saturate(150%);backdrop-filter:blur(18px) saturate(150%);
border:1px solid var(--edge);border-radius:20px;box-shadow:inset 0 1px 0 rgba(255,255,255,.08),0 14px 40px rgba(0,0,0,.35);padding:22px 24px}
/* רקע: התמונה של דף השער, חלשה, עם מעבר לכהה */
.bg{position:fixed;inset:0;z-index:-1;pointer-events:none;background:var(--bg)}
.bg::before{content:"";position:absolute;inset:-24px;background:url("/machine/assets/portal-hero-desktop.jpg") left center/cover no-repeat;opacity:var(--bg-o);filter:blur(var(--bg-blur)) saturate(1.1)}
.bg::after{content:"";position:absolute;inset:0;background:linear-gradient(to left,rgba(11,20,24,.6) 0%,rgba(11,20,24,.25) 55%,rgba(11,20,24,.35))}
.bg.glow::before{background:radial-gradient(60% 50% at 15% 0%,rgba(46,196,201,.18),transparent 70%),radial-gradient(40% 40% at 85% 100%,rgba(255,159,28,.10),transparent 70%);opacity:1}
.bg.glow::after{display:none}
/* פס עליון: לוגו, שם הדף, חזרה לדף הראשי - בלי קישורים לדפים אחרים */
.topbar{position:sticky;top:0;z-index:20;background:rgba(11,20,24,.72);-webkit-backdrop-filter:blur(16px);backdrop-filter:blur(16px);border-block-end:1px solid var(--line)}
.topbar .in{max-inline-size:1320px;margin-inline:auto;padding:12px 24px;display:flex;align-items:center;gap:18px}
.brand{display:flex;align-items:center;gap:10px;text-decoration:none;color:var(--ink);flex:none}
.brand img{block-size:30px;inline-size:auto;display:block}
.brandText{font-weight:800;font-size:18px;white-space:nowrap}
.here{display:inline-flex;align-items:center;gap:8px;font-size:17px;font-weight:700;color:var(--ink);padding-inline-start:16px;border-inline-start:1px solid var(--line)}
.here svg{color:var(--brand)}
.upd{font-size:13px;color:var(--muted);white-space:nowrap;margin-inline-start:auto}
.back{display:inline-flex;align-items:center;gap:8px;min-block-size:44px;padding:0 18px;border-radius:999px;color:var(--ink);text-decoration:none;font-size:15px;font-weight:500;
border:1.5px solid rgba(46,196,201,.55);background:rgba(11,20,24,.5);transition:border-color .2s,box-shadow .2s;white-space:nowrap}
.back:hover{color:var(--ink);border-color:var(--brand);box-shadow:0 0 18px rgba(46,196,201,.35)}
@media (max-width:760px){.bg::before{background-image:url("/machine/assets/portal-hero-mobile.jpg");background-position:center top}}
@media (max-width:700px){.topbar .in{padding:10px 16px;gap:10px}.brand img{block-size:26px}.upd{display:none}.here{font-size:16px;padding-inline-start:10px;margin-inline-end:auto}
.back{padding:0 14px}.back span{display:none}.back::after{content:"לראשי";font-size:14px}}
@media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}
"""


def _icon(name):
    return f'<svg class="ni" viewBox="0 0 24 24" aria-hidden="true">{ICONS[name]}</svg>'


def bg_html(kind="image"):
    """kind: image - התמונה של דף השער חלשה מאחור; glow - רק זוהר מותג עדין."""
    return f'<div class="bg{" glow" if kind == "glow" else ""}" aria-hidden="true"></div>'


def _page(active):
    for cid, name, page, ic in PAGES:
        if cid == active:
            return name, ic
    return "", "bars"


# הלקוח שהדפים נבנים עבורו עכשיו (מ-17/11/2026, כמה לקוחות). build_hub קובע לפני כל לקוח: set_client(...).
# slug=None = דף משותף של המכונה (חדר הצוות, מרכז הבקרה, המנויים) - חוזר לשער המכונה (/), בלי סינון לקוח.
CTX = {"slug": None, "name": "מדפסה", "back": "/"}


def set_client(slug=None, name="מדפסה"):
    CTX.update(slug=slug, name=name, back=f"/c/{slug}/" if slug else "/")


def client_script():
    """בדף של לקוח: כל קריאה ל-/api/ מקבלת client=<slug>, כדי שהשרת יחזיר רק את הנתונים שלו."""
    if not CTX["slug"]:
        return ""
    return ('<script>(function(){var s=' + repr(CTX["slug"]).replace("'", '"') + ',f=window.fetch;window.fetch=function(u,o){'
            'if(typeof u==="string"&&u.indexOf("/api/")===0&&!/[?&]client=/.test(u)){u+=(u.indexOf("?")<0?"?":"&")+"client="+encodeURIComponent(s)}'
            'return f.call(this,u,o)}})();</script>')


def nav_html(active, updated, logo_src, back=None):
    """הפס העליון של כל דף פנימי (הכרעת מתן 05/11/2026): בלי קישורים לדפים אחרים - רק הלוגו, שם הדף הנוכחי,
    מתי עודכן (updated=None - בלי, למשל בדף חי כמו הסטודיו), וכפתור אחד חזרה לדף הראשי.
    דף של לקוח חוזר לשער של הלקוח (/c/<slug>/), דף משותף - לשער המכונה (/)."""
    back = back or CTX["back"]
    who = CTX["name"]
    name, ic = _page(active)
    logo = (f'<img src="{logo_src}" alt="{who}" width="96" height="30">' if logo_src
            else f'<span class="brandText">{who}</span>')
    return (client_script() + f'<header class="topbar"><div class="in">'
            f'<a class="brand" href="{back}" aria-label="{who} - לדף הראשי">{logo}</a>'
            f'<span class="here">{_icon(ic)}<span>{name}</span></span>'
            + (f'<span class="upd">עודכן {updated.day}/{updated.month} {updated:%H:%M}</span>' if updated else '<span class="upd"></span>')
            + f'<a class="back" href="{back}">{_icon("back")}<span>לדף הראשי</span></a></div></header>')
