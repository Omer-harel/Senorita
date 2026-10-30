#!/usr/bin/env python3
# הכנת תמונה לפוסט אורגני (פייסבוק + אינסטגרם): חיתוך ל-4:5 (1080x1350) ו"מגירת" הלוגו האמיתי של הלקוח.
# מקומי בלבד, $0 (ImageMagick). לא יוצר תמונות חדשות - עובד על תמונות קיימות.
#
# "מגירה" = משטח לבן צמוד לשני קצוות התמונה (פינה תחתונה), פינה פנימית מעוגלת וצל עדין,
# ועליו assets/logo.png בצבע מלא. אושר ע"י מתן ב-30/10/2026 (קמפיין premium-bottles).
#
# שימוש:
#   python3 .claude/skills/social-post/make_post_image.py --src <תמונה> --out <פלט.jpg>
#       [--crop-top 0] [--corner bl|br|none] [--client Madpesa]
#   --crop-top  כמה פיקסלים לחתוך מלמעלה במקור (למשל כדי להוריד כותרת צרובה)
#   --corner    bl = שמאל-למטה, br = ימין-למטה, none = בלי לוגו

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT_W, OUT_H = 1080, 1350
DRAWER_W, DRAWER_H, RADIUS, LOGO_W = 330, 128, 26, 250   # ביחס לבסיס של ~1024px, כמו שאושר
SHADOW = "#0b3a40"


def magick(*args):
    r = subprocess.run(["magick", *map(str, args)], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"❌ ImageMagick: {r.stderr.strip()}")
    return r.stdout.strip()


def size(path):
    w, h = magick("identify", "-format", "%w %h", path).split()
    return int(w), int(h)


def main():
    ap = argparse.ArgumentParser(description="תמונת פוסט 4:5 עם מגירת לוגו")
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--crop-top", type=int, default=0)
    ap.add_argument("--corner", choices=["bl", "br", "none"], default="bl")
    ap.add_argument("--client", default="Madpesa")
    a = ap.parse_args()

    if not shutil.which("magick"):
        sys.exit("❌ חסר ImageMagick (brew install imagemagick)")
    src = Path(a.src).resolve()
    logo = ROOT / "clients" / a.client / "assets" / "logo.png"
    if not src.exists():
        sys.exit(f"❌ לא נמצא: {src}")

    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        # 1) חיתוך 4:5 - מתחת ל-crop-top, ממורכז לרוחב
        w, h = size(src)
        avail = h - a.crop_top
        cw = min(w, int(avail / 1.25))
        ch = int(cw * 1.25)
        x = (w - cw) // 2
        base = t / "base.png"
        magick(src, "-crop", f"{cw}x{ch}+{x}+{a.crop_top}", "+repage", base)

        if a.corner != "none":
            # 2) מגירה בגודל יחסי לבסיס (הערכים אושרו על בסיס ~1024px)
            k = cw / 1024
            dw, dh, r, lw = round(DRAWER_W * k), round(DRAWER_H * k), round(RADIUS * k), round(LOGO_W * k)
            x0, x1 = (-r, dw - 1) if a.corner == "bl" else (0, dw - 1 + r)   # רק הפינה הפנימית מעוגלת
            # TrueColorAlpha/PNG32 - אחרת המשטח נוצר בגווני אפור והלוגו יוצא אפור
            magick("-size", f"{dw}x{dh}", "xc:rgba(255,255,255,0)", "-colorspace", "sRGB", "-type", "TrueColorAlpha",
                   "-fill", "white", "-draw", f"roundrectangle {x0},0 {x1},{dh - 1 + r} {r},{r}", f"PNG32:{t/'shape.png'}")
            magick(logo, "-trim", "+repage", "-resize", f"{lw}x", f"PNG32:{t/'logo.png'}")
            magick(t / "shape.png", t / "logo.png", "-gravity", "center", "-compose", "over", "-composite",
                   "-type", "TrueColorAlpha", f"PNG32:{t/'drawer.png'}")
            pad = round(20 * k)   # הצל מרחיב את הקנבס - מקזזים כדי שהמגירה תהיה צמודה לקצה
            grav = "southwest" if a.corner == "bl" else "southeast"
            magick(base, "(", t / "drawer.png", "(", "+clone", "-background", SHADOW, "-shadow", f"35x{round(10*k)}+0+0", ")",
                   "+swap", "-background", "none", "-layers", "merge", "+repage", ")",
                   "-gravity", grav, "-geometry", f"-{pad}-{pad}", "-compose", "over", "-composite", base)

        out = Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        magick(base, "-resize", f"{OUT_W}x{OUT_H}!", "-quality", "90", out)
    print(f"✅ {out} · {OUT_W}x{OUT_H} · מגירה: {a.corner}")


if __name__ == "__main__":
    main()
