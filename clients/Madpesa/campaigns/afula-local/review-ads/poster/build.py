"""Builds the two Afula poster ads (4:5, 1080x1350 at 2x) as standalone HTML. Local, $0."""
from pathlib import Path

ADS = {
    # key: (title, headline lines, photo, photo focus)
    "a": ("מיתוג כמו בהייטק", ["מיתוג כמו בהייטק.", "עכשיו גם לעסק", "שלכם בעפולה."], "cafe.png", "50% 22%"),
    "b": ("נראים כמו אקזיט", ["נראים כמו אקזיט.", "יושבים בעפולה."], "team.png", "50% 30%"),
}

TPL = """<!doctype html>
<html lang="he" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=540">
<meta name="robots" content="noindex, nofollow">
<title>מודעת עפולה - __TITLE__</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700;900&family=Karantina:wght@700&display=swap">
<style>
:root{--brand:#13ABBD;--brand-700:#007D8C;--accent-700:#C44000;--ink:#181B1E;--ink-soft:#3B4146;--muted:#687077;--line:#DDE3E6;--white:#FFFFFF;--wa:#25D366}
*{box-sizing:border-box;margin:0;padding:0}
html,body{inline-size:540px;block-size:__H__px;overflow:hidden}
:root{__VARS__}
body{font-family:"Heebo",Arial,sans-serif;background:var(--white);color:var(--ink);display:flex;flex-direction:column}
.edge{block-size:9px;background:var(--brand);flex:none}
.poster{padding:var(--top-pad) 30px 0;flex:none}
.top{display:flex;align-items:center;gap:14px;margin-block-end:18px}
.top img{block-size:32px;inline-size:auto}
.top span{font-size:16px;font-weight:500;color:var(--muted);padding-inline-start:14px;border-inline-start:1px solid var(--line)}
h1{font-family:"Karantina","Heebo",sans-serif;font-weight:700;font-size:var(--h1);line-height:.84;color:var(--ink)}
h1 span{display:block;white-space:nowrap}
.band{position:relative;flex:1;min-block-size:var(--band-min);margin-block-start:var(--band-gap);background:var(--brand)}
.band::after{content:"";position:absolute;inset-inline:0;inset-block-start:calc(100% + 8px);block-size:7px;background:var(--brand)}
.tag{position:absolute;inset-inline-start:30px;inset-block-start:50%;max-inline-size:170px;background:var(--accent-700);color:var(--white);font-size:19px;font-weight:700;line-height:1.3;padding:8px 13px;border-radius:7px;transform:translateY(-50%) rotate(2deg)}
.snap{position:absolute;z-index:2;inset-inline-end:26px;inset-block-start:-30px;block-size:calc(100% + 48px);aspect-ratio:.92;transform:rotate(-4deg)}
.snap::before{content:"";position:absolute;inset:0;background:var(--white);border-radius:7px;transform:rotate(7deg) translate(-7px,5px);box-shadow:0 2px 7px rgba(24,27,30,.18)}
.frame{position:relative;block-size:100%;background:var(--white);padding:8px;border-radius:7px;box-shadow:0 12px 28px rgba(24,27,30,.28)}
.frame img{inline-size:100%;block-size:100%;object-fit:cover;object-position:__FOCUS__;border-radius:4px;display:block}
.sheet{flex:none;padding:30px 30px var(--bottom-pad)}
.foot{flex:none;block-size:var(--foot-h);background:var(--brand);color:var(--white);display:none;align-items:flex-start;justify-content:center;padding-block-start:22px;font-size:17px;font-weight:500;letter-spacing:.2px}
.story .foot{display:flex}
.lead b{font-weight:700;color:var(--ink)}
.lead{font-size:18px;font-weight:500;line-height:1.4;color:var(--ink-soft)}
.wa{display:flex;align-items:center;justify-content:center;gap:11px;min-block-size:60px;margin-block-start:14px;border-radius:999px;background:var(--wa);color:var(--ink);font-size:22px;font-weight:700}
.wa svg{inline-size:25px;block-size:25px;flex:none}
</style>
</head>
<body class="__FMT__">
<div class="edge"></div>
<div class="poster">
  <div class="top"><img src="logo.png" alt="מדפסה"><span>סדנת מיתוג בעפולה</span></div>
  <h1>__LINES__</h1>
</div>
<div class="band">
  <p class="tag">מיתוג לעסקים בעפולה והסביבה</p>
  <figure class="snap"><div class="frame"><img src="__IMG__" alt="צוות עסק מקומי עם מוצרים ממותגים"></div></figure>
</div>
<div class="sheet">
  <p class="lead">חולצות, כובעים, בקבוקים וכל מה שאפשר למתג, עם הלוגו שלכם. <b>אותה סדנה שממתגת חברות גדולות, עכשיו גם לעסק שלכם.</b></p>
  <div class="wa"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 01-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0012.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 005.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 00-3.48-8.413z"/></svg>שלחו לוגו וקבלו הדמיה חינם</div>
</div>
<div class="foot">סדנת מיתוג · התעשיה 3, עפולה</div>
</body>
</html>
"""

here = Path(__file__).resolve().parent
# feed 4:5 = 1080x1350; story/reel 9:16 = 1080x1920. In 9:16 the top ~14% and bottom ~20% are covered by
# Meta's UI (profile line, reply box / reel caption), so nothing that matters lives there.
FORMATS = {
    "feed":  dict(h=675, vars="--h1:84px;--band-min:140px;--band-gap:28px;--top-pad:16px;--bottom-pad:22px;--foot-h:0px"),
    "story": dict(h=960, vars="--h1:96px;--band-min:200px;--band-gap:40px;--top-pad:104px;--bottom-pad:26px;--foot-h:170px"),
}
for key, (title, lines, img, focus) in ADS.items():
    for fmt, f in FORMATS.items():
        html = (TPL.replace("__TITLE__", title)
                   .replace("__LINES__", " ".join(f"<span>{l}</span>" for l in lines))
                   .replace("__H__", str(f["h"])).replace("__VARS__", f["vars"]).replace("__FMT__", fmt).replace("__IMG__", img).replace("__FOCUS__", focus))
        name = f"ad-{key}.html" if fmt == "feed" else f"ad-{key}-story.html"
        (here / name).write_text(html, encoding="utf-8")
print("built feed + story for a, b")
