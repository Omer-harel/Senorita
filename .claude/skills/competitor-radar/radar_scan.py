#!/usr/bin/env python3
"""רדאר מתחרים ועונתיות - הסריקה השבועית (קריאה בלבד, $0).

פותח את ספריית המודעות הציבורית של Meta (ישראל, מודעות פעילות) ב-Chrome של המק במצב ללא ממשק (בלי התקנות),
לכל מילת חיפוש ולכל מתחרה מ-`clients/<לקוח>/radar/competitors.md`, שומר את הטקסט הגולמי,
מפרק אותו לכרטיסי מודעות, משווה לסריקה הקודמת, ומצרף את לוח ישראל מ-Hebcal
ואת הרגעים הקבועים מ-`moments.json`. התוצרים: `radar/<תאריך>/raw/`, `scan.json`, `scan.md`.

בלי כניסה לחשבון, בלי API של Meta, בלי שום כתיבה החוצה. רועי (האנליסט) קורא את `scan.md`
ו-`scan.json` וכותב את `brief.md`. הפעלה: `python3 .claude/skills/competitor-radar/radar_scan.py [--client Madpesa]`.
"""
import argparse
import datetime as dt
import glob
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CLIENTS = ROOT / "clients"

AD_LIB = ("https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country=IL"
          "&q={q}&search_type=keyword_unordered&media_type=all")
HEBCAL = ("https://www.hebcal.com/hebcal?v=1&cfg=json&maj=on&min=on&mod=on&nx=on&mf=on&ss=off"
          "&year={y}&month={m}&il=on&lg=he")
UA = (   # Chrome רגיל - הדף הציבורי נפתח לכולם, בלי כניסה
     "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0.0.0 Safari/537.36")

HEB_MONTHS = {"ינו": 1, "פבר": 2, "מרץ": 3, "מרס": 3, "אפר": 4, "מאי": 5, "יוני": 6, "יולי": 7,
              "אוג": 8, "ספט": 9, "אוק": 10, "נוב": 11, "דצמ": 12}
CTA_WORDS = ("Shop Now", "Learn More", "Send WhatsApp Message", "שליחת הודעת WhatsApp", "לפרטים",
             "מידע נוסף", "לקנייה", "הרשמה", "Get Quote", "Book Now", "Order Now", "Apply Now",
             "Sign Up", "See Details", "Get in touch", "להתקשר כעת", "יצירת קשר", "הורדה",
             "ביקור בפרופיל אינסטגרם", "Visit Instagram Profile", "שליחת הודעה", "Watch More", "קבלת הצעת מחיר")
TAGS = {"חורף": ("חורף", "מתקרר", "קר ", "שמיכ", "פליז", "חימום", "סופטשל", "מטרי"),
        "חנוכה": ("חנוכה", "סופגני", "נר "), "מחיר": ("₪", "ש\"ח", "מחיר", "הנחה", "מבצע", "קופון", "זול"),
        "הדמיה": ("הדמיה", "הדמייה", "סימולצי"), "ותק": ("שנה בתחום", "שנות ניסיון", "שנה שאנחנו", "מעל 20 שנה", "מעל 30 שנה", "40 שנה", "50 שנה"),
        "מינימום": ("מינימום", "החל מ", "מ-1 יחיד", "ללא מינימום", "בלי מינימום"), "וואטסאפ": ("וואטסאפ", "WhatsApp", "whatsapp"),
        "כנס": ("כנס", "תערוכ", "אירוע"), "קליטה": ("קליטה", "onboarding", "עובד חדש", "עובדים חדשים", "welcome"),
        "ביגוד": ("חולצ", "קפוצ", "פולו", "דרייפיט", "סווטשירט", "בגדי עבודה", "ביגוד"), "כובעים": ("כובע",),
        "בקבוקים": ("בקבוק", "כוס", "תרמי", "ספל"), "מתנות לעובדים": ("מתנה לעובד", "מתנות לעובד", "לעובדים שלכם", "מארז"),
        "מרצ": ("מרצ", "merch", "אופנ"), "ייעוץ": ("ייעוץ", "נתאים", "נמצא יחד", "נחשוב יחד", "בוחרים את השיטה"),
        "סדנה/מפעל": ("מפעל", "הסדנה", "בייצור", "מאחורי הקלעים", "המכונ"), "דרושים": ("דרושים", "דרוש/ה", "משרה", "קו\"ח", "קורות חיים", "מגייסים")}
MIN_RE = re.compile(r"(?:מינימום(?: הזמנה| להזמנה)?[:\s-]*|החל מ[־\-]?\s*|מ[־\-]\s*)(\d[\d,]*)\s*(?:יחידות|יח'|יח\"|פריטים|ש\"ח|₪)")

NOISE = ("פתח/י תפריט נפתח", "תפריט", "ראה/ראי את פרטי המודעה", "הצג/הציגי פרטי סיכום", "פלטפורמות",
         "​", "השקיפות באיחוד האירועי", "השקיפות באיחוד האירופי")


def norm(s):
    return re.sub(r"[^\w\u0590-\u05FF]+", "", s.lower())


def slugify(s):
    s = re.sub(r"[^\w֐-׿]+", "-", s.strip()).strip("-")
    return s[:40] or "q"


def heb_date(s):
    """'26 ביולי 2026' / '4 בנוב' 2026' / '23 באוק' 2025' -> date"""
    m = re.search(r"(\d{1,2}) ב?([֐-׿]+)'? (\d{4})", s)
    if not m:
        return None
    d, mon, y = int(m.group(1)), m.group(2).rstrip("'"), int(m.group(3))
    for k, v in HEB_MONTHS.items():
        if mon.startswith(k):
            try:
                return dt.date(y, v, d)
            except ValueError:
                return None
    return None


def read_competitors(path):
    """מילות החיפוש (השורה אחרי '## מילות החיפוש'), שמות המתחרים הישירים (סעיף א, הטקסט המודגש בעמודה הראשונה),
    ומפרסמים לא רלוונטיים (שורות '- שם' תחת '## לא רלוונטי')."""
    text = path.read_text(encoding="utf-8")
    keywords, names, ignore, section = [], [], [], ""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("## "):
            section = line
            if "מילות החיפוש" in line:
                for nxt in lines[i + 1:]:
                    if nxt.strip():
                        keywords = [k.strip() for k in nxt.split("·") if k.strip()]
                        break
            continue
        if section.startswith("## א") and line.startswith("| **"):
            m = re.match(r"\| \*\*(.+?)\*\*", line)
            if m:
                name = re.sub(r"\s*\(.*?\)", "", m.group(1)).strip()
                names.append(name)
        if "לא רלוונטי" in section and line.startswith("- "):
            ignore.append(line[2:].split(" - ")[0].strip())
    return keywords, names, ignore


def parse_cards(text, query):
    """מפרק את innerText של דף הספרייה לכרטיסים. כל כרטיס מתחיל ב'מזהה ספרייה:'."""
    cards = []
    total = 0 if "אין מודעות שמתאימות" in text else None
    m = re.search(r"כ-([\d,]+) תוצאות", text)
    if m:
        total = int(m.group(1).replace(",", ""))
    chunks = re.split(r"\n(?=מזהה ספרייה: \d+)", text)
    for ch in chunks[1:]:
        lines = [l.strip() for l in ch.split("\n")]
        lines = [l for l in lines if l and l not in NOISE]
        lib = re.match(r"מזהה ספרייה: (\d+)", lines[0]).group(1)
        start, variants, uses = None, False, 1
        adv, body, links, cta = None, [], [], None
        state = "head"
        for l in lines[1:]:
            if l.startswith("מזהה ספרייה"):
                break
            if state == "head":
                if l.startswith("התחילה לפעול"):
                    start = heb_date(l)
                    continue
                mm = re.match(r"(\d+) מודעות משתמש", l)
                if mm:
                    uses = int(mm.group(1))
                    continue
                if "מספר גרסאות" in l:
                    variants = True
                    continue
                if l == "ממומן":
                    state = "body"
                    continue
                if l in ("פעילה", "לא פעילה"):
                    continue
                if l.startswith("חשיפות") or l.startswith("‏<‏") or l.startswith("המודעה לא מופעלת"):
                    continue
                adv = l   # השורה שלפני "ממומן" היא שם המפרסם
                continue
            # body: טקסט המודעה עד הדומיין / הכפתור
            if re.match(r"^\d+:\d\d / \d+:\d\d$", l):
                continue
            if re.match(r"^[A-Z0-9.\-]+\.[A-Z]{2,}$", l) or l in ("WHATSAPP", "INSTAGRAM.COM", "FB.ME"):
                links.append(l)
                state = "tail"
                continue
            if l in CTA_WORDS:
                cta = cta or l
                state = "tail"
                continue
            if state == "body":
                body.append(l)
        dest = "אחר"
        joined = " ".join(links) + " " + (cta or "")
        if "WHATSAPP" in joined:
            dest = "וואטסאפ"
        elif "INSTAGRAM" in joined:
            dest = "אינסטגרם"
        elif "FB.ME" in joined or cta in ("הרשמה", "Sign Up", "Apply Now", "קבלת הצעת מחיר", "Get Quote"):
            dest = "טופס"
        elif links:
            dest = "אתר"
        text_all = "\n".join(body)
        tags = [t for t, words in TAGS.items() if any(w in text_all for w in words)]
        mm = MIN_RE.search(text_all)
        cards.append({"id": lib, "advertiser": adv, "start": start.isoformat() if start else None,
                      "tags": tags, "min_order": mm.group(1) if mm else None,
                      "irrelevant": "דרושים" in tags,
                      "days_running": (dt.date.today() - start).days if start else None,
                      "variants": variants, "uses": uses, "text": "\n".join(body).strip()[:1200],
                      "dest": dest, "domain": next((x for x in links if "." in x and x != "FB.ME"), None),
                      "cta": cta, "query": query})
    return total, cards


CHROME_CANDIDATES = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                     "/Applications/Chromium.app/Contents/MacOS/Chromium"]


def find_chrome(browser_path):
    for c in ([browser_path] if browser_path else []) + CHROME_CANDIDATES + sorted(glob.glob(os.path.expanduser(
            "~/Library/Caches/ms-playwright/chromium-*/chrome-mac*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing")), reverse=True):
        if c and Path(c).exists():
            return c
    sys.exit("לא מצאתי Chrome או Chromium במק (אפשר לציין --browser-path)")


def dom_to_text(h):
    """DOM -> טקסט בשורות, בערך כמו innerText: כל אלמנט בשורה משלו."""
    h = re.sub(r"<(script|style|noscript|svg)\b.*?</\1>", "", h, flags=re.S | re.I)
    h = re.sub(r"<br\s*/?>", "\n", h, flags=re.I)
    t = html.unescape(re.sub(r"<[^>]+>", "\n", h))
    t = "\n".join(l.strip() for l in t.split("\n"))
    return re.sub(r"\n{2,}", "\n", t)


def scan_query(chrome, profile, q, budget_ms, out_raw):
    """פותח את דף החיפוש ב-Chrome ללא ממשק ומחזיר את ה-DOM אחרי שה-JS רץ (virtual-time-budget)."""
    url = AD_LIB.format(q=urllib.parse.quote(q))
    cmd = [chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
           f"--user-data-dir={profile}", f"--virtual-time-budget={budget_ms}", "--timeout=60000",
           "--lang=he", f"--user-agent={UA}", "--window-size=1280,900", "--dump-dom", url]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if r.returncode != 0 and not r.stdout:
        raise RuntimeError(f"Chrome נכשל ({r.returncode}): {(r.stderr or '').strip().splitlines()[-1][:100] if r.stderr else ''}")
    text = dom_to_text(r.stdout)
    if "מזהה ספרייה" not in text and "אין מודעות" not in text:
        if "התחברות" in text or "log in" in text.lower():
            raise RuntimeError("הדף דורש כניסה או נחסם")
        raise RuntimeError("הדף לא נטען עד הסוף (אולי צריך --budget גדול יותר)")
    (out_raw / f"{slugify(q)}.txt").write_text(text, encoding="utf-8")
    return parse_cards(text, q)


def hebcal(weeks):
    today = dt.date.today()
    end = today + dt.timedelta(weeks=weeks)
    items, seen = [], set()
    y, m = today.year, today.month
    while (y, m) <= (end.year, end.month):
        try:
            with urllib.request.urlopen(HEBCAL.format(y=y, m=m), timeout=20) as r:
                d = json.load(r)
        except Exception as e:   # noqa
            items.append({"date": None, "title": f"Hebcal לא נענה ({e})", "category": "error"})
            break
        for it in d.get("items", []):
            day = it["date"][:10]
            key = (day, it["title"])
            if key in seen or not (today.isoformat() <= day <= end.isoformat()):
                continue
            seen.add(key)
            cat = it.get("category")
            plain = re.sub(r"[\u0591-\u05C7]", "", it["title"])   # בלי ניקוד
            quiet = it.get("subcat") == "fast" or any(w in plain for w in ("זיכרון", "השואה", "כיפור", "עשרה בטבת", "תשעה באב", "צום", "תענית"))
            items.append({"date": day, "title": plain, "category": cat, "quiet": quiet,
                          "subcat": it.get("subcat")})
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return items


def moments(weeks):
    today = dt.date.today()
    end = today + dt.timedelta(weeks=weeks)
    out = []
    data = json.loads((HERE / "moments.json").read_text(encoding="utf-8"))
    for mo in data["moments"]:
        when = None
        if mo.get("date"):
            when = dt.date.fromisoformat(mo["date"])
        elif mo.get("month_day"):
            mm, dd = map(int, mo["month_day"].split("-"))
            for y in (today.year, today.year + 1):
                cand = dt.date(y, mm, dd)
                if today <= cand <= end:
                    when = cand
        elif mo.get("month"):
            for y in (today.year, today.year + 1):
                cand = dt.date(y, mo["month"], 1)
                if today.replace(day=1) <= cand <= end:
                    when = cand
        if when and today.replace(day=1) <= when <= end:
            out.append({"date": when.isoformat(), "title": mo["title"], "note": mo.get("note", ""),
                        "audiences": mo.get("audiences", []), "check": bool(mo.get("check")),
                        "whole_month": bool(mo.get("month"))})
    return sorted(out, key=lambda x: x["date"])


def audience_moments(client_dir):
    p = client_dir / "audiences.md"
    if not p.exists():
        return []
    out, cur, grab = [], None, False
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            cur, grab = re.sub(r"^## \d+\.\s*", "", line).strip(), False
        elif "רגעים בלוח השנה" in line:
            grab = True
        elif grab and line.startswith("  - "):
            out.append({"audience": cur, "text": line.strip("- ").strip()})
        elif grab and not line.startswith("  "):
            grab = False
    return out


def previous_scan(radar_dir, today):
    dirs = sorted(d for d in glob.glob(str(radar_dir / "20*")) if Path(d).name < today and (Path(d) / "scan.json").exists())
    if not dirs:
        return None, None
    return Path(dirs[-1]).name, json.loads((Path(dirs[-1]) / "scan.json").read_text(encoding="utf-8"))


def write_md(out, res):
    L = [f"# סריקת רדאר - {res['date']}", "",
         f"> נוצר אוטומטית ע\"י radar_scan.py. מודעות פעילות בישראל, {len(res['queries'])} חיפושים, "
         f"{len(res['ads'])} מודעות ייחודיות ({sum(1 for a in res['ads'] if not a.get('irrelevant') and not a.get('copy_of'))} מסרים שונים אחרי הסרת לא-רלוונטי וכפילויות), "
         f"{len(res['advertisers'])} מפרסמים. "
         + (f"השוואה ל-{res['previous']}." if res['previous'] else "אין סריקה קודמת להשוואה.")]
    if res["errors"]:
        L += ["", "**שגיאות:** " + " · ".join(res["errors"])]
    L += ["", "## כמה מודעות לכל חיפוש", "| חיפוש | סה\"כ בספרייה | נקראו |", "|---|---|---|"]
    for q in res["queries"]:
        L.append(f"| {q['q']} | {q['total'] if q['total'] is not None else '?'} | {q['read']} |")
    L += ["", "## מפרסמים (לפי כמות מודעות שנקראו)", "| מפרסם | מודעות | הכי ותיקה | חדשה השבוע | לאן הכפתור |", "|---|---|---|---|---|"]
    for a in res["advertisers"]:
        L.append(f"| {a['name']} | {a['ads']} | {a['oldest'] or '?'} ({a['oldest_days'] or '?'} ימים) | "
                 f"{'כן' if a['new_this_week'] else ''} | {', '.join(a['dests'])} |")
    if res["new_ids"]:
        L += ["", f"## חדש מאז הסריקה הקודמת ({len(res['new_ids'])})"]
        for ad in res["ads"]:
            if ad["id"] in res["new_ids"]:
                L.append(f"- **{ad['advertiser']}** ({ad['start'] or '?'}): {ad['text'][:160].replace(chr(10), ' ')}")
    if res["gone_ids"]:
        L += ["", f"## נעצר מאז הסריקה הקודמת ({len(res['gone_ids'])})"]
        for ad in res["gone"]:
            L.append(f"- **{ad['advertiser']}**: {ad['text'][:120].replace(chr(10), ' ')}")
    L += ["", "## לפי נושא (תגיות אוטומטיות לפי מילים בטקסט - לא מושלם, אבל חוסך חיפוש)"]
    rel = [a for a in res["ads"] if not a.get("irrelevant") and not a.get("copy_of")]
    for tag in TAGS:
        if tag == "דרושים":
            continue
        hits = [a for a in rel if tag in a["tags"]]
        if hits:
            advs = sorted({a["advertiser"] for a in hits})
            L.append(f"- **{tag}** ({len(hits)}): " + " · ".join(advs[:12]) + (" ·…" if len(advs) > 12 else ""))
    mins = [a for a in rel if a.get("min_order")]
    if mins:
        L += ["", "## מינימום הזמנה שמופיע בטקסט"]
        for a_ in sorted(mins, key=lambda a: int(a["min_order"].replace(",", ""))):
            L.append(f"- **{a_['advertiser']}**: {a_['min_order']}")
    L += ["", "## רץ הרבה זמן (מעל 90 יום - כנראה עובד להם)"]
    for ad in sorted((a for a in rel if (a["days_running"] or 0) > 90), key=lambda a: -a["days_running"])[:15]:
        L.append(f"- **{ad['advertiser']}** ({ad['days_running']} ימים): {ad['text'][:140].replace(chr(10), ' ')}")
    L += ["", "## כל המודעות (עד 450 תווים לכל אחת; הטקסט המלא ב-scan.json)"]
    skipped = [a for a in res["ads"] if a.get("irrelevant")]
    if skipped:
        L += ["", f"לא רלוונטי ודולג ({len(skipped)}): " + " · ".join(sorted({a['advertiser'] or '?' for a in skipped}))
              + ". (מודעות דרושים, או מפרסמים מהסעיף \"לא רלוונטי\" ב-competitors.md)"]
    for ad in sorted(rel, key=lambda a: (a["advertiser"] or "", a["start"] or "")):
        flag = " 🆕" if ad["id"] in res["new_ids"] else ""
        L += ["", f"### {ad['advertiser']}{flag} · מ-{ad['start'] or '?'} · {ad['dest']}"
              + (f" · {ad['uses']} מודעות עם אותו קריאייטיב" if ad["uses"] > 1 else "")
              + (f" · {ad['copies']} מודעות עם אותו מסר" if ad.get("copies", 1) > 1 else "")
              + (f" · מינימום {ad['min_order']}" if ad.get("min_order") else "")
              + (f" · [{', '.join(ad['tags'])}]" if ad["tags"] else "")
              + (" · כמה גרסאות" if ad["variants"] else "") + f" · נמצא ב\"{ad['query']}\"",
              "", (ad["text"][:450] + (" …" if len(ad["text"]) > 450 else "")) if ad["text"] else "(בלי טקסט - כנראה סרטון/תמונה בלבד)"]
    L += ["", f"## לוח ישראל (Hebcal) ל-{res['weeks']} השבועות הקרובים", "| תאריך | מה | שקט? |", "|---|---|---|"]
    for it in res["calendar"]:
        L.append(f"| {it['date']} | {it['title']} | {'**בלי פוסט מכירתי**' if it.get('quiet') else ''} |")
    L += ["", "## רגעים עסקיים (moments.json)", "| מתי | מה | למי | הערה |", "|---|---|---|---|"]
    for mo in res["moments"]:
        when = mo["date"][:7] + " (כל החודש)" if mo["whole_month"] else mo["date"]
        L.append(f"| {when} | {mo['title']}{' (לבדוק)' if mo['check'] else ''} | {', '.join(mo['audiences'])} | {mo['note']} |")
    L += ["", "## הרגעים של הקהלים (audiences.md)"]
    for am in res["audience_moments"]:
        L.append(f"- **{am['audience']}:** {am['text']}")
    (out / "scan.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="סריקת רדאר מתחרים (קריאה בלבד)")
    ap.add_argument("--client", help="שם תיקיית הלקוח ב-clients/ (ברירת מחדל: הלקוח היחיד)")
    ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--budget", type=int, default=15000, help="כמה מילישניות לתת ל-JS של הדף לרוץ (virtual-time-budget)")
    ap.add_argument("--weeks", type=int, default=10)
    ap.add_argument("--from-raw", action="store_true", help="לפרק מחדש את raw/ של אותו תאריך בלי לפתוח דפדפן (לפיתוח)")
    ap.add_argument("--only", help="להריץ רק חיפוש אחד (לבדיקה)")
    ap.add_argument("--no-names", action="store_true", help="בלי חיפוש לפי שמות המתחרים")
    ap.add_argument("--browser-path", help="נתיב ל-Chrome/Chromium אחר (ברירת מחדל: Google Chrome של המק)")
    a = ap.parse_args()

    # רק לקוחות שיש להם רשימת מתחרים (radar/competitors.md). אחד כזה = ברירת המחדל, גם כשיש כמה לקוחות.
    clients = [p for p in CLIENTS.iterdir() if p.is_dir() and not p.name.startswith(("_", "."))
               and (p / "radar" / "competitors.md").exists()]
    if a.client:
        sys.path.insert(0, str(CLIENTS.parent / "live"))
        import clients as reg
        client_dir = reg.resolve(a.client).dir
    elif len(clients) == 1:
        client_dir = clients[0]
    else:
        sys.exit("יש כמה לקוחות עם רדאר - ציין --client")
    comp = client_dir / "radar" / "competitors.md"
    if not comp.exists():
        sys.exit(f"חסר {comp}")
    keywords, names, ignore = read_competitors(comp)
    ignore_keys = [norm(x) for x in ignore]
    queries = [a.only] if a.only else keywords + ([] if a.no_names else names)
    name_set = set(names)
    out = client_dir / "radar" / a.date
    raw = out / "raw"
    raw.mkdir(parents=True, exist_ok=True)

    chrome = None if a.from_raw else find_chrome(a.browser_path)
    profile = tempfile.mkdtemp(prefix="radar-chrome-")
    ads, qres, errors = {}, [], []
    try:
        for q in queries:
            try:
                if a.from_raw:
                    rp = raw / f"{slugify(q)}.txt"
                    if not rp.exists():
                        raise RuntimeError("אין קובץ גולמי")
                    total, cards = parse_cards(rp.read_text(encoding="utf-8"), q)
                else:
                    total, cards = scan_query(chrome, profile, q, a.budget, raw)
            except Exception as e:   # noqa
                errors.append(f"{q}: {str(e).splitlines()[0][:100]}")
                qres.append({"q": q, "total": None, "read": 0})
                print(f"  ✗ {q}: {errors[-1]}", flush=True)
                continue
            if q in name_set:   # חיפוש לפי שם: רק המפרסם עצמו
                key = norm(q)
                cards = [c for c in cards if key in norm(c["advertiser"] or "")]
                total = len(cards)
            new = 0
            for c in cards:
                if any(k and k in norm(c["advertiser"] or "") for k in ignore_keys):
                    c["irrelevant"] = True
                if c["id"] not in ads:
                    ads[c["id"]] = c
                    new += 1
            qres.append({"q": q, "total": total, "read": len(cards)})
            print(f"  {q}: {total if total is not None else '?'} בספרייה, {len(cards)} נקראו, {new} חדשות לסריקה", flush=True)
            if not a.from_raw:
                time.sleep(2)
    finally:
        shutil.rmtree(profile, ignore_errors=True)

    # כפילויות: אותו מפרסם ואותן 80 אותיות ראשונות = אותו מסר בכמה מודעות
    seen_msg = {}
    for c in sorted(ads.values(), key=lambda c: c["start"] or ""):
        k = (c["advertiser"], norm(c["text"][:80]))
        if k in seen_msg:
            seen_msg[k]["copies"] = seen_msg[k].get("copies", 1) + 1
            c["copy_of"] = seen_msg[k]["id"]
        else:
            seen_msg[k] = c
            c["copies"] = 1
    prev_date, prev = previous_scan(client_dir / "radar", a.date)
    prev_ids = {x["id"] for x in prev["ads"]} if prev else set()
    cur_ids = set(ads)
    new_ids = sorted(cur_ids - prev_ids) if prev else []
    gone_ids = sorted(prev_ids - cur_ids) if prev else []
    gone = [x for x in prev["ads"] if x["id"] in gone_ids] if prev else []
    week_ago = (dt.date.fromisoformat(a.date) - dt.timedelta(days=7)).isoformat()
    by_adv = {}
    for c in ads.values():
        if c.get("irrelevant"):
            continue
        g = by_adv.setdefault(c["advertiser"] or "?", {"name": c["advertiser"] or "?", "ads": 0, "oldest": None,
                                                        "oldest_days": None, "new_this_week": False, "dests": set()})
        g["ads"] += 1
        g["dests"].add(c["dest"])
        if c["start"] and (g["oldest"] is None or c["start"] < g["oldest"]):
            g["oldest"], g["oldest_days"] = c["start"], c["days_running"]
        if c["start"] and c["start"] >= week_ago:
            g["new_this_week"] = True
    advertisers = sorted(by_adv.values(), key=lambda g: -g["ads"])
    for g in advertisers:
        g["dests"] = sorted(g["dests"])

    res = {"date": a.date, "client": client_dir.name, "queries": qres, "errors": errors, "weeks": a.weeks,
           "ads": sorted(ads.values(), key=lambda c: (c["advertiser"] or "", c["start"] or "")),
           "advertisers": advertisers, "previous": prev_date, "new_ids": new_ids, "gone_ids": gone_ids, "gone": gone,
           "calendar": hebcal(a.weeks), "moments": moments(a.weeks), "audience_moments": audience_moments(client_dir)}
    (out / "scan.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    write_md(out, res)
    print(f"✅ {len(ads)} מודעות מ-{len(advertisers)} מפרסמים, {len(qres)} חיפושים"
          + (f", {len(errors)} שגיאות" if errors else "") + f". נשמר ב-{out.relative_to(ROOT)}/ (scan.md, scan.json, raw/)")
    if prev:
        print(f"   לעומת {prev_date}: {len(new_ids)} חדשות, {len(gone_ids)} נעצרו")


if __name__ == "__main__":
    main()
