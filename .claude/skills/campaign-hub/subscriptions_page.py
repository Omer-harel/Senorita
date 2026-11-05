# דף המנויים - clients/<לקוח>/hub/subscriptions.html: כל השירותים שהמכונה מחוברת אליהם, מה עולה כמה,
# יתרות, טוקנים ומה דורש תשומת לב. נבנה מ-build_hub.py, ואונליין ב-hub.madpesa.co.il.
# עיצוב: "קוקפיט" כהה כמו מרכז הבקרה (05/11/2026) - שורת מדדים, Meta בפאנל רחב, שירות לכל כרטיס זכוכית.
# השכבה המשותפת (צבעים, רקע הסוכנים, הפס העליון עם חזרה לדף הראשי בלבד) - hub_theme.py; תגיות מצב ומדים - control_page.CSS.
# הנתונים: subscriptions.py. מה שלא נבדק נאמר במפורש בדף, ומחיר לא ידוע מוצג כ"לא ידוע" - לא מנחשים.

import datetime as dt
import html

import control_page
import hub_theme
import subscriptions
import team_art

esc = lambda s: html.escape(str(s or ""), quote=True)
usd = lambda v: f"${v:,.2f}".replace(".00", "")
ils = lambda v: f"{v:,.2f} ₪".replace(".00", "")
num = lambda v: f"{v:,.0f}"
chip = control_page.chip
NAMES = {"manager": "איתן", "copywriter": "נועה", "creative": "יעל", "video": "עומר", "campaigner": "דניאל",
         "landing-builder": "טל", "analyst": "רועי", "social": "מאיה"}
HEB_M = control_page.HEB_M
BILLING = {"usage": "לפי שימוש", "monthly": "מנוי חודשי", "yearly": "שנתי", "free": "חינם"}
ACCOUNT_STATUS = {1: "פעיל", 2: "מושבת", 3: "חוב פתוח", 7: "בבדיקה", 9: "בתקופת חסד", 100: "בסגירה", 101: "סגור"}


def when(iso, with_time=False):
    t = subscriptions.control.parse_time(iso) if iso else None
    if not t:
        return ""
    t = t.astimezone(subscriptions.control.TZ)
    return f"{t.day}/{t.month}" + (f" {t:%H:%M}" if with_time else "")


def meter(pct, label):
    st = "problem" if pct >= 95 else ("warning" if pct >= 80 else "ok")
    return (f'<div class="meter m-{st}" role="img" aria-label="{esc(label)}"><i style="inline-size:{max(min(pct, 100), 0.5):.1f}%"></i></div>')


def faces(agents):
    if not agents:
        return ""
    return ('<span class="faces">' + "".join(
        f'<svg class="av" width="26" height="26" role="img" aria-label="{esc(NAMES.get(a, a))}"><title>{esc(NAMES.get(a, a))}</title>'
        f'<use href="#av-{a}"/></svg>' for a in agents) + "</span>")


# ---------- כל שירות: מצב + שורות עובדות ----------

def svc_state(s, d):
    """(מצב, שורות [(תווית, ערך)], מד אופציונלי, הערה למצב)"""
    live, u, sid = d["live"], d["usage"], s["id"]
    rows, bar, why = [], "", ""
    state = "ok"
    if sid == "claude":
        c = live.get("claude") or {}
        rows.append(("מסלול", c.get("plan") or s["plan"]))
        for w in c.get("windows", []):
            rows.append((f"ניצול - {w['label']}", f"{w['pct']}%"))
        if c.get("windows"):
            top = max(w["pct"] for w in c["windows"])
            bar = meter(top, f"ניצול המנוי {top}%")
            state = "problem" if top >= 95 else ("warning" if top >= 80 else "ok")
        rows.append(("תשלום נוסף מעבר למנוי", "כבוי" if c.get("extra_usage") is False else "לא נבדק"))
        if not c:
            state, why = "unknown", "לא נרשם ניצול - איתן מריץ get_usage ורושם"
    elif sid == "openai":
        rows += [("תמונות החודש", usd(u["openai_month"])), ("בחודש שעבר", usd(u["openai_prev"])),
                 ("מההתחלה", f'{usd(u["openai_all"])} · {u["openai_images"]} תמונות'), ("היתרה בחשבון", "לא נבדקת מכאן")]
    elif sid == "runway":
        r = live.get("runway") or {}
        if r:
            plan_total = r.get("plan_credits_month") or u["runway_cap"] or 2250
            left = r.get("total_credits", 0)
            rows += [("נשארו עכשיו", f'{num(left)} קרדיטים'),
                     ("מהמנוי החודשי", f'{num(r.get("plan_credits", 0))} מתוך {num(plan_total)}'),
                     ("שנקנו בנפרד", num(r.get("purchased_credits", 0))),
                     ("ביומן של השער החודש", f'{num(u["runway_month"])} קרדיטים (בחודש שעבר {num(u["runway_prev"])})')]
            bar = meter(100 * (plan_total - r.get("plan_credits", 0)) / plan_total, "ניצול קרדיטי המנוי")
            if left < plan_total * 0.1:
                state = "problem" if left < 100 else "warning"
                why = f"נשארו {num(left)} קרדיטים - בערך קליפ אחד קצר"
        else:
            state, why = "unknown", "לא נבדק - איתן מריץ show_plans_and_credits ורושם"
            rows.append(("ביומן של השער החודש", f'{num(u["runway_month"])} קרדיטים'))
    elif sid == "elevenlabs":
        cap = u["elevenlabs_cap"] or 30000
        rows += [("נוצל החודש (לפי היומן)", f'{num(u["elevenlabs_month"])} מתוך {num(cap)}'),
                 ("בחודש שעבר", num(u["elevenlabs_prev"])), ("היתרה בחשבון עצמו", "לא נבדקת - אין כלי לזה במחבר")]
        pct = 100 * u["elevenlabs_month"] / cap
        bar = meter(pct, f"{pct:.0f}% מהמנוי")
        state = "problem" if pct >= 95 else ("warning" if pct >= 80 else "ok")
    elif sid == "digitalocean":
        do = live.get("digitalocean") or {}
        if do.get("error") or not do:
            state, why = "unknown", do.get("error", "לא נבדק")
        for a in do.get("apps", []):
            price = "חינם" if a["usd_month"] == 0 else (f'{usd(a["usd_month"])} לחודש' if a["usd_month"] is not None else "מחיר לא ידוע")
            tag = "" if a["machine"] else " · לא של המכונה"
            rows.append((a["name"], f'{price}{tag} · {"פעיל" if a["phase"] == "ACTIVE" else (a["phase"] or "?")}'))
            if a["machine"] and a["phase"] != "ACTIVE":
                state, why = "problem", f'{a["name"]} לא פעיל'
    elif sid == "supabase":
        sb = live.get("supabase") or {}
        rows.append(("הפרויקט", "עונה" if sb.get("ok") else ("לא עונה" if sb else "לא נבדק")))
        if sb and not sb.get("ok"):
            state, why = "problem", "הפרויקט לא עונה - אולי נכנס להשהיה"
        elif not sb:
            state = "unknown"
    elif sid == "github":
        g = live.get("github") or {}
        free = s.get("actions_free_minutes") or 2000
        if g.get("error") or not g:
            state, why = "unknown", g.get("error", "לא נבדק")
        else:
            rows += [("דקות Actions החודש (הערכה)", f'{num(g["minutes_month"])} מתוך {num(free)}'),
                     ("הרצות החודש", f'{g["runs_month"]}' + (f' · {g["failed_month"]} נכשלו' if g["failed_month"] else ""))]
            pct = 100 * g["minutes_month"] / free
            bar = meter(pct, f"{pct:.0f}% מהדקות החינמיות")
            state = "problem" if pct >= 95 else ("warning" if pct >= 80 else "ok")
    elif sid == "box":
        state, why = "warning", "רשומות ה-CNAME של hub ו-go עוד חסרות"
    return state, rows, bar, why


# ---------- Meta: סקשן מורחב ----------

def meta_html(d):
    m = d["live"].get("meta") or {}
    s = next((x for x in d["services"] if x["id"] == "meta"), {})
    if not m:
        return '<p class="note">עוד לא נשלפו נתונים מ-Meta. להריץ: <code dir="ltr">subscriptions.py refresh</code></p>'
    a, sp = m.get("account") or {}, m.get("spend") or {}
    cur = ils if (a.get("currency") or "ILS") == "ILS" else usd
    month = HEB_M[d["updated"].month - 1]
    prev = HEB_M[(d["updated"].month - 2) % 12]
    st = a.get("status")
    acc_state = "ok" if st == 1 else "problem"
    big = (f'<div class="mstats">'
           f'<div><span>הוצאה ב{month}</span><b class="num">{cur(sp.get("this_month", {}).get("spend", 0))}</b></div>'
           f'<div><span>ב{prev}</span><b class="num">{cur(sp.get("last_month", {}).get("spend", 0))}</b></div>'
           f'<div><span>מאז שנפתח החשבון</span><b class="num">{cur(a.get("spent_total", 0))}</b></div>'
           f'<div><span>יתרה שתחויב בכרטיס</span><b class="num">{cur(a.get("balance_due", 0))}</b></div></div>')
    c = m.get("campaigns") or {}
    px = m.get("pixel") or {}
    pg = m.get("page") or {}
    left = [("חשבון המודעות", f'{esc(a.get("name"))} {chip(acc_state, account_label(st))}'),
            ("העסק", esc(a.get("business"))),
            ("תקרת הוצאה בחשבון", "אין תקרה" if not a.get("spend_cap") else cur(a["spend_cap"])),
            ("תקרה יומית לאד-סט (בלם החירום)", ils(d["usage"]["daily_budget_ils"] or 0)),
            ("קמפיינים בחשבון", f'{c.get("total", 0)} · {c.get("active", 0)} פעילים · {c.get("paused", 0)} כבויים'),
            ("חשיפות וקליקים מההתחלה", f'{num(sp.get("maximum", {}).get("impressions", 0))} · {num(sp.get("maximum", {}).get("clicks", 0))}')]
    right = [("הפיקסל", f'{esc(px.get("name"))} · ירה לאחרונה {when(px.get("last_fired"), True)}' if px.get("name") else "לא נבדק"),
             ("עמוד הפייסבוק", f'{esc(pg.get("name"))} · {num(pg.get("followers") or 0)} עוקבים' if pg.get("name") else "לא נבדק"),
             ("אינסטגרם", f'<span dir="ltr">@{esc(pg.get("ig_username"))}</span> · {num(pg.get("ig_followers") or 0)} עוקבים · {num(pg.get("ig_posts") or 0)} פוסטים'
              if pg.get("ig_username") else "לא נבדק"),
             ("האפליקציה", esc((m.get("app") or {}).get("name") or "לא ידוע"))]
    dl = lambda rows: "<dl>" + "".join(f"<dt>{esc(k)}</dt><dd>{v}</dd>" for k, v in rows) + "</dl>"
    toks = ""
    for k, t in (m.get("tokens") or {}).items():
        if not t.get("present"):
            tstate, tlab = "problem", "חסר ב-.env"
        elif t.get("error"):
            tstate, tlab = "problem", "שגיאה בבדיקה"
        elif not t.get("valid"):
            tstate, tlab = "problem", "לא תקף"
        else:
            tstate, tlab = "ok", "תקף"
        exp = "לא פג אף פעם" if t.get("valid") and not t.get("expires") else (f'פג ב-{when(t["expires"])}' if t.get("expires") else "")
        kind = {"SYSTEM_USER": "System User", "USER": "משתמש", "PAGE": "עמוד"}.get(t.get("type"), t.get("type") or "")
        scopes = " ".join(f'<code dir="ltr">{esc(x)}</code>' for x in t.get("scopes", []))
        toks += (f'<li><div class="trow"><code dir="ltr">{esc(k)}</code>{chip(tstate, tlab)}<span class="muted">{esc(kind)} · {esc(exp)}</span></div>'
                 + (f'<details><summary>{len(t.get("scopes", []))} הרשאות</summary><p class="scopes">{scopes}</p></details>' if scopes else "")
                 + "</li>")
    notes = "".join(f"<li>{esc(n)}</li>" for n in s.get("notes", []))
    return (f'{big}<div class="two">{dl(left)}{dl(right)}</div>'
            f'<h3 class="sub">הטוקנים של Meta</h3><ul class="toks">{toks}</ul>'
            f'<ul class="notes">{notes}</ul>'
            f'<p class="note">נבדק {when(m.get("checked_at"), True)} · {faces(s.get("agents"))} '
            f'<a href="{esc(s.get("console"))}" target="_blank" rel="noopener">לפתוח את Ads Manager</a></p>')


def account_label(st):
    return ACCOUNT_STATUS.get(st, f"מצב {st}" if st is not None else "לא ידוע")


# ---------- שאר השירותים ----------

def price_text(s):
    p = s.get("price_usd_month")
    if s["billing"] == "usage":
        return "לפי שימוש"
    if p is None:
        return "מחיר לא ידוע"
    return "חינם" if p == 0 else f'{usd(p)} לחודש'


def services_html(d):
    out = ""
    for s in d["services"]:
        if s["id"] == "meta":
            continue
        state, rows, bar, why = svc_state(s, d)
        dl = "".join(f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k, v in rows)
        notes = "".join(f"<li>{esc(n)}</li>" for n in s.get("notes", []))
        link = (f'<a href="{esc(s["console"])}" target="_blank" rel="noopener">לחשבון</a>') if s.get("console") else ""
        out += (f'<article class="panel svc s-{state}" aria-labelledby="sv-{s["id"]}">'
                f'<header><h3 id="sv-{s["id"]}">{esc(s["name"])}</h3>{chip(state)}'
                f'<span class="price num">{esc(price_text(s))}</span></header>'
                f'<p class="what">{esc(s["what"])}</p>'
                f'<p class="plan">{esc(s["plan"])}{(" · " + esc(s["price_note"])) if s.get("price_note") else ""}</p>'
                + (f'<p class="why">{esc(why)}</p>' if why else "") + bar
                + (f"<dl>{dl}</dl>" if dl else "")
                + (f'<ul class="notes">{notes}</ul>' if notes else "")
                + f'<footer>{faces(s.get("agents"))}{link}</footer></article>')
    return out


def fixed_html(d):
    rows, total, unknown = "", 0.0, []
    for s in d["services"]:
        if s["billing"] in ("usage", "free"):
            continue
        p = s.get("price_usd_month")
        if p is None:
            unknown.append(s.get("short") or s["name"])
            rows += f'<li><span>{esc(s["name"])} <small class="muted">{esc(s["plan"])}</small></span><span class="muted">לא ידוע</span></li>'
            continue
        if s["id"] == "digitalocean":
            apps = (d["live"].get("digitalocean") or {}).get("apps") or []
            mine = [a for a in apps if a["machine"] and a["usd_month"] is not None]
            p = sum(a["usd_month"] for a in mine) if mine else p
        total += p
        rows += f'<li><span>{esc(s["name"])} <small class="muted">{esc(s["plan"])}</small></span><span class="num">{usd(p)}</span></li>'
    rows += f'<li class="sum"><span>סה"כ ידוע</span><span class="num">{usd(total)} לחודש</span></li>'
    others = [a for a in ((d["live"].get("digitalocean") or {}).get("apps") or []) if not a["machine"]]
    extra = ""
    if others:
        extra = ('<p class="note">באותו חשבון DigitalOcean, לא של המכונה: ' +
                 ", ".join(f'{esc(a["name"])} ({usd(a["usd_month"]) if a["usd_month"] is not None else "?"})' for a in others) + ".</p>")
    return total, unknown, f'<ul class="fixed">{rows}</ul>{extra}'


def keys_html(d):
    rows = ""
    meta_tok = (d["live"].get("meta") or {}).get("tokens") or {}
    sb, gh, do = (d["live"].get(k) or {} for k in ("supabase", "github", "digitalocean"))
    for k in d["keys"]:
        live = k.get("live")
        if live in ("meta_ads", "meta_organic"):
            t = meta_tok.get("META_ADS_ACCESS_TOKEN" if live == "meta_ads" else "META_ORGANIC_ACCESS_TOKEN", {})
            st = ("ok", "תקף, לא פג") if t.get("valid") and not t.get("expires") else (("ok", f'תקף עד {when(t["expires"])}') if t.get("valid") else ("problem", "לא תקף"))
        elif live == "do":
            st = ("ok", "עובד") if do.get("token_ok") else ("unknown", None)
        elif live == "supabase":
            st = ("ok", "עובד") if sb.get("ok") else (("problem", "לא עונה") if sb else ("unknown", None))
        elif live == "github":
            st = ("ok", "מחובר") if gh.get("auth_ok") else ("unknown", None)
        elif live == "runway":
            st = ("ok", "מחובר") if d["live"].get("runway") else ("unknown", None)
        elif k.get("present") is True:
            st = ("ok", "קיים")
        elif k.get("present") is False:
            st = ("unknown", "ריק - לא נדרש") if k.get("optional") else ("problem", "חסר")
        else:
            st = ("unknown", None)
        name = esc(k["name"])
        rows += (f'<tr><th scope="row"><code dir="ltr">{name}</code><small>{esc(k["what"])}</small></th>'
                 f'<td>{chip(*st)}</td><td class="muted">{esc(k["where"])}</td></tr>')
    return (f'<table class="health keys"><thead><tr><th>מפתח</th><th>מצב</th><th>איפה יושב</th></tr></thead><tbody>{rows}</tbody></table>'
            f'<p class="note">הערכים עצמם לא מופיעים בשום מקום בדף. "קיים" = יש ערך ב-.env; "עובד" = נבדק מול השירות.</p>')


def attention(d):
    out = []
    for s in d["services"]:
        if s["id"] == "meta":
            continue
        state, _, _, why = svc_state(s, d)
        if state in ("problem", "warning") and why:
            out.append((state, f'{s["name"]}: {why}'))
    m = d["live"].get("meta") or {}
    for k, t in (m.get("tokens") or {}).items():
        if t.get("present") and not t.get("valid"):
            out.append(("problem", f"טוקן Meta {k} לא תקף - המודעות והתזמון לא יעבדו"))
        if t.get("expires"):
            left = (subscriptions.control.parse_time(t["expires"]) - d["updated"]).days
            if left < 30:
                out.append(("warning", f"טוקן Meta {k} פג בעוד {left} ימים"))
    st = (m.get("account") or {}).get("status")
    if st not in (None, 1):
        out.append(("problem", f"חשבון המודעות: {account_label(st)}"))
    for k in d["keys"]:
        if k.get("present") is False and not k.get("optional"):
            out.append(("problem", f"חסר ב-.env: {k['name']}"))
    if d["live_age"] is None or d["live_age"] > d["stale_hours"]:
        out.append(("warning", "הנתונים החיים לא עדכניים - להריץ subscriptions.py refresh"))
    return sorted(out, key=lambda x: x[0] != "problem")


CSS = control_page.CSS + """
.mstats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-block:4px 18px}
.mstats div{padding:12px 14px;border-radius:14px;background:rgba(255,255,255,.04);border:1px solid var(--line)}
.mstats span{display:block;font-size:13px;color:var(--muted)}.mstats b{display:block;font-size:24px;font-weight:900;line-height:1.25}
.two{display:grid;grid-template-columns:1fr 1fr;gap:28px}
dl{display:grid;grid-template-columns:max-content 1fr;gap:6px 14px;font-size:14.5px;margin-block:8px}
dt{color:var(--muted)}dd{color:var(--ink);min-inline-size:0;overflow-wrap:anywhere}
.toks{list-style:none;display:grid;gap:4px}.toks li{padding:10px 0;border-block-end:1px solid var(--line)}.toks li:last-child{border:0}
.trow{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center}.trow code{font-weight:700}
code{font-family:ui-monospace,Menlo,monospace;font-size:13px;background:rgba(255,255,255,.08);color:var(--soft);padding:1px 6px;border-radius:5px}
.scopes{display:flex;flex-wrap:wrap;gap:6px;margin-block-start:6px}details summary{cursor:pointer;color:var(--brand);font-size:14px;font-weight:700}
.notes{font-size:14px;color:var(--soft);padding-inline-start:18px;margin-block:8px}
.meta h2{font-size:21px}.what{color:var(--soft);margin-block:2px 10px}
.svcs{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
.svc{display:flex;flex-direction:column;gap:2px}
.svc header{display:flex;flex-wrap:wrap;align-items:center;gap:8px 10px}.svc h3{font-size:18px;font-weight:800}
.svc .price{margin-inline-start:auto;font-weight:800}.svc .what{margin-block:6px 0;font-size:15px}
.svc .plan{font-size:14px;color:var(--muted)}.svc .why{font-size:14px;color:var(--a700);font-weight:700;margin-block-start:6px}
.svc.s-problem{border-color:rgba(255,159,28,.6);box-shadow:inset 0 1px 0 rgba(255,255,255,.08),0 0 24px rgba(255,159,28,.18),0 14px 40px rgba(0,0,0,.35)}
.svc footer{display:flex;align-items:center;gap:12px;font-size:14px;margin-block-start:auto;padding-block-start:10px}
.faces{display:inline-flex;gap:2px;vertical-align:middle}
.lead{font-size:16px;color:var(--soft);max-inline-size:70ch;margin-block-end:14px}
.fixed .sum{font-weight:800;border-block-end:0}
.attn{list-style:none;display:grid;gap:8px;margin-block-end:16px}.attn li{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.keys thead th{font-size:13px;color:var(--muted);font-weight:500}
.duo{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:16px;align-items:start;margin-block-start:16px}
.block{margin-block-start:16px}.block>h2{margin-block-end:12px}
.duo>*{min-inline-size:0}.keys code{white-space:normal;overflow-wrap:anywhere}.keys th{min-inline-size:0}
@media (max-width:1100px){.svcs{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:900px){dl{grid-template-columns:minmax(0,1fr) minmax(0,1.4fr)}.mstats{grid-template-columns:1fr 1fr}.two,.svcs,.duo{grid-template-columns:1fr}.keys td.muted{display:block}}"""


def logo_src(client_dir):
    return control_page.logo_src(client_dir)


def render(d, logo=""):
    now = d["updated"]
    total, unknown, fixed = fixed_html(d)
    m = d["live"].get("meta") or {}
    spend = (m.get("spend") or {}).get("this_month", {}).get("spend")
    month = HEB_M[now.month - 1]
    prev_spend = (m.get("spend") or {}).get("last_month", {}).get("spend")
    sub = []
    if unknown:
        sub.append(f'העלות הקבועה לא כוללת את {" ו".join(unknown)} - המחיר לא רשום אצלנו.')
    if prev_spend is not None:
        sub.append(f'פרסום ב-Meta ב{HEB_M[(now.month - 2) % 12]}: <span class="num">{ils(prev_spend)}</span>.')
    att = attention(d)
    if att:
        alert = '<ul class="attn">' + "".join(f"<li>{chip(s)}<span>{esc(t)}</span></li>" for s, t in att) + "</ul>"
    else:
        alert = f'<div class="alert calm">{chip("ok", "הכל תקין")}<span>כל הטוקנים תקפים ואין מנוי שמתקרב לסוף.</span></div>'
    age = d["live_age"]
    fresh = "עוד לא נשלפו נתונים חיים" if age is None else f'הנתונים החיים נשלפו {when(d["live"].get("refreshed_at"), True)}'
    agents = sorted({a for s in d["services"] for a in s.get("agents", [])})
    probs = sum(1 for s, _ in att if s == "problem")
    kpis = (f'<div class="kpis">'
            f'<div class="panel kpi"><span class="l">עלות קבועה לחודש</span><span class="v num">{usd(total)}</span>'
            f'<span class="note" style="margin:0">{"בלי " + str(len(unknown)) + " שמחירם לא ידוע" if unknown else "כל המחירים ידועים"}</span></div>'
            f'<div class="panel kpi"><span class="l">שירותים מחוברים</span><span class="v num">{len(d["services"])}</span>'
            f'<span class="note" style="margin:0">כולל Meta</span></div>'
            f'<div class="panel kpi{" hot" if att else ""}"><span class="l">דורשים תשומת לב</span><span class="v num">{len(att)}</span>'
            f'<span class="note" style="margin:0">{(str(probs) + " מהם תקלה") if probs else ("הכל תקין" if not att else "בלי תקלות")}</span></div>'
            f'<div class="panel kpi hot"><span class="l">פרסום ב-Meta ב{month}</span>'
            f'<span class="v num">{ils(spend) if spend is not None else "-"}</span><span class="note" style="margin:0">עד עכשיו</span></div></div>')
    meta_state = "ok" if (m.get("account") or {}).get("status") == 1 else ("unknown" if not m else "problem")
    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow">
<title>המנויים - מדפסה</title>
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700;800;900&display=swap" rel="stylesheet">
<style>{hub_theme.BASE_CSS}{CSS}</style>
</head>
<body>
{team_art.sprite(agents)}
<a class="skip-link" href="#main">דלג לתוכן הראשי</a>
{hub_theme.bg_html("image")}
{hub_theme.nav_html("subscriptions", now, logo)}
<header class="wrap head"><h1>המנויים</h1><span class="muted" style="font-size:14px">{esc(fresh)}</span></header>
<main id="main" class="wrap">
{kpis}
{f'<p class="lead">{" ".join(sub)}</p>' if sub else ""}{alert}
<section class="panel meta" aria-labelledby="h-meta"><h2 id="h-meta">Meta {chip(meta_state)}</h2>
<p class="what">פרסום ממומן בפייסבוק ובאינסטגרם, ותזמון פוסטים אורגניים. משלמים רק על מודעות שרצות.</p>{meta_html(d)}</section>
<section class="block" aria-labelledby="h-all"><h2 id="h-all">שאר השירותים</h2><div class="svcs">{services_html(d)}</div></section>
<div class="duo">
<section class="panel" aria-labelledby="h-keys"><h2 id="h-keys">טוקנים ומפתחות</h2>{keys_html(d)}</section>
<section class="panel" aria-labelledby="h-fix"><h2 id="h-fix">עלות קבועה לחודש</h2>{fixed}</section>
</div>
<p class="note">לא נבדק מכאן: היתרה בחשבון OpenAI (חוק 8), היתרה בחשבון ElevenLabs (אין כלי לזה במחבר - הצריכה מהיומן של השער), החשבונית של DigitalOcean (הטוקן בלי הרשאת חיוב), ומחיר המנוי של Claude והדומיין ב-Box.</p>
</main>
<footer class="wrap">דף פנימי - לא לפרסום. נבנה ע"י build_hub.py מתוך config/subscriptions.json ותמונת המצב של subscriptions.py (Meta, DigitalOcean, GitHub, Supabase, Runway, Claude).</footer>
</body>
</html>
"""


def build(client_dir, hub_dir):
    d = subscriptions.collect(client_dir)
    out = hub_dir / "subscriptions.html"
    out.write_text(render(d, logo_src(client_dir)), encoding="utf-8")
    return out, d
