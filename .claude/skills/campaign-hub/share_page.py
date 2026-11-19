#!/usr/bin/env python3
# הדף של הלקוח עם קישור סודי (מ-19/11/2026, לירז סויסה): התוכנית החודשית שלו - מה מתוכנן, מה לצלם ועד מתי,
# וכפתור לתיקיית החומרים שלו בדרייב. בלי שום נתון פנימי: בלי בריפים, בלי הוצאות, בלי קמפיינים ובלי הערות לצוות.
#
# נכתב ל-clients/<לקוח>/hub/share.html, רק כשיש "share_token" ב-client.json.
# אונליין: https://hub.madpesa.co.il/s/<share_token> - הנתיב היחיד בלי כניסה שמגיש דף של לקוח (hub_server/server.py).
# קישור דלף? מחליפים את share_token ב-client.json (python3 -c "import secrets;print(secrets.token_urlsafe(18))"),
# בונים ודוחפים - הקישור הישן מפסיק לעבוד מיד אחרי הפריסה.

import html
import json

import build_hub as bh
import control_page
import hub_theme

esc = html.escape


def token_of(client):
    try:
        d = json.loads((client.dir / "client.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    t = (d.get("share_token") or "").strip()
    return t if len(t) >= 20 else None


def build(client, data, hub_dir):
    out = hub_dir / "share.html"
    if not token_of(client):
        if out.exists():
            out.unlink()
        return None
    plans = [p for p in data["desk"]["plans"] if p["status"] == "approved" and p["has_table"]]
    drive = next((t.get("drive") for p in plans for t in p["tiles"] if t.get("drive")), None)

    body = ""
    for i, pl in enumerate(plans):
        feed = ""
        for w in pl["weeks"]:
            lab = f' <span>{esc(w["label"])}</span>' if w["label"] else ""
            feed += (f'<div class="week"><h3>{esc(w["range"])}{lab}</h3><ol class="tiles">'
                     + "".join(bh.tile_html(t, hub_dir, pl["ym"], share=True) for t in w["tiles"]) + "</ol></div>")
        n = len(pl["tiles"])
        body += (f'<section class="wrap sp" aria-labelledby="m-{pl["ym"]}"><div class="panel feed">'
                 f'<h2 id="m-{pl["ym"]}">{esc(pl["month_name"])}</h2>'
                 f'<p class="muted">{n} פוסטים. לוחצים על פוסט כדי לראות מה לצלם ועד מתי.</p>{feed}</div></section>')
    if not body:
        body = ('<section class="wrap sp"><div class="panel feed"><p>התוכנית של החודש הבא עוד בהכנה. '
                'נעדכן כאן ברגע שהיא מוכנה.</p></div></section>')

    btn = (f'<a class="btn" href="{esc(drive)}" target="_blank" rel="noopener">'
           f'<svg class="i" aria-hidden="true"><use href="#ic-cam"/></svg>לתיקיית החומרים בדרייב</a>') if drive else ""
    intro = (f'<section class="wrap sp"><div class="panel intro">'
             f'<p>כאן כל הפוסטים של החודש. בכל פוסט כתוב מה לצלם ועד איזה יום להעלות לדרייב, '
             f'לתיקייה של אותו שבוע. מה שמגיע - אנחנו הופכים לפוסט מוכן: תמונות, סטורי, ריל וטקסט.</p>'
             f'<ul class="tips"><li>טלפון עומד, באור יום</li><li>סרטון קצר, 10-20 שניות, בלי לדבר</li>'
             f'<li>לא צריך לביים - רק מה שממילא קורה אצלך</li><li>ילדים רק באישור ההורים, ועדיף בלי פנים</li></ul>'
             f'{btn}</div></section>')

    page = f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow">
<meta name="referrer" content="no-referrer">
<title>התוכנית החודשית - {esc(client.name)}</title>
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700;800;900&display=swap" rel="stylesheet">
<style>{hub_theme.BASE_CSS}{control_page.CSS}{bh.CSS}{bh.PLAN_CSS}{CSS}</style>
</head>
<body>
{bh.ICONS}
{hub_theme.bg_html("glow")}
<header class="wrap head sh"><p class="eyebrow">{esc(client.name)}</p><h1>התוכנית החודשית</h1></header>
<main id="main">
{intro}
{body}
</main>
{bh.PD_JS}
</body>
</html>
"""
    out.write_text(page, encoding="utf-8")
    return out


CSS = """
@media (max-width:640px){.wrap{padding-inline:16px}}
.sh{padding-block:28px 6px}
.sh .eyebrow{font-size:14px;font-weight:700;color:var(--b700)}
.sh h1{font-size:clamp(28px,6vw,40px);font-weight:900;line-height:1.1}
.sp{margin-block-start:14px}
.intro{padding:18px 20px;font-size:16px;line-height:1.6}
.intro .tips{display:flex;flex-wrap:wrap;gap:6px;list-style:none;margin-block:12px 4px}
.intro .tips li{padding:4px 10px;border-radius:999px;background:rgba(46,196,201,.08);border:1px solid rgba(46,196,201,.28);font-size:14px}
.intro .btn{display:inline-flex;align-items:center;gap:8px;margin-block-start:12px;min-block-size:44px;padding:10px 16px;border-radius:10px;
background:var(--brand);color:#06262a;font-weight:800;text-decoration:none}
.intro .btn .i{inline-size:18px;block-size:18px}
.sp .feed h2{font-size:22px;font-weight:900;padding-block-start:16px}
@media (max-width:640px){.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}}
"""
