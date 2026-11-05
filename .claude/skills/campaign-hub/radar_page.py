# דף הרדאר - clients/<לקוח>/hub/radar.html: הבריף השבועי של רועי (סקיל competitor-radar) כדף קריא,
# לא כקובץ טקסט. נבנה מ-build_hub.py, ואונליין ב-hub.madpesa.co.il מאחורי הכניסה (שמות המתחרים מותרים שם).
# המקורות: clients/<לקוח>/radar/<תאריך>/brief.md (7 הסעיפים של הסקיל) ו-scan.json (המספרים, לוח ישראל, הרגעים).
# עיצוב: "קוקפיט" כהה כמו מרכז הבקרה והמנויים (05/11/2026) - השורה של השבוע בפאנל פתיחה, מספרי הסריקה כשורת מדדים,
# ושני טורים של פאנלי זכוכית. השכבה המשותפת והפס העליון (רק "לדף הראשי") - hub_theme.py. בלי אימוג'י, אייקוני SVG בלבד.

import datetime as dt
import glob
import html
import json
import re
from pathlib import Path

import control_page
import hub_theme
import team_art

esc = lambda s: html.escape(str(s or ""), quote=True)
chip = control_page.chip
HEB_M = control_page.HEB_M
WEEKDAYS = ["שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת", "ראשון"]


# ---------- Markdown קטן: בדיוק מה שהבריף משתמש בו ----------
def md_section(text, title):
    """התוכן שמתחת ל-'## <title>...' עד ה-'## ' הבא, או עד קו מפריד '---' (אחריו באה החתימה של רועי, לא חלק מהסעיף)."""
    m = re.search(r"^##\s+" + re.escape(title) + r"[^\n]*\n(.*?)(?=^##\s|^-{3,}\s*$|\Z)", text, re.S | re.M)
    return m.group(1).strip() if m else ""


def md_inline(s):
    s = esc(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"`([^`]+)`", r'<code dir="ltr">\1</code>', s)
    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", s)


def md_table(block):
    lines = [l.strip() for l in block.splitlines() if l.strip().startswith("|")]
    if len(lines) < 2:
        return [], []
    cells = lambda l: [c.strip() for c in l.strip().strip("|").split("|")]
    head = [re.sub(r"\*\*", "", h) for h in cells(lines[0])]
    rows = [cells(l) for l in lines[1:] if not re.fullmatch(r"[\s|:\-]+", l)]
    return head, [r + [""] * (len(head) - len(r)) for r in rows]


def md_items(block):
    """פריטי רשימה (1. / -) כרשימת מחרוזות; שורות המשך מצטרפות לפריט הקודם."""
    items = []
    for line in block.splitlines():
        m = re.match(r"^\s*(?:\d+\.|-|\*)\s+(.*)", line)
        if m:
            items.append(m.group(1))
        elif line.strip() and items and not line.startswith("|") and not line.startswith(">"):
            items[-1] += " " + line.strip()
    return items


def md_paras(block):
    """פסקאות חופשיות (לא טבלה, לא רשימה, לא ציטוט)."""
    return [l.strip() for l in block.splitlines()
            if l.strip() and not l.strip().startswith(("|", "-", ">", "*")) and not re.match(r"^\d+\.", l.strip())]


def split_head(item):
    """'**29/11 "סוללת גיבוי" - להחליף...** טקסט' -> (כותרת מודגשת, שאר הטקסט)."""
    m = re.match(r"^\*\*(.+?)\*\*\s*[-:]?\s*(.*)$", item, re.S)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return "", item


# ---------- איסוף ----------
def collect(client_dir):
    radar = client_dir / "radar"
    weeks = []
    for b in sorted(glob.glob(str(radar / "20*" / "brief.md")), reverse=True):
        p = Path(b)
        text = p.read_text(encoding="utf-8")
        line = md_paras(md_section(text, "בשורה אחת"))
        weeks.append({"date": p.parent.name, "path": p, "text": text, "line": line[0] if line else ""})
    if not weeks:
        return None
    cur = weeks[0]
    scan = None
    sp = cur["path"].parent / "scan.json"
    if sp.exists():
        try:
            scan = json.loads(sp.read_text(encoding="utf-8"))
        except ValueError:
            scan = None
    return {"weeks": weeks, "cur": cur, "scan": scan, "updated": dt.datetime.now(), "radar_dir": radar}


# ---------- רינדור ----------
def heb_date(iso):
    d = dt.date.fromisoformat(iso)
    return f"{WEEKDAYS[d.weekday()]} {d.day}/{d.month}"


def recs_html(text):
    items = md_items(md_section(text, "המלצות"))
    if not items:
        return "<p class=\"muted\">אין המלצות השבוע.</p>"
    out = ""
    for it in items:
        head, body = split_head(it)
        dont = head.startswith("לא לעשות") or it.startswith("**לא לעשות")
        out += (f'<li class="rec{" dont" if dont else ""}">'
                + (f"<b>{md_inline(head)}</b>" if head else "") + f"<p>{md_inline(body)}</p></li>")
    return f'<ol class="recs">{out}</ol>'


def hooks_html(text):
    items = md_items(md_section(text, "הוקים שחוקים"))
    if not items:
        return ""
    out = ""
    for it in items:
        head, body = split_head(it)
        out += f"<li><b>{md_inline(head)}</b><span>{md_inline(body)}</span></li>" if head else f"<li><span>{md_inline(it)}</span></li>"
    return f'<ol class="hooks">{out}</ol>'


def gap_html(text):
    items = md_items(md_section(text, "החור"))
    if not items:
        return ""
    out = ""
    for it in items:
        head, body = split_head(it)
        out += f"<li><b>{md_inline(head)}</b><span>{md_inline(body)}</span></li>" if head else f"<li><span>{md_inline(it)}</span></li>"
    return f'<ul class="gap">{out}</ul>'


def running_html(text):
    sec = md_section(text, "מה רץ עכשיו")
    head, rows = md_table(sec)
    if not rows:
        return ""
    trs = ""
    for r in rows:
        topic, who, since, what = (r + ["", "", "", ""])[:4]
        topic = topic.replace("**", "")
        trs += (f'<tr><th scope="row">{md_inline(topic)}</th><td>{md_inline(who)}</td>'
                f'<td class="since">{md_inline(since)}</td><td class="what">{md_inline(what)}</td></tr>')
    notes = "".join(f"<p>{md_inline(p)}</p>" for p in md_paras(sec))
    return (f'<div class="runwrap"><table class="run"><thead><tr><th>נושא</th><th>מי</th><th>מאז</th><th>מה הם אומרים</th></tr></thead>'
            f"<tbody>{trs}</tbody></table></div><div class=\"notes\">{notes}</div>")


def moments_html(text):
    sec = md_section(text, "רגעים מתקרבים")
    head, rows = md_table(sec)
    if not rows:
        return ""
    out = ""
    for r in rows:
        when, what, meaning = (r + ["", "", ""])[:3]
        quiet = "בלי פוסט" in meaning or "בלי פוסט" in what
        out += (f'<li class="{"quiet" if quiet else ""}"><time>{md_inline(when)}</time><div><b>{md_inline(what)}</b>'
                + (chip("warning", "בלי פוסט") if quiet else "") + f"<span>{md_inline(meaning)}</span></div></li>")
    return f'<ol class="moments">{out}</ol>'


def ask_html(text):
    items = md_items(md_section(text, "מה צריך ממתן"))
    if not items:
        return ""
    lis = ""
    for it in items:
        head, body = split_head(it)
        lis += f"<li><b>{md_inline(head)}</b> {md_inline(body)}</li>" if head else f"<li>{md_inline(it)}</li>"
    return (f'<section class="panel ask" aria-labelledby="h-ask"><h2 id="h-ask">{chip("warning", "מחכה לך")} מה רועי צריך ממך</h2>'
            f"<ul>{lis}</ul></section>")


def scan_tiles(scan):
    ads = [a for a in scan.get("ads", []) if not a.get("irrelevant") and not a.get("copy_of")]
    tiles = [(len(ads), "מסרים שונים", "מודעות פעילות בישראל"), (len(scan.get("advertisers", [])), "מפרסמים", "בסריקה הזו"),
             (len(scan.get("queries", [])), "חיפושים", "בספריית המודעות")]
    if scan.get("previous"):
        tiles.append((len(scan.get("new_ids", [])), "חדשות השבוע", f'{len(scan.get("gone_ids", []))} נעצרו'))
    return tiles


def kpis_html(scan):
    if not scan:
        return ""
    return '<div class="kpis">' + "".join(
        f'<div class="panel kpi{" hot" if k == 3 else ""}"><span class="l">{esc(l)}</span><span class="v num">{n}</span>'
        f'<span class="note" style="margin:0">{esc(sub)}</span></div>' for k, (n, l, sub) in enumerate(scan_tiles(scan))) + "</div>"


def numbers_html(scan):
    if not scan:
        return '<p class="muted">אין קובץ סריקה לשבוע הזה.</p>'
    ads = [a for a in scan.get("ads", []) if not a.get("irrelevant") and not a.get("copy_of")]
    advs = len(scan.get("advertisers", []))
    q = len(scan.get("queries", []))
    tiles = [(len(ads), "מסרים שונים"), (advs, "מפרסמים"), (q, "חיפושים")]
    if scan.get("previous"):
        tiles += [(len(scan.get("new_ids", [])), "חדשות מהשבוע שעבר"), (len(scan.get("gone_ids", [])), "נעצרו")]
    # נושאים: כמה מסרים נוגעים בכל תגית
    counts = {}
    for a in ads:
        for tag in a.get("tags", []):
            if tag != "דרושים":
                counts[tag] = counts.get(tag, 0) + 1
    top = sorted(counts.items(), key=lambda kv: -kv[1])[:8]
    mx = top[0][1] if top else 1
    bars = "".join(f'<li><span>{esc(k)}</span><i style="inline-size:{round(100 * v / mx)}%"></i><b class="num">{v}</b></li>' for k, v in top)
    prev = f'לעומת הסריקה של {heb_date(scan["previous"])}.' if scan.get("previous") else "סריקה ראשונה, עוד אין השוואה."
    return (f'<p class="note" style="margin-block:0 12px">{esc(prev)} מודעות פעילות בישראל, עד כ-25 לכל חיפוש, לפי חשיפות. '
            f'Meta לא מראה הוצאה וחשיפות, אז "רץ חודשים" הוא סימן, לא נתון.</p>'
            + (f'<h3 class="sub">על מה מדברים</h3><ul class="bars">{bars}</ul>' if bars else ""))


def week_href(w, d, prefix):
    return f"{prefix}radar.html" if w is d["weeks"][0] else f"{prefix}radar-weeks/{w['date']}.html"


def weeks_html(d, prefix):
    out = ""
    for w in d["weeks"]:
        cur = " aria-current=\"page\"" if w is d["cur"] else ""
        link = "" if w is d["cur"] else f'<a href="{esc(week_href(w, d, prefix))}">לבריף של השבוע הזה</a>'
        out += f'<li{cur}><time>{esc(heb_date(w["date"]))}</time><span>{md_inline(w["line"] or "(בלי שורה)")}</span>{link}</li>'
    return f'<ol class="weeks">{out}</ol>'


CSS = control_page.CSS + """
.kpis{grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}
.intro{padding:26px 28px;margin-block-end:16px;border-color:rgba(46,196,201,.35)}
.intro .kicker{font-size:14px;color:var(--brand);font-weight:700;margin-block-end:8px}
.say{max-inline-size:56ch;font-size:25px;font-weight:800;line-height:1.45;letter-spacing:0}
.src{font-size:13px;color:var(--muted);margin-block-start:12px}.src a{margin-inline-start:10px}
code{font:inherit;font-size:.92em;color:var(--muted)}
.cols{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(0,1fr);gap:16px;align-items:start}
.col{display:grid;grid-template-columns:minmax(0,1fr);gap:16px;min-inline-size:0}
.recs,.hooks,.gap,.moments,.weeks,.bars{list-style:none}
.recs{display:grid;gap:10px;counter-reset:r}.recs li{position:relative;padding:14px 50px 14px 16px;border:1px solid var(--line);border-radius:14px;background:rgba(255,255,255,.03);counter-increment:r}
.recs li::before{content:counter(r);position:absolute;inset-inline-start:14px;top:13px;inline-size:26px;block-size:26px;border-radius:50%;background:rgba(46,196,201,.15);color:var(--brand);font-weight:800;font-size:13px;display:grid;place-items:center;box-shadow:0 0 12px rgba(46,196,201,.25)}
.recs li b{display:block;font-weight:800;margin-block-end:4px;color:#7FE3E6}.recs li p{font-size:15px;color:var(--soft)}
.recs li.dont{background:rgba(255,159,28,.07);border-color:rgba(255,159,28,.4)}.recs li.dont b{color:var(--a700)}
.recs li.dont::before{background:rgba(255,159,28,.15);color:var(--accent);box-shadow:0 0 12px rgba(255,159,28,.25)}
.hooks{display:grid;counter-reset:h}.hooks li{display:grid;grid-template-columns:22px 1fr;gap:2px 8px;padding:9px 0;border-block-end:1px solid var(--line);counter-increment:h;font-size:15px}
.hooks li:last-child,.gap li:last-child,.moments li:last-child,.weeks li:last-child{border:0}
.hooks li::before{content:counter(h);color:var(--accent);font-weight:800;grid-row:1 / span 2}.hooks li b,.hooks li span{grid-column:2}.hooks li b{display:block}.hooks li span{color:var(--soft);font-size:14px}
.gap li{padding:9px 0;border-block-end:1px solid var(--line);font-size:15px}.gap li b{display:block;color:#7FE3E6}.gap li span{color:var(--soft);font-size:14px}
.runwrap{overflow-x:auto;margin-inline:-4px;padding-inline:4px}
.run{inline-size:100%;border-collapse:collapse;font-size:14px}.run th,.run td{padding:10px 8px;border-block-end:1px solid var(--line);text-align:start;vertical-align:top}
.run thead th{font-weight:500;color:var(--muted);font-size:13px}.run tbody th{font-weight:800;min-inline-size:120px}.run .since{white-space:nowrap;color:var(--muted);font-size:13px}.run .what{color:var(--soft)}
.notes p{font-size:14px;color:var(--soft);margin-block-start:8px}
.moments li{display:grid;grid-template-columns:100px 1fr;gap:10px;padding:10px 0;border-block-end:1px solid var(--line);font-size:14px}
.moments time{font-weight:700;color:var(--brand)}.moments li.quiet time{color:var(--accent)}.moments b{display:block}.moments .st{margin-block:4px 2px}.moments span{display:block;color:var(--soft)}
.ask{border-color:rgba(255,159,28,.55);box-shadow:inset 0 1px 0 rgba(255,255,255,.08),0 0 26px rgba(255,159,28,.16),0 14px 40px rgba(0,0,0,.35)}
.ask h2{flex-wrap:wrap}.ask ul{padding-inline-start:18px;font-size:15px}.ask li{margin-block:6px}
.bars li{display:grid;grid-template-columns:120px 1fr 32px;gap:10px;align-items:center;font-size:14px;padding-block:4px}
.bars i{display:block;block-size:8px;background:var(--brand);border-radius:4px;box-shadow:0 0 10px rgba(46,196,201,.5)}.bars b{text-align:end}
.weeks li{display:grid;grid-template-columns:100px 1fr auto;gap:12px;padding:10px 0;border-block-end:1px solid var(--line);font-size:14px;align-items:baseline}
.weeks li[aria-current] time{color:var(--brand)}.weeks time{font-weight:700}.weeks span{color:var(--soft)}
.old{margin-block-end:12px}
@media (max-width:1000px){.cols{grid-template-columns:minmax(0,1fr)}}
@media (max-width:900px){.intro{padding:20px}.say{font-size:18px}.run .since{white-space:normal}.moments li{grid-template-columns:86px 1fr}.weeks li{grid-template-columns:1fr;gap:2px}.bars li{grid-template-columns:96px 1fr 28px}
.run thead{display:none}.run tr{display:grid;padding-block:8px;border-block-end:1px solid var(--line)}.run th,.run td{border:0;padding:2px 0}.run tbody th{min-inline-size:0}.run .since::before{content:"מאז "}}
"""


def render(d, week, prefix="", logo=""):
    """דף של שבוע אחד. prefix = '' לדף הנוכחי (hub/radar.html), '../' לדף שבוע ישן (hub/radar-weeks/<תאריך>.html).
    הכול בתוך הדף - בלי קישורים לקבצי radar/, כי הם לא עולים לאוויר (רק דפי hub/ עולים, דרך publish_hub.py)."""
    cur, now = week, d["updated"]
    d = dict(d, cur=cur)
    scan = d["scan"] if cur is d["weeks"][0] else week.get("scan")
    text = cur["text"]
    day = heb_date(cur["date"])
    old = "" if cur is d["weeks"][0] else (f'<p class="alert calm old">{chip("unknown", "שבוע קודם")}<span>זה הרדאר של {esc(day)}. '
                                            f'<a href="{prefix}radar.html">לרדאר העדכני</a></span></p>')
    base = hub_theme.BASE_CSS.replace('url("assets/', f'url("{prefix}assets/')
    src = f'<p class="src">נכתב ע"י רועי מתוך הסריקה של {esc(day)}. הסריקה המלאה והבריף כטקסט - במק, בתיקיית radar/{esc(cur["date"])}.</p>'
    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow">
<title>רדאר המתחרים {esc(cur["date"][8:10] + "/" + str(int(cur["date"][5:7])))} - מדפסה</title>
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700;800;900&display=swap" rel="stylesheet">
<style>{base}{CSS}</style>
</head>
<body>
{team_art.sprite(["analyst"])}
<a class="skip-link" href="#main">דלג לתוכן הראשי</a>
{hub_theme.bg_html("image")}
{hub_theme.nav_html("radar", now, logo)}
<header class="wrap head"><h1>הרדאר</h1><span class="muted" style="font-size:14px">מתחרים ועונתיות - הבריף השבועי של רועי</span></header>
<main id="main" class="wrap">{old}
<section class="panel intro" aria-label="השבוע בשורה אחת"><p class="kicker">רדאר של {esc(day)} - בשורה אחת</p><p class="say">{md_inline(cur["line"])}</p>{src}</section>
{kpis_html(scan)}
<div class="cols">
<div class="col">
<section class="panel" aria-labelledby="h-recs"><h2 id="h-recs">המלצות למאיה ולנועה</h2>{recs_html(text)}</section>
<section class="panel" aria-labelledby="h-hooks"><h2 id="h-hooks">הוקים שחוקים - לא משתמשים</h2>{hooks_html(text)}</section>
<section class="panel" aria-labelledby="h-gap"><h2 id="h-gap">החור: מה אף אחד לא עושה</h2>{gap_html(text)}</section>
<section class="panel" aria-labelledby="h-run"><h2 id="h-run">מה רץ עכשיו בשוק</h2>{running_html(text)}</section>
</div>
<div class="col">
{ask_html(text)}
<section class="panel" aria-labelledby="h-mom"><h2 id="h-mom">רגעים מתקרבים</h2>{moments_html(text)}</section>
<section class="panel" aria-labelledby="h-num"><h2 id="h-num">המספרים מהסריקה</h2>{numbers_html(scan)}</section>
<section class="panel" aria-labelledby="h-weeks"><h2 id="h-weeks">כל השבועות</h2>{weeks_html(d, prefix)}</section>
</div>
</div>
</main>
<footer class="wrap">דף פנימי - לא לפרסום. שמות המתחרים נשארים כאן ובתיקיית radar/, ולא נכנסים לפוסטים ולמודעות. נבנה ע"י radar_page.py.</footer>
</body>
</html>
"""


def build(client_dir, hub_dir):
    """hub/radar.html (השבוע האחרון) + hub/radar-weeks/<תאריך>.html לכל שבוע קודם."""
    d = collect(client_dir)
    out = hub_dir / "radar.html"
    if not d:
        out.write_text("<!DOCTYPE html><html lang=\"he\" dir=\"rtl\"><meta charset=\"UTF-8\"><title>רדאר</title><p>אין עדיין בריף רדאר.</p>", encoding="utf-8")
        return out, None
    logo = control_page.logo_src(client_dir)
    out.write_text(render(d, d["weeks"][0], "", logo), encoding="utf-8")
    old_dir = hub_dir / "radar-weeks"
    for w in d["weeks"][1:]:
        sp = w["path"].parent / "scan.json"
        try:
            w["scan"] = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else None
        except ValueError:
            w["scan"] = None
        old_dir.mkdir(exist_ok=True)
        (old_dir / f'{w["date"]}.html').write_text(render(d, w, "../", logo), encoding="utf-8")
    return out, d
