# דף דפי הנחיתה - clients/<לקוח>/hub/landings.html: כל דפי הנחיתה במקום אחד (בקשת מתן 08/11/2026).
# המקור: התיקיות ב-public/<slug>/ (מה שבאמת באוויר ב-go.madpesa.co.il), מוצלבות עם campaign.json לפי landing_slug,
# ועוד דפים שנכתבו בקמפיין (campaigns/<x>/landing/index.html) ועוד לא פורסמו - "בעבודה".
# בדיקת "עונה/לא עונה" נעשית בזמן הבנייה במק (כמו מרכז הבקרה). מספר הלידים לכל דף נטען חי מ-/api/leads אחרי כניסה.
# עיצוב: השכבה המשותפת והפס העליון מ-hub_theme.py, הצ'יפים וה-CSS הבסיסי מ-control_page.py. בלי אימוג'י.

import datetime as dt
import html
import re
import urllib.request
from pathlib import Path

import control_page
import hub_theme
import team_art

esc = lambda s: html.escape(str(s or ""), quote=True)
chip = control_page.chip
NOT_PAGES = {"index.html", "404.html", "robots.txt"}
STATUS = {"running": ("ok", "רץ"), "organic": ("ok", "אורגני"), "ready": ("ok", "מוכן"), "paused": ("warning", "מושהה"),
          "draft": ("unknown", "טיוטה"), "off": ("unknown", "כובה")}


def page_meta(page):
    text = page.read_text(encoding="utf-8", errors="ignore")
    get = lambda pat: (m.group(1).strip() if (m := re.search(pat, text, re.S)) else "")
    title = re.sub(r"\s*[·|]\s*מדפסה\s*$|^מדפסה\s*-\s*", "", html.unescape(get(r"<title>(.*?)</title>")))
    return {"title": title or page.parent.name,
            "desc": html.unescape(get(r'name="description"\s+content="([^"]*)"')),
            "url": get(r'property="og:url"\s+content="([^"]+)"'),
            "image": get(r'property="og:image"\s+content="([^"]+)"')}


def probe(url, timeout=5):
    """עונה? 200-399 = ok. בלי רשת או שגיאה = problem. רק קריאה (HEAD), לא נוגע בדף."""
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "madpesa-hub-check"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return "ok" if r.status < 400 else "problem"
    except Exception:
        return "problem"


def collect(client_dir, public_dir, campaigns, make_thumb, hub_dir, base_url, only_matched=False):
    """only_matched - לקוח שאינו מדפסה: רק הדפים שמשויכים לקמפיינים שלו (public/ משותף לכל הלקוחות)."""
    by_slug = {c["landing_slug"]: c for c in campaigns if c.get("landing_slug")}
    live, general = [], []
    for d in sorted(p for p in public_dir.iterdir() if p.is_dir() and (p / "index.html").exists()):
        if d.name in NOT_PAGES or (only_matched and d.name not in by_slug):
            continue
        m = page_meta(d / "index.html")
        url = m["url"] or f"{base_url}/{d.name}/"
        # תמונת השיתוף: og:image של הדף (כתובת מלאה) -> הקובץ המקומי ב-public/<slug>/...; אחרת og.jpg אם קיים
        og = d / "og.jpg"
        if m["image"] and f"/{d.name}/" in m["image"]:
            cand = d / m["image"].split(f"/{d.name}/", 1)[1]
            og = cand if cand.exists() else og
        item = dict(m, slug=d.name, url=url, camp=by_slug.get(d.name),
                    thumb=make_thumb(og if og.exists() else None, hub_dir, f"landing-{d.name}", 480),
                    state=probe(url), mtime=dt.datetime.fromtimestamp((d / "index.html").stat().st_mtime))
        (live if item["camp"] else general).append(item)
    published = {i["slug"] for i in live + general}
    drafts = [c for c in campaigns if c.get("has_draft_landing") and (c.get("landing_slug") or "") not in published]
    order = {"running": 0, "organic": 1, "ready": 2, "paused": 3, "draft": 4, "off": 5}
    live.sort(key=lambda i: (order.get(i["camp"].get("status"), 9), -i["mtime"].timestamp()))
    return {"live": live, "general": general, "drafts": drafts, "updated": dt.datetime.now()}


def card(i):
    c = i["camp"]
    st = ""
    if c:
        k, lab = STATUS.get(c.get("status"), ("unknown", c.get("status") or "?"))
        st = chip(k, f"הקמפיין: {c.get('status_label') or lab}")
    alive = chip("ok", "עונה") if i["state"] == "ok" else chip("problem", "לא עונה")
    img = (f'<img src="{esc(i["thumb"])}" alt="" loading="lazy" width="480" height="252">' if i["thumb"]
           else '<div class="noimg" aria-hidden="true"></div>')
    camp = f'<p class="camp">קמפיין: {esc(c.get("name"))}</p>' if c else ""
    return (f'<li class="panel lp" data-slug="{esc(i["slug"])}">{img}<div class="body">'
            f'<h3>{esc(i["title"])}</h3>{camp}'
            f'<p class="desc">{esc(i["desc"])}</p>'
            f'<div class="chips">{alive}{st}<span class="st st-unknown leads" data-live-only hidden>'
            f'<span class="n num">…</span>&nbsp;לידים ב-90 יום</span></div>'
            f'<p class="url"><a href="{esc(i["url"])}" target="_blank" rel="noopener" dir="ltr">{esc(i["url"])}</a></p>'
            f'<p class="note">פורסם לאחרונה {i["mtime"].day}/{i["mtime"].month} · /{esc(i["slug"])}/</p></div></li>')


def draft_row(c):
    return (f'<li><b>{esc(c.get("name"))}</b><span class="muted">campaigns/{esc(c["slug"])}/landing/ - עוד לא פורסם. '
            f'טל מפרסם עם tools/publish-landing.py, אחרי אישור.</span></li>')


CSS = control_page.CSS + """
.kpis{grid-template-columns:repeat(auto-fit,minmax(170px,1fr))}
.lps{list-style:none;display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:16px;margin-block-end:22px}
.lp{padding:0;overflow:hidden;display:flex;flex-direction:column}
.lp img,.lp .noimg{display:block;inline-size:100%;block-size:auto;aspect-ratio:1200/630;object-fit:cover;background:rgba(255,255,255,.05);border-block-end:1px solid var(--line)}
.lp .body{padding:16px 18px 18px;display:grid;gap:8px}
.lp h3{font-size:18px;font-weight:800;line-height:1.3}
.lp .camp{font-size:14px;color:var(--brand)}.lp .desc{font-size:14px;color:var(--soft)}
.lp .chips{display:flex;flex-wrap:wrap;gap:6px}
.lp .url{font-size:14px;overflow-wrap:anywhere}
.sec{font-size:15px;font-weight:800;color:var(--soft);margin-block:6px 12px}
.drafts{list-style:none;display:grid;gap:8px}.drafts li{display:grid;gap:2px;font-size:15px;padding-block:8px;border-block-end:1px solid var(--line)}
.drafts li:last-child{border:0}
.head{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;padding-block:22px 14px}
.head h1{font-size:30px;font-weight:900}
footer.wrap{padding-block:26px;font-size:13px;color:var(--muted)}
@media (max-width:700px){.lps{grid-template-columns:minmax(0,1fr)}.head h1{font-size:24px}}
"""

LEADS_JS = """<script>
(function(){
if(!/^https?:$/.test(location.protocol))return;
document.querySelectorAll('[data-live-only]').forEach(function(x){x.hidden=false;});
fetch('/api/leads?since=90&limit=300',{credentials:'same-origin',cache:'no-store'}).then(function(r){return r.ok?r.json():null}).then(function(d){
 var list=d&&(d.items||d.leads);
 if(!Array.isArray(list)){document.querySelectorAll('.leads .n').forEach(function(x){x.textContent='-';});return;}
 var n={},tot=0;
 list.forEach(function(l){if(l&&l.slug){n[l.slug]=(n[l.slug]||0)+1;tot++;}});
 document.querySelectorAll('.lp[data-slug]').forEach(function(el){var s=el.getAttribute('data-slug'),x=el.querySelector('.leads .n');if(x)x.textContent=n[s]||0;});
 var t=document.getElementById('k-leads');if(t)t.textContent=tot;
}).catch(function(){});
})();
</script>"""


def render(d, logo):
    live, gen, drafts = d["live"], d["general"], d["drafts"]
    up = sum(1 for i in live + gen if i["state"] == "ok")
    kpis = (f'<div class="kpis">'
            f'<div class="panel kpi"><span class="l">דפים באוויר</span><span class="v num">{len(live) + len(gen)}</span>'
            f'<span class="note" style="margin:0">{up} עונים עכשיו</span></div>'
            f'<div class="panel kpi"><span class="l">דפי קמפיין</span><span class="v num">{len(live)}</span>'
            f'<span class="note" style="margin:0">{len(gen)} דפים כלליים</span></div>'
            f'<div class="panel kpi"><span class="l">לידים מהדפים</span><span class="v num" id="k-leads">-</span>'
            f'<span class="note" style="margin:0">90 יום אחרונים, רק אונליין</span></div>'
            f'<div class="panel kpi{" hot" if drafts else ""}"><span class="l">בעבודה</span><span class="v num">{len(drafts)}</span>'
            f'<span class="note" style="margin:0">נכתבו ועוד לא פורסמו</span></div></div>')
    sec_live = (f'<h2 class="sec">דפים של קמפיינים</h2><ul class="lps">{"".join(card(i) for i in live)}</ul>' if live else "")
    sec_gen = (f'<h2 class="sec">דפים כלליים</h2><ul class="lps">{"".join(card(i) for i in gen)}</ul>' if gen else "")
    sec_dr = (f'<section class="panel"><h2>בעבודה</h2><ul class="drafts">{"".join(draft_row(c) for c in drafts)}</ul></section>' if drafts else "")
    now = d["updated"]
    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow">
<title>דפי הנחיתה - מדפסה</title>
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700;800;900&display=swap" rel="stylesheet">
<style>{hub_theme.BASE_CSS}{CSS}</style>
</head>
<body>
{team_art.sprite([])}
<a class="skip-link" href="#main">דלג לתוכן הראשי</a>
{hub_theme.bg_html("image")}
{hub_theme.nav_html("landings", now, logo)}
<header class="wrap head"><h1>דפי הנחיתה</h1><span class="muted" style="font-size:14px">כל הדפים שבאוויר ב-go.madpesa.co.il, ומה עוד בעבודה</span></header>
<main id="main" class="wrap">
{kpis}
{sec_live}
{sec_gen}
{sec_dr}
</main>
<footer class="wrap">דף פנימי - לא לפרסום. "עונה" נבדק במק בזמן הבנייה; הלידים נטענים חי אחרי כניסה. נבנה ע"י landings_page.py.</footer>
{LEADS_JS}
</body>
</html>
"""


def build(client_dir, hub_dir, campaigns, make_thumb, public_dir, base_url, only_matched=False):
    d = collect(client_dir, public_dir, campaigns, make_thumb, hub_dir, base_url, only_matched)
    out = hub_dir / "landings.html"
    out.write_text(render(d, control_page.logo_src(client_dir)), encoding="utf-8")
    return out, d
