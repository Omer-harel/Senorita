# HyperFrames - איך משתמשים, ואיפה הכללים שלנו גוברים

> אומץ ב-30/10/2026 למושן-גרפיקס (סגנון ב׳), אחרי מבחן השוואה מול הריל של ffmpeg ב-hitech-tshirts. HyperFrames (heygen-com/hyperframes, Apache-2.0) מרנדר HTML לווידאו, מקומית ובחינם.
>
> **שני סקילים:** הסקיל הרשמי `hyperframes` (מ-`npx skills add heygen-com/hyperframes --skill hyperframes`, ב-`.agents/skills/` עם קישור ב-`.claude/skills/`, גרסה ב-`skills-lock.json`) - חוזה הרינדור, תנועה, בדיקה. הוא נשאר **מילה במילה** כמו במקור. והסקיל שלנו `hyperframes-video` - שומר הבטיחות `hf.py` ותהליך העבודה של מדפסה. כל התאמה - כאן.

## מה מותקן

| מה | איפה | הערה |
|---|---|---|
| CLI | `npx hyperframes@0.8.216` (מטמון npm, לא בפרויקט) | גרסה קבועה ב-`hf.py` (`PIN`) |
| Node 22 | `~/.nvm/versions/node/v22.*` | **ברירת המחדל נשארת 20** - הכלים ב-`tools/` לא הושפעו |
| Chrome לרינדור | מטמון של הכלי | הורד אוטומטית ברינדור הראשון |
| גופן Heebo | `clients/Madpesa/assets/fonts/Heebo.ttf` | Google Fonts, רישיון OFL. `init` מעתיק אותו לכל פרויקט |
| הסקיל הרשמי | `.agents/skills/hyperframes/` | רק ה-core. **לא** הותקנו `hyperframes-cli`, `hyperframes-registry`, `media-use`, `figma`, `slideshow` |

## ההכרעות - "הסקיל הרשמי אומר X, אצלנו Y"

1. **הפעלה.** הסקיל: `npx hyperframes <command>`. **אצלנו: רק `python3 .claude/skills/hyperframes-video/hf.py`.** אף פעם לא `npx hyperframes` ישירות - גם לא "רק לבדיקה". `hf.py` הוא מה שמכבה טלמטריה, מוחק מפתחות ומגביל פקודות.
2. **פרסום, אפליקציית הדסקטופ, Framey, `catch-up`, `preview`/Studio.** הסקיל מבקש להציע את אפליקציית הדסקטופ ולפתוח preview לפני כל רינדור. **אצלנו: לא.** במקום preview - גיליון פריימים מ-`snapshot` נשלח למתן. `publish` לעולם לא - זה מעלה את הפרויקט לשרת של HeyGen.
3. **סאונד ומדיה (`/media-use`, `tts`, מוזיקה, `transcribe`, `remove-background`).** **אצלנו: לא דרך HyperFrames.** קריינות ומוזיקה - רק מ-ElevenLabs/Runway דרך שער הבטיחות, ומוכנסים ב-`generate-video` (הרינדור השקט נכנס כסצנת `clip`). זה גם מה ש-`references/sound.md` שלהם אומר לעשות כשאין מקור סאונד: למסור שקט.
4. **חשבון HeyGen, `auth`, רינדור בענן (`cloud`, `lambda`, `cloudrun`).** **לא.** בלי חשבון אין הוצאה. `hf.py` מפנה את תיקיית ההרשאות לתיקייה ריקה, כך שגם אם יום אחד יהיה חשבון במחשב - הכלי לא ישתמש בו.
5. **מפתחות API.** סקריפטי הסאונד שלהם לוקחים לבד `HEYGEN_*`, `ELEVENLABS_API_KEY`, `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `OPENROUTER_API_KEY` - גם מ-`.env` קרוב. **אצלנו: אסור שמפתחות כאלה יהיו ב-`.env`.** `hf.py` מסרב לרוץ אם יש, ומוחק אותם מהסביבה של הכלי בכל מקרה.
6. **הסקריפטים בתיקיית הסקיל הרשמי** (`scripts/locate.mjs` - קורא ל-Gemini עם מפתח, `scripts/bake-basemap.mjs` - מוריד אריחי מפה, `scripts/plugin-cli.mjs` - מריץ npx). **לא מריצים.**
7. **התקנת סקילים ועדכונים** (`skills update`, `upgrade`, `init` שמתקין core). **אצלנו: לא אוטומטית.** `init` רץ עם `--skip-skills`, ו-`hf.py` מוחק את `CLAUDE.md`/`AGENTS.md` שהכלי שותל (הוראות לסוכן להתקין ולפרסם). עדכון גרסה - רק באישור מתן (ראו למטה).
8. **פורמט ברירת מחדל.** הסקיל: 1920x1080. **אצלנו: ריל 9:16 (1080x1920)**, ופיד 4:5 / ריבוע כשמבקשים.
9. **שלוש עלילות במילים לסרט מעל 15 שניות** (`references/story.md`). **אצלנו:** טבלת סצנות לאישור, ואז גיליון פריימים לאישור לפני רינדור. כיוון חדש לגמרי - אפשר שלוש סקיצות של הפריים הראשון, כמו בדפי הנחיתה.
10. **הטקסט.** הסקיל מציע לכתוב קופי. **אצלנו:** כל מילה על המסך מ-`copy.md`, לפי `docs/hebrew-skills.md` (כתיב מלא, מקף רגיל).
11. **פס בטוח.** `types/vertical.md` שלהם: טקסט בין 168 ל-1330 פיקסלים - **מאמצים כמו שהוא** (מחמיר יותר מהכלל הכללי של 10% / 20%).
12. **רכיבים מהספרייה (`add`, `catalog`).** מותר דרך `hf.py` - זה קוד HTML שנכנס לפרויקט ואפשר לערוך. לפני שימוש - להסתכל, ולהתאים לצבעים ולגופן של המותג.

## עדכון גרסה

1. בודקים מה חדש ב-GitHub (`heygen-com/hyperframes`, releases).
2. מתן מאשר.
3. משנים את `PIN` ב-`hf.py`, מריצים `run -- check --json` ו-`render` (dry-run, ואז `--confirm` בשם חדש) על `hf-drop`, ומשווים לגרסה הקודמת.
4. הסקיל הרשמי: `npx skills update` - ואז לעבור שוב על ההכרעות כאן מול ה-`SKILL.md` החדש, ולסרוק את הסקריפטים שלו.

## אכיפה

השער `media_guard.py` שומר על Runway ו-ElevenLabs. ל-HyperFrames אין שער ברמת המערכת - האכיפה היא `hf.py` + חוק 9 ב-CLAUDE.md. אם מתן ירצה גם חסימה ברמת המערכת (hook שחוסם `npx hyperframes` ישירות ב-Bash) - זה שינוי ב-`.claude/settings.json`, שרק הוא עושה.
