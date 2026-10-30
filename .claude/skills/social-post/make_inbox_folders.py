#!/usr/bin/env python3
# תיקיות בתיבת החומרים לכל פוסט בתוכנית החודשית - כדי שמתן ישייך חומרים מהסדנה למקום הנכון.
# רץ אחרי שמתן אישר את התוכנית (בראש הקובץ "✅ אושר"). מקומי בלבד, $0, לא נוגע ב-git או ב-Meta.
#
# שימוש:
#   python3 .claude/skills/social-post/make_inbox_folders.py clients/Madpesa/organic/plan-2026-11.md
#   python3 .claude/skills/social-post/make_inbox_folders.py <plan> --force     ← גם לפני אישור (לבדיקה)
#
# נוצר בתוך clients/<לקוח>/inbox/:
#   <YYYY-MM>/<dd-mm> <נושא קצר>/מה-צריך.txt   ← תיקייה לכל פוסט, ובה מה לצלם (מעמודת "תמונה" בתוכנית)
#   <YYYY-MM>/כללי/                            ← חומר מהחודש שעוד לא שייך לפוסט
#   references/                                ← מודעות שמתן אהב (קבצים בשם reference-...), ליעל
# הרצה חוזרת לא מוחקת ולא דורסת כלום - רק משלימה מה שחסר.

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BAD_CHARS = re.compile(r'[\\/:*?"<>|`]')


def short_topic(topic, words=5):
    """הנושא עד הנקודתיים הראשונות, עד 5 מילים, בלי תווים שאסורים בשם תיקייה."""
    head = re.split(r"[:(]", topic, 1)[0].strip()
    head = re.sub(r"\*\*|https?://\S+", "", head)
    return BAD_CHARS.sub("", " ".join(head.split()[:words])).strip(" .-")


def parse_plan(text):
    """שורות הטבלה תחת '## לוח החודש': מחזיר (יום, חודש, נושא, מה-צריך-לתמונה)."""
    body = text.split("## לוח החודש", 1)[-1].split("\n## ", 1)[0]
    rows = []
    for line in body.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 7:
            continue
        m = re.search(r"(\d{1,2})/(\d{1,2})", cells[1])
        if not m:
            continue
        rows.append((int(m.group(1)), int(m.group(2)), cells[2], cells[6]))
    return rows


def main():
    ap = argparse.ArgumentParser(description="תיקיות בתיבת החומרים לפי התוכנית החודשית")
    ap.add_argument("plan")
    ap.add_argument("--force", action="store_true", help="ליצור גם לפני שהתוכנית אושרה")
    args = ap.parse_args()
    plan = Path(args.plan).resolve()
    m = re.match(r"plan-(\d{4})-(\d{2})\.md$", plan.name)
    if not plan.exists() or not m:
        sys.exit("❌ צריך נתיב ל-plan-YYYY-MM.md קיים.")
    text = plan.read_text(encoding="utf-8")
    if "✅ אושר" not in text[:400] and not args.force:
        sys.exit("⏳ התוכנית עוד לא אושרה ע\"י מתן - התיקיות נוצרות רק אחרי אישור (או --force לבדיקה).")
    client_dir = plan.parents[1]
    inbox = client_dir / "inbox"
    month = inbox / f"{m.group(1)}-{m.group(2)}"
    made = []
    for folder in (month / "כללי", inbox / "references", inbox / "used"):
        if not folder.exists():
            folder.mkdir(parents=True)
            made.append(folder)
    for day, mon, topic, need in parse_plan(text):
        folder = month / f"{day:02d}-{mon:02d} {short_topic(topic)}"
        if not folder.exists():
            folder.mkdir(parents=True)
            made.append(folder)
        note = folder / "מה-צריך.txt"
        if not note.exists():
            clean = re.sub(r"\*\*|`", "", need)
            note.write_text(f"{topic}\n\nמה צריך לצלם / לשלוח:\n{clean}\n", encoding="utf-8")
    for f in made:
        print(f"📁 {f.relative_to(ROOT)}")
    print(f"✅ {len(made)} תיקיות חדשות" if made else "✅ הכל כבר קיים - לא נוצר כלום")


if __name__ == "__main__":
    main()
