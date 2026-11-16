"""Build intro-card.jpg (1080x1080) for the WhatsApp intro message. Local only, $0.

Pillow preps the product photos; the layout is HTML (Heebo, RTL) rendered by
headless Chrome so Hebrew shaping and direction are correct.
"""
import subprocess, tempfile, pathlib
from PIL import Image, ImageOps

HERE = pathlib.Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
OUT = HERE / "intro-card.jpg"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

PRODUCTS = [  # (file, crop box or None, full-bleed)
    ("reference-sweatshirt-black.png", (0, 24, 955, 1024), False),  # starts below the chin, no face
    ("reference-cap-dadstone-front.png", (40, 0, 873, 1024), False),
    ("reference-bottle-metro.jpg", None, False),
    ("reference-coffee-kit-bag.png", None, False),
]

def prep(name, box, bleed, tmp):
    im = Image.open(ASSETS / name)
    if im.mode == "RGBA":
        bg = Image.new("RGBA", im.size, "white")
        im = Image.alpha_composite(bg, im)
    im = im.convert("RGB")
    if box:
        im = im.crop(box)
    # lift near-white studio backgrounds to pure white so tiles stay clean
    im = im.point(lambda v: 255 if v > 224 else int(v * 255 / 224))
    if not bleed:  # trim to the product so it fills its tile
        bbox = ImageOps.invert(im).getbbox()
        if bbox:
            im = im.crop(bbox)
    p = tmp / (pathlib.Path(name).stem + ".png")
    im.save(p)
    return p.as_uri()

def main():
    tmp = pathlib.Path(tempfile.mkdtemp())
    imgs = [(prep(n, b, f, tmp), f) for n, b, f in PRODUCTS]
    font = (ASSETS / "fonts" / "Heebo.ttf").as_uri()
    logo = (ASSETS / "logo.png").as_uri()
    tiles = "".join(f'<div class="t{" bleed" if f else ""}"><img src="{u}"></div>' for u, f in imgs)
    html = f"""<!doctype html><html lang="he" dir="rtl"><head><meta charset="utf-8">
<style>
@font-face{{font-family:Heebo;src:url('{font}');font-weight:100 900}}
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1080px;overflow:hidden}}
body{{background:#F6F4F0;font-family:Heebo;color:#1E2A2E;display:flex;flex-direction:column}}
.top{{padding:84px 90px 0;display:flex;flex-direction:column;align-items:center}}
.logo{{width:430px}}
.line{{margin-top:38px;font-size:44px;font-weight:600;letter-spacing:-.3px;text-align:center}}
.rule{{width:64px;height:5px;background:#EA591B;border-radius:3px;margin-top:30px}}
.grid{{flex:1;display:grid;grid-template-columns:repeat(4,1fr);gap:20px;padding:0 64px;align-content:center}}
.t{{background:#fff;border-radius:22px;height:360px;display:flex;align-items:center;justify-content:center;padding:24px;overflow:hidden}}
.t img{{width:100%;height:100%;object-fit:contain}}
.t.bleed{{padding:0}}
.t.bleed img{{object-fit:cover}}
.foot{{background:#13ABBD;color:#fff;height:150px;display:flex;align-items:center;justify-content:center;gap:42px;font-size:42px;font-weight:500}}
.dot{{width:9px;height:9px;border-radius:50%;background:#fff;opacity:.8}}
.ltr{{direction:ltr;unicode-bidi:isolate}}
</style></head><body>
<div class="top"><img class="logo" src="{logo}">
<div class="line">מיתוג ומוצרים ממותגים לחברות וארגונים</div><div class="rule"></div></div>
<div class="grid">{tiles}</div>
<div class="foot"><span class="ltr">050-2327660</span><span class="dot"></span><span class="ltr">www.madpesa.co.il</span></div>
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
