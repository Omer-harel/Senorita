"""Afula ads, layout v2 (20/11): the photo big and full-bleed on top, the headline under it,
almost no teal (only the logo and one thin rule). Feed 4:5 and story/reel 9:16. Local, $0."""
from pathlib import Path

ADS = {
    "a": ("מיתוג כמו בהייטק", ["מיתוג כמו בהייטק.", "עכשיו גם לעסק שלכם בעפולה."], "cafe.png", "50% 18%"),
    "b": ("נראים כמו אקזיט", ["נראים כמו אקזיט.", "יושבים בעפולה."], "team.png", "50% 8%"),
}
# Story: top ~14% and bottom ~20% are under Meta's UI, so they hold nothing that matters.
FORMATS = {
    "feed":  dict(h=675, vars="--top-pad:0px;--photo-h:300px;--h1:58px;--h1-2:44px;--foot-h:0px;--sheet-pad:20px"),
    "story": dict(h=960, vars="--top-pad:96px;--photo-h:420px;--h1:66px;--h1-2:50px;--foot-h:150px;--sheet-pad:22px"),
}

TPL = """<!doctype html>
<html lang="he" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=540">
<meta name="robots" content="noindex, nofollow">
<title>מודעת עפולה v2 - __TITLE__</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700;900&family=Karantina:wght@700&display=swap">
<style>
:root{--brand:#13ABBD;--accent-700:#C44000;--ink:#181B1E;--ink-soft:#3B4146;--muted:#687077;--line:#E4E7E9;--paper:#FBF8F3;--white:#FFFFFF;--wa:#25D366;__VARS__}
*{box-sizing:border-box;margin:0;padding:0}
html,body{inline-size:540px;block-size:__H__px;overflow:hidden}
body{font-family:"Heebo",Arial,sans-serif;background:var(--paper);color:var(--ink);display:flex;flex-direction:column;padding-block-start:var(--top-pad)}
.photo{position:relative;flex:none;block-size:var(--photo-h)}
.photo img{inline-size:100%;block-size:100%;object-fit:cover;object-position:__FOCUS__;display:block}
.tag{position:absolute;inset-inline-start:22px;inset-block-end:-18px;background:var(--accent-700);color:var(--white);font-size:17px;font-weight:700;line-height:1.25;padding:8px 13px;border-radius:7px;transform:rotate(-2deg);box-shadow:0 6px 16px rgba(24,27,30,.22)}
.sheet{flex:1;display:flex;flex-direction:column;padding:34px 30px var(--sheet-pad)}
.brand{display:flex;align-items:center;gap:12px}
.brand img{block-size:28px;inline-size:auto}
.brand span{font-size:15px;font-weight:500;color:var(--muted);padding-inline-start:12px;border-inline-start:1px solid #D5D9DC}
h1{font-family:"Karantina","Heebo",sans-serif;font-weight:700;line-height:.9;color:var(--ink);margin-block-start:12px}
h1 .l1{display:block;font-size:var(--h1)}
h1 .l2{display:block;font-size:var(--h1-2)}
.rule{inline-size:64px;block-size:4px;background:var(--brand);border-radius:2px;margin-block:12px}
.lead{font-size:17.5px;line-height:1.45;color:var(--ink-soft)}
.lead b{font-weight:700;color:var(--ink)}
.wa{display:flex;align-items:center;justify-content:center;gap:11px;min-block-size:56px;margin-block-start:auto;border-radius:999px;background:var(--wa);color:var(--ink);font-size:21px;font-weight:700}
.wa svg{inline-size:24px;block-size:24px;flex:none}
.foot{flex:none;block-size:var(--foot-h);display:none;justify-content:center;padding-block-start:20px;border-block-start:1px solid var(--line);color:var(--muted);font-size:16px;font-weight:500}
.story .foot{display:flex}
</style>
</head>
<body class="__FMT__">
<div class="photo">
  <img src="__IMG__" alt="צוות עסק מקומי עם מוצרים ממותגים">
  <p class="tag">מיתוג לעסקים בעפולה והסביבה</p>
</div>
<div class="sheet">
  <div class="brand"><img src="logo.png" alt="מדפסה"><span>סדנת מיתוג בעפולה</span></div>
  <h1>__LINES__</h1>
  <div class="rule"></div>
  <p class="lead">חולצות, כובעים, בקבוקים וכל מה שאפשר למתג, עם הלוגו שלכם. <b>אותה סדנה שממתגת חברות גדולות, עכשיו גם לעסק שלכם.</b></p>
  <div class="wa"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 01-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0012.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 005.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 00-3.48-8.413z"/></svg>שלחו לוגו וקבלו הדמיה חינם</div>
</div>
<div class="foot">סדנת מיתוג · התעשיה 3, עפולה</div>
</body>
</html>
"""

here = Path(__file__).resolve().parent
for key, (title, lines, img, focus) in ADS.items():
    for fmt, f in FORMATS.items():
        html = (TPL.replace("__TITLE__", title).replace("__H__", str(f["h"])).replace("__VARS__", f["vars"])
                   .replace("__FMT__", fmt).replace("__IMG__", img).replace("__FOCUS__", focus)
                   .replace("__LINES__", f'<span class="l1">{lines[0]}</span><span class="l2">{lines[1]}</span>'))
        (here / (f"v2-ad-{key}.html" if fmt == "feed" else f"v2-ad-{key}-story.html")).write_text(html, encoding="utf-8")
print("built v2 feed + story for a, b")
