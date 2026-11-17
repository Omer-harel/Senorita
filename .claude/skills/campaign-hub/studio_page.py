# הסטודיו - clients/<לקוח>/hub/studio.html. נבנה מ-build_hub.py לצד חדר הצוות. מקומי בלבד, לעולם לא ב-public/.
# הדף הוא מעטפת סטטית: כל הנתונים מגיעים חיים משרת ה-hub (GET /api/studio) אחרי כניסה, ולכן בלי השרת הוא
# מציג רק הודעה. תוכנית: docs/organic-studio-plan.md (שלב א׳, נבנה 04/11/2026 לפי המוקאפ hub/sketches/studio.html).
#
# מה יש בדף:
#   - הלוח: שבוע אחרי שבוע - הפוסטים של מתן (studio_posts) והפוסטים של הצוות (תמונת המצב שהמק כותב ל-studio_sync).
#   - המלחין: תמונות מהטלפון (עולות דרך השרת לדלי פרטי), כיתוב (אחד, או נפרד לאינסטגרם), רשתות, תאריך ושעה
#     בשעון ישראל (מתן בחו"ל - הדף לא סומך על שעון הטלפון), טקסט חלופי, ותיבת הבדיקה שהמק ממלא (dry-run של הכלי הנעול).
#   - "לתזמון" = ה"כן" של מתן (הכרעה 04/11/2026). הדף שואל פעם אחת "זה ה'כן' שלך?", ואז המק מתזמן תוך דקה.
#   - סוג (מ-06/11/2026, שלבים ב׳-ג׳ של התוכנית): שלושה אריחים בראש הכרטיס - פוסט (פיד, 4:5, תמונות), סטורי (9:16,
#     תמונה אחת או סרטון, בלי כיתוב, קריאה לפעולה שנצרבת בתמונה - ל-API של Meta אין סטיקרים), ריל (סרטון עד 90 שניות עם
#     כיתוב). סרטון מהטלפון עולה דרך השרת (עד 50MB), המק ממיר ל-9:16 ומכין כריכה - הכרטיס מציג אותה.
# עיצוב: כהה וזכוכית כמו שאר דפי ההאב (06/11/2026) - רקע הסוכנים והפס העליון (רק "לדף הראשי") מ-hub_theme.py.
# שמות המחלקות לא השתנו, כי ה-JS בונה את הכרטיסים לפיהן. אייקוני SVG, בלי אימוג'י, CSS לוגי (RTL).

import datetime as dt
from pathlib import Path

import control_page
import hub_theme

CSS = """
:root{--fb:#1877F2;--ig:#C13584;--ok:#5FD39A;--okbg:rgba(95,211,154,.12);--bad:#FF7A6B;--badbg:rgba(255,122,107,.12);
--field:rgba(11,20,24,.7);--card:rgba(17,30,35,.85);--soft2:rgba(255,255,255,.06)}
html{scroll-behavior:smooth}
.wrap{max-inline-size:1240px;margin-inline:auto;padding-inline:24px}
svg.i{inline-size:18px;block-size:18px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;flex:none}
button{font:inherit;color:inherit}
[hidden]{display:none!important}
.head{display:flex;flex-wrap:wrap;align-items:center;gap:10px 14px;padding-block:26px 6px}
.head h1{font-size:30px;font-weight:900;line-height:1.1}
.mac{font-size:12.5px;font-weight:700;padding:4px 11px;border-radius:999px;background:var(--soft2);color:var(--muted);display:inline-flex;align-items:center;gap:6px;border:1px solid var(--line)}
.mac::before{content:"";inline-size:8px;block-size:8px;border-radius:50%;background:currentColor}
.mac.on{background:var(--okbg);color:var(--ok);border-color:rgba(95,211,154,.35)}.mac.on::before{box-shadow:0 0 8px currentColor}
.mac.off{background:rgba(255,159,28,.12);color:var(--a700);border-color:rgba(255,159,28,.4)}
.bar{display:flex;flex-wrap:wrap;align-items:center;gap:10px 14px;padding-block:14px 8px}
.week{display:inline-flex;align-items:center;gap:4px;background:var(--card);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);border:1px solid var(--edge);border-radius:999px;padding:4px 6px}
.week b{padding:0 8px;font-size:15px;min-inline-size:118px;text-align:center}
.week button{inline-size:36px;block-size:36px;border:0;background:var(--soft2);border-radius:50%;cursor:pointer;display:grid;place-items:center;color:var(--soft)}
.week button:hover{background:rgba(46,196,201,.15);color:var(--ink)}
.week button.txt{inline-size:auto;padding:0 12px;border-radius:999px;font-size:13px;font-weight:700}
.stats{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:13.5px;color:var(--soft)}.stats b{font-size:17px;color:var(--ink);margin-inline-end:4px}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-block-size:44px;padding:0 18px;border-radius:999px;border:1.5px solid transparent;background:var(--brand);color:#0B1418;font-weight:700;font-size:15px;cursor:pointer;text-decoration:none;transition:background .15s,box-shadow .15s}
.btn:hover{box-shadow:0 0 18px rgba(46,196,201,.45);color:#0B1418}.btn:disabled{opacity:.5;cursor:default;box-shadow:none}
.btn.ghost{background:transparent;color:var(--ink);border-color:rgba(46,196,201,.55)}.btn.ghost:hover{background:rgba(46,196,201,.1);color:var(--ink)}
.btn.warm{background:var(--accent);color:var(--on-accent)}.btn.warm:hover{box-shadow:0 0 22px rgba(255,159,28,.5);color:var(--on-accent)}
.btn.danger{background:transparent;color:var(--bad);border-color:rgba(255,122,107,.5)}.btn.danger:hover{background:var(--badbg);color:var(--bad);box-shadow:none}
.btn.sm{min-block-size:36px;padding:0 14px;font-size:14px}
.bar .btn{margin-inline-start:auto}
.grid{display:grid;grid-template-columns:minmax(0,1fr) 440px;gap:24px;padding-block:6px 48px;align-items:start}
h2{font-size:17px;font-weight:800;margin-block:12px 8px;color:var(--soft)}
.day{margin-block-end:16px}
.day h3{font-size:15px;font-weight:800;display:flex;align-items:baseline;gap:8px;margin-block-end:8px}.day h3 span{font-weight:500;color:var(--muted);font-size:13px}
.day h3.today b{color:var(--accent)}
.day.empty h3{color:var(--muted);font-weight:600}
.post{display:grid;grid-template-columns:72px 1fr;gap:12px;background:var(--glass);-webkit-backdrop-filter:blur(16px);backdrop-filter:blur(16px);border:1px solid var(--edge);border-radius:16px;padding:12px;margin-block-end:10px;text-align:start;box-shadow:inset 0 1px 0 rgba(255,255,255,.06)}
.post .th{inline-size:72px;block-size:90px;border-radius:10px;object-fit:cover;background:var(--soft2);display:block}
.post .th.empty{display:grid;place-items:center;color:var(--muted);border:1px dashed rgba(255,255,255,.22)}
.post .bd{display:grid;gap:6px;min-inline-size:0;align-content:start}
.post .hd{display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center}.post .hd b{font-size:16px}
.post .tx{font-size:14px;color:var(--soft);overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;white-space:pre-line}
.post .ft{display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center;font-size:13px;color:var(--muted)}
.post .ft .btn{margin-inline-start:auto}
.post .err{font-size:13px;color:var(--a700);font-weight:700}
.net{display:inline-flex;gap:4px;align-items:center}.net i{inline-size:22px;block-size:22px;border-radius:6px;display:grid;place-items:center;color:#fff;font-style:normal;font-size:12px;font-weight:900;line-height:1}
.net .f{background:var(--fb)}.net .g{background:var(--ig)}.net i.off{background:rgba(255,255,255,.1);color:var(--muted)}
.st{display:inline-flex;align-items:center;gap:5px;font-size:12.5px;font-weight:700;padding:2px 10px;border-radius:999px;background:var(--soft2);color:var(--soft)}
.st::before{content:"";inline-size:8px;block-size:8px;border-radius:50%;background:currentColor}
.st.sched{background:rgba(46,196,201,.14);color:var(--b700)}.st.pub{background:var(--okbg);color:var(--ok)}.st.draft{background:var(--soft2);color:var(--muted)}
.st.wait{background:rgba(255,159,28,.14);color:var(--a700)}.st.miss,.st.fail{background:var(--badbg);color:var(--bad)}.st.cancel{background:var(--soft2);color:var(--muted);text-decoration:line-through}
.who{font-size:12.5px;color:var(--muted)}.who b{color:var(--soft);font-weight:700}
.post.mine{border-color:rgba(255,159,28,.5);box-shadow:inset 0 1px 0 rgba(255,255,255,.06),0 0 18px rgba(255,159,28,.12)}
.post.mine.sched{border-color:rgba(46,196,201,.5);box-shadow:inset 0 1px 0 rgba(255,255,255,.06),0 0 18px rgba(46,196,201,.12)}
.legend{display:flex;flex-wrap:wrap;gap:8px 14px;font-size:13px;color:var(--muted);padding-block:10px 0}
.weeks{display:grid;gap:12px;margin-block-end:18px}.weeks:empty{display:none}
.wk{border:1px solid rgba(255,159,28,.45);border-radius:16px;padding:14px 16px;background:rgba(255,159,28,.06);display:grid;gap:8px}
.wk h3{display:flex;flex-wrap:wrap;align-items:center;gap:8px;font-size:15px;font-weight:800}.wk h3 small{font-weight:500;color:var(--muted);font-size:13px}
.wk ul{list-style:none;display:grid;gap:3px;font-size:14px;color:var(--soft)}.wk li span{color:var(--muted)}.wk li.skip{opacity:.55}
.wk .msg{font-size:13px}.wk .err{color:#FFC170}.wk .acts{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.pv{border:0;padding:0;background:transparent;max-inline-size:min(560px,96vw);inline-size:100%;margin:auto;color:var(--ink)}
.pv::backdrop{background:rgba(5,10,12,.78);backdrop-filter:blur(4px)}
.pv-in{background:#111E23;border:1px solid var(--edge);border-radius:20px;max-block-size:92vh;overflow:auto}
.pv header{position:sticky;top:0;z-index:2;display:flex;align-items:center;gap:10px;flex-wrap:wrap;padding:14px 16px;background:#111E23;border-block-end:1px solid var(--line)}
.pv header h2{font-size:17px;margin:0}.pv .x{margin-inline-start:auto;inline-size:40px;block-size:40px;border-radius:50%;border:1px solid var(--edge);background:transparent;color:var(--ink);font-size:22px;cursor:pointer}
.pv-tabs{display:flex;gap:4px;background:rgba(255,255,255,.06);border-radius:999px;padding:3px}
.pv-tabs button{border:0;background:transparent;color:var(--soft);padding:6px 14px;border-radius:999px;font:inherit;font-size:14px;cursor:pointer}
.pv-tabs button[aria-selected=true]{background:var(--brand);color:#0B1418;font-weight:700}
#pv-body{padding:16px;display:grid;gap:22px}
.pvp{background:#fff;color:#1c1e21;border-radius:12px;overflow:hidden;box-shadow:0 8px 30px rgba(0,0,0,.35)}
.pvp .who{display:flex;align-items:center;gap:10px;padding:10px 12px}.pvp .who i{inline-size:36px;block-size:36px;border-radius:50%;background:#13ABBD;flex:none}
.pvp .who b{display:block;font-size:14px}.pvp .who small{color:#65676b;font-size:12px}
.pvp .cap{padding:2px 12px 12px;font-size:14.5px;line-height:1.45;white-space:pre-wrap;overflow-wrap:anywhere}.pvp .cap a{color:#1b74e4}
.pvp.ig .cap{padding-block-start:10px}.pvp.ig .cap b{margin-inline-end:6px}
.car{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;background:#000}.car img{flex:0 0 100%;inline-size:100%;aspect-ratio:4/5;object-fit:cover;scroll-snap-align:center}
.car-n{font-size:12px;color:#65676b;padding:6px 12px 0}
.pvs{margin-inline:auto;inline-size:min(300px,80%);aspect-ratio:9/16;border-radius:14px;overflow:hidden;background:#000;box-shadow:0 8px 30px rgba(0,0,0,.35)}
.pvs img,.pvs video{inline-size:100%;block-size:100%;object-fit:cover}
.pvh{font-size:14px;color:var(--soft);display:flex;gap:8px;align-items:center;margin-block-end:8px}.pvh b{color:var(--ink)}
.pv-none{color:var(--muted);font-size:14px}
.meta-list{font-size:13px;color:var(--muted);margin-block-start:14px}.meta-list summary{cursor:pointer;font-weight:700;color:var(--soft)}
.meta-list ul{list-style:none;padding-block-start:6px;display:grid;gap:3px}
.comp{background:var(--glass);-webkit-backdrop-filter:blur(18px) saturate(150%);backdrop-filter:blur(18px) saturate(150%);border:1px solid var(--edge);border-radius:20px;padding:18px;display:grid;align-content:start;gap:14px;
position:sticky;inset-block-start:82px;box-shadow:inset 0 1px 0 rgba(255,255,255,.08),0 14px 40px rgba(0,0,0,.35);max-block-size:calc(100dvh - 98px);overflow:auto}
.comp h2{margin:0;color:var(--ink);font-size:19px;display:flex;align-items:center;gap:8px}.comp h2 svg{color:var(--accent)}
.comp h2 small{font-size:13px;font-weight:500;color:var(--muted);margin-inline-start:auto}
.comp .x{display:none}
.photos{display:flex;gap:8px;overflow-x:auto;block-size:112px;align-items:start;padding-block:4px 6px;scroll-snap-type:x proximity}
.ph{position:relative;flex:none;scroll-snap-align:start}
.ph img{inline-size:78px;block-size:98px;object-fit:cover;border-radius:10px;border:1px solid var(--line);display:block;background:var(--soft2)}
.ph .rm{position:absolute;inset-block-start:-6px;inset-inline-end:-6px;inline-size:24px;block-size:24px;border-radius:50%;border:1px solid var(--edge);background:#0B1418;color:#fff;cursor:pointer;display:grid;place-items:center}
.ph .rm svg.i{inline-size:14px;block-size:14px}
.ph .raw{position:absolute;inset-block-end:4px;inset-inline-start:4px;font-size:10.5px;font-weight:700;background:rgba(11,20,24,.85);border-radius:6px;padding:1px 6px;color:var(--soft)}
.ph.busy img{opacity:.45}
.add{inline-size:78px;block-size:98px;border-radius:10px;border:2px dashed rgba(46,196,201,.7);color:var(--b700);display:grid;place-items:center;align-content:center;gap:2px;font-size:12px;font-weight:700;text-align:center;flex:none;background:rgba(46,196,201,.08);cursor:pointer}
.add:hover{background:rgba(46,196,201,.15);box-shadow:0 0 14px rgba(46,196,201,.3)}
.add svg.i{inline-size:22px;block-size:22px}
.photos.tall .ph img,.photos.tall .add{block-size:150px;inline-size:92px}.photos.tall{block-size:164px}.photos.tall .add{font-size:11px;padding-inline:4px}
.ph .vid{position:absolute;inset-block-end:4px;inset-inline-end:4px;inline-size:26px;block-size:26px;border-radius:50%;background:rgba(255,255,255,.92);color:#0B1418;display:grid;place-items:center}
.ph .vid svg{inline-size:13px;block-size:13px;fill:#0B1418;stroke:none}
.ph .dur{position:absolute;inset-block-end:4px;inset-inline-start:4px;font-size:10.5px;font-weight:700;background:rgba(11,20,24,.85);border-radius:6px;padding:1px 6px;color:#fff}
.ph.conv img{opacity:.5}.ph .raw.bad{color:var(--bad)}
.kinds{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.kind{display:grid;justify-items:center;gap:3px;padding:11px 6px 9px;border-radius:14px;border:1px solid var(--line);background:var(--soft2);color:var(--soft);cursor:pointer;text-align:center}
.kind svg.i{inline-size:26px;block-size:26px}
.kind b{font-size:15px}.kind small{font-size:11.5px;color:var(--muted);line-height:1.25}
.kind[aria-pressed=true]{background:rgba(46,196,201,.14);border-color:var(--brand);color:var(--ink);box-shadow:0 0 14px rgba(46,196,201,.25)}
.kind[aria-pressed=true] svg,.kind[aria-pressed=true] small{color:var(--b700)}
.kind:disabled{opacity:.6;cursor:default}
.kchip{display:inline-flex;align-items:center;gap:5px;font-size:12.5px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(46,196,201,.14);color:var(--b700);border:1px solid rgba(46,196,201,.35)}
.kchip svg.i{inline-size:14px;block-size:14px}.chip.now{border-color:rgba(255,159,28,.55)}.chip.now[aria-pressed=true]{background:var(--accent);color:var(--on-accent);border-color:var(--accent);box-shadow:0 0 12px rgba(255,159,28,.3)}.chip.now svg{inline-size:14px;block-size:14px;margin-inline-end:4px;vertical-align:-2px}
.kchip.reel{background:rgba(255,159,28,.14);color:var(--a700);border-color:rgba(255,159,28,.35)}
.note{font-size:13px;color:var(--muted)}
.tabs{display:flex;gap:4px;border-block-end:1px solid var(--line)}
.tabs button{min-block-size:40px;padding:0 12px;border:0;background:none;font-weight:700;color:var(--muted);cursor:pointer;border-block-end:3px solid transparent;font-size:15px;display:inline-flex;align-items:center;gap:6px}
.tabs button[aria-selected=true]{color:var(--ink);border-color:var(--accent)}
textarea,input[type=text],input[type=datetime-local]{inline-size:100%;border:1px solid rgba(255,255,255,.18);border-radius:12px;padding:10px 12px;font:inherit;font-size:16px;background:var(--field);min-block-size:44px;color:var(--ink);color-scheme:dark}
textarea:focus,input:focus{border-color:var(--brand);outline:none;box-shadow:0 0 0 3px rgba(46,196,201,.25)}
textarea::placeholder,input::placeholder{color:#7C8C91}
textarea{min-block-size:130px;resize:vertical;line-height:1.5}
input:disabled,textarea:disabled{background:var(--soft2);color:var(--soft)}
.counts{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:12.5px;color:var(--muted)}.counts .ok{color:var(--b700)}.counts .warn{color:var(--a700);font-weight:700}
label.f{display:grid;gap:6px;font-size:14px;color:var(--soft);font-weight:700}
.chips{display:flex;flex-wrap:wrap;gap:8px}.chip{min-block-size:38px;padding:0 14px;border-radius:999px;border:1px solid var(--line);background:var(--soft2);color:var(--soft);cursor:pointer;font-size:14px;display:inline-flex;align-items:center;gap:6px}
.chip[aria-pressed=true]{background:rgba(46,196,201,.14);border-color:var(--brand);color:var(--ink);font-weight:700;box-shadow:0 0 12px rgba(46,196,201,.2)}
.chip:disabled{opacity:.55;cursor:default}
.tog{display:flex;align-items:center;gap:10px;font-size:14px;color:var(--soft);cursor:pointer;user-select:none}
.tog i{inline-size:40px;block-size:24px;border-radius:999px;background:rgba(255,255,255,.16);position:relative;flex:none;transition:background .15s}
.tog i::after{content:"";position:absolute;inset-block-start:3px;inset-inline-start:3px;inline-size:18px;block-size:18px;border-radius:50%;background:#fff;box-shadow:0 1px 3px rgba(0,0,0,.35);transition:inset-inline-start .15s}
.tog.on i{background:var(--brand)}.tog.on i::after{inset-inline-start:19px}
.tog small{color:var(--muted);font-size:12px}
.check{border:1px solid var(--line);background:var(--soft2);border-radius:14px;padding:14px 16px;display:grid;gap:8px}
.check.ok{border-color:rgba(95,211,154,.4);background:var(--okbg)}.check.bad{border-color:rgba(255,159,28,.45);background:rgba(255,159,28,.08)}
.check h3{font-size:15px;font-weight:800;color:var(--soft)}.check.ok h3{color:var(--ok)}.check.bad h3{color:var(--a700)}
.check ul{list-style:none;display:grid;gap:4px;font-size:14px;color:var(--soft)}
.check li{display:flex;gap:8px;align-items:flex-start}.check li svg.i{color:var(--ok);inline-size:16px;block-size:16px;margin-block-start:3px}
.check li.warn svg.i{color:var(--a700)}.check li.err svg.i{color:var(--bad)}
.check p{font-size:13.5px;color:var(--ink)}.check p b{color:var(--a700)}
.actions{display:flex;flex-wrap:wrap;gap:8px}.actions .btn{flex:1}
.msg{font-size:14px;font-weight:700;color:var(--a700);min-block-size:1.2em}.msg.ok{color:var(--ok)}
.ro{font-size:13px;color:var(--soft);background:var(--soft2);border-radius:10px;padding:8px 12px}
.offline{background:var(--glass);-webkit-backdrop-filter:blur(18px);backdrop-filter:blur(18px);border:1px solid var(--edge);border-radius:20px;padding:24px;margin-block:20px;color:var(--soft);line-height:1.7}
.offline b{color:var(--ink)}
footer{font-size:13px;color:var(--muted);padding-block:0 30px}
.fab{display:none}
@media (max-width:900px){
.wrap{padding-inline:16px}.head{padding-block:18px 4px}.head h1{font-size:26px}
.grid{grid-template-columns:minmax(0,1fr);gap:0}.bar .btn{display:none}
.comp{display:none}
body[data-view=compose] .comp{display:grid;position:fixed;inset:0;z-index:40;border-radius:0;max-block-size:none;padding:14px 16px 90px;box-shadow:none;border:0;background:#0F1A1F;-webkit-backdrop-filter:none;backdrop-filter:none}
body[data-view=compose]{overflow:hidden}
.comp .x{display:grid;place-items:center;inline-size:40px;block-size:40px;border-radius:50%;border:1px solid var(--line);background:var(--soft2);color:var(--ink);cursor:pointer;margin-inline-start:auto}
.comp h2 small{margin-inline-start:8px}
.fab{display:inline-flex;position:fixed;inset-block-end:18px;inset-inline-end:18px;z-index:9;border-radius:999px;min-block-size:52px;padding:0 20px;box-shadow:0 8px 26px rgba(255,159,28,.35)}
body[data-view=compose] .fab{display:none}
.actions{position:fixed;inset-block-end:0;inset-inline:0;background:#0F1A1F;padding:12px 16px calc(12px + env(safe-area-inset-bottom));border-block-start:1px solid var(--line);z-index:41}
}
@media (prefers-reduced-motion:reduce){*{transition:none!important}html{scroll-behavior:auto}}
"""

ICONS = {
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "prev": '<path d="m9 6 6 6-6 6"/>',
    "next": '<path d="m15 6-6 6 6 6"/>',
    "img": '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="m21 15-5-5L5 21"/>',
    "send": '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
    "pen": '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
    "ok": '<path d="M20 6 9 17l-5-5"/>',
    "warn": '<circle cx="12" cy="12" r="10"/><path d="M12 8v4M12 16h.01"/>',
    "x": '<path d="M18 6 6 18M6 6l12 12"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    "post": '<rect x="4" y="3" width="16" height="18" rx="2"/><circle cx="9" cy="9" r="1.5"/><path d="m20 15-5-4-7 7"/>',
    "story": '<rect x="6" y="2" width="12" height="20" rx="3" stroke-dasharray="3 2"/><rect x="8.5" y="5" width="7" height="11" rx="1.2"/>',
    "reel": '<rect x="6" y="2" width="12" height="20" rx="3"/><path d="m10.5 9 4.5 3-4.5 3z"/>',
}


def ico(name, cls="i"):
    return f'<svg class="{cls}" viewBox="0 0 24 24" aria-hidden="true">{ICONS[name]}</svg>'


def shell(logo=""):
    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<title>הסטודיו - מדפסה</title>
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700;800;900&display=swap" rel="stylesheet">
<style>{hub_theme.BASE_CSS}{CSS}</style>
</head>
<body>
{hub_theme.bg_html("image")}
{hub_theme.nav_html("studio", None, logo)}  
<div class="wrap head"><h1>הסטודיו</h1><span class="mac" id="mac">מתחבר</span></div>

<main class="wrap">
<div class="offline" id="offline"><b>הסטודיו עובד רק אונליין, אחרי כניסה.</b><br>כאן כותבים פוסט לפייסבוק ולאינסטגרם מהטלפון, והמק מתזמן אותו דרך הכלי הנעול. אם הדף נפתח מקובץ - לפתוח אותו ב-hub.madpesa.co.il.</div>

<div id="app" hidden>
<div class="bar">
<div class="week"><button type="button" id="w-prev" aria-label="שבוע קודם">{ico("prev")}</button><b id="w-label"></b><button type="button" id="w-next" aria-label="שבוע הבא">{ico("next")}</button><button type="button" class="txt" id="w-today">השבוע</button></div>
<div class="stats" id="stats"></div>
<button type="button" class="btn warm" id="new-top">{ico("plus")}פוסט חדש</button>
</div>

<div class="grid">
<section aria-labelledby="board-t">
<div id="weeks" class="weeks"></div>
<dialog id="pv" class="pv" aria-labelledby="pv-t"><div class="pv-in"><header><h2 id="pv-t">תצוגה מקדימה</h2><div class="pv-tabs" role="tablist"><button type="button" role="tab" data-pvnet="facebook" aria-selected="true">פייסבוק</button><button type="button" role="tab" data-pvnet="instagram" aria-selected="false">אינסטגרם</button></div><button type="button" class="x" id="pv-close" aria-label="סגירה">×</button></header><div id="pv-body"></div></div></dialog>
<h2 id="board-t">הלוח</h2>
<div id="board"></div>
<p class="legend"><span class="st draft">טיוטה</span><span class="st wait">מחכה למק</span><span class="st sched">מתוזמן</span><span class="st pub">פורסם</span><span class="st fail">נכשל</span><span>· כרטיס כתום = שלך · בלי תג = פוסט לפיד</span></p>
<details class="meta-list" id="meta-list" hidden><summary></summary><ul id="meta-ul"></ul></details>
</section>

<section class="comp" id="comp" aria-labelledby="comp-t">
<h2 id="comp-t">{ico("pen")}<span id="comp-title">פוסט חדש</span><small id="comp-sub">שלך, מהטלפון</small><button type="button" class="x" id="comp-close" aria-label="סגירה">{ico("x")}</button></h2>
<p class="ro" id="ro" hidden></p>
<div class="kinds" id="kinds" role="group" aria-label="סוג">
<button type="button" class="kind" data-kind="post" aria-pressed="true">{ico("post")}<b>פוסט</b><small>לפיד, 4:5<br>תמונה או קרוסלה</small></button>
<button type="button" class="kind" data-kind="story" aria-pressed="false">{ico("story")}<b>סטורי</b><small>9:16, 24 שעות<br>תמונה או סרטון</small></button>
<button type="button" class="kind" data-kind="reel" aria-pressed="false">{ico("reel")}<b>ריל</b><small>סרטון 9:16<br>עד 90 שניות</small></button>
</div>
<div class="photos" id="photos"></div>
<input type="file" id="file" accept="image/*" multiple hidden>
<p class="note" id="photos-note"></p>
<label class="f">כותרת לעצמך<input type="text" id="title" maxlength="120" placeholder="למשל: הגיעה המדפסת החדשה" autocomplete="off"></label>
<label class="f" id="cta-f" hidden>קריאה לפעולה בתמונה <small style="font-weight:500;color:var(--muted)">(נצרבת בסטורי - ל-Meta אין סטיקרים דרך המכונה)</small>
<div class="chips" id="cta-chips"><button type="button" class="chip" data-cta="שלחו לנו הודעה">שלחו לנו הודעה</button><button type="button" class="chip" data-cta="לפרטים בוואטסאפ">לפרטים בוואטסאפ</button><button type="button" class="chip" data-cta="דברו איתנו">דברו איתנו</button><button type="button" class="chip" data-cta="">בלי</button></div></label>
<div id="caps">
<div class="tabs" role="tablist" id="cap-tabs"><button type="button" role="tab" aria-selected="true" data-cap="facebook"><span class="net"><i class="f">f</i></span>פייסבוק</button><button type="button" role="tab" aria-selected="false" data-cap="instagram" id="tab-ig"><span class="net"><i class="g">ig</i></span>אינסטגרם</button></div>
<textarea id="cap-fb" aria-label="הכיתוב לפייסבוק" placeholder="מה רוצים להגיד? קישור וואטסאפ בשורה אחרונה: https://wa.me/972502327660"></textarea>
<textarea id="cap-ig" aria-label="הכיתוב לאינסטגרם" placeholder="אותו רעיון, בלי קישור (לא לחיץ באינסטגרם), עם 3-6 האשטגים בסוף" hidden></textarea>
<div class="counts" id="counts"></div>
<label class="tog" id="same-tog"><i></i>נוסח נפרד לאינסטגרם <small>(בלי קישור, עם האשטגים)</small></label>
</div>
<p class="note" id="kind-note" hidden></p>
<label class="f">רשתות
<div class="chips"><button type="button" class="chip" data-plat="facebook" aria-pressed="true"><span class="net"><i class="f">f</i></span>פייסבוק</button><button type="button" class="chip" data-plat="instagram" aria-pressed="true"><span class="net"><i class="g">ig</i></span>אינסטגרם</button></div></label>
<label class="f">מתי (שעון ישראל)
<input type="datetime-local" id="time" step="300">
<div class="chips" id="time-chips"></div></label>
<p class="note" id="time-note">לפחות שעה קדימה, עד 30 יום, עד 3 פוסטים ביום. או "עכשיו": מתפרסם מיד אחרי הלחיצה, בלי אפשרות לבטל.</p>
<label class="f" id="alt-f">טקסט חלופי לתמונה (נגישות, לא חובה)<input type="text" id="alt" maxlength="300" placeholder="מה רואים בתמונה, במשפט" autocomplete="off"></label>
<div class="check" id="check"></div>
<p class="msg" id="msg" aria-live="polite"></p>
<div class="actions" id="actions"></div>
</section>
</div>
</div>

<button type="button" class="btn warm fab" id="new-fab">{ico("plus")}פוסט חדש</button>
</main>
<footer class="wrap">הפוסטים שלך עוברים דרך אותו כלי נעול כמו הפוסטים של מאיה: פוסט וריל בפייסבוק מתוזמנים ב-Meta; אינסטגרם וסטוריז בתור, והשעון בענן מפרסם בשעה. ביטול: מה שבתור - מכאן; מה שב-Meta - ב-Business Suite.</footer>
{JS}
</body>
</html>"""


JS = r"""<script>
(function(){
'use strict';
var $=function(s,r){return (r||document).querySelector(s)};
var API='/api/studio';
var esc=function(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})};
var DAYS=['ראשון','שני','שלישי','רביעי','חמישי','שישי','שבת'];
var ST={draft:['draft','טיוטה'],ready:['wait','מחכה למק'],working:['wait','המק עובד'],scheduled:['sched','מתוזמן'],failed:['fail','נכשל'],cancelled:['cancel','בוטל']};
var KIND={post:'פוסט',story:'סטורי',reel:'ריל'};
var KNOTE={post:'עד 10 תמונות. כמה תמונות = קרוסלה (ככה גם רואים את הפוסט ב-Business Suite). המק חותך ל-4:5 ומוסיף את מגירת הלוגו לבד, והתצוגה כאן מתעדכנת תוך דקה.',
 story:'תמונה אחת או סרטון עד 60 שניות (עד 50MB). המק חותך ל-9:16, מוסיף את מגירת הלוגו וצורב את הקריאה לפעולה. סטורי נעלם אחרי 24 שעות.',
 reel:'סרטון עד 90 שניות (עד 50MB). המק ממיר ל-9:16 (1080×1920), לוקח פריים לכריכה ובודק מול Meta. הכיתוב כמו בפוסט.'};
var KINFO={story:'סטורי: בלי כיתוב ובלי האשטגים (ככה ב-API של Meta). בשתי הרשתות השעון בענן מעלה אותו בשעה, ולכן בפייסבוק לא רואים אותו מראש ב-Business Suite - ביטול מכאן.',
 reel:'ריל: פייסבוק מתוזמן ב-Meta (רואים ב-Business Suite, ביטול שם). אינסטגרם דרך השעון בענן - ביטול מכאן.'};
var state={approvals:{},posts:[],board:{},nowIL:null,runner:null,limits:{},week:null,open:null,dirty:false,uploading:0,timer:null,failed:0};
var isLocal=/^(127\.0\.0\.1|localhost)$/.test(location.hostname);
if(location.protocol==='file:'){return}

// ---- זמן: הכל בשעון ישראל, בלי Date של הדפדפן (מתן בחו"ל) ----
function parseT(s){var m=/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(s||'');return m?Date.UTC(+m[1],+m[2]-1,+m[3],+m[4],+m[5]):NaN}
function fmtT(ms){var d=new Date(ms);var p=function(n){return (n<10?'0':'')+n};return d.getUTCFullYear()+'-'+p(d.getUTCMonth()+1)+'-'+p(d.getUTCDate())+'T'+p(d.getUTCHours())+':'+p(d.getUTCMinutes())}
function dayOf(s){return (s||'').slice(0,10)}
function dmy(s){var m=/^(\d{4})-(\d{2})-(\d{2})/.exec(s||'');return m?(+m[3])+'/'+(+m[2]):''}
function hm(s){return (s||'').slice(11,16)}
function wd(s){var ms=parseT(s+'T00:00');return isNaN(ms)?'':DAYS[new Date(ms).getUTCDay()]}
function addDays(day,n){return fmtT(parseT(day+'T00:00')+n*864e5).slice(0,10)}
function weekStart(day){var ms=parseT(day+'T00:00');return fmtT(ms-new Date(ms).getUTCDay()*864e5).slice(0,10)}
function ago(iso){if(!iso)return '';var s=(Date.now()-new Date(iso).getTime())/1000;if(s<90)return 'לפני רגע';if(s<3600)return 'לפני '+Math.round(s/60)+' דקות';if(s<86400)return 'לפני '+Math.round(s/3600)+' שעות';return 'לפני '+Math.round(s/86400)+' ימים'}

// ---- שרת ----
function api(path,opts){opts=opts||{};opts.credentials='same-origin';opts.cache='no-store';return fetch(path,opts).then(function(r){return r.json().catch(function(){return {}}).then(function(d){if(!r.ok){var e=new Error(d.error||('שגיאה '+r.status));e.status=r.status;e.data=d;throw e}return d})})}
function load(){return api(API).then(function(d){state.posts=d.posts||[];state.board=d.board||{};state.approvals=d.approvals||{};state.nowIL=d.now_il;state.runner=d.runner;state.limits=d.limits||{};state.boardAt=d.board_at;state.legacy=!!d.legacy;state.failed=0;
 $('#offline').hidden=true;$('#app').hidden=false;if(!state.week)state.week=weekStart(dayOf(state.nowIL));renderAll();
 if(state.open&&state.open.id){var fresh=state.posts.filter(function(p){return p.id===state.open.id})[0];if(fresh)refreshOpen(fresh)}
}).catch(function(e){state.failed++;if(e.status===401||e.status===403){$('#offline').innerHTML='<b>צריך להיכנס.</b> <a href="/login?next='+encodeURIComponent(location.pathname)+'">לדף הכניסה</a>';$('#offline').hidden=false}
 else if(e.status===503){$('#offline').innerHTML='<b>'+esc(e.message)+'</b>';$('#offline').hidden=false}
 else if(state.failed>2){$('#mac').className='mac off';$('#mac').textContent='אין חיבור לשרת'}})}

// ---- הלוח ----
function sig(){return JSON.stringify([state.approvals,state.week,(state.board||{}).at,dayOf(state.nowIL),state.posts.map(function(p){return [p.id,p.status,p.updated_at,p.cancel_requested]})])}
function renderAll(){renderMac();var k=sig();if(k!==state.sig){state.sig=k;renderWeek();renderBoard();renderWeeks()}renderTimeChips();if(!state.open)renderActions()}
function renderMac(){var r=state.runner||{},m=$('#mac');if(r.online){m.className='mac on';m.textContent='המק מחובר'}else{m.className='mac off';m.textContent='המק לא מחובר - פוסטים יחכו לו'}}
function renderWeek(){var a=state.week,b=addDays(a,6);$('#w-label').textContent=dmy(a)+' - '+dmy(b);
 var inW=state.posts.filter(function(p){return p.time&&dayOf(p.time)>=a&&dayOf(p.time)<=b});var c={};inW.forEach(function(p){c[p.status]=(c[p.status]||0)+1});
 var team=(state.board.posts||[]).filter(function(p){return p.date>=a&&p.date<=b}).length;
 var s='';var lab={scheduled:'מתוזמנים שלך',ready:'מחכים למק',draft:'טיוטות',failed:'נכשלו'};['scheduled','ready','draft','failed'].forEach(function(k){if(c[k])s+='<span><b>'+c[k]+'</b>'+lab[k]+'</span>'});
 s+='<span><b>'+team+'</b>של הצוות</span>';$('#stats').innerHTML=s}
function netHtml(plats){plats=plats||[];return '<span class="net"><i class="f'+(plats.indexOf('facebook')<0?' off':'')+'">f</i><i class="g'+(plats.indexOf('instagram')<0?' off':'')+'">ig</i></span>'}
function statusPill(p){var st=ST[p.status]||['draft',p.status];var t=st[1],cls=st[0];var r=p.result||{};if(p.status==='scheduled'&&p.time)t='מתוזמן '+hm(p.time);if(p.status==='scheduled'&&r.now){t='פורסם'+(p.time?' '+hm(p.time):'');cls='pub'}if(p.status==='scheduled'&&p.cancel_requested)t='מבטל...';if(p.status==='ready'&&p.publish_now)t='מתפרסם...';return '<span class="st '+cls+'">'+esc(t)+'</span>'}
function kindOf(p){return p.kind||'post'}
var nowSel=false;   // "עכשיו" בכרטיס הפתוח (06/11/2026): במקום שעה - המק מפרסם מיד אחרי הלחיצה
function setNow(on){nowSel=!!on&&!state.legacy;$('#time').hidden=nowSel;$('#time-note').textContent=nowSel?'מתפרסם מיד אחרי הלחיצה, ברשתות שנבחרו. אי אפשר לבטל אחר כך - רק למחוק בפייסבוק ובאינסטגרם עצמם.':'לפחות שעה קדימה, עד 30 יום, עד 3 פוסטים ביום. או "עכשיו": מתפרסם מיד אחרי הלחיצה, בלי אפשרות לבטל.'}
function kindChip(k){return k&&k!=='post'?'<span class="kchip '+k+'">'+ICO[k]+KIND[k]+'</span>':''}
function thumbOf(p){var v=p.video||{};if(v.cover)return API+'/file?p='+encodeURIComponent(v.cover);var im=(p.images||[])[0];if(!im)return '';return API+'/file?p='+encodeURIComponent(im.processed||im.path)}
function mediaLabel(p){var n=(p.images||[]).length,v=p.video;if(v)return 'סרטון'+(v.duration?' '+Math.round(v.duration)+' שניות':'');return n===1?'תמונה אחת':n?n+' תמונות':(kindOf(p)==='post'?'בלי תמונה':'בלי תמונה או סרטון')}
function mineCard(p){var th=thumbOf(p);var k=kindOf(p);var cap=k==='story'?'':(p.caption_facebook||p.caption_instagram||'').trim();var r=p.result||{},chk=p.check||{};
 var foot='<span class="who">כתבת <b>אתה</b> · '+mediaLabel(p)+(p.time?' · '+wd(dayOf(p.time))+' '+dmy(p.time)+' '+hm(p.time):' · בלי שעה')+'</span>';
 if(p.status==='scheduled'&&r.now){var pn=[];if(r.fb||r.fb_queue)pn.push('פייסבוק: פורסם');if(r.ig)pn.push('אינסטגרם: פורסם');foot+='<span>'+pn.join(' · ')+'</span>'}
 else if(p.status==='scheduled'){var parts=[];if(r.fb)parts.push('פייסבוק: ב-Meta');if(r.fb_queue)parts.push(r.pushed?'פייסבוק: בתור':'פייסבוק: מחכה ל-push');if(r.ig)parts.push(r.pushed?'אינסטגרם: בתור':'אינסטגרם: מחכה ל-push');foot+='<span>'+parts.join(' · ')+'</span>'}
 else if(p.status==='draft'&&chk.at)foot+='<span>'+(chk.ok?'בדיקה: תקין':'בדיקה: '+esc((chk.errors||[])[0]||''))+'</span>';
 var err=p.error?'<p class="err">'+esc(p.error)+'</p>':'';
 var btn=p.status==='scheduled'||p.status==='cancelled'||p.status==='working'?'לפתוח':(p.status==='ready'?'לפתוח':'להמשיך לכתוב');
 return '<article class="post mine '+(p.status==='scheduled'?'sched':'')+'">'+(th?'<img class="th" src="'+th+'" alt="" loading="lazy">':'<div class="th empty">'+ICO.img+'</div>')+
 '<div class="bd"><div class="hd"><b>'+esc(p.title||(cap.split('\n')[0]||'').slice(0,40)||'בלי כותרת עדיין')+'</b>'+kindChip(k)+netHtml(p.platforms)+statusPill(p)+'</div>'+
 (cap?'<p class="tx">'+esc(cap.slice(0,200))+'</p>':'')+err+'<div class="ft">'+foot+'<button type="button" class="btn ghost sm" data-open="'+p.id+'">'+btn+'</button></div></div></article>'}
function teamCard(p){var th=p.image?p.image.split('/').map(encodeURIComponent).join('/'):'';/* thumbs/... ליד הדף */var cls=/פוספס|נחסם/.test(p.state)?'miss':(/פורסם/.test(p.state)?'pub':(/מתוזמן|בתור/.test(p.state)?'sched':'draft'));
 return '<article class="post">'+(th?'<img class="th" src="'+th+'" alt="" loading="lazy">':'<div class="th empty">'+ICO.img+'</div>')+
 '<div class="bd"><div class="hd"><b>'+esc(p.title)+'</b>'+kindChip(p.kind)+'<span class="st '+cls+'">'+esc(p.state||'מוכן')+(p.time&&!/\d\d:\d\d/.test(p.state||'')?' '+esc(p.time):'')+'</span></div>'+
 '<div class="ft"><span class="who">הכינה <b>מאיה</b>'+(p.campaign?' · קמפיין '+esc(p.campaign):'')+'</span>'+(p.link?'<a class="btn ghost sm" href="'+esc(p.link)+'" target="_blank" rel="noopener">לפוסט</a>':'')+'</div></div></article>'}
function renderBoard(){var a=state.week,today=dayOf(state.nowIL),h='';
 var noTime=state.posts.filter(function(p){return !p.time&&p.status!=='cancelled'});
 if(noTime.length){h+='<div class="day"><h3><b>בלי שעה עדיין</b><span>טיוטות שלך</span></h3>'+noTime.map(mineCard).join('')+'</div>'}
 for(var i=0;i<7;i++){var d=addDays(a,i);var mine=state.posts.filter(function(p){return p.time&&dayOf(p.time)===d&&p.status!=='cancelled'});
  var team=(state.board.posts||[]).filter(function(p){return p.date===d});
  var items=mine.map(function(p){return {t:hm(p.time),h:mineCard(p)}}).concat(team.map(function(p){return {t:p.time||'99',h:teamCard(p)}})).sort(function(x,y){return x.t<y.t?-1:1});
  h+='<div class="day'+(items.length?'':' empty')+'"><h3 class="'+(d===today?'today':'')+'"><b>'+wd(d)+' '+dmy(d)+'</b>'+(d===today?'<span>היום</span>':'')+'</h3>'+items.map(function(x){return x.h}).join('')+'</div>'}
 var cancelled=state.posts.filter(function(p){return p.status==='cancelled'&&p.time&&dayOf(p.time)>=a&&dayOf(p.time)<=addDays(a,6)});
 if(cancelled.length)h+='<div class="day"><h3><b>בוטלו</b></h3>'+cancelled.map(mineCard).join('')+'</div>';
 $('#board').innerHTML=h;
 var fb=state.board.facebook_scheduled||[],ml=$('#meta-list');if(state.boardAt){ml.hidden=false;$('summary',ml).textContent='מה Meta רואה: '+fb.length+' פוסטים מתוזמנים בפייסבוק (עודכן '+ago(state.boardAt)+')';
  $('#meta-ul').innerHTML=fb.map(function(f){return '<li>'+esc(f.when)+' - '+esc(f.text)+'</li>'}).join('')||'<li>אין</li>'}else ml.hidden=true}

// ---- חבילות השבוע של מאיה: "לתזמון" לכל חבילה (מתן 08/11/2026) ----
var APST={ready:['wait','מחכה למק'],working:['wait','המק מתזמן עכשיו'],scheduled:['sched','תוזמן'],failed:['fail','לא תוזמן'],cancelled:['draft','בוטל']};
function weekCard(w){var ap=state.approvals[w.week]||{},st=APST[ap.status],busy=ap.status==='ready'||ap.status==='working';var stale=ap.hash&&ap.hash!==w.hash&&!busy;
 var items=(w.items||[]).map(function(x){return '<li'+(x.skip?' class="skip"':'')+'>'+esc(x.when)+' · '+(x.net==='facebook'?'פייסבוק':'אינסטגרם')+' · '+esc(x.kind)+' · <b>'+esc(x.name)+'</b>'+(x.skip?' <span>(כבר מתוזמן)</span>':(x.note?' <span>'+esc(x.note)+'</span>':''))+'</li>'}).join('');
 var h='<article class="wk"><h3>'+ICO.send+esc(w.title||w.week)+'<small>הכינה מאיה · '+esc(w.week)+'</small>'+(st&&!(stale&&ap.status!=='scheduled')?'<span class="st '+st[0]+'">'+st[1]+'</span>':'')+'</h3><ul>'+items+'</ul>';
 if(!w.ok)h+='<p class="msg err">'+ICO.warn+' הבדיקה במק לא עברה: '+esc((w.errors||[]).join(' · '))+'</p>';
 else if((w.warnings||[]).length)h+='<p class="msg">'+ICO.warn+' '+esc(w.warnings.join(' · '))+'</p>';
 if(ap.status==='failed'&&ap.error)h+='<p class="msg err">'+esc(ap.error)+'</p>';
 h+='<div class="acts">'+((w.preview||[]).length?'<button type="button" class="btn ghost" data-wk-pv="'+esc(w.week)+'">תצוגה מקדימה</button>':'');
 if(busy)h+=(ap.status==='ready'?'<button type="button" class="btn ghost sm" data-wk-unready="'+esc(w.week)+'">ביטול</button>':'')+'<span class="muted" style="font-size:13px">אישרת '+ago(ap.at)+'. המק מתזמן בסבב הבא (עד דקה).</span>';
 else if(w.ok&&w.pending)h+='<button type="button" class="btn warm" data-wk-ready="'+esc(w.week)+'" data-hash="'+esc(w.hash)+'">'+ICO.ok+'לתזמון ('+w.pending+' פריטים)</button><span class="muted" style="font-size:13px">נבדק במק '+ago(w.at)+'. רק פרסום אורגני, בלי עלות.</span>';
 return h+'</div></article>'}
var pvWeek=null,pvNet='facebook';
function capHtml(t){return esc(t).replace(/(https?:\/\/[^\s<]+)/g,'<a href="$1" target="_blank" rel="noopener">$1</a>')}
function pvPost(p,net){var when=p.time==='now'?'מיד':(dmy(p.time)+' '+hm(p.time)),k=p.kind||'post';
 var head='<div class="pvh"><b>'+esc(p.name)+'</b><span>'+esc(wd(dayOf(p.time)))+' '+esc(when)+'</span>'+kindChip(k)+'</div>';
 if((p.platforms||[]).indexOf(net)<0)return head+'<p class="pv-none">הפוסט הזה לא עולה ב'+(net==='facebook'?'פייסבוק':'אינסטגרם')+'.</p>';
 var media=p.video?'<video src="../'+esc(p.video)+'" controls playsinline preload="metadata"></video>':'';
 var imgs=(p.images||[]).map(function(src,i){return '<img src="../'+src.split('/').map(encodeURIComponent).join('/')+'" alt="'+esc((p.alt||[])[i]||'')+'" loading="lazy">'}).join('');
 if(k==='story'){var f=(p.images||[])[0];return head+'<div class="pvs">'+(media||(f?'<img src="../'+f.split('/').map(encodeURIComponent).join('/')+'" alt="">':''))+'</div>'}
 var cap=net==='facebook'?p.caption_facebook:p.caption_instagram;var car=media?'<div class="car">'+media+'</div>':(imgs?'<div class="car">'+imgs+'</div>':'');
 var n=(p.images||[]).length>1?'<p class="car-n">קרוסלה של '+p.images.length+' - גוללים הצידה</p>':'';
 if(net==='facebook')return head+'<article class="pvp fb"><div class="who"><i></i><div><b>מַּדְפֵּסָה - סדנת דפוס</b><small>'+esc(when)+'</small></div></div><div class="cap">'+capHtml(cap)+'</div>'+car+n+'</article>';
 return head+'<article class="pvp ig"><div class="who"><i></i><div><b>madpesa</b></div></div>'+car+n+'<div class="cap"><b>madpesa</b>'+capHtml(cap)+'</div></article>'}
function renderPv(){var w=(state.board.weeks||[]).filter(function(x){return x.week===pvWeek})[0];if(!w)return;$('#pv-t').textContent=w.title||w.week;
 document.querySelectorAll('[data-pvnet]').forEach(function(b){b.setAttribute('aria-selected',String(b.dataset.pvnet===pvNet))});
 $('#pv-body').innerHTML=(w.preview||[]).map(function(p){return '<section>'+pvPost(p,pvNet)+'</section>'}).join('')||'<p class="pv-none">אין מה להציג.</p>'}
function openPv(week){pvWeek=week;pvNet='facebook';renderPv();var d=$('#pv');if(d.showModal)d.showModal();else d.setAttribute('open','')}
function renderWeeks(){var ws=(state.board.weeks||[]);$('#weeks').innerHTML=ws.length?'<h2>מחכה לאישור שלך</h2>'+ws.map(weekCard).join(''):''}
function weekAction(week,action,hash){var b=document.querySelector('[data-wk-ready="'+week+'"],[data-wk-unready="'+week+'"]');if(b)b.disabled=true;
 return api(API+'/week',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({week:week,action:action,hash:hash||''})})
  .then(function(d){state.approvals[week]=d.approval||{};state.sig='';renderAll()}).catch(function(e){alert(e.message);if(b)b.disabled=false})}

// ---- המלחין ----
var ICO={img:'<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="m21 15-5-5L5 21"/></svg>',
 ok:'<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>',warn:'<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="M12 8v4M12 16h.01"/></svg>',
 x:'<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>',bolt:'<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M13 2 3 14h9l-1 8 10-12h-9l1-8Z"/></svg>',send:'<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/></svg>',
 plus:'<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>',
 play:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>',
 story:'<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="2" width="12" height="20" rx="3" stroke-dasharray="3 2"/><rect x="8.5" y="5" width="7" height="11" rx="1.2"/></svg>',
 reel:'<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="2" width="12" height="20" rx="3"/><path d="m10.5 9 4.5 3-4.5 3z"/></svg>'};
function blank(){return {id:null,kind:'post',cta:'שלחו לנו הודעה',video:null,publish_now:false,title:'',caption_facebook:'',caption_instagram:'',same_caption:true,platforms:['facebook','instagram'],time:'',alt_text:'',images:[],status:'draft',check:null,result:null,error:null}}
function curKind(){var b=document.querySelector('[data-kind][aria-pressed=true]');return b?b.dataset.kind:'post'}
function curCta(){var b=document.querySelector('[data-cta][aria-pressed=true]');return b?b.dataset.cta:''}
function applyKind(k){var ed=editable();if(state.legacy)k='post';$('#kinds').hidden=state.legacy;document.querySelectorAll('[data-kind]').forEach(function(b){b.setAttribute('aria-pressed',String(b.dataset.kind===k));b.disabled=!ed});
 $('#caps').hidden=k==='story';$('#cta-f').hidden=k!=='story';$('#alt-f').hidden=k!=='post';$('#photos-note').textContent=KNOTE[k];
 var kn=$('#kind-note');kn.hidden=!KINFO[k];kn.textContent=KINFO[k]||'';$('#file').accept=k==='post'?'image/*':(k==='reel'?'video/mp4,video/quicktime,video/*':'image/*,video/mp4,video/quicktime,video/*');$('#file').multiple=k==='post';
 $('#comp-title').textContent=state.open&&state.open.id?$('#comp-title').textContent:(k==='post'?'פוסט חדש':k==='story'?'סטורי חדש':'ריל חדש');
 document.querySelectorAll('[data-cta]').forEach(function(b){b.disabled=!ed})}
function editable(){return !!state.open&&(state.open.status==='draft'||state.open.status==='failed')}
function openPost(p){state.open=p?JSON.parse(JSON.stringify(p)):blank();state.dirty=false;setMsg('');fill();document.body.dataset.view='compose';$('#comp').scrollTop=0;if(!p)setTimeout(function(){$('#title').focus()},50)}
function closeComp(){if(state.dirty&&!confirm('יש שינויים שלא נשמרו. לסגור בלי לשמור?'))return;setMsg('');delete document.body.dataset.view;idle()}
// במחשב הטופס תמיד גלוי בצד, אז "אין פוסט פתוח" הוא פוסט חדש ריק: אפשר להקליד, להעלות ולשמור מיד (תוקן 06/11/2026 - קודם
// הטופס נראה פתוח אבל בלי כפתור תמונות, והשמירה לא עשתה כלום עד לחיצה על "פוסט חדש"). בטלפון הטופס נסגר ונשאר null.
function isDesk(){return !window.matchMedia('(max-width:900px)').matches}
function idle(){state.open=isDesk()?blank():null;state.dirty=false;fill()}
function fill(){var p=state.open||blank(),ed=editable();
 $('#comp-title').textContent=p.id?(ed?'עריכה':KIND[kindOf(p)]==='פוסט'?'הפוסט':'ה'+KIND[kindOf(p)])+(p.title?': '+p.title:' #'+p.id):'פוסט חדש';$('#comp-sub').textContent=p.id?'':'שלך, מהטלפון';
 $('#title').value=p.title||'';$('#cap-fb').value=p.caption_facebook||'';$('#cap-ig').value=p.caption_instagram||'';$('#alt').value=p.alt_text||'';$('#time').value=p.time||'';setNow(p.publish_now);
 $('#same-tog').classList.toggle('on',p.same_caption===false);$('#tab-ig').hidden=p.same_caption!==false;
 var cta=p.cta==null?'שלחו לנו הודעה':p.cta;document.querySelectorAll('[data-cta]').forEach(function(b){b.setAttribute('aria-pressed',String(b.dataset.cta===cta))});
 if(!document.querySelector('[data-cta][aria-pressed=true]'))document.querySelector('[data-cta=""]').setAttribute('aria-pressed','true');
 document.querySelectorAll('[data-plat]').forEach(function(b){b.setAttribute('aria-pressed',String((p.platforms||[]).indexOf(b.dataset.plat)>=0))});
 ['#title','#cap-fb','#cap-ig','#alt','#time'].forEach(function(s){$(s).disabled=!ed});document.querySelectorAll('[data-plat],#time-chips .chip').forEach(function(b){b.disabled=!ed});
 var ro=$('#ro'),rr=p.result||{};if(state.open&&state.open.id&&!ed){ro.hidden=false;ro.textContent=p.status==='ready'?'מחכה למק: ברגע שהמק מחובר הוא מתזמן דרך הכלי הנעול (עד דקה'+(p.video?', סרטון - קצת יותר':'')+').':p.status==='working'?'המק עובד על זה עכשיו.':p.status==='scheduled'&&rr.now?'פורסם עכשיו'+(p.time?' ('+hm(p.time)+' שעון ישראל)':'')+'. '+esc(rr.cancel||'אין מה לבטל - מחיקה בפייסבוק ובאינסטגרם עצמם.'):p.status==='scheduled'?'תוזמן. '+(rr.fb?'פייסבוק מופיע ב-Business Suite תחת מתוזמנים'+(rr.kind==='reel'?' (רילים)':'')+'. ':'')+(rr.fb_queue?'פייסבוק בתור, והשעון בענן מעלה בשעה. ':'')+(rr.ig?'אינסטגרם בתור, והשעון בענן מפרסם בשעה.':''):p.status==='cancelled'?'בוטל. '+esc(rr.cancel||''):''}else ro.hidden=true;
 applyKind(kindOf(p));selectCap('facebook');renderPhotos();renderCounts();renderCheck();renderActions()}
function selectCap(which){document.querySelectorAll('#cap-tabs [role=tab]').forEach(function(b){b.setAttribute('aria-selected',String(b.dataset.cap===which))});$('#cap-fb').hidden=which!=='facebook';$('#cap-ig').hidden=which!=='instagram'}
function renderPhotos(){var p=state.open||blank(),ed=editable(),k=curKind(),h='';var want=k==='story'?'story:'+curCta():'post';
 (p.images||[]).forEach(function(im){var src=API+'/file?p='+encodeURIComponent(im.processed||im.path);var stale=im.processed&&k!=='reel'&&(im.fmt||'post')!==want;
 h+='<div class="ph'+(im._busy?' busy':'')+'"><img src="'+src+'" alt="">'+(im.processed&&!stale?'':'<span class="raw'+(im.error?' bad':'')+'">'+(im.error?'לא עבר':stale?'מעבד מחדש':'מקור')+'</span>')+(ed&&!im._busy?'<button type="button" class="rm" data-rm="'+esc(im.path)+'" aria-label="הסרת התמונה">'+ICO.x+'</button>':'')+'</div>'});
 var v=p.video;if(v){var src=v.cover?API+'/file?p='+encodeURIComponent(v.cover):'';
  h+='<div class="ph'+(v._busy?' busy':'')+(v.processed?'':' conv')+'">'+(src?'<img src="'+src+'" alt="">':'<div class="add" style="cursor:default;border-style:solid">'+ICO.play+'</div>')+'<span class="vid">'+ICO.play+'</span>'+(v.processed?'<span class="dur">'+Math.round(v.duration||0)+' שנ׳</span>':'<span class="raw'+(v.error?' bad':'')+'">'+(v.error?'לא עבר':'ממיר...')+'</span>')+(ed&&!v._busy?'<button type="button" class="rm" data-rm="'+esc(v.path)+'" aria-label="הסרת הסרטון">'+ICO.x+'</button>':'')+'</div>'}
 var room=k==='post'?(p.images||[]).length<(state.limits.max_images||10):(k==='reel'?!v:!(v||(p.images||[]).length));
 if(ed&&room)h+='<button type="button" class="add" id="add-ph">'+ICO.plus+(state.uploading?'מעלה '+state.uploading:(k==='reel'?'סרטון':k==='story'?'תמונה או סרטון':'מהגלריה'))+'</button>';
 $('#photos').innerHTML=h;$('#photos').classList.toggle('tall',k!=='post');$('#photos-note').hidden=!ed}
function hashtags(s){return (s.match(/#[\w\u0590-\u05FF]+/g)||[]).length}
function renderCounts(){var fb=$('#cap-fb').value,ig=$('#cap-ig').value,same=!$('#same-tog').classList.contains('on'),max=state.limits.caption_max||2200,h='';
 h+='<span class="'+(fb.length>max?'warn':'ok')+'">פייסבוק: '+fb.length+' תווים</span>';if(/https?:\/\//.test(fb))h+='<span>קישור נמצא</span>';
 var igt=same?fb:ig;if(!same)h+='<span class="'+(ig.length>max?'warn':'ok')+'">אינסטגרם: '+ig.length+' תווים</span>';
 var n=hashtags(igt);h+='<span class="'+(n>30?'warn':'')+'">'+n+' האשטגים'+(same?' (אותו נוסח)':'')+'</span>';if(/https?:\/\//.test(igt))h+='<span class="warn">קישור באינסטגרם לא לחיץ</span>';$('#counts').innerHTML=h}
function localCheck(){var p=current(),errs=[],warns=[];var plats=p.platforms;if(!plats.length)errs.push('לא נבחרה רשת');
 var imgs=(state.open&&state.open.images)||[],v=state.open&&state.open.video,k=p.kind;
 if(k==='post'){if(!imgs.length)errs.push('אין תמונה');if(v)errs.push('לפוסט בפיד מעלים תמונות - להסיר את הסרטון, או להחליף לריל')}
 else if(k==='story'){if(!imgs.length&&!v)errs.push('לסטורי צריך תמונה אחת או סרטון');if(imgs.length&&v)errs.push('סטורי: תמונה או סרטון, לא שניהם');if(imgs.length>1)errs.push('סטורי: תמונה אחת בלבד')}
 else{if(!v)errs.push('לריל צריך סרטון');if(imgs.length)errs.push('ריל: בלי תמונות - הכריכה נלקחת מהסרטון')}
 if(v&&v.error)errs.push(v.error);else if(v&&!v.processed&&k!=='post')warns.push('המק עוד ממיר את הסרטון');
 var want=k==='story'?'story:'+p.cta:'post';if(imgs.some(function(i){return !i.processed||(k!=='reel'&&(i.fmt||'post')!==want)}))warns.push(state.dirty?'אחרי שמירה המק יעבד את התמונה לפורמט הזה':'המק עוד לא עיבד את כל התמונות');
 if(k!=='story'){if(plats.indexOf('facebook')>=0&&!p.caption_facebook)errs.push('חסר כיתוב לפייסבוק');if(plats.indexOf('instagram')>=0&&!(p.same_caption?p.caption_facebook:p.caption_instagram))errs.push('חסר כיתוב לאינסטגרם')}
 var dayP=p.publish_now?dayOf(state.nowIL):dayOf(p.time);
 if(!p.publish_now&&!p.time)errs.push('חסרים תאריך ושעה');else{if(!p.publish_now){var t=parseT(p.time),now=parseT(state.nowIL);if(t<now+(state.limits.min_lead_min||60)*6e4)errs.push('השעה צריכה להיות לפחות שעה קדימה (עכשיו בישראל '+hm(state.nowIL)+')');if(t>now+(state.limits.max_ahead_days||30)*864e5)errs.push('עד 30 יום קדימה')}
  var same=state.posts.filter(function(q){return q.id!==(state.open||{}).id&&kindOf(q)===k&&q.time&&dayOf(q.time)===dayP&&['ready','working','scheduled'].indexOf(q.status)>=0}).length+(state.board.posts||[]).filter(function(q){return q.date===dayP&&(q.kind||'post')===k}).length;
  if(same)warns.push('באותו יום יש כבר '+same+' '+(k==='post'?(same>1?'פוסטים':'פוסט'):k==='story'?(same>1?'סטוריז':'סטורי'):(same>1?'רילים':'ריל'))+' - '+(same>=3?'הכלי מרשה עד 3 ביום מכל סוג':'שלך יהיה נוסף'))}
 return {errs:errs,warns:warns}}
function renderCheck(){var c=$('#check'),p=state.open;if(!p){c.innerHTML='';return}var lc=localCheck(),mac=p.check||null,h='',cls='',items=[];
 if(editable()){lc.errs.forEach(function(e){items.push('<li class="err">'+ICO.warn+esc(e)+'</li>')});lc.warns.forEach(function(w){items.push('<li class="warn">'+ICO.warn+esc(w)+'</li>')});
  if(mac&&mac.at&&!mac.local){(mac.errors||[]).forEach(function(e){items.push('<li class="err">'+ICO.warn+'המק: '+esc(e)+'</li>')});(mac.warnings||[]).forEach(function(w){items.push('<li class="warn">'+ICO.warn+'המק: '+esc(w)+'</li>')});if(mac.ok&&!mac.errors.length)items.push('<li>'+ICO.ok+'המק בדק מול Meta: תקין ('+ago(mac.at)+')</li>')}
  else if(!lc.errs.length&&p.id)items.push('<li class="warn">'+ICO.warn+(state.dirty?'אחרי שמירה המק יבדוק מול Meta':(state.runner||{}).online?'המק בודק מול Meta תוך דקה...':'המק לא מחובר - הבדיקה מול Meta תיעשה כשיתחבר')+'</li>');
  if(!lc.errs.length&&lc.warns.length===0&&items.length===0)items.push('<li>'+ICO.ok+'הכל במקום</li>');
  cls=lc.errs.length||(mac&&mac.errors&&mac.errors.length)?'bad':(items.some(function(i){return i.indexOf('class="warn"')>=0})?'':'ok');
  var k=curKind();h='<h3>לפני '+(nowSel?'הפרסום':'התזמון')+' המכונה בודקת</h3><ul>'+items.join('')+'</ul><p>'+(nowSel?'<b>הלחיצה על "לפרסם עכשיו" היא ה"כן" שלך.</b> המק מפרסם מיד דרך הכלי הנעול, ברשתות שנבחרו'+(k!=='post'&&state.open&&state.open.video?' (סרטון - כמה דקות)':'')+'. אי אפשר לבטל אחר כך.':'<b>הלחיצה על "לתזמון" היא ה"כן" שלך.</b> המק מתזמן תוך דקה: '+(k==='story'?'שתי הרשתות בתור, והשעון בענן מעלה את הסטורי בשעה.':'פייסבוק ב-Meta, אינסטגרם בתור והשעון בענן מפרסם בשעה.'))+'</p>'}
 else{var r=p.result||{};if(mac&&mac.at){(mac.errors||[]).forEach(function(e){items.push('<li class="err">'+ICO.warn+esc(e)+'</li>')});(mac.warnings||[]).forEach(function(w){items.push('<li class="warn">'+ICO.warn+esc(w)+'</li>')})}
  (r.lines||[]).forEach(function(l){if(/^[✅❌⚠️🧪📌]/.test(l))items.push('<li class="'+(l[0]==='❌'?'err':(l[0]==='⚠'?'warn':''))+'">'+(l[0]==='✅'?ICO.ok:ICO.warn)+esc(l.replace(/^[✅❌⚠️🧪📌]\s*/,''))+'</li>')});
  if(p.error)items.push('<li class="err">'+ICO.warn+esc(p.error)+'</li>');cls=p.status==='scheduled'?'ok':(p.status==='failed'?'bad':'');
  h=items.length?'<h3>'+(p.status==='scheduled'?'תוזמן':p.status==='failed'?'לא תוזמן':'מצב')+'</h3><ul>'+items.join('')+'</ul>':''}
 c.className='check '+cls;c.innerHTML=h;c.hidden=!h}
function renderActions(){var a=$('#actions'),p=state.open;if(!p){a.innerHTML='<button type="button" class="btn warm" id="new-act">'+ICO.plus+'פוסט חדש</button>';return}
 var h='';if(editable()){h+='<button type="button" class="btn ghost" data-act="save">שמירה כטיוטה</button><button type="button" class="btn warm" data-act="ready">'+ICO.send+(nowSel?'לפרסם עכשיו':'לתזמון')+'</button>';if(p.id)h+='<button type="button" class="btn danger sm" data-act="delete" style="flex:0 0 auto">מחיקה</button>'}
 else if(p.status==='ready')h+='<button type="button" class="btn ghost" data-act="unready">להחזיר לטיוטה</button><button type="button" class="btn ghost" data-act="close">סגירה</button>';
 else if(p.status==='scheduled')h+=(p.cancel_requested||(p.result||{}).now?'':'<button type="button" class="btn danger" data-act="cancel">ביטול</button>')+'<button type="button" class="btn ghost" data-act="close">סגירה</button>';
 else if(p.status==='cancelled')h+='<button type="button" class="btn danger sm" data-act="delete">מחיקה</button><button type="button" class="btn ghost" data-act="close">סגירה</button>';
 else h+='<button type="button" class="btn ghost" data-act="close">סגירה</button>';a.innerHTML=h}
function renderTimeChips(){var now=parseT(state.nowIL),c=$('#time-chips'),chips=[];if(isNaN(now))return;var d0=dayOf(state.nowIL);
 var dis=editable()||!state.open?'':' disabled';var nowChip=state.legacy?'':'<button type="button" class="chip now" data-now="1" aria-pressed="'+String(nowSel)+'"'+dis+'>'+ICO.bolt+'עכשיו</button>';
 chips.push([addDays(d0,1)+'T08:30','מחר 08:30']);chips.push([addDays(d0,1)+'T12:30','מחר 12:30']);chips.push([addDays(d0,2)+'T12:30',wd(addDays(d0,2))+' 12:30']);
 var sun=addDays(weekStart(d0),7);chips.push([sun+'T08:30','ראשון '+dmy(sun)+' 08:30']);
 c.innerHTML=nowChip+chips.map(function(x){return '<button type="button" class="chip" data-time="'+x[0]+'" aria-pressed="'+String(!nowSel&&$('#time').value===x[0])+'"'+dis+'>'+esc(x[1])+'</button>'}).join('')}
function current(){var plats=[];document.querySelectorAll('[data-plat][aria-pressed=true]').forEach(function(b){plats.push(b.dataset.plat)});var k=curKind();
 return {kind:k,cta:k==='story'?curCta():'',publish_now:nowSel,title:$('#title').value.trim(),caption_facebook:k==='story'?'':$('#cap-fb').value.trim(),caption_instagram:k==='story'?'':$('#cap-ig').value.trim(),same_caption:!$('#same-tog').classList.contains('on'),platforms:plats,time:$('#time').value?$('#time').value.slice(0,16):'',alt_text:k==='post'?$('#alt').value.trim():''}}
function markDirty(){if(!state.open)return;state.dirty=true;renderCounts();renderCheck()}
function refreshOpen(fresh){var o=state.open;if(o.updated_at===fresh.updated_at&&JSON.stringify(o.images)===JSON.stringify(fresh.images)&&JSON.stringify(o.video)===JSON.stringify(fresh.video)&&JSON.stringify(o.check)===JSON.stringify(fresh.check))return;
 var was=o.status;o.images=fresh.images;o.check=fresh.check;o.status=fresh.status;o.result=fresh.result;o.error=fresh.error;o.cancel_requested=fresh.cancel_requested;o.updated_at=fresh.updated_at;
 o.video=fresh.video;if(!state.dirty){o.kind=fresh.kind||'post';o.cta=fresh.cta;o.title=fresh.title||'';o.caption_facebook=fresh.caption_facebook||'';o.caption_instagram=fresh.caption_instagram||'';o.same_caption=fresh.same_caption;o.platforms=fresh.platforms;o.time=fresh.time||'';o.publish_now=!!fresh.publish_now;o.alt_text=fresh.alt_text||''}
 if(was!==fresh.status||!state.dirty)fill();else{renderPhotos();renderCheck()}}
function setMsg(t,ok){var m=$('#msg');m.textContent=t||'';m.className='msg'+(ok?' ok':'')}
function save(action){if(!state.open)return Promise.reject();var body=current();body.action=action;if(state.open.id)body.id=state.open.id;
 document.querySelectorAll('#actions .btn').forEach(function(b){b.disabled=true});
 return api(API+'/post',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(function(d){if(d.item){state.open=d.item;state.dirty=false;var i=state.posts.findIndex(function(p){return p.id===d.item.id});if(i>=0)state.posts[i]=d.item;else state.posts.push(d.item)}return d}).finally(function(){renderActions()})}
function uploadOne(f,i,total){state.uploading=(i+1)+'/'+total;renderPhotos();
 return fetch(API+'/upload?id='+state.open.id+'&name='+encodeURIComponent(f.name.slice(0,80)),{method:'POST',credentials:'same-origin',headers:{'Content-Type':f.type||'application/octet-stream'},body:f})
  .then(function(r){return r.json().catch(function(){return {}}).then(function(d){if(!r.ok)throw new Error(d.error||'ההעלאה נכשלה');if(d.item){state.open.images=d.item.images;state.open.video=d.item.video;state.open.check=d.item.check}})})}
function upload(files){if(!state.open)return;var k=curKind(),all=Array.prototype.slice.call(files);
 var vids=all.filter(function(f){return /^video\//.test(f.type)||/\.(mp4|mov)$/i.test(f.name)});
 if(k==='post'&&vids.length){setMsg('סרטון מעלים לסטורי או לריל - לבחור סוג למעלה');return}
 var maxMb=state.limits.max_video_mb||50;var big=vids.filter(function(f){return f.size>maxMb*1024*1024});if(big.length){setMsg('הסרטון גדול מ-'+maxMb+'MB - לקצר או לכווץ בטלפון');return}
 var list=k==='post'?all.slice(0,(state.limits.max_images||10)-(state.open.images||[]).length):all.slice(0,1);if(!list.length)return;
 var start=(state.open.id&&!state.dirty)?Promise.resolve():save('save');setMsg(vids.length?'מעלה סרטון... (עד דקה-שתיים בנייד)':'מעלה תמונות...');
 start.then(function(){var chain=Promise.resolve();list.forEach(function(f,i){chain=chain.then(function(){return uploadOne(f,i,list.length)})});return chain})
  .then(function(){setMsg(vids.length?'הסרטון עלה. המק ממיר ל-9:16 ומכין כריכה - כמה דקות.':(k==='story'?'התמונה עלתה. המק חותך ל-9:16 וצורב את הקריאה לפעולה תוך דקה.':'התמונות עלו. המק חותך ל-4:5 ומוסיף לוגו תוך דקה.'),true)}).catch(function(e){setMsg(e.message)})
  .finally(function(){state.uploading=0;renderPhotos();renderCheck()})}
function removeImage(path){if(!state.open||!state.open.id)return;var v=state.open.video;var im=(v&&v.path===path)?v:(state.open.images||[]).filter(function(i){return i.path===path})[0];if(im)im._busy=true;renderPhotos();
 api(API+'/image/remove',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:state.open.id,path:path})}).then(function(d){if(d.item){state.open.images=d.item.images;state.open.video=d.item.video;state.open.check=d.item.check}}).catch(function(e){setMsg(e.message);if(im)delete im._busy}).finally(function(){renderPhotos();renderCheck()})}
function act(a){if(!state.open)return;
 if(a==='close')return closeComp();
 if(a==='save')return save('save').then(function(){setMsg('נשמר כטיוטה. המק יבדוק מול Meta תוך דקה.',true);load()}).catch(function(e){setMsg(e.message)});
 if(a==='ready'){var lc=localCheck();if(lc.errs.length){setMsg('עוד לא אפשר '+(nowSel?'לפרסם':'לתזמן')+': '+lc.errs[0]);return}
  var p=current();var nets=p.platforms.map(function(x){return x==='facebook'?'פייסבוק':'אינסטגרם'}).join(' ו');
  if(p.publish_now){if(!confirm('לפרסם את ה'+KIND[p.kind]+' עכשיו ב'+nets+'?\n\nזה ה"כן" שלך: המק מפרסם מיד דרך הכלי הנעול. אי אפשר לבטל אחר כך - רק למחוק בפייסבוק ובאינסטגרם עצמם.'))return}
  else if(!confirm('לתזמן את ה'+KIND[p.kind]+' ל-'+wd(dayOf(p.time))+' '+dmy(p.time)+' בשעה '+hm(p.time)+' (שעון ישראל)?\n\nזה ה"כן" שלך: המק יתזמן תוך דקה דרך הכלי הנעול. ביטול אחר כך: '+(p.kind==='story'?'מכאן (שתי הרשתות בתור).':'אינסטגרם מכאן, פייסבוק ב-Business Suite.')))return;
  return save('ready').then(function(){setMsg(p.publish_now?'נשלח. המק מפרסם תוך דקה'+(state.open&&state.open.video?' (סרטון - כמה דקות)':'')+'.':'נשלח. המק מתזמן תוך דקה.',true);load()}).catch(function(e){setMsg(e.message)})}
 if(a==='unready')return save('unready').then(function(){setMsg('חזר לטיוטה.',true);load()}).catch(function(e){setMsg(e.message)});
 if(a==='cancel'){var rr=state.open.result||{};if(!confirm('לבטל?\n'+(rr.fb?'פייסבוק: כבר תוזמן ב-Meta - מבטלים ב-Business Suite (הכלי לא מוחק). ':'')+((rr.ig||rr.fb_queue)?'מה שבתור - המק מוציא מהתור.':'')))return;return save('cancel').then(function(){setMsg('הביטול נרשם.',true);load()}).catch(function(e){setMsg(e.message)})}
 if(a==='delete'){if(!confirm('למחוק את הפוסט ואת התמונות שלו?'))return;return api(API+'/post',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:state.open.id,action:'delete'})}).then(function(){delete document.body.dataset.view;idle();load()}).catch(function(e){setMsg(e.message)})}}

// ---- אירועים ----
document.addEventListener('click',function(e){var pv=e.target.closest('[data-wk-pv]');if(pv){openPv(pv.dataset.wkPv);return}
 var pn=e.target.closest('[data-pvnet]');if(pn){pvNet=pn.dataset.pvnet;renderPv();return}
 if(e.target.closest('#pv-close')){$('#pv').close();return}
 if(e.target.id==='pv'){$('#pv').close();return}
 var wk=e.target.closest('[data-wk-ready]');if(wk){if(confirm('לתזמן את חבילת השבוע של מאיה? כל מה שברשימה ועוד לא מתוזמן ייכנס לתזמון בפייסבוק ובאינסטגרם.'))weekAction(wk.dataset.wkReady,'ready',wk.dataset.hash);return}
 var wu=e.target.closest('[data-wk-unready]');if(wu){weekAction(wu.dataset.wkUnready,'unready');return}
 if(e.target.closest('#same-tog')){e.preventDefault();if(!editable())return;var tg=$('#same-tog');tg.classList.toggle('on');$('#tab-ig').hidden=!tg.classList.contains('on');selectCap(tg.classList.contains('on')?'instagram':'facebook');markDirty();return}
 var t=e.target.closest('button,a');if(!t)return;
 if(t.id==='new-top'||t.id==='new-fab'||t.id==='new-act'){openPost(null);return}
 if(t.id==='comp-close'){closeComp();return}
 if(/^w-(prev|next|today)$/.test(t.id)&&!state.week)return;   // עוד לא נטען - אין שבוע לזוז ממנו
 if(t.id==='w-prev'){state.week=addDays(state.week,-7);renderAll();return}
 if(t.id==='w-next'){state.week=addDays(state.week,7);renderAll();return}
 if(t.id==='w-today'){state.week=weekStart(dayOf(state.nowIL));renderAll();return}
 if(t.dataset.open){var p=state.posts.filter(function(x){return String(x.id)===t.dataset.open})[0];if(p){if(state.dirty&&!confirm('יש שינויים שלא נשמרו. להמשיך?'))return;openPost(p)}return}
 if(t.id==='add-ph'){$('#file').value='';$('#file').click();return}
 if(t.dataset.rm){removeImage(t.dataset.rm);return}
 if(t.dataset.cap){selectCap(t.dataset.cap);return}
 if(t.dataset.plat&&!t.disabled){t.setAttribute('aria-pressed',String(t.getAttribute('aria-pressed')!=='true'));markDirty();return}
 if(t.dataset.kind&&!t.disabled){if(t.getAttribute('aria-pressed')==='true')return;applyKind(t.dataset.kind);markDirty();renderPhotos();return}
 if(t.dataset.cta!=null&&!t.disabled){document.querySelectorAll('[data-cta]').forEach(function(b){b.setAttribute('aria-pressed',String(b===t))});markDirty();renderPhotos();return}
 if(t.dataset.now&&!t.disabled){setNow(!nowSel);renderTimeChips();markDirty();renderCheck();renderActions();return}
 if(t.dataset.time&&!t.disabled){setNow(false);$('#time').value=t.dataset.time;renderTimeChips();markDirty();renderCheck();renderActions();return}
 if(t.dataset.act){act(t.dataset.act);return}});
$('#file').addEventListener('change',function(){if(this.files&&this.files.length)upload(this.files)});
['#title','#cap-fb','#cap-ig','#alt'].forEach(function(s){$(s).addEventListener('input',markDirty)});
$('#time').addEventListener('change',function(){renderTimeChips();markDirty()});
document.addEventListener('keydown',function(e){if(e.key==='Escape'&&document.body.dataset.view==='compose')closeComp()});
window.addEventListener('beforeunload',function(e){if(state.dirty){e.preventDefault();e.returnValue=''}});
function tick(){if(document.hidden)return;load()}
idle();load();state.timer=setInterval(tick,10000);document.addEventListener('visibilitychange',function(){if(!document.hidden)load()});
})();
</script>"""


def build(hub_dir):
    out = Path(hub_dir) / "studio.html"
    out.write_text(shell(control_page.logo_src(Path(hub_dir).parent)), encoding="utf-8")
    return out
