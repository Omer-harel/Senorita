#!/usr/bin/env python3
# הכנת תמונה לפוסט אורגני (פייסבוק + אינסטגרם): חיתוך ל-4:5 (1080x1350) או לסטורי 9:16 (1080x1920),
# ו"מגירת" הלוגו האמיתי של הלקוח.
# מקומי בלבד, $0 (ImageMagick). לא יוצר תמונות חדשות - עובד על תמונות קיימות.
#
# "מגירה" = משטח לבן צמוד לשני קצוות התמונה (פינה תחתונה), פינה פנימית מעוגלת וצל עדין,
# ועליו assets/logo.png בצבע מלא. אושר ע"י מתן ב-30/10/2026 (קמפיין premium-bottles).
#
# שימוש:
#   python3 .claude/skills/social-post/make_post_image.py --src <תמונה> --out <פלט.jpg>
#       [--format post|story] [--crop-top 0] [--corner bl|br|none] [--client Madpesa]
#   --format    post = 4:5 לפיד (ברירת מחדל) · story = 9:16. בסטורי המגירה מורמת מעל פס התגובה של
#               אינסטגרם (18% התחתונים) ויוצאת מהצד כלשונית, כדי שלא תוסתר
#   --crop-top  כמה פיקסלים לחתוך מלמעלה במקור (למשל כדי להוריד כותרת צרובה)
#   --corner    bl = שמאל-למטה, br = ימין-למטה, none = בלי לוגו
#   --cta       קריאה לפעולה צרובה בתמונה (לסטורי שעולה דרך הכלי - ל-API של Meta אין סטיקרים), למשל
#               "שלחו לנו הודעה". "גלולה" לבנה מעל מגירת הלוגו, באותו צד. ImageMagick כאן בלי תמיכה בכתב
#               ימין-לשמאל, לכן המחרוזת מתהפכת לפני הרינדור (עברית בלי ספרות/אנגלית יוצאת נכון).
#               להוסיף קריאה לפעולה לסטורי שכבר קיים: --src story-x.jpg --out story-x.jpg --format story --corner none --cta "..."

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FORMATS = {"post": (1080, 1350), "story": (1080, 1920)}
STORY_SAFE_BOTTOM = 0.18   # פס "שליחת הודעה" של אינסטגרם מסתיר את התחתית בסטורי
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
    ap = argparse.ArgumentParser(description="תמונת פוסט 4:5 או סטורי 9:16 עם מגירת לוגו")
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--format", choices=list(FORMATS), default="post")
    ap.add_argument("--crop-top", type=int, default=0)
    ap.add_argument("--corner", choices=["bl", "br", "none"], default="bl")
    ap.add_argument("--client", default="Madpesa")
    ap.add_argument("--cta", default="", help="קריאה לפעולה צרובה בתמונה (סטורי)")
    a = ap.parse_args()

    if not shutil.which("magick"):
        sys.exit("❌ חסר ImageMagick (brew install imagemagick)")
    src = Path(a.src).resolve()
    logo = ROOT / "clients" / a.client / "assets" / "logo.png"
    if not src.exists():
        sys.exit(f"❌ לא נמצא: {src}")

    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        # 1) חיתוך ליחס היעד - מתחת ל-crop-top, ממורכז לרוחב
        out_w, out_h = FORMATS[a.format]
        ratio = out_h / out_w
        story = a.format == "story"
        w, h = size(src)
        avail = h - a.crop_top
        cw = min(w, int(avail / ratio))
        ch = int(cw * ratio)
        x = (w - cw) // 2
        base = t / "base.png"
        magick(src, "-crop", f"{cw}x{ch}+{x}+{a.crop_top}", "+repage", base)

        if a.corner != "none":
            # 2) מגירה בגודל יחסי לבסיס (הערכים אושרו על בסיס ~1024px)
            k = cw / 1024
            dw, dh, r, lw = round(DRAWER_W * k), round(DRAWER_H * k), round(RADIUS * k), round(LOGO_W * k)
            x0, x1 = (-r, dw - 1) if a.corner == "bl" else (0, dw - 1 + r)   # רק הפינה הפנימית מעוגלת
            y1 = dh - 1 if story else dh - 1 + r   # בסטורי המגירה לא צמודה לתחתית, אז שתי הפינות הפנימיות מעוגלות
            # TrueColorAlpha/PNG32 - אחרת המשטח נוצר בגווני אפור והלוגו יוצא אפור
            magick("-size", f"{dw}x{dh}", "xc:rgba(255,255,255,0)", "-colorspace", "sRGB", "-type", "TrueColorAlpha",
                   "-fill", "white", "-draw", f"roundrectangle {x0},0 {x1},{y1} {r},{r}", f"PNG32:{t/'shape.png'}")
            magick(logo, "-trim", "+repage", "-resize", f"{lw}x", f"PNG32:{t/'logo.png'}")
            magick(t / "shape.png", t / "logo.png", "-gravity", "center", "-compose", "over", "-composite",
                   "-type", "TrueColorAlpha", f"PNG32:{t/'drawer.png'}")
            pad = round(20 * k)   # הצל מרחיב את הקנבס - מקזזים כדי שהמגירה תהיה צמודה לקצה
            lift = round(ch * STORY_SAFE_BOTTOM) if story else 0
            grav = "southwest" if a.corner == "bl" else "southeast"
            magick(base, "(", t / "drawer.png", "(", "+clone", "-background", SHADOW, "-shadow", f"35x{round(10*k)}+0+0", ")",
                   "+swap", "-background", "none", "-layers", "merge", "+repage", ")",
                   "-gravity", grav, "-geometry", f"-{pad}{lift - pad:+d}", "-compose", "over", "-composite", base)

        if a.cta.strip():
            # 3) גלולת הקריאה לפעולה - מעל המגירה (או במקומה כשאין לוגו), באותו צד
            k = cw / 1024
            font = ROOT / "clients" / a.client / "assets" / "fonts" / "Heebo.ttf"
            if not font.exists():
                sys.exit(f"❌ חסר הגופן {font}")
            text = a.cta.strip()[::-1]   # היפוך ידני במקום בידי
            magick("-background", "none", "-fill", "#181B1E", "-font", font, "-weight", "Bold",
                   "-pointsize", str(round(46 * k)), f"label:{text}", f"PNG32:{t/'cta-text.png'}")
            tw, th = size(t / "cta-text.png")
            px, py, pr = round(34 * k), round(16 * k), round(26 * k)
            pw, ph = tw + 2 * px, th + 2 * py
            magick("-size", f"{pw}x{ph}", "xc:rgba(255,255,255,0)", "-colorspace", "sRGB", "-type", "TrueColorAlpha",
                   "-fill", "white", "-draw", f"roundrectangle 0,0 {pw - 1},{ph - 1} {pr},{pr}", f"PNG32:{t/'cta-pill.png'}")
            magick(t / "cta-pill.png", t / "cta-text.png", "-gravity", "center", "-compose", "over", "-composite",
                   "-type", "TrueColorAlpha", f"PNG32:{t/'cta.png'}")
            pad = round(20 * k)
            lift = round(ch * STORY_SAFE_BOTTOM) if story else 0
            dh = round(DRAWER_H * k) if a.corner != "none" else 0
            inset = round(36 * k)
            grav = "southeast" if a.corner == "br" else "southwest"
            magick(base, "(", t / "cta.png", "(", "+clone", "-background", SHADOW, "-shadow", f"30x{round(10*k)}+0+0", ")",
                   "+swap", "-background", "none", "-layers", "merge", "+repage", ")",
                   "-gravity", grav, "-geometry", f"+{inset - pad}+{lift + dh + round(22 * k) - pad}", "-compose", "over", "-composite", base)

        out = Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        magick(base, "-resize", f"{out_w}x{out_h}!", "-quality", "90", out)
    print(f"✅ {out} · {out_w}x{out_h} · מגירה: {a.corner}" + (f" · קריאה לפעולה: {a.cta.strip()}" if a.cta.strip() else ""))


if __name__ == "__main__":
    main()
