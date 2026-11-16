"""Build intro-card.jpg (1080x1080) for the WhatsApp intro message - round 2. Local only, $0.

No product photos: branding-method icons + a short service infographic.
Layout is HTML (Heebo, RTL) rendered by headless Chrome so Hebrew is shaped
and ordered correctly. Round 1 lives in make_card_v1.py / intro-card-v1.jpg.
"""
import subprocess, tempfile, pathlib
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
OUT = HERE / "intro-card.jpg"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# Line icons, 64x64 viewBox, stroke only (colour comes from CSS currentColor).
ICONS = {
    # needle on a diagonal + a row of stitches
    "embroidery": '<path d="M14 50 L46 18"/><ellipse cx="49" cy="15" rx="3.2" ry="5.5" transform="rotate(45 49 15)"/>'
                  '<path d="M46 18 C56 26 52 38 40 40"/><path d="M8 58 h6 M20 58 h6 M32 58 h6 M44 58 h6 M56 58 h2"/>',
    # laser head, beam, sparks on a plate
    "laser": '<rect x="22" y="6" width="20" height="14" rx="3"/><path d="M28 20 v4 h8 v-4"/><path d="M32 24 v20"/>'
             '<path d="M8 52 h48"/><path d="M8 58 h48"/><path d="M32 44 l-8 -4 M32 44 l8 -4 M32 44 l-10 3 M32 44 l10 3"/>',
    # t-shirt with a transfer square on the chest
    "dtf": '<path d="M22 8 L10 14 L4 26 L13 30 L16 24 V56 H48 V24 L51 30 L60 26 L54 14 L42 8 C40 13 36 15 32 15 C28 15 24 13 22 8 Z"/>'
           '<rect x="24" y="26" width="16" height="14" rx="1.5"/><path d="M27 36 l4 -5 l3 3 l3 -4"/>',
    # screen frame + squeegee
    "screen": '<rect x="6" y="14" width="52" height="40" rx="3"/><rect x="14" y="22" width="36" height="24" rx="1"/>'
              '<path d="M30 4 v14 M18 18 h24 M20 18 l2 -4 h16 l2 4"/>',
    # mug with heat waves
    "sublimation": '<path d="M12 26 h32 v22 c0 6 -4 10 -10 10 h-12 c-6 0 -10 -4 -10 -10 Z"/>'
                   '<path d="M44 31 h5 c5 0 8 3 8 7 s-3 7 -8 7 h-5"/>'
                   '<path d="M20 8 c-3 4 3 7 0 12 M28 8 c-3 4 3 7 0 12 M36 8 c-3 4 3 7 0 12"/>',
    # delivery truck
    "truck": '<path d="M4 16 h34 v28 H4 Z"/><path d="M38 24 h12 l10 10 v10 H38"/>'
             '<circle cx="15" cy="48" r="5"/><circle cx="48" cy="48" r="5"/><path d="M42 24 v10 h18"/>',
    # monitor showing a shirt mock-up
    "mockup": '<rect x="4" y="8" width="56" height="38" rx="3"/><path d="M24 56 h16 M32 46 v10"/>'
              '<path d="M26 16 l-6 3 l-2 6 l4 2 l1 -2 v11 h18 v-11 l1 2 l4 -2 l-2 -6 l-6 -3 c-1 2 -3 3 -6 3 s-5 -1 -6 -3 Z"/>',
    # quote sheet with a check
    "quote": '<path d="M14 4 h26 l12 12 v44 H14 Z"/><path d="M40 4 v12 h12"/>'
             '<path d="M21 26 h18 M21 33 h22 M21 40 h12"/><path d="M34 50 l4 4 l8 -9"/>',
    # path from idea (bulb) to a box
    "journey": '<path d="M14 22 a9 9 0 1 1 10 0 v5 h-10 Z"/><path d="M15 31 h8"/>'
               '<path d="M19 38 c0 10 8 12 16 12" stroke-dasharray="3 4"/>'
               '<path d="M40 38 l10 -6 l10 6 v12 l-10 6 l-10 -6 Z"/><path d="M40 38 l10 6 l10 -6 M50 44 v12"/>',
    "phone": '<path d="M18 6 h10 l4 12 l-6 4 c3 7 9 13 16 16 l4 -6 l12 4 v10 c0 4 -3 6 -6 6 C30 52 12 34 12 12 c0 -3 2 -6 6 -6 Z"/>',
    "globe": '<circle cx="32" cy="32" r="26"/><path d="M6 32 h52 M32 6 c-10 10 -10 42 0 52 M32 6 c10 10 10 42 0 52"/>',
    "instagram": '<rect x="8" y="8" width="48" height="48" rx="14"/><circle cx="32" cy="32" r="11"/><circle cx="46" cy="18" r="2.2"/>',
}

METHODS = [("embroidery", "רקמה"), ("laser", "חריטת לייזר"), ("dtf", "הדפסת DTF"),
           ("screen", "הדפסת משי"), ("sublimation", "סובלימציה")]

SERVICE = [
    ("truck", "משלוחים לכל הארץ", "וגם איסוף עצמי מעפולה"),
    ("mockup", "הדמיה לפני ייצור", "רואים לפני שמאשרים"),
    ("quote", "הצעת מחיר מותאמת", "תוך יום עסקים"),
    ("journey", "ליווי צמוד", "מהרעיון ועד המוצר ביד"),
]


def svg(name, cls="ic"):
    return (f'<svg class="{cls}" viewBox="0 0 64 64" fill="none" stroke="currentColor" '
            f'stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')


def main():
    tmp = pathlib.Path(tempfile.mkdtemp())
    font = (ASSETS / "fonts" / "Heebo.ttf").as_uri()
    logo = (ASSETS / "logo.png").as_uri()
    methods = "".join(f'<div class="m">{svg(k)}<span>{t}</span></div>' for k, t in METHODS)
    service = "".join(f'<div class="s"><div class="sic">{svg(k)}</div><div><b>{t}</b><small>{d}</small></div></div>'
                      for k, t, d in SERVICE)
    html = f"""<!doctype html><html lang="he" dir="rtl"><head><meta charset="utf-8">
<style>
@font-face{{font-family:Heebo;src:url('{font}');font-weight:100 900}}
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden}}
body{{background:#F6F4F0;font-family:Heebo;color:#1E2A2E;display:flex;flex-direction:column}}
.top{{padding:64px 80px 0;display:flex;flex-direction:column;align-items:center}}
.logo{{width:400px}}
.line{{margin-top:30px;font-size:42px;font-weight:600;letter-spacing:-.3px;text-align:center}}
.rule{{width:56px;height:5px;background:#EA591B;border-radius:3px;margin-top:22px}}
.methods{{display:flex;justify-content:center;gap:0;margin:auto 56px 0}}
.m{{flex:1;display:flex;flex-direction:column;align-items:center;gap:12px;color:#13ABBD}}
.m + .m{{border-inline-start:1.5px solid #DCD8D0}}
.m .ic{{width:84px;height:84px}}
.m span{{color:#1E2A2E;font-size:28px;font-weight:500}}
.service{{display:grid;grid-template-columns:1fr 1fr;column-gap:48px;row-gap:40px;
  margin:auto 72px;padding-top:52px;border-top:1.5px solid #DCD8D0;align-content:start}}
.s{{display:flex;align-items:center;gap:20px}}
.sic{{flex:none;width:92px;height:92px;border-radius:50%;background:#13ABBD;color:#fff;display:flex;align-items:center;justify-content:center}}
.sic .ic{{width:54px;height:54px}}
.s b{{display:block;font-size:34px;font-weight:700;line-height:1.15}}
.s small{{display:block;font-size:26px;font-weight:400;color:#4A575B;margin-top:4px}}
.foot{{background:#13ABBD;color:#fff;height:124px;display:flex;align-items:center;justify-content:center;gap:40px;font-size:29px;font-weight:500}}
.f{{display:flex;align-items:center;gap:12px}}
.f .ic{{width:32px;height:32px}}
.ltr{{direction:ltr;unicode-bidi:isolate}}
</style></head><body>
<div class="top"><img class="logo" src="{logo}">
<div class="line">מיתוג ומוצרים ממותגים לחברות וארגונים</div><div class="rule"></div></div>
<div class="methods">{methods}</div>
<div class="service">{service}</div>
<div class="foot">
<div class="f">{svg("phone")}<span class="ltr">050-2327660</span></div>
<div class="f">{svg("globe")}<span class="ltr">www.madpesa.co.il</span></div>
<div class="f">{svg("instagram")}<span class="ltr">@madpesa_workshop</span></div>
</div>
</body></html>"""
    page = tmp / "card.html"
    page.write_text(html, encoding="utf-8")
    png = tmp / "card.png"
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=1", "--window-size=1080,1080",
                    "--allow-file-access-from-files", f"--screenshot={png}", page.as_uri()],
                   check=True, capture_output=True)
    Image.open(png).convert("RGB").crop((0, 0, 1080, 1080)).save(OUT, quality=95, subsampling=0)
    print(OUT)


if __name__ == "__main__":
    main()
