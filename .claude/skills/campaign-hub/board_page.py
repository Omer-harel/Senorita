# לוח התוכן - clients/<לקוח>/hub/board.html (מ-24/11/2026). לוח ויזואלי לערוץ אורגני: הפיד של התוכנית עם מצב לכל
# פוסט (מתוזמן / מוכן / בהפקה / מחכה / עוד לא התחלנו), הסטוריז, ומה שכבר בפיד. עמודת "רשת" (אינסטגרם/טיקטוק)
# בתוכנית ובקטלוג מאחדת את שתי הרשתות בלוח אחד (מ-28/11/2026). נבנה רק ללקוח שיש לו "board" ב-client.json
# (היום: תדר 118, הערוץ האישי של מתן). בלי לידים, עלויות ודוחות. סקיצה: clients/Madpesa/hub/sketches/teder118-a.html.
#
# המקורות (קריאה בלבד):
#   clients/<לקוח>/organic/plan-YYYY-MM.md - "## לוח החודש" (או "לוח התקופה"), "## סטוריז", "## פתוח", "## בדיקה מקצועית"
#   clients/<לקוח>/catalog.md              - "## מה כבר פורסם"
#   board.production ב-client.json          - תיקיית ההפקה (מחוץ לריפו); הנתיבים בגרשיים ההפוכים יחסיים אליה
# המצב של כל פוסט נקבע מעמודת "תמונה" בתוכנית:
#   "✅ פורסם" = פורסם · "✅ מתוזמן" = בתור ב-Metricool · "✅" = מוכן (התמונה מהנתיב; mp4 = השער -cover.png) · "בהפקה" · "⏳" = מחכה (לנתונים או להחלטה
#   של מתן) · אחר = עוד לא התחלנו. ההערה של "מחכה"/"בהפקה" = הטקסט שאחרי האימוג'י, עד " · ".

import datetime as dt
import glob
import html
import re
from pathlib import Path

import build_hub as bh
import control_page
import hub_theme

esc = lambda s: html.escape(str(s or ""), quote=True)
PROD = Path.home()   # נקבע ב-build() מ-client.json
FMT = {"c": ("קרוסלה", "car"), "r": ("Reel", "reel"), "p": ("פוסטר", "poster")}
ST = {"published": "פורסם", "sched": "מתוזמן", "ready": "מוכן לפרסום", "prod": "בהפקה", "wait": "מחכה",
      "todo": "עוד לא התחלנו"}
SICON = {"published": "check", "sched": "check", "ready": "check", "prod": "gear", "wait": "clock", "todo": "dot"}
# עמודת "רשת" (מ-28/11/2026): אינסטגרם / טיקטוק / שתיהן. בלי העמודה = אינסטגרם (התוכניות הישנות)
NET = {"ig": ("אינסטגרם", "IG"), "tt": ("טיקטוק", "TikTok")}


def _nets(cell):
    c = bh.md_clean(cell or "").lower()
    out = [k for k, words in (("ig", ("אינסטגרם", "instagram", "ig")), ("tt", ("טיקטוק", "tiktok"))) if any(w in c for w in words)]
    return out or ["ig"]

ICONS = """<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false">
<symbol id="ic-reel" viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="4"/><path d="M3 8h18M8 3l3 5M14 3l3 5"/><path d="M10 12v5l4-2.5z" fill="currentColor"/></symbol>
<symbol id="ic-car" viewBox="0 0 24 24"><rect x="7" y="4" width="13" height="16" rx="2"/><path d="M4 7v10"/></symbol>
<symbol id="ic-poster" viewBox="0 0 24 24"><rect x="5" y="3" width="14" height="18" rx="1.5"/><path d="M8 15l3-3 2 2 3-3"/></symbol>
<symbol id="ic-gear" viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1 7 17M17 7l2.1-2.1"/></symbol>
<symbol id="ic-clock" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></symbol>
<symbol id="ic-dot" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/></symbol>
</svg>"""

CSS = """
.wrap{max-inline-size:1240px;margin-inline:auto;padding-inline:24px}
main{padding-block:22px 60px}
.prof{display:flex;flex-wrap:wrap;align-items:center;gap:18px 28px}
.prof img.av{inline-size:84px;block-size:84px;border-radius:50%;border:2px solid var(--brand);box-shadow:0 0 22px rgba(46,196,201,.35)}
.prof h1{font-size:28px;font-weight:900;line-height:1.1;letter-spacing:-.4px}
.prof .h{font-size:15px;color:var(--soft);margin-block-start:4px}
.prof .h b{color:var(--ink);font-weight:700}
.kpis{display:flex;flex-wrap:wrap;gap:10px;margin-inline-start:auto}
.kpi{min-inline-size:104px;padding:10px 14px;border-radius:14px;background:rgba(255,255,255,.04);border:1px solid var(--line);text-align:center}
.kpi b{display:block;font-size:28px;font-weight:900;line-height:1.1;font-variant-numeric:tabular-nums}
.kpi span{font-size:13.5px;color:var(--soft)}
.kpi.ok b{color:var(--brand)}.kpi.warn b{color:var(--accent)}.kpi.dim b{color:var(--muted)}
.tile.prod{background:rgba(46,196,201,.05);border:2px dashed rgba(46,196,201,.7)}
.tile.prod .src{color:var(--b700)}
.tile.wait{background:rgba(255,159,28,.05);border:2px dashed rgba(255,159,28,.75)}
.tile.wait .src{color:var(--accent)}
.tile.todo{background:rgba(255,255,255,.03);border:1px solid var(--line)}
.tile.todo .src{color:var(--muted)}
.tile.todo .what{color:var(--soft)}
.tile .fmt{display:inline-flex;align-items:center;gap:5px;font-size:13.5px;color:var(--soft);margin-block-start:4px}
.tile .fmt svg{inline-size:16px;block-size:16px}
.tile.img .fmt{color:#fff}
.tile .nt{display:block;font-size:13.5px;color:var(--soft);margin-block-start:4px;line-height:1.3}
.tile.wait .nt{color:var(--a700)}
.tile.img img{object-position:50% 12%}
.tile.next{box-shadow:0 0 0 3px var(--accent),0 0 26px rgba(255,159,28,.35)}
.tile .flag{position:absolute;inset-block-end:10px;inset-inline-end:10px;z-index:2;padding:3px 9px;border-radius:999px;background:var(--accent);color:var(--on-accent);font-size:12.5px;font-weight:900}
.tile .play{position:absolute;inset-block-start:10px;inset-inline-start:10px;z-index:2;inline-size:22px;block-size:22px;color:#fff;filter:drop-shadow(0 1px 3px rgba(0,0,0,.6))}
.tile.pub{opacity:.72}
.nets{display:inline-flex;gap:4px;vertical-align:middle}
.n-ig,.n-tt{display:inline-block;padding:1px 6px;border-radius:6px;font-size:11.5px;font-weight:800;line-height:1.5;direction:ltr}
.n-ig{background:#e1306c;color:#fff}.n-tt{background:#fff;color:#000;box-shadow:inset 2px 0 0 #25f4ee,inset -2px 0 0 #fe2c55}
.tile .play{display:none}   /* "Reel" כבר כתוב באריח, והאייקון כיסה את התאריך */
.grid .nets{position:absolute;inset-block-start:7px;inset-inline-end:7px;z-index:2}
.side h3{font-size:17px;font-weight:900;margin-block-end:8px}
.side h3 span{font-size:14px;font-weight:400;color:var(--soft)}
.side section+section{margin-block-start:18px;padding-block-start:16px;border-block-start:1px solid var(--line)}
.stories{list-style:none;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px}
.stories li{aspect-ratio:9/16;border-radius:10px;border:1px dashed rgba(255,255,255,.22);background:rgba(255,255,255,.03);padding:7px;display:flex;flex-direction:column;justify-content:space-between}
.stories li.done{border:1px solid var(--brand);background:rgba(46,196,201,.08)}
.stories .d{font-size:12.5px;font-weight:700;color:var(--soft);font-variant-numeric:tabular-nums}
.stories .q{font-size:12.5px;line-height:1.25;color:var(--ink)}
.todo-l{list-style:none}
.todo-l li{display:flex;gap:9px;align-items:flex-start;padding-block:6px;font-size:15px;color:var(--soft)}
.todo-l li b{color:var(--ink)}
.todo-l li svg{margin-block-start:3px;color:var(--accent)}
.todo-l.chk li svg{color:var(--brand)}
.side .key{list-style:none;display:flex;flex-wrap:wrap;gap:6px 14px;font-size:14px;color:var(--soft)}
.side .key li{display:flex;align-items:center;gap:6px}
.side .key i{inline-size:14px;block-size:14px;border-radius:4px;display:inline-block}
.side details{margin:0;border:0;padding:0}
.side details summary{font-size:17px;font-weight:900;cursor:pointer}
.side details ul{list-style:none;margin-block-start:8px}
.side details li{padding-block:5px;font-size:15px;color:var(--soft)}
.side details li b{color:var(--ink)}
.grid{list-style:none;display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:8px;margin-block-start:12px}
.grid li{position:relative;aspect-ratio:4/5;border-radius:10px;overflow:hidden;background:#000}
.grid img{inline-size:100%;block-size:100%;object-fit:cover;object-position:50% 12%}
.grid span{position:absolute;inset-inline:0;inset-block-end:0;padding:14px 8px 6px;font-size:13px;font-weight:700;background:linear-gradient(transparent,rgba(11,20,24,.9))}
.grid svg{position:absolute;inset-block-start:7px;inset-inline-start:7px;inline-size:18px;block-size:18px;color:#fff;filter:drop-shadow(0 1px 3px rgba(0,0,0,.6))}
.pubh{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 12px}
.pubh h2{font-size:22px;font-weight:900}
.pubh p{font-size:15px;color:var(--soft)}
@media(max-width:900px){.wrap{padding-inline:16px}.prof h1{font-size:23px}.prof img.av{inline-size:64px;block-size:64px}
.kpis{margin-inline-start:0;inline-size:100%}.kpi{flex:1;min-inline-size:0;padding:8px 4px}.kpi b{font-size:22px}.kpi span{font-size:12px}
.grid{grid-template-columns:repeat(3,minmax(0,1fr))}.stories{gap:5px}.stories li{padding:5px}
.stories .q,.stories .d{font-size:11px}.tile .nt,.tile .fmt{font-size:12px}.tile .flag{font-size:11px}}
"""


def _resolve(cell):
    """הנתיב הראשון בגרשיים ההפוכים -> קובץ תמונה. glob = השקף הראשון; mp4 = השער (-cover.png)."""
    for raw in re.findall(r"`([^`]+)`", cell or ""):
        p = raw.strip().replace("~", str(Path.home()), 1)
        if not p.startswith("/"):
            p = str(PROD / p)
        if p.endswith(".mp4"):
            p = p[:-4] + "-cover.png"
        if any(ch in p for ch in "*?["):
            hits = sorted(glob.glob(p))
            p = next((h for h in hits if h.endswith("-1.png")), hits[0] if hits else "")
        if p and Path(p).is_file() and p.lower().endswith((".png", ".jpg", ".jpeg")):
            return Path(p)
    return None


def _state(cell):
    c = bh.md_clean(cell)
    if "✅" in c:
        return "published" if "פורסם" in c else "sched" if "מתוזמן" in c else "ready"
    if "בהפקה" in c:
        return "prod"
    if "⏳" in c:
        return "wait"
    return "todo"


def _note(cell):
    c = re.sub(r"`[^`]*`", "", cell or "")
    c = bh.md_clean(c)
    c = re.sub(r"^[^\wא-ת\"]+", "", c)              # האימוג'י בהתחלה
    c = re.sub(r"^(בהפקה|מחכה)\s*[:：]?\s*", "", c)
    return c.split(" · ")[0].strip(" :·")


def _fmt(row):
    f = bh.pick(row, "פורמט")
    if "Reel" in f or "ריל" in f:
        return "r"
    if "פוסטר" in bh.pick(row, "נושא") or "פוסטר" in bh.pick(row, "שם קצר"):
        return "p"
    return "c"


def _date(dm, year, plan_month):
    m = re.match(r"(\d{1,2})/(\d{1,2})", dm or "")
    if not m:
        return None
    d, mo = int(m.group(1)), int(m.group(2))
    y = year - 1 if mo - plan_month > 6 else year + 1 if plan_month - mo > 6 else year
    try:
        return dt.date(y, mo, d)
    except ValueError:
        return None


def collect(chan):
    today = dt.date.today()
    tiles, stories, open_items, checks, approved = [], [], [], [], ""
    for path in sorted((chan / "organic").glob("plan-*.md")):
        m = re.search(r"plan-(\d{4})-(\d{2})", path.name)
        if not m:
            continue
        year, month = int(m.group(1)), int(m.group(2))
        text = path.read_text(encoding="utf-8")
        rows = bh.md_table(bh.md_section(text, "לוח התקופה") or bh.md_section(text, "לוח החודש"))
        plan_tiles = []
        for r in rows:
            when = bh.md_clean(bh.pick(r, "יום ושעה"))
            wm = re.match(r"(\S+)\s+(\d{1,2}/\d{1,2})(?:,\s*(\d{1,2}:\d{2}))?", when)
            if not wm:
                continue
            cell = bh.pick(r, "תמונה")
            st = _state(cell)
            short = bh.md_clean(bh.pick(r, "שם קצר")) or bh.md_clean(bh.pick(r, "נושא")).split(":")[0][:24]
            note = _note(cell) if st in ("wait", "prod") else ""
            plan_tiles.append({"day": wm.group(1), "dm": wm.group(2), "date": _date(wm.group(2), year, month),
                               "time": wm.group(3) or "20:00", "nets": _nets(bh.pick(r, "רשת")),
                               "short": short, "topic": bh.md_clean(bh.pick(r, "נושא")), "fmt": _fmt(r), "st": st,
                               "img": _resolve(cell) if st in ("ready", "sched", "published") else None, "note": note})
        if not plan_tiles or max((t["date"] for t in plan_tiles if t["date"]), default=today) < today:
            continue   # תוכנית שכל התאריכים שלה עברו
        tiles += plan_tiles
        if not approved:
            am = re.search(r"✅\s*אושר[^\d]*(\d{1,2}/\d{1,2})", text[:400])
            approved = am.group(1) if am else ""
        for r in bh.md_table(bh.md_section(text, "סטוריז")):
            day = bh.md_clean(bh.pick(r, "יום"))
            q = bh.md_clean(bh.pick(r, "חידון"))
            qm = re.search(r"[\"״“]([^\"״”]+)[\"״”]", q)
            label = qm.group(1) if qm else re.sub(r"\s*\(.*?\)", "", q)
            label = label if len(label) <= 32 else label[:30].rsplit(" ", 1)[0] + "…"
            stories.append({"day": day, "q": label, "done": "✅" in q})
        for line in (bh.md_section(text, "פתוח") or "").splitlines():
            if line.strip().startswith("- "):
                open_items.append(line.strip()[2:])
        for r in bh.md_table(bh.md_section(text, "בדיקה מקצועית")):
            checks.append((bh.md_clean(bh.pick(r, "שבוע")), bh.pick(r, "מה מתן בודק")))
    tiles.sort(key=lambda t: (t["date"] or today, t["time"]))

    published = []
    cat = chan / "catalog.md"
    if cat.exists():
        for r in bh.md_table(bh.md_section(cat.read_text(encoding="utf-8"), "מה כבר פורסם")):
            files = bh.pick(r, "קבצים")
            topic = bh.md_clean(bh.pick(r, "נושא"))
            label = re.split(r"\s+-\s+|\s*\(", topic)[0].strip()
            published.append({"label": label, "reel": ".mp4" in files or "Reel" in bh.pick(r, "פורמט"),
                               "img": _resolve(files), "nets": _nets(bh.pick(r, "רשת"))})
    published.reverse()   # מהחדש לישן

    nxt = next((t for t in tiles if t["st"] in ("sched", "ready") and t["date"] and t["date"] >= today), None)
    return {"tiles": tiles, "stories": stories, "open": open_items, "checks": checks, "approved": approved,
            "published": published, "next": nxt, "today": today}


def nets_html(nets):
    return ('<span class="nets">' + "".join(f'<b class="n-{k}" title="{NET[k][0]}">{NET[k][1]}</b>' for k in nets)
            + "</span>")


def tile_html(t, hub_dir, is_next, idx):
    name, ic = FMT[t["fmt"]]
    when = f'<span class="when">{esc(t["day"])} {esc(t["dm"])} · {esc(t["time"])} {nets_html(t["nets"])}</span>'
    fmt = f'<span class="fmt"><svg class="i" aria-hidden="true"><use href="#ic-{ic}"/></svg>{name}</span>'
    play = '<svg class="play" aria-hidden="true"><use href="#ic-play"/></svg>' if t["fmt"] == "r" else ""
    sr = f'<span class="sr">. {esc(t["topic"])}</span>' if t["topic"] and t["topic"] != t["short"] else ""
    what = f'<p class="what">{esc(t["short"])}{sr}</p>'
    if t["img"]:
        src = bh.make_thumb(t["img"], hub_dir, f"board-plan-{idx:02d}", 480)
        flag = '<span class="flag">הבא בתור</span>' if is_next else ""
        cls = " next" if is_next else " pub" if t["st"] == "published" else ""
        return (f'<li class="tile img{cls}"><img src="{esc(src)}" alt="" loading="lazy">{play}{flag}'
                f'<div class="over">{when}<div>{what}{fmt}<br><span class="st">{ST[t["st"]]}</span></div></div></li>')
    src = (f'<span class="src"><svg class="i" aria-hidden="true"><use href="#ic-{SICON[t["st"]]}"/></svg>'
           f'{ST[t["st"]]}</span>')
    nt = f'<span class="nt">{esc(t["note"])}</span>' if t["note"] else ""
    return f'<li class="tile {t["st"]}">{when}<div>{src}{what}{fmt}{nt}</div></li>'


def render(d, hub_dir, logo, updated):
    tiles = d["tiles"]
    counts = {k: sum(1 for t in tiles if t["st"] == k) for k in ST}
    n_pub = len(d["published"])   # הקטלוג הוא המקור; שורה "✅ פורסם" בתוכנית כבר רשומה בו
    last = max((t["date"] for t in tiles if t["date"]), default=None)
    title = f"התוכנית עד {bh.dm_txt(last)}" if last else "התוכנית"
    approved = f" · <b>התוכנית אושרה {esc(d['approved'])}</b>" if d["approved"] else ""
    avatar = bh.make_thumb(PROD / "out" / "logo.png", hub_dir, "board-avatar", 160) if (PROD / "out" / "logo.png").exists() else ""

    feed = "".join(tile_html(t, hub_dir, t is d["next"], i) for i, t in enumerate(tiles))
    n_ig = sum(1 for t in tiles if "ig" in t["nets"])
    n_tt = sum(1 for t in tiles if "tt" in t["nets"])
    split = f" · {n_ig} באינסטגרם, {n_tt} בטיקטוק" if n_tt else ""
    feed = (f'<div class="week"><h3>{esc(title)} <span>{len(tiles)} פוסטים{split}, לפי הסדר שבו יעלו'
            f'</span></h3><ol class="tiles">{feed}</ol></div>') if tiles else \
        '<p class="note">אין תוכנית פעילה בתיקיית organic/ של הלקוח. מבקשים ממאיה תוכנית חודשית.</p>'

    waits = [t for t in tiles if t["st"] == "wait"]
    wait_html = "".join(f'<li><svg class="i" aria-hidden="true"><use href="#ic-clock"/></svg><span><b>{esc(t["dm"])} {esc(t["short"])}:</b> '
                        f'{esc(t["note"])}</span></li>' for t in waits)
    wait_html = f'<section><h3>מחכה לנתונים או לך</h3><ul class="todo-l">{wait_html}</ul></section>' if waits else ""
    st_html = ""
    if d["stories"]:
        done = sum(1 for s in d["stories"] if s["done"])
        lis = "".join(f'<li class="{"done" if s["done"] else ""}"><span class="d">{esc(s["day"])}</span>'
                      f'<span class="q">{esc(s["q"])}</span></li>' for s in d["stories"])
        st_html = (f'<section><h3>סטוריז חידון <span>{len(d["stories"])} · ב-12:00 · '
                   f'{"עוד לא הוכנו" if not done else f"{done} מוכנים"}</span></h3><ol class="stories">{lis}</ol></section>')
    open_html = ""
    if d["open"]:
        open_html = ('<section><details><summary>פתוח בתוכנית</summary><ul>'
                     + "".join(f"<li>{bh.md_inline(x)}</li>" for x in d["open"]) + "</ul></details></section>")
    chk_html = ""
    if d["checks"]:
        chk_html = ('<section><details><summary>הבדיקה המקצועית שלך</summary><ul>'
                    + "".join(f"<li><b>שבוע {esc(w)}:</b> {bh.md_inline(x)}</li>" for w, x in d["checks"]) + "</ul></details></section>")
    key = ('<section><h3>מקרא</h3><ul class="key">'
           '<li><i style="background:var(--brand)"></i>מוכן או מתוזמן (רואים את התמונה)</li>'
           '<li><b class="n-ig">IG</b> אינסטגרם</li><li><b class="n-tt">TikTok</b> טיקטוק</li>'
           '<li><i style="border:2px dashed var(--brand)"></i>בהפקה</li>'
           '<li><i style="border:2px dashed var(--accent)"></i>מחכה לנתונים או להחלטה שלך</li>'
           '<li><i style="border:1px solid rgba(255,255,255,.25)"></i>עוד לא התחלנו</li></ul></section>')

    grid = ""
    for i, p in enumerate(d["published"]):
        src = bh.make_thumb(p["img"], hub_dir, f"board-pub-{i:02d}", 300) if p["img"] else ""
        img = f'<img src="{esc(src)}" alt="" loading="lazy">' if src else ""
        ic = '<svg aria-hidden="true"><use href="#ic-play"/></svg>' if p["reel"] else ""
        grid += f'<li>{img}{ic}{nets_html(p["nets"])}<span>{esc(p["label"])}</span></li>'
    pub_ig = sum(1 for p in d["published"] if "ig" in p["nets"])
    pub_tt = sum(1 for p in d["published"] if "tt" in p["nets"])
    pub_split = f" · {pub_ig} באינסטגרם, {pub_tt} בטיקטוק" if pub_tt else ""
    pub_html = (f'<div class="wrap" style="margin-block-start:16px"><div class="panel"><div class="pubh"><h2>כבר בפיד</h2>'
                f'<p>{len(d["published"])} פוסטים{pub_split} · מהחדש לישן</p></div><ul class="grid">{grid}</ul></div></div>') if grid else ""

    av = f'<img class="av" src="{esc(avatar)}" alt="">' if avatar else ""
    body = f"""<main id="main">
<div class="wrap"><div class="panel prof">{av}
 <div><h1>{esc(d["name"])} · {esc(title)}</h1>
 <p class="h"><b dir="ltr">@{esc(d["handle"])}</b> · אינסטגרם וטיקטוק · אורגני, מתוזמן ב-Metricool{approved}</p></div>
 <div class="kpis">
  <div class="kpi ok"><b>{n_pub}</b><span>כבר בפיד</span></div>
  <div class="kpi ok"><b>{counts['sched']}</b><span>מתוזמנים</span></div>
  <div class="kpi ok"><b>{counts['ready']}</b><span>מוכנים לפרסום</span></div>
  <div class="kpi"><b>{counts['prod']}</b><span>בהפקה</span></div>
  <div class="kpi warn"><b>{counts['wait']}</b><span>מחכים</span></div>
  <div class="kpi dim"><b>{counts['todo']}</b><span>עוד לא התחלנו</span></div>
 </div></div></div>
<section class="plan"><div class="wrap body">
 <div class="panel feed">{feed}</div>
 <aside class="panel side" aria-label="פרטי התוכנית">{key}{wait_html}{st_html}{open_html}{chk_html}</aside>
</div></section>
{pub_html}
</main>"""
    css = hub_theme.BASE_CSS + bh.PLAN_CSS + CSS
    return f"""<!DOCTYPE html><html lang="he" dir="rtl"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>לוח התוכן - מדפסה</title>
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700;900&display=swap" rel="stylesheet">
<style>{css}</style></head><body><a class="skip-link" href="#main">דילוג לתוכן</a>
{bh.ICONS}{ICONS}{hub_theme.bg_html("image")}{hub_theme.nav_html("board", updated, logo)}{body}</body></html>"""


def build(client, hub_dir):
    """board.html ללקוח עם "board" ב-client.json; אחרת None."""
    global PROD
    cfg = client.data.get("board")
    if not cfg:
        return None, None
    PROD = Path(str(cfg.get("production") or "")).expanduser()
    d = collect(client.dir)
    d["name"], d["handle"] = client.name, client.handle
    out = hub_dir / "board.html"
    out.write_text(render(d, hub_dir, control_page.logo_src(client.dir), dt.datetime.now()), encoding="utf-8")
    return out, d

