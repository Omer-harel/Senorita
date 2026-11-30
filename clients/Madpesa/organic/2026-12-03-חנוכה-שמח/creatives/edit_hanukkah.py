#!/usr/bin/env python3
"""העריכה המקומית של תמונת "חנוכה שמח" (מתן, 30/11/2026). $0, בלי AI.

מקור: hanukkah-2.png (הווריאציה שמתן בחר, נוצרה ב-generate-image).
מה נוסף:
  1. האייקון של מדפסה חרוט על הסביבון, מוטה כמו הסביבון (ברירת מחדל 43 מעלות ימינה).
  2. שמש ונר ראשון עומדים בחנוכייה, לא דולקים (הפוסט עולה בבוקר שלפני הנר הראשון).
פלט: hanukkah-final.png. את post-hanukkah.jpg ואת story-hanukkah.jpg בונים ממנו עם
.claude/skills/social-post/make_post_image.py (חיתוך 4:5 מ-y=128, וחיתוך 9:16 ממורכז).

    python3 edit_hanukkah.py [--angle 43] [--width 30]
"""
import argparse
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
ICON = ROOT / "clients" / "Madpesa" / "assets" / "logo-icon-flat.png"
K = 4  # ציור בפי 4 והקטנה - קצוות חלקים

FACE_CENTER = (711.0, 818.0)       # מרכז הפאה השמאלית של הסביבון, בפיקסלים של המקור
ENGRAVE = (59, 36, 18)              # חום כהה, כמו חריטת לייזר על עץ
ENGRAVE_OPACITY = 0.62
CANDLES = [(507.0, 498.5), (801.5, 548.0)]   # (מרכז הקנה, גובה השפה): השמש, והקנה הימני


def icon_mask(size, width, angle):
    """מסכה בגודל התמונה: לבן = האייקון, מסובב `angle` מעלות עם כיוון השעון סביב מרכז הפאה."""
    ico = Image.open(ICON).convert("RGBA")
    bg = Image.new("RGBA", ico.size, (255, 255, 255, 255))
    gray = Image.alpha_composite(bg, ico).convert("L")
    mask = gray.point(lambda v: 255 if v < 205 else 0)
    mask = mask.crop(mask.getbbox())
    w = int(width * K)
    mask = mask.resize((w, int(w * mask.height / mask.width)), Image.LANCZOS)
    mask = mask.rotate(-angle, expand=True, resample=Image.BICUBIC)
    full = Image.new("L", (size[0] * K, size[1] * K), 0)
    full.paste(mask, (int(FACE_CENTER[0] * K - mask.width / 2), int(FACE_CENTER[1] * K - mask.height / 2)))
    return full.resize(size, Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.3))


def engrave(img, mask):
    dark = ImageChops.multiply(img, Image.new("RGB", img.size, ENGRAVE))
    return Image.composite(dark, img, mask.point(lambda v: int(v * ENGRAVE_OPACITY)))


def candle_layer(size, cx, rim_y, width=14, height=140, base=(247, 234, 198)):
    w, h = size
    lay = Image.new("RGBA", (w * K, h * K), (0, 0, 0, 0))
    px = lay.load()
    x0, x1 = int((cx - width / 2) * K), int((cx + width / 2) * K)
    y0, y1 = int((rim_y - height) * K), int((rim_y + 2) * K)
    tip = 8 * K
    for y in range(y0, y1):
        if y - y0 < tip:
            f = 0.36 + 0.64 * ((y - y0 + 1) / tip) ** 0.55
        elif y1 - y < 2 * K:
            f = 1 - 0.25 * (1 - (y1 - y) / (2 * K))
        else:
            f = 1.0
        half, mid = (x1 - x0) / 2 * f, (x0 + x1) / 2
        for x in range(int(mid - half), int(mid + half) + 1):
            t = (x - (mid - half)) / max(1, 2 * half)
            b = 1 - 0.14 * ((0.33 - t) / 0.33) ** 2 if t < 0.33 else 1 - 0.32 * ((t - 0.33) / 0.67) ** 2
            b *= 1 - 0.05 * (y - y0) / (y1 - y0)
            px[x, y] = tuple(int(c * b) for c in base) + (255,)
    d = ImageDraw.Draw(lay)
    wx = cx * K
    d.line([(wx, y0 + K), (wx + 0.6 * K, y0 - 7 * K)], fill=(238, 231, 218, 255), width=int(1.5 * K))
    d.line([(wx + 0.5 * K, y0 + K), (wx + 1.1 * K, y0 - 7 * K)], fill=(196, 184, 166, 255), width=max(1, K // 2))
    lay = lay.resize(size, Image.LANCZOS)
    lay.putalpha(lay.getchannel("A").filter(ImageFilter.GaussianBlur(0.45)))
    return lay


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--angle", type=float, default=43, help="הטיית האייקון במעלות, עם כיוון השעון")
    ap.add_argument("--width", type=float, default=30, help="רוחב האייקון בפיקסלים של המקור")
    ap.add_argument("--src", default=str(HERE / "hanukkah-2.png"))
    ap.add_argument("--out", default=str(HERE / "hanukkah-final.png"))
    a = ap.parse_args()
    img = Image.open(a.src).convert("RGB")
    img = engrave(img, icon_mask(img.size, a.width, a.angle))
    for cx, rim in CANDLES:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse([cx + 3, rim - 3, cx + 16, rim + 4], fill=(40, 28, 10, 70))
        sh = sh.filter(ImageFilter.GaussianBlur(2))
        img.paste(sh, (0, 0), sh)
        lay = candle_layer(img.size, cx, rim)
        img.paste(lay, (0, 0), lay)
    img.save(a.out)
    print(f"-> {a.out}")


if __name__ == "__main__":
    main()
