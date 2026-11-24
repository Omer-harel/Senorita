# דף השער - clients/<לקוח>/hub/portal.html. נבנה מ-build_hub.py לצד שאר דפי ההאב, ומוגש בשורש (/) של hub.madpesa.co.il
# *בלי* שער: זו מעטפת סטטית בלי שום נתון - לוגו, תמונת רקע, כותרת ושבעה כרטיסים לכל דף. הכרטיסים "כבויים" (אפורים, מנעול)
# עד שהשרת עונה 200 ל-GET /api/me, ואז הם נפתחים לקישור ישיר. לחיצה על "כניסה למערכת" או על כרטיס כבוי פותחת את
# טופס הכניסה כחלון מודאלי (<dialog>) שמגיש POST /login עם next=<הדף>; בלי JS הקישורים מובילים ל-/login כרגיל.
#
# העיצוב (05/11/2026, הגרסה השנייה): מתן שלח קומפוננטת Next.js (madpesa-studio-home.zip - StudioHome.tsx + module.css)
# וביקש לא לשנות את העיצוב, רק להתאים נתיבים, לשים את לוגו מדפסה במקום הכיתוב, ולפתוח את הכניסה כמודאל.
# הקובץ הזה הוא ההעברה אחד-לאחד של הקומפוננטה ל-HTML+CSS רגיל (השרת שלנו הוא פייתון, בלי React): אותם ערכים,
# אותן נקודות שבירה (1100 / 760), מסך אחד בלי גלילה (100dvh). הצבעים כאן (#2EC4C9 / #FF9F1C) הם של העיצוב שמתן שלח.
# תמונות הרקע: hub/assets/portal-hero-{desktop,mobile}.jpg - מהזיפ (bg-desktop / bg-mobile). ציבוריות בשרת.
# הגרסה הראשונה (רובוט בודד / צוות רובוטים, שלוש סקיצות) - בהיסטוריית git ובסקיצות hub/sketches/portal-*.

import argparse
import base64
import sys
from pathlib import Path

# מ-17/11/2026 (כמה לקוחות): שני סוגי שערים.
#   שער המכונה  - / (machine/hub/portal.html): כרטיס לכל לקוח + שלושת הדפים המשותפים.
#   שער לקוח    - /c/<slug>/ (clients/<לקוח>/hub/portal.html): הדפים של הלקוח הזה בלבד, עם השם, הלוגו והקישורים שלו.
MACHINE_TITLE = "מדפסה סטודיו סושיאל"
MACHINE_EYEBROW = "MADPESA SOCIAL STUDIO"
TAGS = ["תוכן", "קמפיינים", "ניהול סושיאל", "תוצאות"]
ASSETS = "/machine/assets/"     # תמונות הרקע - machine/hub/assets/portal-hero-*.jpg, ציבוריות בשרת

# הדפים של כל לקוח: (שם, דף בתוך hub/, גוון, אייקון)
CLIENT_PAGES = [
    ("אישורים", "approvals.html", "orange", "check"),   # בדף עצמו: "מרכז האישורים" (הארוך לא נכנס באריח)
    ("קמפיינים", "index.html", "teal", "calendar"),
    ("לידים", "leads.html", "teal", "funnel"),
    ("הסטודיו", "studio.html", "orange", "layers"),
    ("הרדאר", "radar.html", "teal", "radar"),
    ("דפי הנחיתה", "landings.html", "orange", "link"),
]
# הדפים המשותפים של המכונה (צוות אחד לכל הלקוחות, הוצאות משותפות): /machine/<דף>
SHARED_PAGES = [
    ("חדר הצוות", "team.html", "orange", "bot"),
    ("מרכז הבקרה", "control.html", "teal", "bars"),
    ("המנויים", "subscriptions.html", "orange", "card"),
]
MADPESA_LINKS = [   # הקישורים בכותרת של שער המכונה - העמודים של מדפסה (נשלפו מ-Meta 05/11/2026)
    {"label": "פייסבוק של מדפסה", "short": "פייסבוק", "url": "https://www.facebook.com/madpesail", "icon": "facebook"},
    {"label": "אינסטגרם של מדפסה", "short": "אינסטגרם", "url": "https://www.instagram.com/madpesa_workshop/", "icon": "instagram"},
    {"label": "Meta Business Suite", "short": "Meta Business", "url": "https://business.facebook.com/", "icon": "business"},
    {"label": "האתר של מדפסה", "short": "madpesa.co.il", "url": "https://madpesa.co.il", "icon": "globe"},
]

ICONS = {
    "calendar": '<rect x="3" y="4" width="18" height="17" rx="2.5"/><path d="M3 9h18M8 2v4M16 2v4"/>',
    "bot": '<rect x="4" y="7" width="16" height="13" rx="4"/><path d="M12 3v4M10 3h4"/><circle cx="9" cy="12.5" r="1.3" fill="currentColor"/>'
           '<circle cx="15" cy="12.5" r="1.3" fill="currentColor"/><path d="M9.5 16.2c1.4 1 3.6 1 5 0"/>',
    "funnel": '<path d="M3 4h18l-7 8.5V19l-4 2v-8.5Z"/>',
    "layers": '<path d="m12 3 9 5-9 5-9-5 9-5ZM3 13l9 5 9-5M3 17l9 5 9-5"/>',
    "bars": '<path d="M4 21h16M7 21v-6M12 21V9M17 21V4"/>',
    "card": '<rect x="2" y="5" width="20" height="14" rx="2.5"/><path d="M2 10h20M6 15h4"/>',
    "link": '<path d="M10 14a4.5 4.5 0 0 0 6.4 0l3.2-3.2a4.5 4.5 0 0 0-6.4-6.4L12 5.6"/><path d="M14 10a4.5 4.5 0 0 0-6.4 0l-3.2 3.2a4.5 4.5 0 0 0 6.4 6.4L12 18.4"/>',
    "check": '<path d="M9 11l3 3 8-8"/><path d="M20 12v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h9"/>',
    "radar": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.3" fill="currentColor"/><path d="m12 12 5.5-5.5"/>',
    "facebook": '<path d="M15 3h-2.5A3.5 3.5 0 0 0 9 6.5V10H6.5v3.5H9V21h3.5v-7.5H15l.5-3.5h-3V7a1 1 0 0 1 1-1H15Z"/>',
    "instagram": '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.3" cy="6.7" r="0.6" fill="currentColor"/>',
    "business": '<rect x="3" y="7" width="18" height="13" rx="2.5"/><path d="M9 7V5.5A1.5 1.5 0 0 1 10.5 4h3A1.5 1.5 0 0 1 15 5.5V7M3 12.5h18"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 3.6 9A14 14 0 0 1 12 21a14 14 0 0 1-3.6-9A14 14 0 0 1 12 3Z"/>',
    "arrow": '<path d="M19 12H5M11 6l-6 6 6 6"/>',
    "store": '<path d="M3 9l1.5-5h15L21 9"/><path d="M3 9h18v2a3 3 0 0 1-6 0 3 3 0 0 1-6 0 3 3 0 0 1-6 0Z"/><path d="M5 13v8h14v-8M10 21v-5h4v5"/>',
    "lock": '<rect x="4" y="11" width="16" height="10" rx="2.5"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    "close": '<path d="M6 6l12 12M18 6 6 18"/>',
    "logout": '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="m16 17 5-5-5-5M21 12H9"/>',
}


def icon(name, cls=""):
    c = f' class="{cls}"' if cls else ""
    return (f'<svg{c} viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{ICONS[name]}</svg>')


def logo_data(client_dir):
    try:
        return "data:image/png;base64," + base64.b64encode((client_dir / "assets" / "logo.png").read_bytes()).decode("ascii")
    except OSError:
        return ""


GOOGLE_G = ('<svg viewBox="0 0 48 48" aria-hidden="true"><path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z"/>'
            '<path fill="#FF3D00" d="m6.3 14.7 6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/>'
            '<path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z"/>'
            '<path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z"/></svg>')

CSS = """
:root{--bg:#0b1418;--text:#eef4f5;--muted:#c9d6d9;--teal:#2ec4c9;--orange:#ff9f1c;--on-orange:#1b1206;--pad:56px}
*{box-sizing:border-box;margin:0;padding:0}html{color-scheme:dark}
body{font-family:"Heebo","Assistant",-apple-system,"Segoe UI",Arial,sans-serif;font-size:16px;line-height:1.5;color:var(--text);background:var(--bg);-webkit-font-smoothing:antialiased}
a{text-decoration:none;color:inherit}a:focus-visible,button:focus-visible{outline:2px solid var(--teal);outline-offset:3px}
svg{flex:none}
.skip{position:absolute;inline-size:1px;block-size:1px;overflow:hidden;clip-path:inset(50%)}
.skip:focus{inline-size:auto;block-size:auto;clip-path:none;inset-inline-start:16px;inset-block-start:12px;background:var(--orange);color:var(--on-orange);padding:8px 14px;border-radius:8px;z-index:50}
.root{position:relative;height:100vh;height:100dvh;min-height:620px;overflow:hidden;display:flex;flex-direction:column;isolation:isolate;
background:var(--bg) url(__ASSETS__portal-hero-desktop.jpg) left center/cover no-repeat}
.root::before,.root::after{content:"";position:absolute;inset:0;pointer-events:none;z-index:-1}
.root::before{background:linear-gradient(to left,rgba(11,20,24,.7) 0%,rgba(11,20,24,.35) 34%,rgba(11,20,24,0) 52%)}
.root::after{background:linear-gradient(to bottom,rgba(11,20,24,.55) 0%,rgba(11,20,24,0) 13%,rgba(11,20,24,0) 70%,rgba(11,20,24,.55) 90%)}
/* כותרת */
.header{height:104px;flex:none;padding:0 var(--pad);display:flex;align-items:center;justify-content:space-between;gap:24px}
.brand{display:flex;align-items:center;gap:14px}
.logo{height:58px;width:auto;display:block;filter:drop-shadow(0 2px 10px rgba(0,0,0,.45))}
.headerEnd{display:flex;align-items:center;gap:28px}
.social{display:flex;align-items:center;gap:12px}
.socialBtn{width:48px;height:48px;border-radius:50%;display:flex;align-items:center;justify-content:center;border:1px solid rgba(46,196,201,.45);
background:rgba(11,20,24,.55);-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);transition:border-color .2s,box-shadow .2s}
.socialBtn svg{width:22px;height:22px}.socialBtn:hover{border-color:var(--teal);box-shadow:0 0 18px rgba(46,196,201,.45)}
.headerCta{display:inline-flex;align-items:center;gap:12px;min-height:52px;padding:0 26px;border-radius:999px;border:1.5px solid rgba(46,196,201,.6);
background:rgba(11,20,24,.6);font-size:17px;font-weight:500;transition:border-color .2s,box-shadow .2s;cursor:pointer}
.headerCta svg,.cta svg{width:20px;height:20px;stroke-width:2.2}
.headerCta:hover{border-color:var(--teal);box-shadow:0 0 18px rgba(46,196,201,.35)}
/* מחוברים (מתן 06/11/2026): דף השער הוא דף הבית - בלי כפתורי "לדף הבית"; "יציאה" בסגנון הכפתור העליון */
html.open .in{display:none}
.out{display:none;align-items:center;gap:12px;min-height:52px;padding:0 26px;border-radius:999px;border:1.5px solid rgba(46,196,201,.6);background:rgba(11,20,24,.6);font-size:17px;font-weight:500;color:var(--text);text-decoration:none;transition:border-color .2s,box-shadow .2s;cursor:pointer}
.out svg{width:20px;height:20px;stroke-width:2.2}.out:hover{border-color:var(--teal);box-shadow:0 0 18px rgba(46,196,201,.35)}
html.open .out-h{display:inline-flex}
/* גיבור */
.hero{flex:1;min-height:0;padding:0 var(--pad);display:flex;align-items:center}
.heroText{width:min(560px,42vw);display:flex;flex-direction:column;gap:26px;text-shadow:0 2px 18px rgba(11,20,24,.6)}
.eyebrow{font-size:15px;font-weight:500;letter-spacing:6px;color:var(--muted);text-align:right}
.title{font-size:clamp(40px,4.45vw,64px);line-height:1.1;font-weight:800;letter-spacing:-1.3px}
.accent{color:var(--orange)}
.tags{display:flex;flex-wrap:wrap;gap:16px;font-size:19px}.tags span[aria-hidden]{color:#4e666c}
.cta{align-self:flex-start;margin-top:6px;display:inline-flex;align-items:center;gap:22px;min-height:64px;padding:0 40px;border-radius:999px;background:var(--orange);
color:var(--on-orange);font-size:21px;font-weight:700;text-shadow:none;box-shadow:0 12px 44px rgba(255,159,28,.32);transition:transform .2s,box-shadow .2s;cursor:pointer}
.cta:hover{transform:translateY(-2px);box-shadow:0 14px 52px rgba(255,159,28,.45)}
/* אריחי הדפים (זכוכית) */
.tiles{flex:none;padding:0 var(--pad) 52px;display:grid;grid-template-columns:repeat(var(--n,9),minmax(0,1fr));gap:18px}
.logoText{font-size:30px;font-weight:800;letter-spacing:-.5px;text-shadow:0 2px 12px rgba(0,0,0,.5)}
.tile.client .tileLabel{font-size:clamp(15px,1.3vw,19px)}
.tile{position:relative;overflow:hidden;height:clamp(104px,14.5vh,132px);border-radius:22px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;
background:linear-gradient(160deg,rgba(255,255,255,.1),rgba(255,255,255,.025) 45%,rgba(255,255,255,.04));-webkit-backdrop-filter:blur(20px) saturate(160%);backdrop-filter:blur(20px) saturate(160%);
border:1px solid rgba(255,255,255,.14);box-shadow:inset 0 1px 0 rgba(255,255,255,.16),0 10px 30px rgba(0,0,0,.35);
transition:border-color .25s ease,box-shadow .25s ease,transform .25s ease,background .25s ease,opacity .25s ease}
.tile>*{position:relative;z-index:1}
.tile::after{content:"";position:absolute;z-index:0;width:75%;height:90%;bottom:-55%;border-radius:50%;filter:blur(22px);opacity:.35;pointer-events:none;transition:opacity .25s ease}
.teal::after{left:-28%;background:rgba(46,196,201,.7)}.orange::after{right:-28%;background:rgba(255,159,28,.7)}
.tileIcon{width:clamp(32px,3vw,46px);height:clamp(32px,3vw,46px);transition:filter .25s ease}
.teal .tileIcon{color:var(--teal)}.orange .tileIcon{color:var(--orange)}
.tile{position:relative}.tile .cnt{position:absolute;inset-block-start:8px;inset-inline-start:8px;min-inline-size:24px;block-size:24px;padding:0 7px;border-radius:999px;background:#FF9F1C;color:#1B1206;font-size:13px;font-weight:800;display:grid;place-items:center;box-shadow:0 0 14px rgba(255,159,28,.6)}
.tileLabel{font-size:clamp(15px,1.45vw,21px);font-weight:700;white-space:nowrap}
.tile:hover,.tile:focus-visible{transform:translateY(-3px);background:linear-gradient(160deg,rgba(255,255,255,.14),rgba(255,255,255,.04) 45%,rgba(255,255,255,.06));outline:none}
.tile:hover::after,.tile:focus-visible::after{opacity:.9}
.teal:hover,.teal:focus-visible{border-color:rgba(46,196,201,.9);box-shadow:inset 0 1px 0 rgba(255,255,255,.22),0 0 0 1px rgba(46,196,201,.35),0 0 30px rgba(46,196,201,.5),0 16px 40px rgba(0,0,0,.4)}
.orange:hover,.orange:focus-visible{border-color:rgba(255,159,28,.9);box-shadow:inset 0 1px 0 rgba(255,255,255,.22),0 0 0 1px rgba(255,159,28,.35),0 0 30px rgba(255,159,28,.45),0 16px 40px rgba(0,0,0,.4)}
.teal:hover .tileIcon,.teal:focus-visible .tileIcon{filter:drop-shadow(0 0 8px rgba(46,196,201,.85))}
.orange:hover .tileIcon,.orange:focus-visible .tileIcon{filter:drop-shadow(0 0 8px rgba(255,159,28,.85))}
/* לפני הכניסה: האריחים כבויים - אפורים, בלי זוהר, עם מנעול. אחרי /api/me = 200 הם נדלקים. */
.lk{position:absolute;top:10px;left:10px;width:22px;height:22px;border-radius:50%;display:grid;place-items:center;background:rgba(255,255,255,.08);color:#8fa0a5}
.lk svg{width:12px;height:12px}
html.open .lk{display:none}
html:not(.open) .tile{opacity:.72}
html:not(.open) .tile .tileIcon{color:#7d8f94;filter:none}
html:not(.open) .tile .tileLabel{color:#b9c6ca}
html:not(.open) .tile::after{opacity:.12}
html:not(.open) .tile:hover{border-color:rgba(255,255,255,.3);box-shadow:inset 0 1px 0 rgba(255,255,255,.16),0 10px 30px rgba(0,0,0,.35);opacity:.9}
html:not(.open) .tile:hover .lk{color:var(--orange)}
/* חלון הכניסה (מודאל) */
.login{border:0;padding:0;background:transparent;color:var(--text);max-width:min(440px,calc(100vw - 32px));width:100%;margin:auto}
.login::backdrop{background:rgba(5,10,12,.72);-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px)}
.login .box{position:relative;background:rgba(11,20,24,.92);border:1px solid rgba(46,196,201,.4);border-radius:24px;padding:40px 28px 26px;
box-shadow:0 0 0 1px rgba(46,196,201,.12),0 0 50px rgba(46,196,201,.18),0 30px 80px rgba(0,0,0,.6)}
.login .x{position:absolute;top:14px;left:14px;width:40px;height:40px;border-radius:50%;border:1px solid rgba(255,255,255,.14);background:transparent;color:var(--muted);display:grid;place-items:center;cursor:pointer}
.login .x svg{width:18px;height:18px}.login .x:hover{border-color:var(--teal);color:var(--text)}
.login h2{font-size:26px;font-weight:800;text-align:center;letter-spacing:-.3px}
.login .sub{text-align:center;color:var(--muted);font-size:15px;margin-top:4px}
.login label{display:block;font-size:15px;font-weight:700;margin:18px 0 6px}
.login input{width:100%;min-height:50px;padding:0 14px;font:inherit;font-size:17px;border-radius:12px;background:#0b1418;border:1.5px solid rgba(201,214,217,.35);color:var(--text)}
.login input:focus{outline:2px solid var(--teal);outline-offset:1px;border-color:var(--teal)}
.login .go{margin-top:22px;width:100%;min-height:54px;border:0;border-radius:999px;font:inherit;font-size:18px;font-weight:700;cursor:pointer;background:var(--orange);color:var(--on-orange);
box-shadow:0 10px 36px rgba(255,159,28,.3);transition:transform .2s,box-shadow .2s}.login .go:hover{transform:translateY(-1px);box-shadow:0 14px 44px rgba(255,159,28,.42)}
.login .or{display:none;align-items:center;gap:12px;margin:20px 0 12px;font-size:14px;color:#8fa0a5}.login .or::before,.login .or::after{content:"";flex:1;border-top:1px solid rgba(255,255,255,.14)}
.login .google{display:none;align-items:center;justify-content:center;gap:10px;min-height:50px;border-radius:12px;font-weight:700;font-size:15px;border:1.5px solid rgba(255,255,255,.18);background:#101c21}
.login .google svg{width:20px;height:20px}.login .google:hover{background:#15242a}
html.madpesa .login .or{display:flex}html.madpesa .login .google{display:flex}
.login .foot{text-align:center;color:#8fa0a5;font-size:13px;margin-top:16px}
/* טאבלט */
@media (max-width:1100px){:root{--pad:32px}.headerCta{display:none}.tiles{gap:12px}
html.open .out-h{display:none}html.open .out-m{display:inline-flex;align-self:flex-start;text-shadow:none}}
/* מובייל */
@media (max-width:760px){
:root{--pad:16px}
.root{min-height:0;background:var(--bg) url(__ASSETS__portal-hero-mobile.jpg) center top/100% auto no-repeat}
.root::before{background:none}
.root::after{background:linear-gradient(to bottom,rgba(11,20,24,.75) 0%,rgba(11,20,24,0) 9%,rgba(11,20,24,0) 56%,rgba(11,20,24,.82) 66%,rgba(11,20,24,.7) 82%)}
.header{height:68px;gap:8px}.logo{height:36px}.logoText{font-size:22px}
.social{gap:6px}.socialBtn{width:44px;height:44px}.socialBtn svg{width:19px;height:19px}
.hero{align-items:flex-end;padding-bottom:14px}.heroText{width:100%;gap:14px}
.eyebrow,.tags,.brDesktop{display:none}
.title{font-size:27px;line-height:1.15;letter-spacing:-.4px}
.cta,html.open .out-m{align-self:stretch;justify-content:center;gap:12px;min-height:48px;padding:0 20px;margin-top:0;font-size:17px}.cta svg{width:17px;height:17px}
.tiles{grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;padding-bottom:max(14px,env(safe-area-inset-bottom))}
.tile{height:58px;border-radius:14px;gap:3px}.tile::after{height:110%;bottom:-70%;filter:blur(16px)}
.tile:hover,.tile:focus-visible{transform:none}
.tileIcon{width:22px;height:22px}.tileLabel{font-size:13px}
.lk{top:6px;left:6px;width:18px;height:18px}.lk svg{width:10px;height:10px}
.wide{grid-column:span 3;height:52px;flex-direction:row;gap:10px}.wide .tileLabel{font-size:15px}
.login .box{padding:34px 20px 22px}
}
@media (prefers-reduced-motion:reduce){.tile,.cta,.tileIcon,.headerCta,.login .go{transition:none}.tile:hover,.cta:hover,.login .go:hover{transform:none}}
"""

JS = """
(function(){
var h=document.documentElement,dlg=document.getElementById('login'),nextInput=document.getElementById('login-next');
if(/\\.madpesa\\.co\\.il$/.test(location.hostname)){h.classList.add('madpesa');
  var g=document.getElementById('login-google');if(g){g.href=g.dataset.app+'/auth/signin?callbackUrl='+encodeURIComponent(location.origin+'/');}}
function openLogin(next){if(!dlg||!dlg.showModal)return false;nextInput.value=next||'/';dlg.showModal();
  var u=document.getElementById('login-user');if(u)setTimeout(function(){u.focus();},50);return true;}
function open(){h.classList.add('open');
  document.querySelectorAll('.tile[data-page]').forEach(function(a){a.href=a.dataset.page;});
  /* כמה דברים מחכים לאישור (רק אחרי כניסה): על אריח האישורים בשער לקוח, ועל כרטיס כל לקוח בשער המכונה */
  document.querySelectorAll('.tile[data-count]').forEach(function(t){
    fetch(t.dataset.count,{credentials:'same-origin',cache:'no-store'}).then(function(r){return r.ok?r.json():null}).then(function(d){
      if(!d||!d.count||t.querySelector('.cnt'))return;
      var b=document.createElement('span');b.className='cnt';b.textContent=d.count;b.setAttribute('aria-label',d.count+' מחכים לאישור');t.appendChild(b);}).catch(function(){});});
}
document.addEventListener('click',function(e){
  if(h.classList.contains('open'))return;
  var a=e.target.closest('a.in, a.tile[data-page]');if(!a)return;
  var next=a.classList.contains('tile')?a.dataset.page:'/';
  if(openLogin(next))e.preventDefault();});
var x=document.getElementById('login-close');if(x)x.addEventListener('click',function(){dlg.close();});
if(dlg)dlg.addEventListener('click',function(e){if(e.target===dlg)dlg.close();});
if(location.search.indexOf('open=1')>-1){open();return;}
fetch('/api/me',{credentials:'same-origin',cache:'no-store'}).then(function(r){if(r.ok)open();}).catch(function(){});
})();
"""


def tile(name, page, tone, ic, wide=False, count=None, extra=""):
    login = "/login?next=" + page.replace("#", "%23")
    cnt = f' data-count="{count}"' if count else ""
    return (f'<a class="tile {tone}{" wide" if wide else ""}{(" " + extra) if extra else ""}" href="{login}" data-page="{page}"{cnt}>{icon(ic, "tileIcon")}'
            f'<span class="tileLabel">{name}</span><span class="lk" aria-label="נעול עד הכניסה">{icon("lock")}</span></a>')


def link_buttons(links):
    return "".join(f'<a href="{l["url"]}" target="_blank" rel="noopener noreferrer" aria-label="{l["label"]}" title="{l["short"]}" class="socialBtn">{icon(l.get("icon") or "globe")}</a>'
                   for l in links if l.get("icon") in ICONS)


def render(logo, tiles_html, n_tiles, *, page_title, eyebrow, headline, brand, links, home="/", back=None,
           assets=ASSETS, app_url="https://app.madpesa.co.il"):
    """home - לאן הלוגו מוביל ולאן חוזרים אחרי כניסה; back - (שער לקוח) כפתור "כל הלקוחות" לשער המכונה."""
    social = link_buttons(links)
    tags = '<span aria-hidden="true">|</span>'.join(f"<span>{t}</span>" for t in TAGS)
    tiles = tiles_html
    logo_html = (f'<img class="logo" src="{logo}" alt="{brand}" width="1461" height="430">' if logo else f'<span class="logoText">{brand}</span>')
    back_html = (f'<a href="{back}" class="socialBtn" aria-label="כל הלקוחות" title="כל הלקוחות">{icon("store")}</a>' if back else "")
    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow"><title>{page_title}</title>
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700;800&display=swap" rel="stylesheet">
<style>{CSS.replace("__ASSETS__", assets)}</style></head>
<body><a class="skip" href="#main">דילוג לתוכן</a>
<div class="root">
<header class="header"><a href="{home}" class="brand" aria-label="{brand}, בית">{logo_html}</a>
<div class="headerEnd"><nav aria-label="קישורים חיצוניים" class="social">{back_html}{social}</nav>
<a href="/login?next={home}" class="headerCta in">כניסה למערכת {icon("arrow")}</a><a class="out out-h" href="/logout">יציאה {icon("logout")}</a></div></header>
<main id="main" class="hero"><div class="heroText"><p class="eyebrow" dir="ltr">{eyebrow}</p>
<h1 class="title">{headline}</h1>
<p class="tags">{tags}</p>
<a href="/login?next={home}" class="cta in">כניסה למערכת {icon("arrow")}</a><a class="out out-m" href="/logout">יציאה {icon("logout")}</a></div></main>
<nav aria-label="דפי המערכת" class="tiles" style="--n:{n_tiles}">{tiles}</nav>
</div>
<dialog id="login" class="login" aria-labelledby="login-title"><div class="box">
<button type="button" class="x" id="login-close" aria-label="סגירה">{icon("close")}</button>
<h2 id="login-title">הצוות מחכה לך</h2><p class="sub">כניסה למדפסה סטודיו סושיאל</p>
<form method="post" action="/login"><input type="hidden" name="next" id="login-next" value="{home}">
<label for="login-user">שם משתמש</label><input id="login-user" name="user" autocomplete="username" autocapitalize="none" spellcheck="false" required dir="ltr">
<label for="login-pass">סיסמה</label><input id="login-pass" name="password" type="password" autocomplete="current-password" required dir="ltr">
<button type="submit" class="go">כניסה</button></form>
<p class="or"><span>או</span></p><a class="google" id="login-google" data-app="{app_url}" href="/login?next=/">{GOOGLE_G}כניסה עם Google של מערכת מדפסה</a>
<p class="foot">למורשים בלבד</p></div></dialog>
<script>{JS}</script></body></html>"""


def build_client(client, logo=None):
    """שער הלקוח: clients/<לקוח>/hub/portal.html, בכתובת /c/<slug>/."""
    base = f"/c/{client.slug}/hub/"
    hide = set(client.data.get("hide_pages") or [])   # לקוח אורגני בלבד (תדר 118) מסתיר דפים שאין לו בהם תוכן
    tiles = [tile(n, base + page, tone, ic, count=(f"/api/approvals?count=1&client={client.slug}" if page == "approvals.html" else None))
             for n, page, tone, ic in CLIENT_PAGES if page not in hide]
    if client.data.get("board"):                       # לוח התוכן (board_page.py)
        tiles.insert(0, tile("לוח התוכן", base + "board.html", "orange", "instagram"))
    tiles.append(tile("כל הלקוחות", "/", "teal", "store"))
    hub_dir = client.hub_dir
    hub_dir.mkdir(parents=True, exist_ok=True)
    out = hub_dir / "portal.html"
    out.write_text(render(logo_data(client.dir) if logo is None else logo, "".join(tiles), len(tiles),
                          page_title=f"{client.name} - מדפסה סטודיו סושיאל", eyebrow=client.eyebrow,
                          headline=f'סטודיו שיווק <br class="brDesktop">וסושיאל חכם,<br>לעסק <span class="accent">{client.name}.</span>',
                          brand=client.name, links=client.links, home=client.url, back="/"), encoding="utf-8")
    return out


def build_machine(all_clients, out_dir, madpesa_dir):
    """שער המכונה: machine/hub/portal.html, בכתובת /. כרטיס לכל לקוח (עם מונה האישורים שלו) + הדפים המשותפים."""
    tiles = [tile(c.name, c.url, "teal" if i % 2 == 0 else "orange", "store", count=f"/api/approvals?count=1&client={c.slug}", extra="client")
             for i, c in enumerate(all_clients)]
    tiles += [tile(n, "/machine/" + page, tone, ic) for n, page, tone, ic in SHARED_PAGES]
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "portal.html"
    out.write_text(render(logo_data(madpesa_dir), "".join(tiles), len(tiles), page_title=MACHINE_TITLE, eyebrow=MACHINE_EYEBROW,
                          headline='סטודיו שיווק <br class="brDesktop">וסושיאל חכם,<br><span class="accent">לכל העסקים שלך.</span>',
                          brand="מדפסה", links=MADPESA_LINKS, home="/"), encoding="utf-8")
    return out


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(root / "live"))
    import clients as reg
    cl = reg.all_clients()
    for c in cl:
        print("✅", build_client(c).relative_to(root))
    print("✅", build_machine(cl, root / "machine" / "hub", reg.by_slug(reg.DEFAULT_SLUG).dir).relative_to(root))
    sys.exit(0)
