---
name: campaign-hub
description: בונה ומעדכן את דף הבית של מכונת הקמפיינים - דף פנימי אחד שמרכז את כל הקמפיינים של הלקוח (סטטוס, קריאייטיב סופי, דף נחיתה חי, תוצאות), לוח התוכן האורגני, הדוחות, ההוצאות מול התקרות והצוות. השתמש בסקיל הזה בסוף כל עבודה על קמפיין (פרסום דף, קריאייטיב חדש, דוח, שינוי סטטוס), וכשהמשתמש מבקש "דף הבית", "הדשבורד" או "תעדכן את המרכז".
---

# דף הבית של מכונת הקמפיינים

**הקובץ:** `clients/<לקוח>/hub/index.html` - **מקומי בלבד.** נפתח בדפדפן כקובץ (לחיצה כפולה / דף הבית של הדפדפן), בלי שרת.
**לעולם לא ב-`public/`** - שם כל דבר מתפרסם לכל העולם ב-push, והדף מכיל הוצאות, תקציבים ותוכניות.

## מקור הנתונים: `campaign.json` בכל תיקיית קמפיין
רק קמפיין שיש בו `campaign.json` מוצג. ספריות תמונות (`hats-catalog`, `agents-explainer`) - בלי הקובץ, בכוונה.

```json
{
  "name": "שם בעברית",
  "status": "running | organic | paused | draft | off",
  "status_label": "רץ / אורגני מתוזמן / PAUSED / טיוטה / כובה",
  "status_note": "משפט הקשר",
  "destination": "whatsapp | landing | website",
  "destination_label": "וואטסאפ / דף נחיתה / אתר מדפסה",
  "dates": {"start": "YYYY-MM-DD", "end": "YYYY-MM-DD"},
  "budget": "טקסט חופשי",
  "landing_slug": "slug או null",
  "final_creatives": [{"label": "שם תיאורי", "path": "creatives/...", "video": "אופציונלי"}],
  "copy": "copy.md",
  "organic": "organic/posts.md (אופציונלי)",
  "organic_guide": "organic/publish-guide.md (אופציונלי)",
  "results": "שורה אחת",
  "next_step": "שורה אחת",
  "updated": "YYYY-MM-DD"
}
```
- **שמות תיאוריים** למודעות ("המטבחון"), לא "A/B" בלבד.
- **אסור** לכתוב בקובץ מזהי חשבון מודעות, Meta IDs, טוקנים או ערכים מ-`.env`.

## מתי ואיך מעדכנים
1. עדכן את `campaign.json` של הקמפיין (סטטוס, תוצאה, צעד הבא, קריאייטיב סופי, `updated`).
2. הרץ:
   ```bash
   python3 .claude/skills/campaign-hub/build_hub.py
   ```
3. קמפיין חדש - צור לו `campaign.json` כבר כשנפתחת התיקייה (סטטוס `draft`).

## מה המחולל קורא (אוטומטית)
- `public/<slug>/index.html` - האם הדף חי, והכתובת מ-`og:url`.
- `reports/*.html` - רשימת הדוחות.
- `organic/posts.md` - טבלת "לוח פרסום מוצע" ו"**תמונה:**" בכל "## פוסט N".
- קבצי ה-JSON שליד הקריאייטיבים - עלות: `run_cost_usd / images_in_run` (אחרת נספר כפול), ו-`render_cost_usd` לווידאו.
- `logs/media-ledger.jsonl` - קרדיטים החודש מול `maxRunwayCreditsPerMonth` / `maxElevenLabsCreditsPerMonth`.
- `config/safety.json`, `.claude/agents/*.md` ("קוראים לך X").

המחולל לא קורא את `.env` ולא נוגע ב-`tools/`. ספריית התקן של Python בלבד.
