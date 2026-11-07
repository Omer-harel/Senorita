#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
יצירת תמונות למודעות מול ה-API של OpenAI (GPT Image 2.5).

בלי --confirm זה dry-run: מדפיס מה עומד להיווצר וכמה זה יעלה, ולא מוציא שקל.
ספריות תקן בלבד - אין מה להתקין.

דוגמה:
  python3 .claude/skills/generate-image/generate_image.py \
      --client Madpesa --campaign gibush-hitech --name hook-a \
      --prompt "two colleagues laughing in a sunlit office" --format feed --n 3
"""

import argparse
import base64
import http.client
import json
import mimetypes
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

# .claude/skills/generate-image/generate_image.py  ->  שורש הפרויקט
ROOT = Path(__file__).resolve().parents[3]

API_BASE = "https://api.openai.com/v1"
TIMEOUT_SECONDS = 180  # התיעוד מזהיר שפרומפט מורכב לוקח עד 2 דקות

MODEL_FINAL = "gpt-image-2.5-sunburst"
MODEL_DRAFT = "gpt-image-2.5-flare"

FORMATS = {
    "feed": "1024x1024",
    "story": "1024x1536",
    "landscape": "1536x1024",
}

# טוקני פלט לתמונת 1024x1024 לכל רמת איכות. העלות: $30 למיליון טוקני פלט.
# זו הערכה - המספר האמיתי מגיע מ-usage.output_tokens שבתשובה.
QUALITY_TOKENS = {"low": 196, "medium": 439, "high": 1756, "xhigh": 3122, "max": 7024}
USD_PER_OUTPUT_TOKEN = 30.0 / 1_000_000
BASE_PIXELS = 1024 * 1024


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


# ---------- קריאת .env ו-safety.json ----------

def load_env():
    """קורא .env ומזין ל-process env. משקף את tools/lib/env.js - לא דורס ערכים קיימים."""
    env_file = ROOT / ".env"
    if not env_file.exists():
        return False
    pattern = re.compile(r"^\s*([A-Z0-9_]+)\s*=\s*(.*?)\s*$")
    for line in env_file.read_text(encoding="utf-8").splitlines():
        m = pattern.match(line)
        if not m:
            continue
        key, value = m.group(1), m.group(2).strip("'\"")
        os.environ.setdefault(key, value)
    return True


def read_safety():
    path = ROOT / "config" / "safety.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        die(f"config/safety.json לא נקרא ({e})", "שחזרו את הקובץ מה-Starter")


# ---------- עלות ----------

def estimate_cost(quality, size, n):
    width, height = (int(x) for x in size.split("x"))
    size_factor = (width * height) / BASE_PIXELS
    tokens = QUALITY_TOKENS.get(quality, QUALITY_TOKENS["high"]) * size_factor
    return tokens * USD_PER_OUTPUT_TOKEN * n


def actual_cost(usage):
    return (usage or {}).get("output_tokens", 0) * USD_PER_OUTPUT_TOKEN


# ---------- HTTP ----------

def post_json(path, payload, api_key):
    req = urllib.request.Request(
        f"{API_BASE}{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    return _send(req)


def post_multipart(path, fields, files, api_key):
    """files = [(field_name, Path), ...]. אסור להגדיר Content-Type ידנית בלי ה-boundary."""
    boundary = "----campaignmachine" + uuid4().hex
    body = bytearray()

    for key, value in fields.items():
        body += f"--{boundary}\r\n".encode()
        body += f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode()
        # כל ערך ב-multipart חייב להיות מחרוזת - אין טיפוס מספר
        body += str(value).encode("utf-8") + b"\r\n"

    for field_name, file_path in files:
        ctype = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
        body += f"--{boundary}\r\n".encode()
        body += (
            f'Content-Disposition: form-data; name="{field_name}"; '
            f'filename="{file_path.name}"\r\n'
        ).encode()
        body += f"Content-Type: {ctype}\r\n\r\n".encode()
        body += file_path.read_bytes() + b"\r\n"

    body += f"--{boundary}--\r\n".encode()

    return _send_multipart(path, bytes(body), {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": f"multipart/form-data; boundary={boundary}",
    })


def _send_multipart(path, body, headers):
    """שליחה ב-http.client ולא ב-urllib (06/11/2026): כש-OpenAI דוחה בקשת עריכה מוקדם (למשל מסכה לא תקינה)
    הוא סוגר את החיבור באמצע ההעלאה, ו-urllib מאבד את התשובה ומדווח רק "Broken pipe".
    כאן ממשיכים לקרוא את התשובה גם אחרי שבירת השליחה, כדי לראות את הודעת השגיאה האמיתית."""
    host = API_BASE.split("://", 1)[1].split("/", 1)[0]
    prefix = "/" + API_BASE.split("://", 1)[1].split("/", 1)[1]
    conn = http.client.HTTPSConnection(host, timeout=TIMEOUT_SECONDS)
    send_broke = None
    try:
        try:
            conn.request("POST", prefix + path, body=body, headers=headers)
        except (BrokenPipeError, ConnectionResetError) as e:
            send_broke = e   # ייתכן שהשרת כבר ענה - מנסים לקרוא
        try:
            res = conn.getresponse()
        except Exception as e:
            reason = send_broke or e
            die(f"אין תקשורת עם OpenAI ({reason})",
                "החיבור נסגר בלי תשובה. בדקו חיבור אינטרנט (ושאין דף כניסה של Wi-Fi) ונסו שוב")
        raw = res.read().decode("utf-8", "replace")
        if res.status >= 400:
            detail = ""
            try:
                detail = json.loads(raw).get("error", {}).get("message", "")
            except Exception:
                detail = raw[:300]
            fixes = {
                401: "המפתח ב-.env לא תקין או חלקי. הריצו npm run doctor",
                429: "חריגת קצב או מכסה. המתינו דקה ונסו שוב, או בדקו את יתרת החשבון ב-OpenAI",
                400: "בדקו את הפרמטרים (מסכה: PNG עם אלפא באותו גודל כמו התמונה הראשונה) ואת הפרומפט",
            }
            note = " (השרת סגר את החיבור באמצע ההעלאה)" if send_broke else ""
            die(f"OpenAI החזיר שגיאה (HTTP {res.status}){note}{': ' + detail if detail else ''}",
                fixes.get(res.status, "בדקו את הפרומפט והפרמטרים ונסו שוב"))
        return json.loads(raw)
    finally:
        conn.close()


def _send(req):
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as res:
            return json.loads(res.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = json.loads(e.read().decode("utf-8")).get("error", {}).get("message", "")
        except Exception:
            pass
        fixes = {
            401: "המפתח ב-.env לא תקין או חלקי. הריצו npm run doctor",
            429: "חריגת קצב או מכסה. המתינו דקה ונסו שוב, או בדקו את יתרת החשבון ב-OpenAI",
            400: "נסחו את הפרומפט מחדש - בלי אלימות, דמויות מפורסמות או מותגים מוגנים",
        }
        die(f"OpenAI החזיר שגיאה (HTTP {e.code}){': ' + detail if detail else ''}",
            fixes.get(e.code, "בדקו את הפרומפט והפרמטרים ונסו שוב"))
    except urllib.error.URLError as e:
        die(f"אין תקשורת עם OpenAI ({e.reason})", "בדקו חיבור אינטרנט ונסו שוב")


# ---------- הרצה ----------

def main():
    p = argparse.ArgumentParser(
        description="יצירת תמונות למודעות מול OpenAI. בלי --confirm זה dry-run."
    )
    p.add_argument("--client", required=True, help="שם תיקיית הלקוח ב-clients/")
    p.add_argument("--campaign", required=True, help="שם תיקיית הקמפיין")
    p.add_argument("--prompt", required=True, help="תיאור התמונה (באנגלית - המודל מבין אותה הכי טוב)")
    p.add_argument("--name", default="ad", help="בסיס שם הקובץ (ברירת מחדל: ad)")
    p.add_argument("--format", choices=sorted(FORMATS), default="feed")
    p.add_argument("--size", help="גודל מפורש, גובר על --format")
    p.add_argument("--quality", choices=sorted(QUALITY_TOKENS), default="high")
    p.add_argument("--n", type=int, default=1, help="כמה תמונות (1-10)")
    p.add_argument("--draft", action="store_true", help="מודל מהיר לסבב רעיונות")
    p.add_argument("--ref", action="append", default=[],
                   help="קובץ רפרנס (לוגו/סגנון), יחסית לתיקיית הלקוח. ניתן לחזור עד 16 פעמים")
    p.add_argument("--transparent", action="store_true", help="רקע שקוף")
    p.add_argument("--mask", help="מסכת עריכה (PNG עם ערוץ אלפא, באותו גודל כמו ה---ref הראשון), יחסית לתיקיית הלקוח. "
                                  "שקוף = האזור שמצויר מחדש. דורש --ref. נוסף 06/11/2026 לבקשת מתן (caps-madpesa)")
    p.add_argument("--confirm", action="store_true", help="בלעדיו לא נוצר כלום")
    args = p.parse_args()

    safety = read_safety()
    max_images = safety.get("maxImagesPerRun", 4)
    max_cost = safety.get("maxImageCostUsd", 1.0)

    # --- נתיבים ---
    client_dir = ROOT / "clients" / args.client
    if not client_dir.is_dir():
        existing = sorted(d.name for d in (ROOT / "clients").iterdir()
                          if d.is_dir() and d.name != "_template")
        die(f"לא נמצא לקוח בשם '{args.client}'",
            f"לקוחות קיימים: {', '.join(existing) if existing else 'אין עדיין'}")

    campaign_dir = client_dir / "campaigns" / args.campaign
    if not campaign_dir.is_dir():
        die(f"לא נמצא קמפיין בשם '{args.campaign}' אצל {args.client}",
            f"צרו את התיקייה clients/{args.client}/campaigns/{args.campaign}/")

    out_dir = campaign_dir / "creatives"
    size = args.size or FORMATS[args.format]
    model = MODEL_DRAFT if args.draft else MODEL_FINAL

    # --- בלם החירום ---
    if args.n < 1 or args.n > 10:
        die(f"--n חייב להיות בין 1 ל-10 (ביקשתם {args.n})")

    if args.n > max_images:
        die(f"ביקשתם {args.n} תמונות, ובלם החירום מתיר עד {max_images} בהרצה אחת",
            f"הקטינו ל---n {max_images}. להעלאת התקרה - ערכו את maxImagesPerRun "
            f"ב-config/safety.json בעצמכם")

    est = estimate_cost(args.quality, size, args.n)
    if est > max_cost:
        die(f"העלות המשוערת ${est:.2f} חורגת מתקרת ${max_cost:.2f} שבבלם החירום",
            "הקטינו את --n או את --quality. להעלאת התקרה - ערכו את maxImageCostUsd "
            "ב-config/safety.json בעצמכם")

    # --- רפרנסים ---
    ref_paths = []
    for ref in args.ref:
        ref_path = (client_dir / ref) if not Path(ref).is_absolute() else Path(ref)
        if not ref_path.is_file():
            die(f"קובץ הרפרנס לא נמצא: {ref}",
                f"הנתיב נבדק יחסית ל-clients/{args.client}/ - ודאו שהקובץ קיים שם")
        ref_paths.append(ref_path)
    if len(ref_paths) > 16:
        die(f"מותר עד 16 קבצי רפרנס (נשלחו {len(ref_paths)})")

    # --- מסכה (עריכה של אזור אחד בלבד) ---
    mask_path = None
    if args.mask:
        if not ref_paths:
            die("--mask דורש --ref: המסכה חלה על הרפרנס הראשון", "הוסיפו --ref עם התמונה שעורכים")
        mask_path = (client_dir / args.mask) if not Path(args.mask).is_absolute() else Path(args.mask)
        if not mask_path.is_file() or mask_path.suffix.lower() != ".png":
            die(f"קובץ המסכה לא נמצא או שאינו PNG: {args.mask}",
                "המסכה חייבת להיות PNG עם ערוץ אלפא, יחסית ל-clients/" + args.client + "/")

    # --- התנגשות שמות: לא דורסים קריאייטיבים קיימים ---
    targets = [out_dir / f"{args.name}-{i}.png" for i in range(1, args.n + 1)]
    clashes = [t.name for t in targets if t.exists()]
    if clashes:
        die(f"כבר קיימים קבצים בשם: {', '.join(clashes)}",
            "בחרו --name אחר, או מחקו את הקבצים הישנים ידנית")

    # --- סיכום ---
    title("יצירת קריאייטיבים")
    info(f"לקוח:      {args.client} / {args.campaign}")
    info(f"מודל:      {model}{'  (טיוטה מהירה)' if args.draft else ''}")
    info(f"גודל:      {size} ({args.format})")
    info(f"איכות:     {args.quality}")
    info(f"כמות:      {args.n}")
    if ref_paths:
        info(f"רפרנסים:   {', '.join(r.name for r in ref_paths)}  (עריכה)")
    if args.transparent:
        info("רקע:       שקוף")
    if mask_path:
        info(f"מסכה:      {mask_path.name}  (רק האזור השקוף בה מצויר מחדש)")
    info(f"יעד:       clients/{args.client}/campaigns/{args.campaign}/creatives/")
    info(f"פרומפט:    {args.prompt[:120]}{'...' if len(args.prompt) > 120 else ''}")
    print()
    info(f"💰 עלות משוערת: ${est:.3f}  (התקרה: ${max_cost:.2f})")

    if not args.confirm:
        print()
        warn("זו הרצת בדיקה (dry-run) - לא נוצר כלום ולא חויב שקל.")
        info("להרצה אמיתית: אותה פקודה בתוספת --confirm")
        return

    # --- מפתח ---
    load_env()
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        die("OPENAI_API_KEY לא מוגדר",
            "הוסיפו את השורה OPENAI_API_KEY=... לקובץ .env, ואז npm run doctor")

    # --- יצירה ---
    print()
    info(f"מייצר {args.n} תמונות... (פרומפט מורכב יכול לקחת עד 2 דקות)")

    common = {
        "model": model,
        "prompt": args.prompt,
        "size": size,
        "quality": args.quality,
        "n": args.n,
        "output_format": "png",
    }
    if args.transparent:
        common["background"] = "transparent"

    if ref_paths:
        fields = {k: str(v) for k, v in common.items()}  # multipart: הכל מחרוזות
        files = [("image[]", r) for r in ref_paths]
        if mask_path:
            files.append(("mask", mask_path))
        resp = post_multipart("/images/edits", fields, files, api_key)
    else:
        resp = post_json("/images/generations", common, api_key)

    out_dir.mkdir(parents=True, exist_ok=True)
    spent = actual_cost(resp.get("usage"))

    print()
    for idx, item in enumerate(resp.get("data", []), start=1):
        b64 = item.get("b64_json")
        if not b64:
            # מודלי GPT Image תמיד מחזירים base64 - אם הגענו לכאן משהו חריג קרה
            bad(f"תמונה {idx}: התשובה הגיעה בלי תוכן תמונה, מדלג")
            continue

        png_path = out_dir / f"{args.name}-{idx}.png"
        png_path.write_bytes(base64.b64decode(b64))

        meta = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "client": args.client,
            "campaign": args.campaign,
            "model": model,
            "prompt": args.prompt,
            "size": size,
            "quality": args.quality,
            "endpoint": "images/edits" if ref_paths else "images/generations",
            "references": [r.name for r in ref_paths],
            "output_tokens_total": (resp.get("usage") or {}).get("output_tokens"),
            "run_cost_usd": round(spent, 4),
            "images_in_run": args.n,
        }
        (out_dir / f"{args.name}-{idx}.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        rel = png_path.relative_to(ROOT)
        ok(f"{rel}")

    print()
    if spent:
        ok(f"עלות בפועל: ${spent:.4f}")
    info("להעלאה ל-Meta: עדכנו את images ב-plan.json לנתיבים היחסיים, למשל "
         f'"creatives/{args.name}-1.png"')


if __name__ == "__main__":
    main()
