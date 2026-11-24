#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
עריכת סרטונים למודעות - מושן-גרפיקס מקומי.

קלוד הוא הבמאי: כותב spec (סצנות, תנועה, טקסט, אינפוגרפיקה). הסקריפט מרנדר:
Pillow מצייר כל פריים (רקע, תנועת מצלמה, טקסט עברי, אינפוגרפיקה), ו-ffmpeg מקודד
ומחבר את הסצנות במעברים.

בלי --confirm זה dry-run: מאמת את ה-spec, מדפיס ציר-זמן ועלות, ולא מרנדר כלום.
רינדור מקומי עולה $0. דורש ffmpeg (brew install ffmpeg) ו-Pillow (pip3 install Pillow python-bidi).

דוגמאות:
  # מצב מהיר - מונטאז' מתמונות קיימות
  python3 .claude/skills/generate-video/generate_video.py \
      --client Madpesa --campaign hitech-tshirts --name montage-a \
      --images "creatives/hook-a-story-1.png,creatives/hook-b-story-1.png" \
      --headline "ביגוד שהצוות באמת ילבש" --format reel

  # מצב מלא - spec שהסוכן כתב
  python3 .claude/skills/generate-video/generate_video.py \
      --client Madpesa --campaign hitech-tshirts --spec video/promo-a.json
"""

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, features
except ImportError:
    Image = None

try:
    from bidi.algorithm import get_display
except ImportError:
    get_display = None

if Image is not None:
    RESAMPLE = getattr(Image, "Resampling", Image)
    AFFINE = getattr(Image, "Transform", Image).AFFINE

# .claude/skills/generate-video/generate_video.py  ->  שורש הפרויקט
ROOT = Path(__file__).resolve().parents[3]
FONTS_DIR = Path(__file__).resolve().parent / "fonts"
FALLBACK_FONT = Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf")

FORMATS = {
    "reel": (1080, 1920),
    "feed": (1080, 1350),
    "feed-square": (1080, 1080),
    "landscape": (1920, 1080),
}
# שוליים בטוחים (למעלה, למטה, צדדים) כשבר מגובה/רוחב. ב-Reels הממשק של Meta מכסה
# את החלק העליון ובעיקר את התחתון - טקסט לא יושב שם.
SAFE_MARGINS = {
    "reel": (0.12, 0.20, 0.06),
    "feed": (0.06, 0.06, 0.06),
    "feed-square": (0.06, 0.06, 0.06),
    "landscape": (0.07, 0.07, 0.05),
}

# שם המעבר ב-xfade של ffmpeg. slide נכנס משמאל - כיוון הקריאה בעברית.
# cut הוא הדבקה פשוטה (concat), לא xfade קצרצר - xfade של פריים אחד חותך את סוף הסרטון.
TRANSITIONS = {"cut": None, "crossfade": "fade", "slide": "slideright", "fadeblack": "fadeblack"}
TRANSITION_SECONDS = 0.4

SCENE_TYPES = {"image", "clip", "color", "gradient"}
MOTIONS = {"none", "kenburns-in", "kenburns-out", "pan-lr", "pan-rl"}
FITS = {"auto", "cover", "contain"}
OVERLAY_KINDS = {"headline", "caption", "stat", "bullets", "bar", "logo", "image", "cta"}
ANIMS = {"none", "fade", "slide-up", "slide-in", "pop"}
BOXES = {"none", "dark", "light", "brand", "accent"}
POSITIONS = {"top", "center", "bottom", "top-right", "top-left", "bottom-right", "bottom-left"}
STYLES = {"clean", "motion"}
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm"}

DEFAULT_POS = {
    "headline": "center", "caption": "bottom", "stat": "center", "bullets": "center",
    "bar": "center", "logo": "top-right", "image": "center", "cta": "bottom",
}
LOGO_SIZES = {"chest": 0.16, "small": 0.12, "medium": 0.22, "large": 0.34}
FONT_WEIGHTS = {"regular": 400, "medium": 500, "bold": 700, "black": 900}

# צבעים ניטרליים - רק אם ה-spec לא הגדיר palette. הסוכן אמור להזין מ-assets/colors.md.
DEFAULT_PALETTE = {"brand": "#1F2937", "accent": "#F59E0B", "ink": "#0A0A0A", "light": "#FFFFFF"}

KENBURNS_ZOOM = 0.10   # כמה המצלמה מתקרבת/זזה לאורך סצנה
FADE_OUT_SECONDS = 0.3
BULLET_STAGGER = 0.3
COUNT_SECONDS = 1.2

SAMPLE_RATE = 48000
DEFAULT_LOUDNESS = -14  # LUFS - הסטנדרט של רשתות חברתיות


# ---------- פלט בעברית, בסגנון doctor.js ----------

def ok(msg):    print(f"✅ {msg}")
def bad(msg):   print(f"❌ {msg}")
def warn(msg):  print(f"🟡 {msg}")
def info(msg):  print(f"   {msg}")
def title(msg): print(f"\n=== {msg} ===")


def die(msg, fix=None):
    bad(msg)
    if fix:
        info(f"🔧 איך מתקנים: {fix}")
    sys.exit(1)


def read_safety():
    path = ROOT / "config" / "safety.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        die(f"config/safety.json לא נקרא ({e})", "שחזרו את הקובץ מה-Starter")


# ---------- עזרים ----------

def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def ease_out(p):
    return 1 - (1 - p) ** 3


def hex_rgb(value):
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", str(value))
    if not m:
        raise ValueError(value)
    h = m.group(1)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def resolve_color(value, palette):
    return hex_rgb(palette.get(value, value))


# ---------- גופנים וטקסט עברי ----------

FONT_PATH = None
FONT_VARIABLE = False
RAQM = False
_fonts = {}


def find_font():
    for p in sorted(FONTS_DIR.glob("Heebo*.ttf")):
        return p, True
    if FALLBACK_FONT.exists():
        return FALLBACK_FONT, False
    return None, False


def get_font(size, weight="bold"):
    key = (int(size), weight)
    if key not in _fonts:
        font = ImageFont.truetype(str(FONT_PATH), int(size))
        if FONT_VARIABLE:
            try:
                font.set_variation_by_axes([FONT_WEIGHTS[weight]])
            except Exception:
                pass  # FreeType בלי תמיכה בגופן משתנה - נשאר במשקל ברירת המחדל
        _fonts[key] = font
    return _fonts[key]


def visual(text):
    """עם libraqm ה-Pillow מסדר RTL לבד. בלעדיו - python-bidi הופך לסדר תצוגה."""
    return text if RAQM else get_display(text)


def text_width(text, font):
    return font.getlength(visual(text))


def wrap(text, font, max_w):
    """שבירת שורות מאוזנת: אותו מספר שורות כמו בשבירה רגילה, אבל באורך דומה - בלי מילה יתומה."""
    lines = greedy_wrap(text, font, max_w)
    if len(lines) > 1:
        lo, hi = 0.0, float(max_w)
        for _ in range(12):
            mid = (lo + hi) / 2
            if len(greedy_wrap(text, font, mid)) > len(lines):
                lo = mid
            else:
                hi = mid
        lines = greedy_wrap(text, font, hi)
    return lines


def greedy_wrap(text, font, max_w):
    lines = []
    for para in str(text).split("\n"):
        cur = ""
        for word in para.split():
            trial = f"{cur} {word}".strip()
            if cur and text_width(trial, font) > max_w:
                lines.append(cur)
                cur = word
            else:
                cur = trial
        lines.append(cur)
    return lines


def text_block(lines, font, color, align="center", spacing=1.18, shadow=False):
    # גובה הדיו האמיתי של אותיות עבריות, בלי המקום שהגופן שומר לניקוד - אחרת השורות רחוקות
    _, top, _, bottom = font.getbbox("לךאבג", anchor="ls")
    lh = int(font.size * spacing)
    w = max([math.ceil(text_width(l, font)) for l in lines] + [1])
    h = (len(lines) - 1) * lh + bottom - top
    pad = int(font.size * 0.25) if shadow else 0
    img = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        y = pad - top + i * lh  # קו הבסיס של השורה
        if align == "right":
            x, anchor = pad + w, "rs"
        elif align == "left":
            x, anchor = pad, "ls"
        else:
            x, anchor = pad + w / 2, "ms"
        d.text((x, y), visual(line), font=font, fill=color, anchor=anchor)
    if shadow:
        # הילה כהה רכה מתחת לטקסט - קריא גם על תמונה בהירה בלי קופסה
        glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
        glow.putalpha(img.getchannel("A").point(lambda v: int(v * 0.6)))
        glow = glow.filter(ImageFilter.GaussianBlur(font.size * 0.08))
        out = Image.new("RGBA", img.size, (0, 0, 0, 0))
        out.alpha_composite(glow)
        out.alpha_composite(img)
        img = out
    return img


def box_fill(style, palette):
    if style == "dark":
        return (0, 0, 0, 150)
    if style == "light":
        return (255, 255, 255, 235)
    if style == "brand":
        return resolve_color("brand", palette) + (235,)
    return resolve_color("accent", palette) + (255,)


def boxed(content, style, palette, pad_x, pad_y, radius):
    if style == "none":
        return content
    w, h = content.width + 2 * pad_x, content.height + 2 * pad_y
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    r = min(w, h) // 2 if radius == "pill" else radius
    ImageDraw.Draw(img).rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=box_fill(style, palette))
    img.alpha_composite(content, (pad_x, pad_y))
    return img


def fade_alpha(img, a):
    out = img.copy()
    out.putalpha(img.getchannel("A").point(lambda v: int(v * a)))
    return out


def stack(images, gap):
    w = max(i.width for i in images)
    h = sum(i.height for i in images) + gap * (len(images) - 1)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    y = 0
    for im in images:
        out.alpha_composite(im, ((w - im.width) // 2, y))
        y += im.height + gap
    return out


def check_icon(d_px, color):
    img = Image.new("RGBA", (d_px, d_px), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    dr.ellipse([0, 0, d_px - 1, d_px - 1], fill=color)
    pts = [(0.27 * d_px, 0.52 * d_px), (0.44 * d_px, 0.68 * d_px), (0.74 * d_px, 0.36 * d_px)]
    dr.line(pts, fill=(255, 255, 255, 255), width=max(2, int(d_px * 0.11)), joint="curve")
    return img


# ---------- הקשר רינדור לפורמט אחד ----------

class Ctx:
    def __init__(self, fmt, fps, palette, resolve):
        self.fmt = fmt
        self.W, self.H = FORMATS[fmt]
        self.u = min(self.W, self.H)
        top, bottom, side = SAFE_MARGINS[fmt]
        self.mt, self.mb, self.ms = int(self.H * top), int(self.H * bottom), int(self.W * side)
        self.safe_w = self.W - 2 * self.ms
        self.fps = fps
        self.palette = palette
        self.resolve = resolve


# ---------- שכבות (טקסט, אינפוגרפיקה, לוגו) ----------

class Overlay:
    def __init__(self, spec, ctx):
        self.spec, self.ctx = spec, ctx
        self.kind = spec["kind"]
        self.anim = spec.get("anim", "fade")
        self.start = float(spec.get("start", 0.2))
        self.dur = float(spec.get("dur", 0.6))
        self.end = spec.get("end")
        self.settle = self.dur        # אחרי הזמן הזה התוכן קבוע - משתמשים בתמונה הסופית
        self.dynamic = None           # פונקציה (זמן מקומי) -> תמונה, לאנימציית תוכן
        self.self_animating = False   # רשימה שמנפישה כל שורה בעצמה
        self.img = getattr(self, f"_build_{self.kind}")()
        self.x, self.y = self._place(self.img.width, self.img.height)

    # --- בנייה לפי סוג ---

    def _text(self, base, weight, default_box, radius=None):
        s, c = self.spec, self.ctx
        font = get_font(base * c.u * s.get("scale", 1.0), weight)
        box = s.get("box", default_box)
        pad_x, pad_y = int(font.size * 0.55), int(font.size * 0.32)
        max_w = c.safe_w - (2 * pad_x if box != "none" else 0)
        color = resolve_color(s.get("color") or ("ink" if box == "light" else "light"), c.palette)
        block = text_block(wrap(s["text"], font, max_w), font, color, shadow=(box == "none"))
        return boxed(block, box, c.palette, pad_x, pad_y, radius or int(font.size * 0.35))

    def _build_headline(self):
        return self._text(0.085, "black", "none")

    def _build_caption(self):
        return self._text(0.046, "medium", "dark")

    def _build_cta(self):
        return self._text(0.055, "bold", "accent", radius="pill")

    def _build_stat(self):
        s, c = self.spec, self.ctx
        scale = s.get("scale", 1.0)
        vfont = get_font(0.17 * c.u * scale, "black")
        lfont = get_font(0.045 * c.u * scale, "medium")
        box = s.get("box", "none")
        vcol = resolve_color(s.get("color", "ink" if box == "light" else "light"), c.palette)
        lcol = resolve_color(s.get("label_color", s.get("color", "ink" if box == "light" else "light")), c.palette)
        label = s.get("label")
        pad = int(lfont.size * 0.8)

        def render(value_text):
            parts = [text_block([value_text], vfont, vcol, shadow=(box == "none"))]
            if label:
                parts.append(text_block(wrap(label, lfont, c.safe_w - 2 * pad), lfont, lcol,
                                        shadow=(box == "none")))
            return boxed(stack(parts, int(lfont.size * 0.1)), box, c.palette, pad, pad // 2,
                         int(lfont.size * 0.6))

        final = render(str(s["value"]))
        m = re.match(r"^(\D*?)(\d[\d,]*)(.*)$", str(s["value"]))
        if s.get("count", True) and m and self.anim != "none":
            prefix, num, suffix = m.groups()
            target = int(num.replace(",", ""))
            self.settle = max(self.dur, COUNT_SECONDS)

            def frame(tl):
                n = round(target * ease_out(clamp(tl / COUNT_SECONDS)))
                shown = f"{n:,}" if "," in num else str(n)
                img = render(f"{prefix}{shown}{suffix}")
                canvas = Image.new("RGBA", final.size, (0, 0, 0, 0))
                canvas.alpha_composite(img, (max(0, (final.width - img.width) // 2), 0))
                return canvas

            self.dynamic = frame
        return final

    def _build_bar(self):
        s, c = self.spec, self.ctx
        font = get_font(0.045 * c.u * s.get("scale", 1.0), "medium")
        bold = get_font(0.045 * c.u * s.get("scale", 1.0), "bold")
        color = resolve_color(s.get("color", "light"), c.palette)
        fill = resolve_color(s.get("fill", "accent"), c.palette) + (255,)
        value = float(s["value"])
        w = int(c.safe_w * s.get("w", 0.9))
        bar_h = int(c.u * 0.028)
        label = text_block([s.get("label", "")], font, color, align="right", shadow=True)
        gap = int(font.size * 0.4)
        h = label.height + gap + bar_h

        def frame(tl):
            p = ease_out(clamp(tl / COUNT_SECONDS)) if self.anim != "none" else 1.0
            img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            img.alpha_composite(label, (w - label.width, 0))  # תווית מימין - RTL
            pct = text_block([f"{round(value * p)}%"], bold, color, shadow=True)
            img.alpha_composite(pct, (0, max(0, label.height - pct.height)))
            d = ImageDraw.Draw(img)
            top = label.height + gap
            d.rounded_rectangle([0, top, w - 1, top + bar_h - 1], radius=bar_h // 2,
                                fill=(255, 255, 255, 70))
            fw = int(w * value / 100 * p)
            if fw > bar_h:
                # המילוי מתקדם מימין לשמאל - כיוון הקריאה בעברית
                d.rounded_rectangle([w - fw, top, w - 1, top + bar_h - 1], radius=bar_h // 2, fill=fill)
            return img

        self.settle = max(self.dur, COUNT_SECONDS)
        self.dynamic = frame
        return frame(10 ** 6)

    def _build_bullets(self):
        s, c = self.spec, self.ctx
        font = get_font(0.062 * c.u * s.get("scale", 1.0), "bold")
        color = resolve_color(s.get("color", "light"), c.palette)
        icon = check_icon(int(font.size * 0.9), resolve_color(s.get("icon_color", "accent"), c.palette) + (255,))
        gap_x, gap_y = int(font.size * 0.45), int(font.size * 0.45)
        max_text = c.safe_w - icon.width - gap_x
        rows = []
        for item in s["items"]:
            txt = text_block(wrap(item, font, max_text), font, color, align="right", shadow=True)
            rh = max(txt.height, icon.height)
            row = Image.new("RGBA", (txt.width + gap_x + icon.width, rh), (0, 0, 0, 0))
            row.alpha_composite(icon, (txt.width + gap_x, (rh - icon.height) // 2))  # אייקון מימין
            row.alpha_composite(txt, (0, (rh - txt.height) // 2))
            rows.append(row)
        w = max(r.width for r in rows)
        h = sum(r.height for r in rows) + gap_y * (len(rows) - 1)
        ys, y = [], 0
        for r in rows:
            ys.append(y)
            y += r.height + gap_y

        def frame(tl):
            img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            for i, (r, ry) in enumerate(zip(rows, ys)):
                p = 1.0 if self.anim == "none" else ease_out(clamp((tl - i * BULLET_STAGGER) / self.dur))
                if p <= 0:
                    continue
                piece = r if p >= 1 else fade_alpha(r, p)
                img.alpha_composite(piece, (w - r.width - int((1 - p) * font.size), ry))
            return img

        self.self_animating = True
        self.settle = (len(rows) - 1) * BULLET_STAGGER + self.dur
        self.dynamic = frame
        return frame(10 ** 6)

    def _picture(self, width_frac, default_box):
        s, c = self.spec, self.ctx
        im = Image.open(c.resolve(s["source"])).convert("RGBA")
        tw = max(1, int(c.W * width_frac))
        im = im.resize((tw, max(1, round(im.height * tw / im.width))), RESAMPLE.LANCZOS)
        pad = int(tw * 0.08)
        return boxed(im, s.get("box", default_box), c.palette, pad, pad, int(tw * 0.08))

    def _build_logo(self):
        return self._picture(LOGO_SIZES[self.spec.get("size", "chest")], "light")

    def _build_image(self):
        return self._picture(float(self.spec.get("w", 0.6)), "none")

    # --- מיקום ---

    def _place(self, w, h):
        c, s = self.ctx, self.spec
        top, bottom = c.mt, c.H - c.mb - h
        left, right = c.ms, c.W - c.ms - w
        cx, cy = (c.W - w) // 2, (c.H - h) // 2
        x, y = {
            "top": (cx, top), "center": (cx, cy), "bottom": (cx, bottom),
            "top-right": (right, top), "top-left": (left, top),
            "bottom-right": (right, bottom), "bottom-left": (left, bottom),
        }[s.get("pos", DEFAULT_POS[self.kind])]
        if "x" in s:
            x = round(float(s["x"]) * c.W - w / 2)
        if "y" in s:
            y = round(float(s["y"]) * c.H - h / 2)
        return x, y

    # --- ציור על פריים ---

    def draw(self, frame, t):
        tl = t - self.start
        if tl < 0 or (self.end is not None and t >= float(self.end)):
            return
        e = 1.0 if self.anim == "none" or self.self_animating else ease_out(clamp(tl / self.dur))
        img = self.dynamic(tl) if self.dynamic and tl < self.settle else self.img
        alpha = e
        if self.end is not None:
            alpha *= clamp((float(self.end) - t) / FADE_OUT_SECONDS)
        if alpha <= 0.001:
            return
        dx = dy = 0
        if self.anim == "slide-up" and not self.self_animating:
            dy = round((1 - e) * 0.05 * self.ctx.H)
        elif self.anim == "slide-in" and not self.self_animating:
            dx = round((1 - e) * 0.08 * self.ctx.W)  # נכנס מימין - כיוון הקריאה בעברית
        elif self.anim == "pop" and e < 0.999:
            sc = 0.82 + 0.18 * e
            nw, nh = max(1, round(img.width * sc)), max(1, round(img.height * sc))
            dx, dy = (img.width - nw) // 2, (img.height - nh) // 2
            img = img.resize((nw, nh), RESAMPLE.BICUBIC)
        if alpha < 0.999:
            img = fade_alpha(img, alpha)
        frame.paste(img, (self.x + dx, self.y + dy), img)


# ---------- רקעים ----------

def cover(im, W, H, fx=0.5, fy=0.5):
    """ממלא את הפריים וחותך את העודף. fx/fy = איפה לעגן את החיתוך (0 = שמאל/למעלה)."""
    s = max(W / im.width, H / im.height)
    r = im.resize((math.ceil(im.width * s), math.ceil(im.height * s)), RESAMPLE.LANCZOS)
    left, top = round((r.width - W) * fx), round((r.height - H) * fy)
    return r.crop((left, top, left + W, top + H))


def contain(im, W, H):
    s = min(W / im.width, H / im.height)
    return im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), RESAMPLE.LANCZOS)


def flat_border(im):
    """אם רוב מסגרת התמונה בצבע אחד (צילום מוצר על רקע קטלוג) - מחזיר אותו, אחרת None.
    לפי רוב ולא לפי ממוצע, כי בצילומי קטלוג יש לפעמים כמה פיקסלים חריגים בקצה."""
    small = im.resize((100, 100))
    px = [small.getpixel((x, y)) for x in range(100) for y in range(100)
          if x < 3 or x > 96 or y < 3 or y > 96]
    med = tuple(sorted(c[i] for c in px)[len(px) // 2] for i in range(3))
    close = sum(1 for c in px if max(abs(c[i] - med[i]) for i in range(3)) <= 12)
    return med if close / len(px) >= 0.9 else None


def build_base(scene, ctx):
    W, H, kind = ctx.W, ctx.H, scene["type"]
    if kind == "color":
        return Image.new("RGB", (W, H), resolve_color(scene.get("bg", "brand"), ctx.palette))
    if kind == "gradient":
        c1 = Image.new("RGB", (W, H), resolve_color(scene.get("bg", "brand"), ctx.palette))
        c2 = Image.new("RGB", (W, H), resolve_color(scene.get("bg2", "ink"), ctx.palette))
        if scene.get("shape", "linear") == "radial":
            mask = Image.radial_gradient("L").resize((W, H), RESAMPLE.BICUBIC)
        else:
            mask = Image.linear_gradient("L").resize((W, H), RESAMPLE.BICUBIC)
        return Image.composite(c2, c1, mask)
    # image
    im = Image.open(ctx.resolve(scene["source"])).convert("RGB")
    if "crop" in scene:
        # חלק נקי מתמונה - למשל אדם אחד מקריאייטיב שצרובים בו טקסט ולוגו
        im = im.crop(tuple(int(v) for v in scene["crop"]))
    fit = scene.get("fit", "auto")
    if fit == "auto":
        fit = "cover" if abs(math.log((im.width / im.height) / (W / H))) < 0.25 else "contain"
    if fit == "cover":
        return cover(im, W, H, *scene.get("focus", (0.5, 0.5)))
    # contain: התמונה המלאה במרכז. צילום מוצר על רקע אחיד (קטלוג) - ממשיכים את צבע הרקע שלו;
    # כל תמונה אחרת - מאחוריה אותה תמונה מטושטשת וכהה מעט
    flat = flat_border(im)
    if flat:
        back = Image.new("RGB", (W, H), flat)
    else:
        back = cover(im, W, H).filter(ImageFilter.GaussianBlur(max(W, H) * 0.03))
        back = Image.blend(back, Image.new("RGB", (W, H), (0, 0, 0)), 0.25)
    fg = contain(im, W, H)
    back.paste(fg, ((W - fg.width) // 2, (H - fg.height) // 2))
    return back


def camera(base, motion, p, W, H):
    """תנועת מצלמה ברמת תת-פיקסל (affine + bicubic) - חלק, בלי הרעידות של zoompan."""
    if motion == "none":
        return base.copy()
    if motion == "kenburns-in":
        s, cx = 1 + KENBURNS_ZOOM * p, W / 2
    elif motion == "kenburns-out":
        s, cx = 1 + KENBURNS_ZOOM * (1 - p), W / 2
    else:
        s = 1 + KENBURNS_ZOOM
        half = W / (2 * s)
        q = p if motion == "pan-lr" else 1 - p
        cx = half + (W - 2 * half) * q
    a = 1 / s
    return base.transform((W, H), AFFINE, (a, 0, cx - W / (2 * s), 0, a, H / 2 - H / (2 * s)),
                          resample=RESAMPLE.BICUBIC)


# ---------- ffmpeg ----------

def run(cmd, what):
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        lines = (res.stderr or "").strip().splitlines()
        die(f"ffmpeg נכשל ב{what}", lines[-1] if lines else None)


def probe(path):
    """(אורך בשניות, האם יש ערוץ שמע) - או (None, None) כש-ffprobe לא מותקן."""
    if not shutil.which("ffprobe"):
        return None, None
    res = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
                          "-of", "json", str(path)], capture_output=True, text=True)
    try:
        data = json.loads(res.stdout)
        return float(data["format"]["duration"]), any(s["codec_type"] == "audio" for s in data.get("streams", []))
    except (KeyError, ValueError):
        return None, False


HDR_TRANSFERS = {"arib-std-b67": "HLG", "smpte2084": "PQ"}


def hdr_kind(path):
    """'HLG' / 'PQ' לקליפ HDR (וידאו מהאייפון), אחרת None. העורך כאן עובד ב-SDR, וקליפ HDR
    שעובר בו בלי המרה יוצא דהוי ואפור - קודם ממירים עם video-fix (vf.py hdr)."""
    if not shutil.which("ffprobe"):
        return None
    res = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=color_transfer", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return HDR_TRANSFERS.get(res.stdout.strip().rstrip(","))


def scene_starts(durs, trans):
    """מתי כל סצנה מתחילה בסרטון הסופי - המעברים חופפים, אז זה לא סכום פשוט של אורכים."""
    starts = [0.0]
    for k in range(1, len(durs)):
        starts.append(starts[-1] + durs[k - 1] - trans[k - 1][1])
    return starts


def audio_graph(spec, durs, trans, total, resolve, idx):
    """קלטים ופילטרים למיקס: סאונד הקליפים, קריינות, ומוזיקה שמונמכת מתחת לקריינות (ducking),
    ובסוף נרמול עוצמה. idx = מספר הקלט הפנוי הראשון ב-ffmpeg. בלי סאונד בכלל - None."""
    audio = spec.get("audio") or {}
    starts = scene_starts(durs, trans)
    fmt = f"aformat=sample_rates={SAMPLE_RATE}:channel_layouts=stereo"
    inputs, parts, mix = [], [], []

    def add_input(args):
        nonlocal idx
        inputs.extend(args)
        idx += 1
        return idx - 1

    for k, sc in enumerate(spec["scenes"]):
        if sc.get("type") != "clip" or not sc.get("sound"):
            continue
        i = add_input(["-ss", str(sc.get("clip_start", 0)), "-t", f"{durs[k]:.3f}", "-i", str(resolve(sc["source"]))])
        # הסאונד נכנס ויוצא יחד עם התמונה במעברים
        t_in = max(trans[k - 1][1] if k > 0 else 0, 0.02)
        t_out = max(trans[k][1] if k < len(trans) else 0, 0.02)
        parts.append(f"[{i}:a]{fmt},volume={sc.get('volume', 1.0)},afade=t=in:d={t_in:.3f},"
                     f"afade=t=out:st={durs[k] - t_out:.3f}:d={t_out:.3f},"
                     f"adelay=delays={round(starts[k] * 1000)}:all=1[c{k}]")
        mix.append(f"[c{k}]")

    voiceover = audio.get("voiceover") or []
    music = audio.get("music")
    duck = bool(voiceover and music and music.get("duck", True))
    for j, seg in enumerate(voiceover):
        i = add_input(["-i", str(resolve(seg["source"]))])
        parts.append(f"[{i}:a]{fmt},volume={seg.get('volume', 1.0)},"
                     f"adelay=delays={round(seg.get('at', 0) * 1000)}:all=1[v{j}]")
    if voiceover:
        labels = "".join(f"[v{j}]" for j in range(len(voiceover)))
        merged = f"{labels}amix=inputs={len(voiceover)}:normalize=0" if len(voiceover) > 1 else f"{labels}anull"
        # ריפוד בשקט עד סוף הסרטון - אחרת המדחס של המוזיקה נעצר כשהקריינות נגמרת, והמוזיקה איתו
        merged += f",apad=whole_dur={total:.3f}"
        parts.append(f"{merged},asplit=2[vo][vosc]" if duck else f"{merged}[vo]")
        mix.append("[vo]")

    if music:
        # מוזיקה קצרה מהסרטון מתנגנת שוב מההתחלה, וכולה דועכת בסוף
        i = add_input(["-stream_loop", "-1", "-i", str(resolve(music["source"]))])
        fade = music.get("fade_out", 1.0)
        chain = (f"[{i}:a]{fmt},atrim=0:{total:.3f},asetpts=PTS-STARTPTS,volume={music.get('volume', 0.25)},"
                 f"afade=t=out:st={max(total - fade, 0):.3f}:d={fade:.3f}")
        if duck:
            parts.append(f"{chain}[mu]")
            parts.append("[mu][vosc]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=350[md]")
        else:
            parts.append(f"{chain}[md]")
        mix.append("[md]")

    if not mix:
        return None
    base = add_input(["-f", "lavfi", "-t", f"{total:.3f}", "-i", f"anullsrc=r={SAMPLE_RATE}:cl=stereo"])
    loud = audio.get("loudness", DEFAULT_LOUDNESS)
    parts.append(f"[{base}:a]{''.join(mix)}amix=inputs={len(mix) + 1}:duration=first:normalize=0,"
                 f"loudnorm=I={loud}:TP=-1:LRA=11,aresample={SAMPLE_RATE},atrim=0:{total:.3f}[aout]")
    return inputs, parts, "[aout]"


def audio_summary(spec, durs, trans, total, resolve):
    """שורות לתצוגה ב-dry-run + אזהרות: מה נשמע, מתי, וכמה זמן - כדי לתזמן כתוביות לקריינות."""
    audio = spec.get("audio") or {}
    starts = scene_starts(durs, trans)
    lines, warnings = [], []
    for k, sc in enumerate(spec["scenes"]):
        if sc.get("type") == "clip" and sc.get("sound"):
            _, has = probe(resolve(sc["source"]))
            if has is False:
                warnings.append(f"סצנה {k + 1}: sound=true אבל בקליפ אין ערוץ שמע - הסצנה תהיה שקטה")
            lines.append(f"סאונד הקליפ · סצנה {k + 1} · {starts[k]:.1f}-{starts[k] + durs[k]:.1f}ש'")
    for j, seg in enumerate(audio.get("voiceover") or [], start=1):
        dur, _ = probe(resolve(seg["source"]))
        at = seg.get("at", 0)
        span = f"{at:.1f}-{at + dur:.1f}ש' ({dur:.1f}ש')" if dur else f"מ-{at:.1f}ש'"
        lines.append(f"קריינות {j} · {seg['source']} · {span}")
        if dur and at + dur > total + 0.05:
            warnings.append(f"קריינות {j} נגמרת ב-{at + dur:.1f}ש' - אחרי סוף הסרטון ({total:.1f}ש'), והסוף שלה ייחתך")
    music = audio.get("music")
    if music:
        dur, _ = probe(resolve(music["source"]))
        loop = " · מתנגנת שוב מההתחלה" if dur and dur < total else ""
        duck = " · יורדת מתחת לקריינות" if audio.get("voiceover") and music.get("duck", True) else ""
        length = f" ({dur:.1f}ש')" if dur else ""
        lines.append(f"מוזיקה · {music['source']}{length}{loop}{duck}")
        if dur and dur < total:
            warnings.append(f"המוזיקה ({dur:.1f}ש') קצרה מהסרטון ({total:.1f}ש') - עדיף ליצור אותה באורך הסרטון")
    if lines:
        lines.append(f"עוצמה סופית: {audio.get('loudness', DEFAULT_LOUDNESS)} LUFS")
    return lines, warnings


def clip_filter(scene, W, H, fps):
    """מסנן ffmpeg שמתאים קליפ לפריים - אותם fit / focus כמו בסצנת image.
    בקליפ auto = cover (כמו שהיה תמיד), כדי שסרטונים קיימים לא ישתנו.
    contain = הקליפ המלא במרכז, ומאחוריו אותו קליפ מטושטש וכהה מעט - למשל סרטון לרוחב בתוך ריל."""
    tail = f"fps={fps},format=rgb24"
    if scene.get("fit", "auto") == "contain":
        blur = round(max(W, H) * 0.03)
        return (f"split[a][b];"
                f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                f"gblur=sigma={blur},colorchannelmixer=rr=0.75:gg=0.75:bb=0.75[bg];"
                f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];"
                f"[bg][fg]overlay=(W-w)/2:(H-h)/2,{tail}")
    fx, fy = scene.get("focus", (0.5, 0.5))
    return (f"scale={W}:{H}:force_original_aspect_ratio=increase,"
            f"crop={W}:{H}:(iw-ow)*{fx}:(ih-oh)*{fy},{tail}")


def render_scene(scene, ctx, frames, out, ffmpeg):
    W, H, fps = ctx.W, ctx.H, ctx.fps
    overlays = [Overlay(o, ctx) for o in scene.get("overlays", [])]
    enc = subprocess.Popen(
        [ffmpeg, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
         "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
         "-pix_fmt", "yuv420p", str(out)],
        stdin=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    reader, base, last = None, None, None
    if scene["type"] == "clip":
        reader = subprocess.Popen(
            [ffmpeg, "-v", "error", "-ss", str(scene.get("clip_start", 0)), "-t", f"{frames / fps:.3f}",
             "-i", str(ctx.resolve(scene["source"])),
             "-vf", clip_filter(scene, W, H, fps),
             "-f", "rawvideo", "-"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
    else:
        base = build_base(scene, ctx)
    motion = scene.get("motion", "none")
    size = W * H * 3
    try:
        for i in range(frames):
            t = i / fps
            if reader:
                buf = reader.stdout.read(size)
                if len(buf) == size:
                    last = Image.frombytes("RGB", (W, H), buf)
                elif last is None:
                    die(f"הקליפ {scene['source']} לא נקרא", "ודאו שזה קובץ וידאו תקין, ושה-clip_start קטן מאורכו")
                frame = last.copy()  # קליפ קצר מהסצנה - מקפיאים את הפריים האחרון
            else:
                frame = camera(base, motion, i / max(1, frames - 1), W, H)
            for ov in overlays:
                ov.draw(frame, t)
            enc.stdin.write(frame.tobytes())
    except BrokenPipeError:
        pass
    finally:
        enc.stdin.close()
        if reader:
            reader.kill()
    if enc.wait() != 0:
        die("ffmpeg נכשל בקידוד סצנה", enc.stderr.read().decode("utf-8", "ignore").strip()[-300:])


def join_scenes(paths, durs, trans, fps, total, out, ffmpeg, spec, resolve):
    cmd = [ffmpeg, "-v", "error", "-y"]
    for p in paths:
        cmd += ["-i", str(p)]
    audio = audio_graph(spec, durs, trans, total, resolve, len(paths))
    if audio:
        a_inputs, a_parts, a_map = audio
        cmd += a_inputs
    else:
        # פס שמע שקט - יש נגנים שמתנהגים מוזר עם וידאו בלי שמע בכלל
        cmd += ["-f", "lavfi", "-t", f"{total:.3f}", "-i", f"anullsrc=r={SAMPLE_RATE}:cl=stereo"]
        a_parts, a_map = [], f"{len(paths)}:a"
    parts = [f"[{i}:v]fps={fps},settb=AVTB,format=yuv420p,setsar=1[s{i}]" for i in range(len(paths))]
    cur, length = "s0", durs[0]
    for k in range(1, len(paths)):
        name, T = trans[k - 1]
        if name is None:
            parts.append(f"[{cur}][s{k}]concat=n=2:v=1:a=0[x{k}]")
        else:
            parts.append(f"[{cur}][s{k}]xfade=transition={name}:duration={T:.3f}:offset={length - T:.3f}[x{k}]")
        cur, length = f"x{k}", length + durs[k] - T
    cmd += ["-filter_complex", ";".join(parts + a_parts), "-map", f"[{cur}]", "-map", a_map,
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(fps),
            "-c:a", "aac", "-b:a", "192k", "-ar", str(SAMPLE_RATE), "-movflags", "+faststart",
            "-t", f"{total:.3f}", str(out)]
    run(cmd, "חיבור הסצנות")


# ---------- spec ----------

def quick_spec(args):
    sources = [s.strip() for s in args.images.split(",") if s.strip()]
    scenes = []
    for i, src in enumerate(sources):
        is_clip = Path(src).suffix.lower() in VIDEO_EXT
        scene = {"type": "clip" if is_clip else "image", "source": src, "duration": args.seconds}
        if not is_clip:
            scene["motion"] = ("kenburns-in", "kenburns-out")[i % 2]
        overlays = []
        if args.logo:
            # אחרי הסצנה הראשונה הלוגו כבר במקום - בלי הנפשה, כדי שלא יהבהב במעברים
            overlays.append({"kind": "logo", "source": args.logo, "size": "chest",
                             "anim": "fade" if i == 0 else "none", "start": 0.2 if i == 0 else 0})
        if i == 0 and args.headline:
            overlays.append({"kind": "headline", "text": args.headline, "pos": "bottom", "box": "dark",
                             "anim": "slide-up", "start": 0.3})
        if overlays:
            scene["overlays"] = overlays
        scenes.append(scene)
    if args.cta:
        end = [{"kind": "cta", "text": args.cta, "pos": "center", "anim": "pop", "start": 0.3}]
        if args.logo:
            end.insert(0, {"kind": "logo", "source": args.logo, "pos": "top", "size": "medium", "start": 0.1})
        scenes.append({"type": "gradient", "bg": "brand", "bg2": "ink", "duration": 2.5, "overlays": end})
    spec = {"name": args.name, "style": "clean", "transitions": "crossfade", "fps": 30, "audio": None,
            "scenes": scenes}
    if args.palette:
        brand, _, accent = args.palette.partition(",")
        spec["palette"] = {"brand": brand.strip(), "accent": (accent or brand).strip()}
    return spec


def validate(spec, resolve, palette):
    errors, warnings = [], []
    err = errors.append

    def color_ok(value, where):
        try:
            resolve_color(value, palette)
        except ValueError:
            err(f"{where}: צבע לא מוכר '{value}' (HEX כמו #13ABBD, או brand / accent / ink / light)")

    def source_ok(value, where):
        try:
            resolve(value)
        except FileNotFoundError:
            err(f"{where}: הקובץ לא נמצא - {value}")

    if spec.get("style", "clean") not in STYLES:
        err(f"style חייב להיות אחד מ: {', '.join(sorted(STYLES))}")
    if spec.get("transitions", "crossfade") not in TRANSITIONS:
        err(f"transitions חייב להיות אחד מ: {', '.join(TRANSITIONS)}")
    def number_ok(value, lo, hi, where, what):
        if not (isinstance(value, (int, float)) and lo <= value <= hi):
            err(f"{where}: {what} חייב להיות מספר בטווח {lo} עד {hi}")

    audio = spec.get("audio")
    if audio not in (None, False):
        if not isinstance(audio, dict):
            err("audio הוא null, או אובייקט עם voiceover / music / loudness")
        else:
            for j, seg in enumerate(audio.get("voiceover") or [], start=1):
                where = f"audio.voiceover {j}"
                if not isinstance(seg, dict) or not seg.get("source"):
                    err(f"{where}: חסר source")
                    continue
                source_ok(seg["source"], where)
                number_ok(seg.get("at", 0), 0, 600, where, "at")
                number_ok(seg.get("volume", 1.0), 0, 2, where, "volume")
            music = audio.get("music")
            if music is not None:
                if not isinstance(music, dict) or not music.get("source"):
                    err("audio.music: חסר source")
                else:
                    source_ok(music["source"], "audio.music")
                    number_ok(music.get("volume", 0.25), 0, 1, "audio.music", "volume")
                    number_ok(music.get("fade_out", 1.0), 0, 10, "audio.music", "fade_out")
            number_ok(audio.get("loudness", DEFAULT_LOUDNESS), -24, -9, "audio", "loudness")
    fps = spec.get("fps", 30)
    if fps not in (24, 25, 30):
        err("fps חייב להיות 24, 25 או 30")
    if "palette" not in spec:
        warnings.append("ה-spec בלי palette - נעשה שימוש בצבעים ניטרליים. הזינו את צבעי המותג מ-assets/colors.md")
    for k, v in spec.get("palette", {}).items():
        color_ok(v, f"palette.{k}")

    scenes = spec.get("scenes") or []
    if not scenes:
        err("אין סצנות ב-spec (scenes ריק)")
    for n, sc in enumerate(scenes, start=1):
        where = f"סצנה {n}"
        kind = sc.get("type")
        if kind not in SCENE_TYPES:
            err(f"{where}: type חייב להיות אחד מ: {', '.join(sorted(SCENE_TYPES))}")
            continue
        if sc.get("sound") and kind != "clip":
            err(f"{where}: sound רק בסצנת clip - לתמונה ולרקע אין סאונד משלהם")
        if "volume" in sc:
            number_ok(sc["volume"], 0, 2, where, "volume")
        d = sc.get("duration")
        if not isinstance(d, (int, float)) or not 1.0 <= d <= 15:
            err(f"{where}: duration חייב להיות מספר בין 1 ל-15 שניות")
            d = 3.0
        if kind in ("image", "clip"):
            if not sc.get("source"):
                err(f"{where}: חסר source")
            else:
                source_ok(sc["source"], where)
                if kind == "image" and Path(sc["source"]).suffix.lower() in VIDEO_EXT:
                    err(f"{where}: {sc['source']} הוא קובץ וידאו - צריך type: clip")
                if kind == "clip" and resolve(sc["source"]).exists():
                    hdr = hdr_kind(resolve(sc["source"]))
                    if hdr:
                        err(f"{where}: {sc['source']} צולם ב-HDR ({hdr}) ויצא דהוי בעריכה. "
                            f"להמיר קודם: python3 .claude/skills/video-fix/vf.py hdr --client <לקוח> "
                            f"--campaign <קמפיין> --clip {sc['source']} --confirm, "
                            f"ולהשתמש בקובץ מ-footage/fixed/")
        if "crop" in sc:
            box = sc["crop"]
            valid = (kind == "image" and isinstance(box, list) and len(box) == 4
                     and all(isinstance(v, (int, float)) for v in box) and box[0] < box[2] and box[1] < box[3])
            if valid and sc.get("source"):
                try:
                    w, h = Image.open(resolve(sc["source"])).size
                    valid = box[0] >= 0 and box[1] >= 0 and box[2] <= w and box[3] <= h
                except FileNotFoundError:
                    pass
            if not valid:
                err(f"{where}: crop הוא [x0, y0, x1, y1] בפיקסלים, בתוך גבולות התמונה (רק בסצנת image)")
        if "focus" in sc:
            f = sc["focus"]
            if not (isinstance(f, list) and len(f) == 2 and all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in f)):
                err(f"{where}: focus הוא [x, y] - שני מספרים בין 0 ל-1")
        if kind in ("color", "gradient"):
            color_ok(sc.get("bg", "brand"), where)
            if kind == "gradient":
                color_ok(sc.get("bg2", "ink"), where)
        if sc.get("motion", "none") not in MOTIONS:
            err(f"{where}: motion חייב להיות אחד מ: {', '.join(sorted(MOTIONS))}")
        if sc.get("fit", "auto") not in FITS:
            err(f"{where}: fit חייב להיות auto / cover / contain")
        if sc.get("transition", "crossfade") not in TRANSITIONS:
            err(f"{where}: transition חייב להיות אחד מ: {', '.join(TRANSITIONS)}")

        for m, ov in enumerate(sc.get("overlays", []), start=1):
            ow = f"{where}, שכבה {m}"
            k = ov.get("kind")
            if k not in OVERLAY_KINDS:
                err(f"{ow}: kind חייב להיות אחד מ: {', '.join(sorted(OVERLAY_KINDS))}")
                continue
            if k in ("headline", "caption", "cta"):
                if not str(ov.get("text", "")).strip():
                    err(f"{ow}: חסר text")
                elif len(ov["text"]) > 70:
                    warnings.append(f"{ow}: טקסט ארוך ({len(ov['text'])} תווים) - בסרטון קוראים מעט, Meta מעדיפה מעט טקסט")
            if k == "stat" and not str(ov.get("value", "")).strip():
                err(f"{ow}: חסר value")
            if k == "bullets":
                items = ov.get("items")
                if not isinstance(items, list) or not 1 <= len(items) <= 6:
                    err(f"{ow}: items חייב להיות רשימה של 1-6 שורות")
            if k == "bar":
                v = ov.get("value")
                if not isinstance(v, (int, float)) or not 0 <= v <= 100:
                    err(f"{ow}: value חייב להיות מספר בין 0 ל-100")
            if k in ("logo", "image"):
                if not ov.get("source"):
                    err(f"{ow}: חסר source")
                else:
                    source_ok(ov["source"], ow)
            if k == "logo" and ov.get("size", "chest") not in LOGO_SIZES:
                err(f"{ow}: size חייב להיות אחד מ: {', '.join(LOGO_SIZES)}")
            if ov.get("anim", "fade") not in ANIMS:
                err(f"{ow}: anim חייב להיות אחד מ: {', '.join(sorted(ANIMS))}")
            if ov.get("pos", DEFAULT_POS[k]) not in POSITIONS:
                err(f"{ow}: pos חייב להיות אחד מ: {', '.join(sorted(POSITIONS))}")
            if ov.get("box", "none") not in BOXES:
                err(f"{ow}: box חייב להיות אחד מ: {', '.join(sorted(BOXES))}")
            for key in ("x", "y"):
                if key in ov and not (isinstance(ov[key], (int, float)) and 0 <= ov[key] <= 1):
                    err(f"{ow}: {key} הוא שבר מגודל הפריים - מספר בין 0 ל-1")
            for key in ("color", "label_color", "fill", "icon_color"):
                if key in ov:
                    color_ok(ov[key], ow)
            start = ov.get("start", 0.2)
            if not isinstance(start, (int, float)) or not 0 <= start < d:
                err(f"{ow}: start חייב להיות בין 0 לאורך הסצנה ({d} שניות)")
            end = ov.get("end")
            if end is not None and not (isinstance(end, (int, float)) and start < end <= d):
                err(f"{ow}: end חייב להיות אחרי start ולא אחרי סוף הסצנה")
    return errors, warnings


def timeline(spec, fps):
    """אורך כל סצנה בפריימים, המעברים ביניהן, ואורך הסרטון הסופי."""
    scenes = spec["scenes"]
    frames = [round(sc["duration"] * fps) for sc in scenes]
    durs = [f / fps for f in frames]
    trans = []
    for sc in scenes[:-1]:
        key = sc.get("transition", spec.get("transitions", "crossfade"))
        trans.append((TRANSITIONS[key], 0.0 if key == "cut" else TRANSITION_SECONDS))
    total = sum(durs) - sum(T for _, T in trans)
    return frames, durs, trans, total


def default_poster(scene, dur, fps):
    """הרגע הראשון בסצנה הראשונה (מ-0.9 שניות) שבו כל שכבה מוצגת במלואה או עוד לא נכנסה -
    לא באמצע אנימציה ולא בדעיכה. הפוסטר הוא התמונה הממוזערת במודעה, אז הוא חייב להיות נקי."""
    overlays = scene.get("overlays", [])
    t = 0.9
    while t < dur - 0.1:
        visible, clean = False, True
        for o in overlays:
            start = o.get("start", 0.2)
            end = o.get("end")
            if t < start or (end is not None and t >= end):
                continue
            settled = start + (0 if o.get("anim", "fade") == "none" else o.get("dur", 0.6))
            if t < settled or (end is not None and t > end - FADE_OUT_SECONDS):
                clean = False
            visible = True
        if clean and (visible or not overlays):
            return t
        t += 1 / fps
    return min(1.4, dur - 0.1)


# ---------- הרצה ----------

def main():
    global FONT_PATH, FONT_VARIABLE, RAQM

    p = argparse.ArgumentParser(description="עריכת סרטונים למודעות (מושן-גרפיקס). בלי --confirm זה dry-run.")
    p.add_argument("--client", required=True, help="שם תיקיית הלקוח ב-clients/")
    p.add_argument("--campaign", required=True, help="שם תיקיית הקמפיין")
    p.add_argument("--spec", help="קובץ spec (JSON), יחסית לתיקיית הקמפיין - בדרך כלל video/<שם>.json")
    p.add_argument("--images", help="מצב מהיר: רשימת תמונות/קליפים מופרדת בפסיקים, יחסית לתיקיית הקמפיין")
    p.add_argument("--headline", help="מצב מהיר: כותרת על הסצנה הראשונה (מתוך copy.md)")
    p.add_argument("--cta", help="מצב מהיר: טקסט לכרטיס סיום (למשל 'לפרטים והצעת מחיר')")
    p.add_argument("--logo", help="מצב מהיר: קובץ לוגו יחסית לתיקיית הלקוח, למשל assets/logo.png")
    p.add_argument("--palette", help="מצב מהיר: צבע מותג וצבע הדגשה, למשל '#13ABBD,#EA591B'")
    p.add_argument("--seconds", type=float, default=3.0, help="מצב מהיר: אורך כל סצנה (ברירת מחדל 3)")
    p.add_argument("--name", help="בסיס שם הקובץ (ברירת מחדל: name מה-spec)")
    p.add_argument("--format", help="פורמט אחד או כמה מופרדים בפסיקים: " + ", ".join(FORMATS))
    p.add_argument("--confirm", action="store_true", help="בלעדיו לא מרונדר כלום")
    args = p.parse_args()

    # --- תלויות ---
    if Image is None:
        die("Pillow לא מותקן", "pip3 install Pillow python-bidi")
    RAQM = features.check("raqm")
    if not RAQM and get_display is None:
        die("python-bidi לא מותקן - בלעדיו טקסט עברי יוצא הפוך", "pip3 install python-bidi")
    FONT_PATH, FONT_VARIABLE = find_font()
    if not FONT_PATH:
        die("לא נמצא גופן עברי", f"הניחו את Heebo ב-{FONTS_DIR.relative_to(ROOT)}/")
    ffmpeg = shutil.which("ffmpeg")

    safety = read_safety()
    max_seconds = safety.get("maxVideoSecondsPerRun", 60)
    max_videos = safety.get("maxVideosPerRun", 3)

    # --- נתיבים ---
    client_dir = ROOT / "clients" / args.client
    if not client_dir.is_dir():
        existing = sorted(d.name for d in (ROOT / "clients").iterdir() if d.is_dir() and d.name != "_template")
        die(f"לא נמצא לקוח בשם '{args.client}'", f"לקוחות קיימים: {', '.join(existing) or 'אין עדיין'}")
    campaign_dir = client_dir / "campaigns" / args.campaign
    if not campaign_dir.is_dir():
        die(f"לא נמצא קמפיין בשם '{args.campaign}' אצל {args.client}",
            f"צרו את התיקייה clients/{args.client}/campaigns/{args.campaign}/")

    def resolve(rel):
        """קבצים נבדקים קודם בתיקיית הקמפיין (creatives/, footage/) ואז בתיקיית הלקוח (assets/)."""
        for cand in (campaign_dir / rel, client_dir / rel, Path(rel)):
            if cand.is_file():
                return cand
        raise FileNotFoundError(rel)

    # --- spec ---
    if args.spec and args.images:
        die("בוחרים מצב אחד: --spec או --images")
    spec_path = None
    if args.spec:
        spec_path = next((c for c in (campaign_dir / args.spec, ROOT / args.spec) if c.is_file()), None)
        if not spec_path:
            die(f"קובץ ה-spec לא נמצא: {args.spec}", "הנתיב נבדק יחסית לתיקיית הקמפיין")
        try:
            spec = json.loads(spec_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            die(f"ה-spec אינו JSON תקין ({e})", "שימו לב: ב-JSON אין הערות ואין פסיק אחרי האיבר האחרון")
    elif args.images:
        if not args.name:
            die("במצב מהיר חובה --name")
        spec = quick_spec(args)
    else:
        die("חסר קלט", "מוסיפים --spec video/<שם>.json או --images \"creatives/a.png,creatives/b.png\"")

    name = args.name or spec.get("name") or "video"
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", name):
        die(f"שם לא תקין: '{name}'", "אותיות באנגלית, ספרות, מקף וקו תחתון בלבד - למשל promo-a")
    formats = args.format.split(",") if args.format else spec.get("format", "reel")
    formats = [f.strip() for f in ([formats] if isinstance(formats, str) else formats)]
    bad_formats = [f for f in formats if f not in FORMATS]
    if bad_formats:
        die(f"פורמט לא מוכר: {', '.join(bad_formats)}", f"פורמטים קיימים: {', '.join(FORMATS)}")
    fps = spec.get("fps", 30)
    palette = {**DEFAULT_PALETTE, **spec.get("palette", {})}

    errors, warnings = validate(spec, resolve, palette)
    if errors:
        title("ה-spec לא עובר את הבדיקות")
        for e in errors:
            bad(e)
        sys.exit(1)
    frames, durs, trans, total = timeline(spec, fps)
    for k, (_, T) in enumerate(trans):
        if durs[k] <= T + 0.3 or durs[k + 1] <= T + 0.3:
            die(f"סצנה {k + 1} או {k + 2} קצרה מדי בשביל המעבר ביניהן", "האריכו את הסצנה או בחרו transition: cut")

    # --- בלם החירום ---
    if len(formats) > max_videos:
        die(f"ביקשתם {len(formats)} סרטונים, ובלם החירום מתיר עד {max_videos} בהרצה אחת",
            "הקטינו את מספר הפורמטים. להעלאת התקרה - ערכו את maxVideosPerRun ב-config/safety.json בעצמכם")
    if total > max_seconds:
        die(f"הסרטון באורך {total:.1f} שניות, ובלם החירום מתיר עד {max_seconds}",
            "קצרו סצנות. להעלאת התקרה - ערכו את maxVideoSecondsPerRun ב-config/safety.json בעצמכם")

    # --- התנגשות שמות: לא דורסים קריאייטיבים קיימים ---
    out_dir = campaign_dir / "creatives"
    targets = [out_dir / f"{name}-{f}{ext}" for f in formats for ext in (".mp4", ".json", ".jpg")]
    clashes = [t.name for t in targets if t.exists()]
    if clashes:
        die(f"כבר קיימים קבצים בשם: {', '.join(clashes)}", "בחרו --name אחר, או מחקו את הקבצים הישנים ידנית")

    # --- סיכום ---
    title("עריכת סרטון")
    info(f"לקוח:      {args.client} / {args.campaign}")
    info(f"שם:        {name}")
    info(f"פורמטים:   {', '.join(f'{f} ({FORMATS[f][0]}x{FORMATS[f][1]})' for f in formats)}")
    info(f"סגנון:     {spec.get('style', 'clean')} · מעברים: {spec.get('transitions', 'crossfade')} · {fps}fps")
    info(f"אורך:      {total:.1f} שניות (תקרה: {max_seconds})")
    info("סצנות:")
    labels = {"image": "תמונה", "clip": "קליפ", "color": "צבע", "gradient": "גרדיאנט"}
    t0 = 0.0
    for n, sc in enumerate(spec["scenes"]):
        what = sc.get("source") or sc.get("bg", "brand")
        kinds = ", ".join(o["kind"] for o in sc.get("overlays", [])) or "בלי שכבות"
        info(f"  {n + 1}. {t0:4.1f}-{t0 + durs[n]:4.1f}ש'  {labels[sc['type']]} {what} · "
             f"{sc.get('motion', 'none')} · {kinds}")
        t0 += durs[n] - (trans[n][1] if n < len(trans) else 0)
    audio_lines, audio_warnings = audio_summary(spec, durs, trans, total, resolve)
    info("סאונד:" if audio_lines else "סאונד:     שקט (בלי קליפים עם סאונד, קריינות או מוזיקה)")
    for line in audio_lines:
        info(f"  · {line}")
    info(f"יעד:       clients/{args.client}/campaigns/{args.campaign}/creatives/{name}-<פורמט>.mp4")
    for w in warnings + audio_warnings:
        warn(w)
    print()
    info("💰 עלות: $0.00 - העריכה מקומית. יצירת קליפים, קול ומוזיקה עולה כסף בנפרד, במחברים")

    if not ffmpeg:
        if args.confirm:
            die("ffmpeg לא מותקן - בלעדיו אי אפשר לרנדר", "brew install ffmpeg")
        warn("ffmpeg לא מותקן - בלעדיו אי אפשר לרנדר")
        info("🔧 איך מתקנים: brew install ffmpeg")

    if not args.confirm:
        print()
        warn("זו הרצת בדיקה (dry-run) - לא רונדר כלום.")
        info("להרצה אמיתית: אותה פקודה בתוספת --confirm")
        return

    # --- רינדור ---
    out_dir.mkdir(parents=True, exist_ok=True)
    review_dir = campaign_dir / "video"
    review_dir.mkdir(exist_ok=True)
    if args.images:
        saved = review_dir / f"{name}.json"
        if not saved.exists():
            saved.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
            spec_path = saved

    for fmt in formats:
        ctx = Ctx(fmt, fps, palette, resolve)
        title(f"מרנדר {fmt} ({ctx.W}x{ctx.H})")
        with tempfile.TemporaryDirectory() as tmp:
            parts = []
            for n, sc in enumerate(spec["scenes"]):
                info(f"סצנה {n + 1}/{len(spec['scenes'])}...")
                part = Path(tmp) / f"scene-{n}.mp4"
                render_scene(sc, ctx, frames[n], part, ffmpeg)
                parts.append(part)
            mp4 = out_dir / f"{name}-{fmt}.mp4"
            join_scenes(parts, durs, trans, fps, total, mp4, ffmpeg, spec, resolve)

        # פוסטר (גם התמונה הממוזערת למודעה ב-Meta) וגיליון פריימים לבדיקה בעיניים
        poster = out_dir / f"{name}-{fmt}.jpg"
        poster_t = spec.get("poster", default_poster(spec["scenes"][0], durs[0], fps))
        run([ffmpeg, "-v", "error", "-y", "-ss", f"{poster_t:.2f}", "-i", str(mp4), "-frames:v", "1",
             "-q:v", "2", str(poster)], "יצירת הפוסטר")
        sheet = review_dir / f"{name}-{fmt}-sheet.jpg"
        run([ffmpeg, "-v", "error", "-y", "-i", str(mp4), "-vf",
             f"fps={9 / total:.4f},scale={ctx.W // 4}:-2,tile=4x2", "-frames:v", "1", "-q:v", "3", str(sheet)],
            "יצירת גיליון הפריימים")

        meta = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "client": args.client,
            "campaign": args.campaign,
            "name": name,
            "engine": "ffmpeg (editor)",
            "format": fmt,
            "resolution": f"{ctx.W}x{ctx.H}",
            "fps": fps,
            "duration_sec": round(total, 2),
            "style": spec.get("style", "clean"),
            "transitions": spec.get("transitions", "crossfade"),
            "scenes": len(spec["scenes"]),
            "inputs": [s["source"] for s in spec["scenes"] if s.get("source")],
            "spec": str(spec_path.relative_to(ROOT)) if spec_path else None,
            "poster": poster.name,
            "audio": audio_lines,
            "render_cost_usd": 0,
        }
        (out_dir / f"{name}-{fmt}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

        ok(str(mp4.relative_to(ROOT)))
        info(f"פוסטר:  {poster.relative_to(ROOT)}")
        info(f"לבדיקה: {sheet.relative_to(ROOT)}")

    print()
    ok("עלות בפועל: $0.00 (רינדור מקומי)")
    info("להעלאה ל-Meta: מוסיפים ל-plan.json את השדה videos עם הנתיב היחסי, למשל "
         f'"videos": ["creatives/{name}-{formats[0]}.mp4"]')


if __name__ == "__main__":
    main()
