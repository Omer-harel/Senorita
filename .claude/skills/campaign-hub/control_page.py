# מרכז הבקרה - clients/<לקוח>/hub/control.html: עלויות ותקלות. נבנה מ-build_hub.py, ואונליין ב-hub.madpesa.co.il.
# עיצוב: סקיצה א׳ "דוח החודש" (hub/sketches/control-a.html), מתן בחר 03/11/2026.
# הנתונים: control.py. רק מה שבאמת נמדד; מה שלא נמדד נאמר במפורש בדף.
# גרף: צבעי המותג שעברו את בודק הצבעים של הסקיל dataviz - #0098A8 (תשלום ישיר) ו-#EA591B (מתוך המנויים).

import html

import control
import team_art

esc = lambda s: html.escape(str(s or ""), quote=True)
usd = lambda v: f"${v:,.2f}"
PAID, PRE = "#0098A8", "#EA591B"
AG = {"creative": ("יעל", "קריאייטיב"), "video": ("עומר", "וידאו")}
REST = "איתן, מאיה, נועה, טל, דניאל, רועי"
HEB_M = ["ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי", "אוגוסט", "ספטמבר", "אוקטובר", "נובמבר", "דצמבר"]
ICON = {"ok": "done", "warning": "waiting", "problem": "failed", "unknown": "unknown", "resolved": "done"}
STLAB = {"ok": "תקין", "warning": "שימו לב", "problem": "תקלה", "unknown": "לא נבדק", "resolved": "טופל"}


def chip(state, label=None):
    return (f'<span class="st st-{state}"><svg aria-hidden="true"><use href="#i-{ICON[state]}"/></svg>'
            f'{esc(label or STLAB[state])}</span>')


def avatar(aid, size):
    return f'<svg class="av" width="{size}" height="{size}" aria-hidden="true"><use href="#av-{aid}"/></svg>'


def chart(d, h=190, w=720):
    """עמודות יומיות מוערמות, 30 יום. זמן משמאל לימין. כל יום הוא יעד ריחוף/לחיצה/מקלדת עם חלונית."""
    days = d["daily"]
    top = max([x["paid"] + x["prepaid"] for x in days] + [0.01])
    step = w / len(days)
    bw = max(4, step - 4)
    plot = h - 22
    bars = ""
    for k, x in enumerate(days):
        cx = k * step + (step - bw) / 2
        hp = (x["paid"] / top) * (plot - 6)
        hq = (x["prepaid"] / top) * (plot - 6)
        total = x["paid"] + x["prepaid"]
        # מתחילים במילה עברית כדי שהסדר יישאר נכון בתוך דף מימין לשמאל
        tip = f'יום {x["day"].day}/{x["day"].month}: סה"כ {usd(total)}'
        if x["prepaid"] and x["paid"]:
            tip += f'. ישיר {usd(x["paid"])}, מהמנויים {usd(x["prepaid"])}'
        elif x["prepaid"]:
            tip += ", מתוך המנויים"
        elif not total:
            tip = f'יום {x["day"].day}/{x["day"].month}: בלי עלויות'
        g = (f'<g class="day" tabindex="0" role="img" aria-label="{esc(tip)}" data-tip="{esc(tip)}">'
             f'<rect class="hit" x="{k * step:.1f}" y="0" width="{step:.1f}" height="{h}" fill="transparent"/>')
        y = plot
        if hp:
            g += f'<rect x="{cx:.1f}" y="{y - hp:.1f}" width="{bw:.1f}" height="{max(hp, 2):.1f}" rx="3" fill="{PAID}"/>'
            y -= hp + (2 if hq else 0)
        if hq:
            g += f'<rect x="{cx:.1f}" y="{y - hq:.1f}" width="{bw:.1f}" height="{max(hq, 2):.1f}" rx="3" fill="{PRE}"/>'
        bars += g + "</g>"
    ticks = "".join(f'<text x="{k * step + step / 2:.1f}" y="{h - 5}" text-anchor="middle" font-size="11" fill="#687077">'
                    f'{days[k]["day"].day}/{days[k]["day"].month}</text>' for k in (0, 10, 20, len(days) - 1))
    grid = (f'<line x1="0" x2="{w}" y1="{plot}" y2="{plot}" stroke="#DDE3E6"/>'
            f'<line x1="0" x2="{w}" y1="6" y2="6" stroke="#EDF1F2" stroke-dasharray="3 4"/>'
            f'<text x="0" y="16" font-size="11" fill="#687077">{usd(top)}</text>')
    total = sum(x["paid"] + x["prepaid"] for x in days)
    rows = "".join(f'<tr><td>{x["day"].day}/{x["day"].month}</td><td class="num">{usd(x["paid"])}</td>'
                   f'<td class="num">{usd(x["prepaid"])}</td></tr>' for x in reversed(days) if x["paid"] or x["prepaid"])
    table = (f'<details class="tbl"><summary>הנתונים בטבלה</summary><table><thead><tr><th>יום</th><th>ישיר</th><th>מהמנויים</th></tr>'
             f'</thead><tbody>{rows or "<tr><td colspan=3>אין עלויות ב-30 הימים האחרונים</td></tr>"}</tbody></table></details>')
    return (f'<div class="chartbox"><svg viewBox="0 0 {w} {h}" class="chart" dir="ltr" role="group" '
            f'aria-label="עלות יומית ב-30 הימים האחרונים, סה&quot;כ {usd(total)}">{grid}{bars}{ticks}</svg>'
            f'<div class="tip" role="status" aria-live="polite" hidden></div></div>'
            f'<p class="key"><span><i style="background:{PAID}"></i>תשלום ישיר (תמונות)</span>'
            f'<span><i style="background:{PRE}"></i>מתוך המנויים (Runway, ElevenLabs)</span></p>{table}')


def agent_bars(summary):
    top = max([v for _, v in summary["by_agent"]] + [0.01])
    rows = ""
    for aid, v in summary["by_agent"]:
        name, role = AG.get(aid, (aid, ""))
        rows += (f'<li>{avatar(aid, 36)}<span class="who"><b>{esc(name)}</b><small>{esc(role)}</small></span>'
                 f'<span class="bar" aria-hidden="true"><i style="inline-size:{100 * v / top:.1f}%"></i></span><span class="num">{usd(v)}</span></li>')
    rows += (f'<li class="rest"><span class="who"><b>שאר הצוות</b><small>{REST}</small></span>'
             f'<span class="num">$0</span></li>')
    return (f'<ul class="agents">{rows}</ul>'
            f'<p class="note">שאר הצוות עובד בטקסט - זה כלול במנוי של Claude, ולא נמדד כאן.</p>')


def caps_html(d, month):
    out = ""
    for c in d["caps"]:
        st = "problem" if c["pct"] >= 95 else ("warning" if c["pct"] >= 80 else "ok")
        out += (f'<div class="cap"><div class="capt"><b>{esc(c["name"])}</b>'
                f'<span class="num muted">{c["used"]:,.0f} / {c["cap"]:,} קרדיטים</span></div>'
                f'<div class="meter m-{st}" role="img" aria-label="{c["pct"]:.0f}% מהתקרה"><i style="inline-size:{max(c["pct"], 0.5):.1f}%"></i></div>'
                f'<span class="note">{c["pct"]:.0f}% מהתקרה של {esc(month)}</span></div>')
    return out


def incidents_html(d):
    open_ = [i for i in d["incidents"] if i["severity"] != "resolved"]
    done = [i for i in d["incidents"] if i["severity"] == "resolved"]
    res = ""
    if done:
        res = '<h3 class="sub">טופלו לאחרונה</h3><ul class="incs done">' + "".join(
            f'<li>{chip("resolved")}<div><b>{esc(i["title"])}</b><span>{esc(i.get("resolved_note"))}'
            f'{(" - " + str(i["resolved_at"].day) + "/" + str(i["resolved_at"].month)) if i.get("resolved_at") else ""}</span></div></li>'
            for i in done) + "</ul>"
    if not open_:
        return f'<p class="calm">{chip("ok", "אין תקלות פתוחות")}</p>' + res
    out = '<ul class="incs">'
    for i in open_:
        when = f'{i["at"].day}/{i["at"].month}' if i.get("at") else ""
        out += (f'<li class="{i["severity"]}">{chip(i["severity"])}<div><b>{esc(i["title"])}</b>'
                f'<span>{esc(i["detail"])}{(" - " + esc(when)) if when else ""}</span>'
                f'<span class="fix">מה עושים: {esc(i["fix"])}</span></div></li>')
    return out + "</ul>" + res


def health_html(d):
    rows = "".join(f'<tr><th scope="row">{esc(h["system"])}<small>{esc(h["what"])}</small></th>'
                   f'<td>{chip(h["state"])}</td><td class="muted">{esc(h["detail"])}</td></tr>' for h in d["health"])
    return f'<table class="health"><tbody>{rows}</tbody></table>'


CSS = """:root{--b600:#0098A8;--b700:#007D8C;--b800:#066573;--b50:#E6F9FB;--b100:#C2F0F4;--accent:#EA591B;--a700:#C44000;--a50:#FFF3EB;
--ink:#181B1E;--soft:#3B4146;--muted:#687077;--line:#DDE3E6;--surface:#F5F7F8}
*{box-sizing:border-box;margin:0;padding:0}html{color-scheme:light}
body{font-family:"Heebo","Assistant",-apple-system,"Segoe UI",Arial,sans-serif;font-size:16px;line-height:1.55;color:var(--ink);background:#fff;-webkit-font-smoothing:antialiased}
a{color:var(--b700)}:focus-visible{outline:3px solid var(--b700);outline-offset:2px;border-radius:6px}
.skip-link{position:absolute;inset-inline-start:16px;top:-60px;background:#fff;padding:8px 12px;z-index:9;border-radius:8px}.skip-link:focus{top:12px}
.wrap{max-inline-size:1240px;margin-inline:auto;padding-inline:24px}
.st{display:inline-flex;align-items:center;gap:6px;font-size:13px;font-weight:500;line-height:1;padding:5px 9px 5px 11px;border-radius:999px;white-space:nowrap;border:1px solid transparent}
.st svg{inline-size:14px;block-size:14px;flex:none}
.st-ok{background:#fff;color:var(--b700);border-color:var(--line)}.st-warning{background:var(--a50);color:var(--a700);border-color:#F8C9B0}
.st-problem{background:var(--a700);color:#fff}.st-unknown{background:#fff;color:var(--muted);border:1px dashed #AEB7BD}
.num{font-variant-numeric:tabular-nums}.muted{color:var(--muted)}.note{font-size:13px;color:var(--muted);margin-block-start:6px}
.av{border-radius:50%;background:var(--surface);flex:none}
.nav{display:flex;flex-wrap:wrap;gap:6px 18px;align-items:center;padding-block:18px 0;font-size:15px}
.nav b{font-weight:800;color:var(--b700);margin-inline-end:auto}.nav span{color:var(--muted);font-size:13px}
.top{padding-block:6px 4px}
.say{font-size:34px;font-weight:900;line-height:1.2;letter-spacing:-.015em;max-inline-size:26ch;margin-block:4px 16px}
.alert{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;padding:12px 16px;border-radius:12px;background:var(--a50);border:1px solid #F8C9B0;margin-block-end:28px}
.alert.calm{background:var(--b50);border-color:var(--b100)}
.grid{display:grid;grid-template-columns:minmax(0,1.4fr) minmax(0,1fr);gap:44px;padding-block-end:24px}
h2{font-size:18px;font-weight:800;margin-block-end:12px}section{margin-block-end:32px}
.chartbox{position:relative}.chart{display:block;inline-size:100%;block-size:auto;margin-block-end:8px;overflow:visible}
.chart .day{cursor:pointer;outline:none}.chart .day:hover rect:not(.hit),.chart .day:focus rect:not(.hit){filter:brightness(.88)}
.chart .day:focus .hit{fill:rgba(0,125,140,.08)}
.tip{position:absolute;top:18px;transform:translateX(-50%);direction:rtl;background:var(--ink);color:#fff;font-size:13px;padding:6px 10px;border-radius:8px;white-space:nowrap;pointer-events:none}
.key{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:13px;color:var(--soft)}
.key i{display:inline-block;inline-size:12px;block-size:12px;border-radius:3px;margin-inline-end:6px;vertical-align:-1px}
.tbl{margin-block-start:10px;font-size:14px}.tbl summary{cursor:pointer;color:var(--b700);font-weight:700}
.tbl table{border-collapse:collapse;margin-block-start:8px;min-inline-size:280px}.tbl th,.tbl td{padding:5px 10px;border-block-end:1px solid var(--line);text-align:start}
.tbl th{font-weight:500;color:var(--muted);font-size:13px}.tbl td.num{text-align:end}
.agents,.camps,.fixed{list-style:none}
.agents li{display:grid;grid-template-columns:36px 150px 1fr 76px;gap:12px;align-items:center;padding-block:8px;border-block-end:1px solid var(--line)}
.agents .who b{display:block;font-weight:800;line-height:1.2}.agents .who small{color:var(--muted);font-size:13px}
.agents .bar{block-size:10px;background:var(--surface);border-radius:4px;overflow:hidden}.agents .bar i{display:block;block-size:100%;background:var(--b600);border-radius:4px}
.agents .rest{grid-template-columns:1fr 76px}.agents .num{text-align:end;font-weight:700}
.camps li,.fixed li{display:flex;justify-content:space-between;gap:12px;padding-block:7px;border-block-end:1px solid var(--line);font-size:15px}
.fixed small{font-size:12.5px}
.cap{margin-block-end:14px}.capt{display:flex;justify-content:space-between;gap:10px;font-size:15px}
.meter{block-size:10px;background:var(--surface);border-radius:4px;overflow:hidden;margin-block:6px 2px}.meter i{display:block;block-size:100%;background:var(--b600);border-radius:4px}
.meter.m-warning i{background:var(--accent)}.meter.m-problem i{background:var(--a700)}
.incs{list-style:none;display:grid;gap:10px}.incs li{display:flex;gap:12px;align-items:flex-start;padding:12px 14px;border:1px solid var(--line);border-radius:12px}
.incs li.problem{border-color:#F8C9B0}.incs.done li{background:var(--surface);border-color:transparent}.incs.done b{font-weight:500;color:var(--soft)}
.sub{font-size:15px;font-weight:700;margin-block:18px 8px;color:var(--soft)}
.calm{margin-block-end:4px}.incs b{display:block}.incs span{display:block;font-size:14px;color:var(--soft)}.incs .fix{color:var(--b800);margin-block-start:2px}
.health{inline-size:100%;border-collapse:collapse;font-size:15px}.health th,.health td{padding:9px 6px;border-block-end:1px solid var(--line);text-align:start;vertical-align:middle}
.health th small{display:block;font-weight:400;color:var(--muted);font-size:13px}
footer{font-size:13px;color:var(--muted);padding-block:8px 32px;border-block-start:1px solid var(--line)}
@media (max-width:900px){.grid{grid-template-columns:1fr;gap:8px}.say{font-size:27px}.agents li{grid-template-columns:36px 1fr 70px}.agents .bar{display:none}
.health td.muted{display:block;padding-block-start:0;border:0}.health tr{display:grid;grid-template-columns:1fr auto;border-block-end:1px solid var(--line)}.health th,.health td{border:0}}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}"""

JS = """<script>
(function(){var box=document.querySelector('.chartbox');if(!box)return;var tip=box.querySelector('.tip'),svg=box.querySelector('svg');
function show(g){var r=g.getBoundingClientRect(),b=box.getBoundingClientRect();tip.textContent=g.getAttribute('data-tip');tip.hidden=false;
var x=r.left+r.width/2-b.left;x=Math.max(70,Math.min(b.width-70,x));tip.style.left=x+'px';}
function hide(){tip.hidden=true;}
svg.querySelectorAll('.day').forEach(function(g){g.addEventListener('mouseenter',function(){show(g);});g.addEventListener('focus',function(){show(g);});
g.addEventListener('click',function(){show(g);});g.addEventListener('mouseleave',hide);g.addEventListener('blur',hide);});
document.addEventListener('keydown',function(e){if(e.key==='Escape')hide();});})();
</script>"""


def render(d):
    now = d["updated"]
    month, prev = HEB_M[now.month - 1], HEB_M[(now.month - 2) % 12]
    probs = [i for i in d["incidents"] if i["severity"] == "problem"]
    warns = [i for i in d["incidents"] if i["severity"] == "warning"]
    say = (f'ב{month} עד עכשיו: <span class="num">{usd(d["month"]["total"])}</span> על AI. '
           f'ב{prev}: <span class="num">{usd(d["prev_month"]["total"])}</span>.')
    if probs:
        alert = (f'<div class="alert">{chip("problem")}<span><b>{len(probs)} {"תקלה פתוחה" if len(probs) == 1 else "תקלות פתוחות"}:</b> '
                 f'{esc(probs[0]["title"])}</span></div>')
    elif warns:
        alert = (f'<div class="alert">{chip("warning")}<span><b>{len(warns)} {"דבר מחכה" if len(warns) == 1 else "דברים מחכים"} לטיפול:</b> '
                 f'{esc(warns[0]["title"])}</span></div>')
    else:
        alert = f'<div class="alert calm">{chip("ok", "הכל תקין")}<span>אין תקלות פתוחות, וכל המערכות עונות.</span></div>'
    fixed = "".join(f'<li><span>{esc(f["name"])} <small class="muted">{esc(f["vendor"])}</small></span>'
                    f'<span class="num">{usd(f["usd_month"])} לחודש</span></li>' for f in d["fixed"])
    camps = "".join(f'<li><span>{esc(c)}</span><span class="num">{usd(v)}</span></li>' for c, v in d["all"]["by_campaign"])
    since = f'{d["first"].day}/{d["first"].month}' if d.get("first") else ""
    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow">
<title>מרכז הבקרה - מדפסה</title>
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700;800;900&display=swap" rel="stylesheet">
<style>{CSS}</style>
</head>
<body>
{team_art.sprite(["creative", "video"])}
<a class="skip-link" href="#main">דלג לתוכן הראשי</a>
<nav class="wrap nav" aria-label="ניווט"><b>מרכז הבקרה - עלויות ותקלות</b><a href="/">דף השער</a><a href="index.html">דף הבית</a><a href="team.html">חדר הצוות</a><a href="subscriptions.html">המנויים</a>
<span>עודכן {now.day}/{now.month} {now:%H:%M}</span></nav>
<header class="wrap top"><h1 class="say">{say}</h1>{alert}</header>
<main id="main" class="wrap grid">
<div>
<section aria-labelledby="h-daily"><h2 id="h-daily">עלות יומית - 30 הימים האחרונים</h2>{chart(d)}</section>
<section aria-labelledby="h-who"><h2 id="h-who">מי הוציא - מההתחלה{(" (" + since + ")") if since else ""}: {usd(d["all"]["total"])}</h2>{agent_bars(d["all"])}</section>
<section aria-labelledby="h-inc"><h2 id="h-inc">תקלות ומה שמחכה לטיפול</h2>{incidents_html(d)}</section>
</div>
<div>
<section aria-labelledby="h-caps"><h2 id="h-caps">תקרות החודש</h2>{caps_html(d, month)}</section>
<section aria-labelledby="h-camp"><h2 id="h-camp">לפי קמפיין</h2><ul class="camps">{camps}</ul></section>
<section aria-labelledby="h-fix"><h2 id="h-fix">עלויות קבועות</h2><ul class="fixed">{fixed}</ul></section>
<section aria-labelledby="h-health"><h2 id="h-health">בריאות המערכת</h2>{health_html(d)}</section>
<p class="note">לא נמדד כאן: השימוש ב-Claude (כלול במנוי), ותקציב הפרסום ב-Meta - הוא בדוחות של רועי, ונשאר נפרד מעלויות ה-AI.
וידאו וקול של Runway ו-ElevenLabs הם צריכה מתוך מנוי ששולם מראש; השווי בדולרים הוא הערכה לפי תעריף הקרדיט.</p>
</div>
</main>
<footer class="wrap">דף פנימי - לא לפרסום. נבנה ע"י build_hub.py מתוך control.py: קבצי העלות, יומני המדיה והאורגני, דיווחי הסוכנים ובדיקות חיים.</footer>
{JS}
</body>
</html>
"""


def build(client_dir, hub_dir):
    d = control.collect(client_dir)
    out = hub_dir / "control.html"
    out.write_text(render(d), encoding="utf-8")
    return out, d
