# tools — סקריפטים שמבצעים פעולות אמיתיות

## התקנה

```bash
pip install -r tools/requirements.txt
cp .env.example .env   # ואז למלא את המפתחות
```

## הרשאות — חשוב

| סקריפט | סוג | דורש אישור מתן? |
|---|---|---|
| `meta/get_insights.py` | קריאה | ❌ לא |
| `meta/create_campaign.py` | כתיבה | ✅ כן, כל הרצה |
| `meta/upload_creative.py` | כתיבה | ✅ כן, כל הרצה |
| `ai/generate_image.py` | יצירה מקומית | ❌ לא (עולה כסף ב-API, להודיע) |

כל סקריפט כתיבה תומך ב-`--dry-run` שמדפיס מה היה קורה בלי לבצע. **תמיד להריץ dry-run קודם.**

## שימוש

```bash
# קריאת ביצועים (בטוח)
python tools/meta/get_insights.py --business needbak --days 7

# יצירת קמפיין — תמיד dry-run קודם!
python tools/meta/create_campaign.py --business needbak --dry-run --config path/to/campaign.json
python tools/meta/create_campaign.py --business needbak --config path/to/campaign.json

# יצירת תמונה
python tools/ai/generate_image.py --prompt "..." --out clients/<עסק>/campaigns/<קמפיין>/creatives/
```

## מצב פיתוח

הסקריפטים כרגע **שלד** — המבנה, ה-CLI וה-guardrails קיימים; הלוגיקה מול ה-API מסומנת ב-`TODO`.
להשלמה צריך credentials אמיתיים של Meta (System User token + ad account IDs של needbak ומדפסה).
