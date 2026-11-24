---
name: video-fix
description: תיקון צילומים גולמיים מהטלפון לפני העריכה - המרת וידאו HDR מהאייפון ל-SDR (אחרת יוצא דהוי ואפור), ייצוב צילום רועד, ושינוי מהירות בתוך קליפ (הילוך איטי / מהיר). מקומי, $0, רק דרך vf.py. השתמש בסקיל הזה כשצילום אמיתי מגיע לעריכה ב-generate-video, וכש-generate-video עוצר על קליפ HDR.
---

# תיקון צילומים (video-fix)

**מה זה:** שלב הכנה לפני `generate-video`. לוקח קליפ מ-`footage/`, מתקן אותו, וכותב עותק ל-`footage/fixed/`. המקור לא נדרס אף פעם. **עלות: $0**, הכל מקומי.

**מה זה לא:** לא עריכה, לא כתוביות, לא טקסט ולא סאונד. את כל אלה עושים ב-`generate-video` (ומושן ב-`hyperframes-video`). מאחורי הסקיל עומדים שלושה כלים מתוך ffmpeg-skill (kajisho5, MIT, עותק נעול ב-`vendor/`), ו-`vf.py` חוסם את כל השאר. ההכרעות: `docs/video-fix.md`.

## מתי

| מצב | פקודה |
|---|---|
| חומר חדש נכנס לקמפיין | `scan` - תמיד, לפני שכותבים spec |
| `scan` או `generate-video` מסמנים HDR | `hdr` |
| צילום מהיד רועד (לא תנועת מצלמה מכוונת) | `stabilize` |
| רוצים הילוך איטי ברגע המעניין, או לקצר קטע משעמם | `speed` |

**סדר כשצריך כמה:** `hdr` ← `stabilize` ← `speed`. כל שלב לוקח את הקובץ מ-`footage/fixed/` של הקודם.

## פקודות

```bash
# קריאה בלבד: כל הקליפים בקמפיין, גודל, אורך, ומי ב-HDR
python3 .claude/skills/video-fix/vf.py scan --client liraz-swisa --campaign vitrina-reel

# בלי --confirm = dry-run. עם --confirm כותב ל-footage/fixed/<שם>-sdr.mp4
python3 .claude/skills/video-fix/vf.py hdr --client liraz-swisa --campaign vitrina-reel --clip footage/IMG_1.mov --confirm

# ייצוב. עובד על עותק 1080 (גודל הריל), כ-25 שניות לקליפ של 8 שניות. --full-res = 4K, פי 10 יותר זמן
python3 .claude/skills/video-fix/vf.py stabilize --client liraz-swisa --campaign vitrina-reel --clip footage/IMG_2.mov --confirm
#   --tripod  מצלמה שהייתה אמורה לעמוד במקום - נועל את הפריים לגמרי
#   --zoom 5  הגדלה קלה כדי להסתיר שוליים שזזים
#   --strength 1-10  כמה רועד המקור

# מהירות: מקטעים שמכסים את כל הקליפ, START-END:FACTOR. 1 = רגיל, 0.4 = הילוך איטי, 2 = כפול. טווח 0.25-4
python3 .claude/skills/video-fix/vf.py speed --client liraz-swisa --campaign vitrina-reel --clip footage/IMG_3.mov \
  --segment 0-3:1 --segment 3-5:0.4 --segment 5-8:2 --confirm
```

אחרי כל `--confirm` מודפסת השורה לשים ב-spec: `"source": "footage/fixed/<שם>.mp4"`. פלט קיים לא נדרס בלי `--replace`.

## כללים

- **dry-run קודם** גם כאן, כמו בכל המכונה. זה בחינם, אבל מתן רואה מה עומד לקרות.
- **להסתכל בעיניים** על התוצאה לפני שהיא נכנסת לעריכה (פריימים מ-`generate-video`). ייצוב לא מציל צילום רועד מאוד, ובהילוך איטי חזק מ-0.4 התנועה נראית קופצנית.
- **הסאונד בהילוך איטי משתנה גם הוא.** בדרך כלל עדיף `"sound": false` על הקליפ ב-spec, עם מוזיקה מעליו.
- **באייפון יש שני ערוצי שמע.** הכלי שומר את הרגיל ומדפיס הודעה. זה בסדר.
- `footage/fixed/` לא נכנס ל-git (כמו שאר חומרי הגלם). אפשר לבנות אותו מחדש מהמקור בכל רגע.

## מה צריך במק

`brew install uv ffmpeg-full` (הותקנו 24/11/2026). `vf.py` מריץ Python 3.12 דרך uv ואת `ffmpeg-full` רק להרצה הזו. ה-`python3` (3.9) וה-`ffmpeg` הרגילים של המכונה לא משתנים. חסר אחד מהם - `vf.py` אומר מה להתקין.
