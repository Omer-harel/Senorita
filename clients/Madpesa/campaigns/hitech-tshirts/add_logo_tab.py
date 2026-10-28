#!/usr/bin/env python3
"""
מרכיב "לשונית" לבנה קטנה עם לוגו מדפסה האמיתי (assets/logo.png)
באזור התחתון-שמאל של תמונה, כמו מגירה/בוקמרק שיוצאת מהשוליים השמאליים:
מלבן לבן צמוד לשוליים השמאליים, פינות מעוגלות בצד הפנימי (ימין) בלבד.
(--tab-y מאפשר היסט אנכי פר-תמונה אם האזור התחתון-שמאל תפוס.)

הרכבה מאושרת במפורש ע"י המשתמש - לוגו מדויק בקוד, לא ציור של מודל התמונות.

שימוש:
  python3 add_logo_tab.py --in creatives/range-lifestyle-v1-1.png
  # פלט: creatives/range-lifestyle-v1-1-logo.png  (המקור נשמר)

דגלים:
  --in     קובץ מקור (חובה)
  --out    קובץ יעד (ברירת מחדל: <שם>-logo.png לצד המקור)
  --logo   נתיב ללוגו (ברירת מחדל: clients/Madpesa/assets/logo.png יחסית לשורש הפרויקט)
  --tab-w  רוחב הלשונית בפיקסלים (ברירת מחדל 250)
  --tab-h  גובה הלשונית (ברירת מחדל 96)
  --tab-y  מרחק מהשוליים העליונים (ברירת מחדל 30)
"""
import argparse
import os
import sys
from PIL import Image, ImageDraw, ImageFilter

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
DEFAULT_LOGO = os.path.join(PROJECT_ROOT, "clients", "Madpesa", "assets", "logo.png")


def add_tab(src_path, out_path, logo_path, tab_w=250, tab_h=96, tab_bottom=30,
            tab_y=None, radius=18, pad=18):
    base = Image.open(src_path).convert("RGBA")
    logo = Image.open(logo_path).convert("RGBA")

    # ברירת המחדל: הלשונית באזור התחתון-שמאל. tab_bottom = מרחק מהשוליים התחתונים.
    # אפשר לדרוס עם tab_y (קואורדינטת ה-top המוחלטת) להיסט אנכי פר-תמונה.
    if tab_y is None:
        tab_y = base.height - tab_h - tab_bottom

    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # צל רך מתחת ללשונית (קל, רק בצד הפנימי)
    shadow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    sdraw.rounded_rectangle([-radius, tab_y + 3, tab_w + 4, tab_y + tab_h + 3],
                            radius=radius, fill=(0, 0, 0, 70))
    shadow = shadow.filter(ImageFilter.GaussianBlur(6))
    overlay = Image.alpha_composite(overlay, shadow)
    draw = ImageDraw.Draw(overlay)

    # הלשונית הלבנה - מתחילה מ-x שלילי כדי שהפינות השמאליות ייחתכו בשוליים
    # ורק הפינות הימניות (הפנימיות) יהיו מעוגלות
    draw.rounded_rectangle([-radius, tab_y, tab_w, tab_y + tab_h],
                           radius=radius, fill=(255, 255, 255, 255))

    # התאמת גודל הלוגו לתוך הלשונית עם מרווח
    max_w = tab_w - 2 * pad
    max_h = tab_h - 2 * pad
    lw, lh = logo.size
    scale = min(max_w / lw, max_h / lh)
    new_w, new_h = max(1, int(lw * scale)), max(1, int(lh * scale))
    logo_r = logo.resize((new_w, new_h), Image.LANCZOS)

    lx = int((tab_w - new_w) / 2)
    ly = int(tab_y + (tab_h - new_h) / 2)

    composed = Image.alpha_composite(base, overlay)
    composed.alpha_composite(logo_r, (lx, ly))

    # שמירה כ-PNG (RGBA) - שומר על איכות
    composed.save(out_path)
    return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", required=True)
    ap.add_argument("--out", dest="out", default=None)
    ap.add_argument("--logo", dest="logo", default=DEFAULT_LOGO)
    ap.add_argument("--tab-w", type=int, default=250)
    ap.add_argument("--tab-h", type=int, default=96)
    ap.add_argument("--tab-bottom", type=int, default=30,
                    help="מרחק הלשונית מהשוליים התחתונים (ברירת מחדל 30)")
    ap.add_argument("--tab-y", type=int, default=None,
                    help="קואורדינטת top מוחלטת (דורס את tab-bottom, להיסט אנכי פר-תמונה)")
    args = ap.parse_args()

    src = args.src
    if not os.path.isabs(src):
        src = os.path.join(os.getcwd(), src)
    if not os.path.exists(src):
        print(f"❌ קובץ מקור לא נמצא: {src}", file=sys.stderr)
        sys.exit(1)
    if not os.path.exists(args.logo):
        print(f"❌ קובץ לוגו לא נמצא: {args.logo}", file=sys.stderr)
        sys.exit(1)

    out = args.out
    if out is None:
        root, ext = os.path.splitext(src)
        out = root + "-logo" + ext

    add_tab(src, out, args.logo, args.tab_w, args.tab_h,
            tab_bottom=args.tab_bottom, tab_y=args.tab_y)
    print(f"✅ נשמר: {out}")


if __name__ == "__main__":
    main()
