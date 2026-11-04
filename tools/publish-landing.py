#!/usr/bin/env python3
# פרסום דף נחיתה של קמפיין לתיקיית public/ - מה שמוגש ב-https://go.madpesa.co.il. עבודה מקומית בלבד.
#
# למה הכלי הזה קיים:
#   דף נחיתה נבנה ב-clients/<לקוח>/campaigns/<קמפיין>/landing/ (זה ה-master, לא נוגעים בו).
#   כדי שתהיה לו כתובת באינטרנט הוא צריך להגיע ל-public/<slug>/ - התיקייה היחידה שאפליקציית DO
#   "madpesa-go" מגישה (ראו .do/app.yaml ו-docs/landing-hosting.md). הכלי מעתיק רק מה שהדף באמת
#   מפנה אליו, מכווץ תמונות כבדות ל-WebP, מזריק את מזהה הפיקסל, ובודק שהדף מוכן למודעה.
#   אחרי --confirm: commit של public/<slug> ו-push ל-main = פריסה אוטומטית (כדקה).
#
# שימוש:
#   python3 tools/publish-landing.py <קמפיין>                 ← dry-run: מה יועתק, גדלים, אזהרות, הכתובת
#   python3 tools/publish-landing.py <קמפיין> --confirm       ← כותב בפועל ל-public/<slug>/
#   python3 tools/publish-landing.py <קמפיין> --client Madpesa --slug <slug>
#   python3 tools/publish-landing.py <קמפיין> --base-url https://madpesa-go-8mwnt.ondigitalocean.app
#       ← כשהדומיין go.madpesa.co.il עדיין לא ACTIVE: og:url/og:image בעותק המפורסם משוכתבים לכתובת הזמנית.
#         דף המקור תמיד נשאר על הכתובת הקבועה; כשהדומיין יעלה - מפרסמים שוב בלי הדגל.
#
# כמו שאר הכלים: dry-run כברירת מחדל, --confirm מבצע. הכלי לא עושה commit/push ולא קורא ל-doctl.
# המזהה היחיד מ-.env שנכנס לדף הוא META_PIXEL_ID (מזהה ציבורי - חריג מפורש ב-CLAUDE.md), והוא
# מחליף את מציין המקום __META_PIXEL_ID__ רק בעותק המפורסם. הכלי לעולם לא מדפיס אותו.
#
# קודי יציאה: 0 תקין · 1 שגיאה חוסמת · 2 שימוש שגוי

import argparse
import hashlib
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLIENTS_DIR = ROOT / "clients"
PUBLIC_DIR = ROOT / "public"
CANONICAL_URL = "https://go.madpesa.co.il"   # הכתובת הקבועה; דף המקור תמיד כותב אותה ב-og:url / og:image

# רק סוגי קבצים שדף נחיתה צריך. כל השאר (copy.md, plan.json, dotfiles) לעולם לא מתפרסם.
ALLOWED_EXT = {".html", ".css", ".js", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg",
               ".ico", ".mp4", ".webm", ".woff", ".woff2", ".txt"}
CONVERT_EXT = {".png", ".jpg", ".jpeg"}      # מומרים ל-WebP כשהם כבדים
CONVERT_MIN_BYTES = 150 * 1024               # מתחת לזה לא שווה להמיר (לוגו, favicon)
WEBP_QUALITY = 82
BIG_FILE_BYTES = 500 * 1024                  # אזהרה על קובץ מפורסם שעדיין כבד
# שמות שאסור להשתמש בהם כ-slug: DO סורק אוטומטית אחרי חלקם, והשאר קבצי השורש של public/
RESERVED_SLUGS = {"public", "_static", "dist", "build", "index.html", "404.html", "robots.txt"}
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
PIXEL_PLACEHOLDER = "__META_PIXEL_ID__"
# רישום פניות (docs/leads.md): lead.js המשותף יושב ב-clients/<לקוח>/landing-shared/ ומועתק לכל דף;
# __LEAD_ENDPOINT__ מוחלף בכתובת שרת ה-hub מ-.env (LEAD_ENDPOINT) - לא סודית, אבל משתנה עד שהדומיין יעלה.
LEAD_PLACEHOLDER = "__LEAD_ENDPOINT__"
LEAD_DEFAULT = "https://hub.madpesa.co.il/api/lead"
SHARED_DIR_NAME = "landing-shared"

REF_RE = re.compile(r"""(?:src|href)\s*=\s*["']([^"']+)["']""", re.I)
URL_RE = re.compile(r"""url\(\s*["']?([^"')]+)["']?\s*\)""", re.I)
OG_IMAGE_RE = re.compile(r"""<meta\s+property=["']og:image["']\s+content=["']([^"']+)["']""", re.I)
PIXEL_INIT_RE = re.compile(r"""fbq\(\s*['"]init['"]\s*,\s*['"]([^'"]+)['"]""")
LEAD_RE = re.compile(r"""fbq\(\s*['"]track['"]\s*,\s*['"]Lead['"]""")
LEAD_JS_RE = re.compile(r"""<script[^>]+src=["']lead\.js["']""", re.I)
LEAD_CALL_RE = re.compile(r"""window\.madpesaLead""")   # הדפים שומרים אותו במשתנה (var L = window.madpesaLead) ואז קוראים
NOINDEX_RE = re.compile(r"""<meta\s+name=["']robots["'][^>]*noindex""", re.I)


def load_env():
    """טוען .env מהשורש בלי תלות חיצונית - אותה שיטה כמו tools/meta-adset-report.py. לא מדפיס ערכים."""
    env = {}
    env_path = ROOT / ".env"
    if not env_path.exists():
        return env
    for line in env_path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$", line)
        if not m:
            continue
        value = re.sub(r"^[\"']|[\"']$", "", m.group(2))
        if value:
            env[m.group(1)] = value
    return env


def fmt_size(n):
    return f"{n / 1024 / 1024:.1f}MB" if n >= 1024 * 1024 else f"{n / 1024:.0f}KB"


def pick_client(explicit):
    """חוק הניתוב מ-CLAUDE.md: לקוח יחיד = ברירת מחדל; כמה לקוחות = חייבים לציין. לא מנחשים."""
    names = sorted(p.name for p in CLIENTS_DIR.iterdir()
                   if p.is_dir() and not p.name.startswith((".", "_")))
    if explicit:
        if explicit not in names:
            sys.exit(f"❌ אין לקוח בשם '{explicit}' ב-clients/. קיימים: {', '.join(names) or 'אף אחד'}")
        return explicit
    if len(names) == 1:
        return names[0]
    sys.exit(f"❌ יש כמה לקוחות ב-clients/ ({', '.join(names)}) - ציינו --client <שם>. לא מנחשים.")


def is_local_ref(ref):
    r = ref.strip()
    if not r or r.startswith(("#", "/", "data:", "mailto:", "tel:", "javascript:")):
        return False
    return not re.match(r"^[a-z][a-z0-9+.-]*:", r, re.I)   # http:, https: וכו' - חיצוני


def clean_ref(ref):
    return ref.strip().split("#")[0].split("?")[0]


def collect_refs(html, slug):
    """כל הנכסים המקומיים שהדף מפנה אליהם, לפי סדר הופעה. og:image מוחזר בנפרד - הוא נשמר גם כמקור."""
    refs = []
    for rx in (REF_RE, URL_RE):
        for m in rx.finditer(html):
            if is_local_ref(m.group(1)):
                refs.append(clean_ref(m.group(1)))
    og_keep = set()
    prefix = f"{CANONICAL_URL}/{slug}/"
    for m in OG_IMAGE_RE.finditer(html):
        value = m.group(1).strip()
        if value.startswith(prefix):
            name = clean_ref(value[len(prefix):])
            if name:
                refs.append(name)
                og_keep.add(name)
    ordered = []
    for r in refs:
        if r not in ordered:
            ordered.append(r)
    return ordered, og_keep


def try_pillow():
    try:
        from PIL import Image
        return Image
    except ImportError:
        return None


def to_webp(Image, src, dst):
    im = Image.open(src)
    im = im.convert("RGBA") if im.mode in ("P", "LA", "RGBA") else im.convert("RGB")
    im.save(dst, "WEBP", quality=WEBP_QUALITY, method=6)


def to_jpeg(Image, src, dst):
    """JPEG קל ל-og:image (תצוגה מקדימה בוואטסאפ/פייסבוק) - שקיפות הופכת לרקע לבן."""
    im = Image.open(src)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.split()[-1])
        im = bg
    else:
        im = im.convert("RGB")
    im.save(dst, "JPEG", quality=85, optimize=True, progressive=True)


def pixel_status(html, env):
    """מצב הפיקסל בדף. מדפיס רק סטטוס - לעולם לא את המזהה."""
    has_lib = "connect.facebook.net/en_US/fbevents.js" in html
    m = PIXEL_INIT_RE.search(html)
    if not (has_lib and m):
        return "אין פיקסל", True
    page_id, env_id = m.group(1), env.get("META_PIXEL_ID", "")
    if page_id == PIXEL_PLACEHOLDER:
        if env_id:
            return "מציין מקום - יוזרק מ-.env", False
        return "מציין מקום, אבל META_PIXEL_ID חסר ב-.env", True
    if not env_id:
        return "קיים בדף (אין META_PIXEL_ID ב-.env להשוואה)", False
    return ("תואם ל-.env", False) if page_id == env_id else ("לא תואם ל-.env", True)


def rewrite_refs(html, rename):
    """משכתב הפניות src/href/url() בלבד - לא og:image, שחייב להישאר על קובץ המקור."""
    for old, new in rename.items():
        html = re.sub(r"""((?:src|href)\s*=\s*["'])""" + re.escape(old) + r"""(["'])""",
                      lambda m, n=new: m.group(1) + n + m.group(2), html)
        html = re.sub(r"""(url\(\s*["']?)""" + re.escape(old) + r"""(["']?\s*\))""",
                      lambda m, n=new: m.group(1) + n + m.group(2), html)
    return html


def build(src_dir, slug, env, Image, work, base_url):
    """בונה את העותק המפורסם בתוך תיקייה זמנית. מחזיר שורות דוח, אזהרות וקבצים שדולגו."""
    html = (src_dir / "index.html").read_text(encoding="utf-8")
    refs, og_keep = collect_refs(html, slug)
    rows, warnings, rename, og_rename = [], [], {}, {}
    published_names = set()

    for ref in refs:
        p = src_dir / ref
        shared = False
        if ref == "lead.js" and not p.is_file():
            # החריג היחיד ל"רק מתוך landing/": הסניפט המשותף של כל הדפים (clients/<לקוח>/landing-shared/lead.js)
            p, shared = src_dir.parents[2] / SHARED_DIR_NAME / "lead.js", True
        try:
            if not shared:
                p.resolve().relative_to(src_dir.resolve())     # אסור לצאת מ-landing/
        except ValueError:
            warnings.append(f"הפניה מחוץ ל-landing/ דולגה: {ref}")
            continue
        if not p.is_file():
            warnings.append(f"נכס שהדף מפנה אליו חסר: {ref}")
            continue
        ext = p.suffix.lower()
        if ext not in ALLOWED_EXT:
            warnings.append(f"סוג קובץ לא מורשה לפרסום, דולג: {ref}")
            continue
        size = p.stat().st_size
        out_rel, action, after = ref, ("משותף" if shared else "העתקה"), size
        if ext in CONVERT_EXT and size >= CONVERT_MIN_BYTES:
            if Image is None:
                warnings.append(f"Pillow לא מותקן - {ref} ({fmt_size(size)}) מועתק בלי כיווץ (pip install pillow)")
            else:
                out_rel = str(Path(ref).with_suffix(".webp"))
                outp = work / out_rel
                outp.parent.mkdir(parents=True, exist_ok=True)
                to_webp(Image, p, outp)
                after, action = outp.stat().st_size, "→ WebP"
                rename[ref] = out_rel
        if action in ("העתקה", "משותף"):
            outp = work / out_rel
            outp.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, outp)
        rows.append(dict(name=ref, out=out_rel, action=action, before=size, after=after))
        published_names.add(ref)
        if ref in og_keep and ref in rename:
            # og:image לא יכול להצביע על WebP (סורקי תצוגה מקדימה לא תמיד קוראים אותו) - מייצרים JPEG קל במקומו.
            og_out = str(Path(ref).with_suffix(".og.jpg"))
            outp = work / og_out
            to_jpeg(Image, p, outp)
            rows.append(dict(name=ref, out=og_out, action="→ JPEG ל-og", before=size, after=outp.stat().st_size))
            og_rename[ref] = og_out

    new_html = rewrite_refs(html, rename)
    for old, new in og_rename.items():
        new_html = new_html.replace(f"{CANONICAL_URL}/{slug}/{old}", f"{CANONICAL_URL}/{slug}/{new}")
    status, pixel_warn = pixel_status(new_html, env)
    if PIXEL_PLACEHOLDER in new_html and env.get("META_PIXEL_ID"):
        new_html = new_html.replace(PIXEL_PLACEHOLDER, env["META_PIXEL_ID"])
    lead_endpoint = (env.get("LEAD_ENDPOINT") or "").strip() or LEAD_DEFAULT
    if LEAD_PLACEHOLDER in new_html:
        if not env.get("LEAD_ENDPOINT"):
            warnings.append(f"LEAD_ENDPOINT חסר ב-.env - הלידים יישלחו ל-{LEAD_DEFAULT} (הדומיין hub.madpesa.co.il כבר פעיל?)")
        new_html = new_html.replace(LEAD_PLACEHOLDER, lead_endpoint)
    if base_url != CANONICAL_URL:
        # הדומיין הקבוע עוד לא פעיל: og:url / og:image בעותק המפורסם מצביעים לכתובת שבאמת עובדת.
        new_html = new_html.replace(f"{CANONICAL_URL}/{slug}/", f"{base_url}/{slug}/")
    (work / "index.html").write_text(new_html, encoding="utf-8")
    rows.insert(0, dict(name="index.html", out="index.html", action="HTML",
                        before=len(html.encode("utf-8")), after=len(new_html.encode("utf-8"))))

    # בדיקות מוכנות למודעה
    if pixel_warn:
        warnings.append(f"פיקסל Meta: {status} - בלי פיקסל Meta לא תמטב ולא תייחס לידים")
    if not LEAD_RE.search(new_html):
        warnings.append("אין אירוע fbq('track', 'Lead') - הקליק לוואטסאפ/הטופס לא יירשם כליד")
    if not LEAD_JS_RE.search(new_html):
        warnings.append("אין lead.js - הפניות לא יירשמו בטאב הלידים של חדר הצוות (docs/leads.md)")
    elif not LEAD_CALL_RE.search(new_html):
        warnings.append("lead.js נטען אבל הדף לא קורא ל-madpesaLead לפני פתיחת וואטסאפ - הפניות לא יירשמו")
    if not NOINDEX_RE.search(new_html):
        warnings.append("אין <meta name=\"robots\" content=\"noindex\"> - דף קמפיין לא אמור להיות באינדקס של גוגל")
    if not OG_IMAGE_RE.search(new_html):
        warnings.append("אין og:image - שיתוף בוואטסאפ יוצג בלי תמונה")
    for r in rows:
        if r["after"] >= BIG_FILE_BYTES:
            warnings.append(f"קובץ כבד גם אחרי כיווץ: {r['out']} ({fmt_size(r['after'])})")

    skipped = sorted(p.name for p in src_dir.iterdir()
                     if p.is_file() and p.name != "index.html" and p.name not in published_names)
    return rows, warnings, skipped, status, lead_endpoint


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def diff_existing(dst, work):
    """השוואה לעותק שכבר מפורסם - מה חדש, מה השתנה, מה יוסר."""
    if not dst.exists():
        return None
    old = {p.relative_to(dst).as_posix(): sha256(p) for p in dst.rglob("*") if p.is_file()}
    new = {p.relative_to(work).as_posix(): sha256(p) for p in work.rglob("*") if p.is_file()}
    return dict(
        added=sorted(k for k in new if k not in old),
        changed=sorted(k for k in new if k in old and old[k] != new[k]),
        removed=sorted(k for k in old if k not in new),
        same=sum(1 for k in new if k in old and old[k] == new[k]),
    )


def main():
    parser = argparse.ArgumentParser(description="Publish a campaign landing page into public/ (served at go.madpesa.co.il)")
    parser.add_argument("campaign", help="שם תיקיית הקמפיין תחת clients/<לקוח>/campaigns/")
    parser.add_argument("--client", help="שם הלקוח (חובה רק אם יש כמה לקוחות)")
    parser.add_argument("--slug", help="הנתיב בכתובת (ברירת מחדל: שם הקמפיין)")
    parser.add_argument("--confirm", action="store_true", help="לכתוב בפועל ל-public/<slug>/ (בלי זה: dry-run)")
    parser.add_argument("--base-url", help="הכתובת שבה הדף באמת מוגש (ברירת מחדל: go.madpesa.co.il; כשהדומיין לא פעיל - הכתובת הזמנית של DO)")
    args = parser.parse_args()

    client = pick_client(args.client)
    src_dir = CLIENTS_DIR / client / "campaigns" / args.campaign / "landing"
    if not (src_dir / "index.html").is_file():
        sys.exit(f"❌ אין דף נחיתה ב-{src_dir.relative_to(ROOT)}/index.html - ה-landing-builder צריך לבנות אותו קודם.")

    slug = (args.slug or args.campaign).strip().lower()
    if not SLUG_RE.match(slug) or slug in RESERVED_SLUGS:
        sys.exit(f"❌ slug לא תקין: '{slug}'. מותר: אותיות קטנות באנגלית, ספרות ומקפים; ולא אחד מ-{', '.join(sorted(RESERVED_SLUGS))}.")

    env = load_env()
    Image = try_pillow()
    dst = PUBLIC_DIR / slug
    base_url = (args.base_url or CANONICAL_URL).strip().rstrip("/")
    url = f"{base_url}/{slug}/"

    with tempfile.TemporaryDirectory(prefix="publish-landing-") as tmp:
        work = Path(tmp) / slug
        work.mkdir()
        rows, warnings, skipped, status, lead_endpoint = build(src_dir, slug, env, Image, work, base_url)
        if base_url != CANONICAL_URL:
            warnings.append(f"מפורסם בכתובת זמנית ({base_url}). כשהדומיין {CANONICAL_URL} יהיה ACTIVE - לפרסם שוב בלי --base-url")
        before, after = sum(r["before"] for r in rows), sum(r["after"] for r in rows)

        mode = "פרסום" if args.confirm else "DRY-RUN (שום דבר לא נכתב)"
        print(f"\n=== {mode} · {client} / {args.campaign} → public/{slug}/ ===")
        print(f"מקור: {src_dir.relative_to(ROOT)}\n")
        for r in rows:
            arrow = f"{fmt_size(r['before'])} → {fmt_size(r['after'])}" if r["before"] != r["after"] else fmt_size(r["after"])
            print(f"  {r['action']:<16} {r['out']:<34} {arrow}")
        print(f"\n  סה\"כ: {fmt_size(before)} → {fmt_size(after)}  ({len(rows)} קבצים)")
        if skipped:
            print(f"  דולג (לא מוזכר בדף או סוג לא מורשה): {', '.join(skipped)}")
        print(f"  פיקסל Meta: {status}")
        print(f"  לידים: נשלחים ל-{lead_endpoint}")

        diff = diff_existing(dst, work)
        if diff:
            print(f"\n  לעומת העותק המפורסם: {len(diff['added'])} חדשים · {len(diff['changed'])} השתנו · "
                  f"{len(diff['removed'])} יוסרו · {diff['same']} ללא שינוי")
            for k in diff["removed"]:
                print(f"    - יוסר: {k}")

        if warnings:
            print("\n⚠️  אזהרות:")
            for w in warnings:
                print(f"   - {w}")

        print(f"\n🌐 הכתובת החיה: {url}")

        if not args.confirm:
            print("\nזה היה dry-run. לפרסום בפועל - אותה פקודה עם --confirm (אחרי אישור המשתמש).")
            return
        if dst.exists():
            shutil.rmtree(dst)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(work, dst)

    print(f"\n✅ נכתב ל-public/{slug}/. הצעד הבא (באישור המשתמש):")
    print(f"   git add public/{slug} && git commit -m \"פרסום דף נחיתה: {slug}\" && git push")
    print("   ה-push ל-main הוא הפריסה (כדקה). לבדוק בכתובת החיה אחרי שה-deploy ב-DO הסתיים.")


if __name__ == "__main__":
    main()
