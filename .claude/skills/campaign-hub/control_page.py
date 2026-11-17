# מרכז הבקרה - clients/<לקוח>/hub/control.html: עלויות ותקלות. נבנה מ-build_hub.py, ואונליין ב-hub.madpesa.co.il.
# עיצוב: "קוקפיט" כהה (hub/sketches/control-dark-b.html), מתן בחר 05/11/2026 - שורת מדדים, לוח פאנלים, בריאות כאריחים.
# השכבה המשותפת (צבעים, זכוכית, רקע הסוכנים, הפס העליון עם חזרה לדף הראשי בלבד) - hub_theme.py.
# הגרסה הבהירה הקודמת (סקיצה א׳ "דוח החודש", 03/11/2026) - בהיסטוריית git.
# הנתונים: control.py. רק מה שבאמת נמדד; מה שלא נמדד נאמר במפורש בדף.
# גרף על כהה: #2EC4C9 (תשלום ישיר) ו-#FF9F1C (מתוך המנויים) - אותם צבעים כמו דף השער.

import html

import control
import hub_theme
import team_art

esc = lambda s: html.escape(str(s or ""), quote=True)
usd = lambda v: f"${v:,.2f}"
PAID, PRE = "#2EC4C9", "#FF9F1C"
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
    ticks = "".join(f'<text x="{k * step + step / 2:.1f}" y="{h - 5}" text-anchor="middle" font-size="11" fill="#8B959C">'
                    f'{days[k]["day"].day}/{days[k]["day"].month}</text>' for k in (0, 10, 20, len(days) - 1))
    grid = (f'<line x1="0" x2="{w}" y1="{plot}" y2="{plot}" stroke="rgba(255,255,255,.16)"/>'
            f'<line x1="0" x2="{w}" y1="6" y2="6" stroke="rgba(255,255,255,.08)" stroke-dasharray="3 4"/>'
            f'<text x="0" y="16" font-size="11" fill="#8B959C">{usd(top)}</text>')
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



CSS = """
.wrap{max-inline-size:1320px;margin-inline:auto;padding-inline:24px}
.st{display:inline-flex;align-items:center;gap:6px;font-size:13px;font-weight:500;line-height:1;padding:6px 10px 6px 12px;border-radius:999px;white-space:nowrap;border:1px solid transparent}
.st svg{inline-size:14px;block-size:14px;flex:none}
.st-ok,.st-resolved{background:rgba(46,196,201,.12);color:#7FE3E6;border-color:rgba(46,196,201,.35)}
.st-warning{background:rgba(255,159,28,.14);color:#FFC170;border-color:rgba(255,159,28,.45)}
.st-problem{background:var(--accent);color:var(--on-accent)}.st-unknown{color:var(--soft);border:1px dashed rgba(255,255,255,.28)}
.note{font-size:13px;color:var(--muted);margin-block-start:8px}
.av{border-radius:50%;background:rgba(255,255,255,.9);flex:none}
h1.say{font-size:clamp(28px,3.4vw,44px);font-weight:900;line-height:1.15;letter-spacing:-.015em;max-inline-size:24ch}
h2{font-size:17px;font-weight:800;margin-block-end:14px;display:flex;align-items:center;gap:8px}
.alert{display:inline-flex;flex-wrap:wrap;gap:8px 12px;align-items:center;padding:10px 16px;border-radius:14px;border:1px solid rgba(255,159,28,.45);background:rgba(255,159,28,.08)}
.alert.calm{border-color:rgba(46,196,201,.35);background:rgba(46,196,201,.07)}
.chartbox{position:relative}.chart{display:block;inline-size:100%;block-size:auto;margin-block-end:8px;overflow:visible}
.chart .day{cursor:pointer;outline:none}.chart .day:hover rect:not(.hit),.chart .day:focus rect:not(.hit){filter:brightness(1.25) drop-shadow(0 0 6px currentColor)}
.chart .day:focus .hit{fill:rgba(46,196,201,.08)}
.tip{position:absolute;top:18px;transform:translateX(-50%);direction:rtl;background:#F5F7F8;color:#0B1418;font-size:13px;padding:6px 10px;border-radius:8px;white-space:nowrap;pointer-events:none}
.key{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:13px;color:var(--soft)}
.key i{display:inline-block;inline-size:12px;block-size:12px;border-radius:3px;margin-inline-end:6px;vertical-align:-1px}
.tbl{margin-block-start:10px;font-size:14px}.tbl summary{cursor:pointer;color:var(--brand);font-weight:700}
.tbl table{border-collapse:collapse;margin-block-start:8px;min-inline-size:280px}.tbl th,.tbl td{padding:5px 10px;border-block-end:1px solid var(--line);text-align:start}
.tbl th{font-weight:500;color:var(--muted);font-size:13px}.tbl td.num{text-align:end}
.agents,.camps,.fixed{list-style:none}
.agents li{display:grid;grid-template-columns:36px 130px 1fr 70px;gap:12px;align-items:center;padding-block:9px;border-block-end:1px solid var(--line)}
.agents li:last-child,.camps li:last-child,.fixed li:last-child{border:0}
.agents .who b{display:block;font-weight:800;line-height:1.2}.agents .who small{color:var(--muted);font-size:13px}
.agents .bar{block-size:8px;background:rgba(255,255,255,.07);border-radius:4px;overflow:hidden}.agents .bar i{display:block;block-size:100%;background:var(--brand);border-radius:4px;box-shadow:0 0 12px rgba(46,196,201,.6)}
.agents .rest{grid-template-columns:1fr 70px}.agents .num{text-align:end;font-weight:700}
.camps li,.fixed li{display:flex;justify-content:space-between;gap:12px;padding-block:8px;border-block-end:1px solid var(--line);font-size:15px}
.fixed small{font-size:12.5px}
.cap{margin-block-end:16px}.capt{display:flex;justify-content:space-between;gap:10px;font-size:15px}
.meter{block-size:8px;background:rgba(255,255,255,.07);border-radius:4px;overflow:hidden;margin-block:7px 2px}
.meter i{display:block;block-size:100%;background:var(--brand);border-radius:4px;box-shadow:0 0 12px rgba(46,196,201,.6)}
.meter.m-warning i{background:var(--accent);box-shadow:0 0 12px rgba(255,159,28,.6)}.meter.m-problem i{background:#FF6B3D}
.incs{list-style:none;display:grid;gap:10px}.incs li{display:flex;gap:12px;align-items:flex-start;padding:12px 14px;border:1px solid var(--line);border-radius:14px;background:rgba(255,255,255,.03)}
.incs li.problem{border-color:rgba(255,159,28,.5)}.incs.done b{font-weight:500;color:var(--soft)}
.sub{font-size:14px;font-weight:700;margin-block:18px 8px;color:var(--soft)}
.incs b{display:block}.incs span{display:block;font-size:14px;color:var(--soft)}.incs .fix{color:var(--brand);margin-block-start:2px}
.health{inline-size:100%;border-collapse:collapse;font-size:15px}.health th,.health td{padding:10px 6px;border-block-end:1px solid var(--line);text-align:start;vertical-align:middle}
.health tr:last-child th,.health tr:last-child td{border:0}
.health th small{display:block;font-weight:400;color:var(--muted);font-size:13px}
footer{font-size:13px;color:var(--muted);padding-block:18px 32px}
@media (max-width:900px){.agents li{grid-template-columns:36px 1fr 64px}.agents .bar{display:none}
.health td.muted{display:block;padding-block-start:0;border:0}.health tr{display:grid;grid-template-columns:1fr auto;border-block-end:1px solid var(--line)}.health th,.health td{border:0}}

.head{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px;padding-block:30px 20px}
.head h1{font-size:30px;font-weight:900}
.kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;margin-block-end:16px}
.kpi{padding:18px 20px;display:grid;gap:4px}
.kpi .l{font-size:14px;color:var(--soft)}.kpi .v{font-size:34px;font-weight:900;line-height:1.1;letter-spacing:-.01em}
.kpi.hot .v{color:var(--accent)}.kpi .meter{margin-block:8px 0}
.kpi::after{content:"";position:absolute;inset-inline-end:-30%;bottom:-60%;inline-size:70%;block-size:100%;border-radius:50%;filter:blur(26px);background:rgba(46,196,201,.35);opacity:.45;pointer-events:none}
.kpi.hot::after{background:rgba(255,159,28,.4)}
.kpi{overflow:hidden}
.board{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
.span2{grid-column:span 2}.span3{grid-column:1/-1}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px}
.ht{padding:14px 16px;border-radius:16px;border:1px solid var(--line);background:rgba(255,255,255,.035);display:grid;gap:6px}
.ht b{font-size:15px}.ht small{font-size:13px;color:var(--muted)}.ht .d{font-size:13px;color:var(--soft)}
@media (max-width:1000px){.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.board{grid-template-columns:1fr}.span2{grid-column:auto}.kpi .v{font-size:28px}}
"""

JS = """<script>
(function(){var box=document.querySelector('.chartbox');if(!box)return;var tip=box.querySelector('.tip'),svg=box.querySelector('svg');
function show(g){var r=g.getBoundingClientRect(),b=box.getBoundingClientRect();tip.textContent=g.getAttribute('data-tip');tip.hidden=false;
var x=r.left+r.width/2-b.left;x=Math.max(70,Math.min(b.width-70,x));tip.style.left=x+'px';}
function hide(){tip.hidden=true;}
svg.querySelectorAll('.day').forEach(function(g){g.addEventListener('mouseenter',function(){show(g);});g.addEventListener('focus',function(){show(g);});
g.addEventListener('click',function(){show(g);});g.addEventListener('mouseleave',hide);g.addEventListener('blur',hide);});
document.addEventListener('keydown',function(e){if(e.key==='Escape')hide();});})();
</script>"""


def kpi_cap(c):
    st = "problem" if c["pct"] >= 95 else ("warning" if c["pct"] >= 80 else "ok")
    return (f'<div class="panel kpi{" hot" if st != "ok" else ""}"><span class="l">{esc(c["name"])} - מהתקרה</span>'
            f'<span class="v num">{c["pct"]:.0f}%</span><div class="meter m-{st}" role="img" aria-label="{c["pct"]:.0f}% מהתקרה">'
            f'<i style="inline-size:{max(c["pct"], .5):.1f}%"></i></div>'
            f'<span class="note num" style="margin:0">{c["used"]:,.0f} / {c["cap"]:,} קרדיטים</span></div>')


def render(d, logo=""):
    now = d["updated"]
    month, prev = HEB_M[now.month - 1], HEB_M[(now.month - 2) % 12]
    probs = [i for i in d["incidents"] if i["severity"] == "problem"]
    warns = [i for i in d["incidents"] if i["severity"] == "warning"]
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
    kpis = (f'<div class="kpis"><div class="panel kpi hot"><span class="l">{month} עד עכשיו</span>'
            f'<span class="v num">{usd(d["month"]["total"])}</span><span class="note" style="margin:0">עלויות AI</span></div>'
            f'<div class="panel kpi"><span class="l">{prev}</span><span class="v num">{usd(d["prev_month"]["total"])}</span>'
            f'<span class="note" style="margin:0">חודש שלם</span></div>' + "".join(kpi_cap(c) for c in d["caps"][:2]) + '</div>')
    tiles = "".join(f'<div class="ht"><div style="display:flex;justify-content:space-between;gap:8px;align-items:center">'
                    f'<b>{esc(h["system"])}</b>{chip(h["state"])}</div><small>{esc(h["what"])}</small>'
                    f'<span class="d">{esc(h["detail"])}</span></div>' for h in d["health"])
    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow">
<title>מרכז הבקרה - מדפסה</title>
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700;800;900&display=swap" rel="stylesheet">
<style>{hub_theme.BASE_CSS}{CSS}</style>
</head>
<body>
{team_art.sprite(["creative", "video"])}
<a class="skip-link" href="#main">דלג לתוכן הראשי</a>
{hub_theme.bg_html("image")}
{hub_theme.nav_html("control", now, logo)}
<header class="wrap head"><h1>מרכז הבקרה</h1>{alert}</header>
<main id="main" class="wrap">{kpis}
<div class="board">
<section class="panel span2" aria-labelledby="h-daily"><h2 id="h-daily">עלות יומית - 30 הימים האחרונים</h2>{chart(d)}</section>
<section class="panel" aria-labelledby="h-inc"><h2 id="h-inc">תקלות ומה שמחכה לטיפול</h2>{incidents_html(d)}</section>
<section class="panel" aria-labelledby="h-who"><h2 id="h-who">מי הוציא - מההתחלה{(" (" + since + ")") if since else ""}: {usd(d["all"]["total"])}</h2>{agent_bars(d["all"])}</section>
<section class="panel" aria-labelledby="h-camp"><h2 id="h-camp">לפי קמפיין</h2><ul class="camps">{camps}</ul></section>
<section class="panel" aria-labelledby="h-fix"><h2 id="h-fix">עלויות קבועות</h2><ul class="fixed">{fixed}</ul></section>
<section class="panel span3" aria-labelledby="h-health"><h2 id="h-health">בריאות המערכת</h2><div class="tiles">{tiles}</div></section>
</div>
<p class="note">לא נמדד כאן: השימוש ב-Claude (כלול במנוי), ותקציב הפרסום ב-Meta - הוא בדוחות של רועי, ונשאר נפרד מעלויות ה-AI.
וידאו וקול של Runway ו-ElevenLabs הם צריכה מתוך מנוי ששולם מראש; השווי בדולרים הוא הערכה לפי תעריף הקרדיט.</p>
</main>
<footer class="wrap">דף פנימי - לא לפרסום. נבנה ע"י build_hub.py מתוך control.py: קבצי העלות, יומני המדיה והאורגני, דיווחי הסוכנים ובדיקות חיים.</footer>
{JS}
</body>
</html>
"""


def logo_src(client_dir):
    import base64
    try:
        return "data:image/png;base64," + base64.b64encode((client_dir / "assets" / "logo.png").read_bytes()).decode("ascii")
    except OSError:
        return ""


def build(client_dir, hub_dir):
    d = control.collect_all(control.all_client_dirs())   # משותף לכל הלקוחות; client_dir - הלוגו (מדפסה)
    out = hub_dir / "control.html"
    out.write_text(render(d, logo_src(client_dir)), encoding="utf-8")
    return out, d
