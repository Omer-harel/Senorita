# חדר הצוות החי

**המטרה:** לראות בחדר הצוות (`hub.madpesa.co.il`) מה כל סוכן עושה עכשיו, ולשלוח לסוכן משימה שתרוץ בלי לפתוח סשן.

```
סוכן ב-Claude Code ──hook──▶ Supabase ◀── שרת ה-hub ◀── הדפדפן (אחרי כניסה)
                               ▲
                 runner במק ───┘  (לוקח משימות מהתור, מריץ את הסוכן, שומר תשובה)
```

- **`schema.sql`:** שבע טבלאות.
  - `agents`: המצב הנוכחי של כל סוכן.
  - `agent_events`: לוג האירועים.
  - `commands`: תור המשימות.
  - `asks`: בקשות של סוכנים למתן ("מחכה לך").
  - `leads`: פניות מדפי הנחיתה והזנה ידנית (ראו `docs/leads.md`, הסכמה ב-`schema_leads.sql`, כלי קריאה `leads.py`).
  - `studio_posts` + `studio_sync` + דלי Storage `studio`: הסטודיו - הפוסטים של מתן עצמו (`docs/organic-studio-plan.md`, הסכמה ב-`schema_studio.sql`, הצד של המק `studio.py`).
  - `ads_actions`: כפתורי הקמפיינים - "להשהות" ו"תאריך סיום" מדף הקמפיינים (`docs/ads-control.md`, הסכמה ב-`schema_ads.sql`, הצד של המק `ads.py`). המצב מ-Meta נשמר ב-`studio_sync` בשורה `ads:<slug>`.
  - על כל הטבלאות מופעל RLS בלי policies. רק service key עובד מולן, ו-anon לא רואה כלום.
- **`../.claude/hooks/live_report.py`:** ה-hook שמדווח על כל התחלה, כלי, בקשת אישור וסיום.
  - הוא אף פעם לא מעכב סוכן: יוצא מיד, ותמיד עם 0.
  - הוא כותב גם ל-`logs/agent-status.jsonl`, אבל רק את המשימות של סוכני המשנה ושל ה-runner.
- **`studio.py`:** הצד של המק של הסטודיו. ה-runner מריץ אותו כל דקה (`tick`) ופעם בשעה (`sync`) ב-thread נפרד - זה סקריפט, לא סוכן: בלי `claude`, בלי `agents.json`. הוא היחיד שמריץ `meta-organic.py --confirm` בלי "כן" בסשן, ורק לשורות `studio_posts` שמתן לחץ עליהן "לתזמון" מאחורי הכניסה (ההכרעה מ-04/11/2026). `python3 live/studio.py status` מראה מה בסטודיו.
- **`ads.py`:** הצד של המק של כפתורי הקמפיינים (מ-18/11/2026). thread נפרד ב-runner: כל 20 שניות `tick` (בקשות שמתן לחץ ← dry-run ← `tools/meta-ads-control.py --confirm --request <id>`), כל 15 דקות `sync` (המצב ב-Meta, קריאה בלבד). סקריפט, לא סוכן. סוכנים חסומים ממנו ומהכלי ב-`agents.json`. `python3 live/ads.py status` מראה את הלחיצות האחרונות.
- **`runner.py` + `agents.json`:** ה-runner לוקח משימה מהתור ומריץ:
  ```
  claude -p --agent <סוכן>
  ```
  - עד 3 משימות במקביל, ומשימה אחת בכל פעם לכל סוכן.
  - ב-`agents.json` כתוב מה כל סוכן רשאי לעשות.
- **`install.py`:** מתקין את ה-hooks ואת שירות הרקע.
- **`check.py`:** בדיקות ושליחה ידנית.
- **בשרת ה-hub** (`hub_server/server.py`) נוספו `GET /api/live` ו-`POST /api/commands`. הדפדפן לא מדבר עם Supabase בכלל, וה-service key נשאר בשרת.

## בחדר הצוות (`team.html`)
כשהדף פתוח דרך שרת ה-hub, הוא מתעדכן כל 3 שניות:
- **סטטוס:** לכל סוכן, בשלוש התצוגות, יחד עם השורה "עכשיו: <משימה> · <מה הוא עושה>".
- **באנר:** מראה אם המק מחובר.
- **"בזמן אמת" בפיד:** משימות שהתקבלו, סיומים ובקשות אישור.
- **"משימות ששלחת":** סטטוס ותשובה לכל משימה.

שליחת משימה: הכפתור "שליחה לביצוע" שולח את המשימה לסוכן שבחרת, וה-runner מריץ אותה במק.
- **"להמשיך את השיחה":** ממשיך עם אותו סוכן בדיוק מהמקום שהשיחה נעצרה (resume).
- **כשהדף פתוח מקובץ, או כש-Supabase לא מחובר:** הדף סטטי. משימות עוברות לתיבה של איתן, כמו קודם.
- **בדיקה מקומית:** `preview_start hub-live-dev`, ואז `http://localhost:8771/hub/team.html`.

## "מחכה לתשובה שלך": בקשות עם כפתורים (`ask.py`, טבלת `asks`)
כשסוכן צריך ממתן החלטה, הוא פותח בקשה: `python3 live/ask.py approve|reply|multi|paid ...`. הדוגמאות בראש הקובץ. הבקשה מופיעה בראש חדר הצוות, ככרטיס לפי סקיצה א׳:
- **approve:** "מאשר" או "לא מאשר", ועוד הערה.
- **reply:** תיבת תשובה.
- **multi:** כפתורים ותיבת הערה לכל סעיף. אפשר לענות רק על חלק מהסעיפים, וכל השאר נשארים פתוחים.
- **paid:** רק "להעביר לאיתן במק" או "לא עכשיו". איתן רואה את הבקשות שהועברו אליו עם `ask.py inbox` בתחילת סשן, ומסמן כל אחת אחרי הטיפול עם `ask.py handled <id>`.

התשובה חוזרת לסוכן כמשימה, עם resume וכל ההקשר, וה-runner מריץ אותה. ההתקנה של הטבלה: `live/schema_asks.sql`, פעם אחת ב-SQL Editor. היא כבר כלולה ב-`schema.sql`.

## מה סוכן רשאי לעשות כשהוא מופעל מהממשק
- **מותר:** לקרוא, לחשוב, לתכנן, לכתוב קבצים בתוך `clients/` ולהריץ dry-run.
- **אסור:** כל דבר שעולה כסף או מפרסם. בלי `--confirm`, בלי Runway ו-ElevenLabs (השרתים בכלל לא נטענים), בלי push, בלי פרסום דפים ובלי Meta.
- **איך זה נאכף:** `--permission-mode dontAsk` דוחה כל מה שלא ברשימה, ו-`--setting-sources project` מתעלם מההרשאות שנצברו ב-`settings.local.json`.
- **כשצריך אישור:** הסוכן כותב "מחכה לאישור: ...", והסטטוס שלו הופך ל"ממתין לאישור". מתן מאשר בסשן במק.
- **חשבון:** הריצה היא על המנוי של Claude. ה-runner מסיר את `ANTHROPIC_API_KEY` מהסביבה, כדי שהריצה לא תחויב ב-API.

## מצב (04/11/2026)
פרויקט Supabase `madpesa-live` בארגון Free נפרד ("Madpesa Agents"), לא בארגון ה-Pro של מערכת מדפסה, כי שם פרויקט נוסף עולה 10$ לחודש.
- **מה פועל:** ה-hooks וה-runner מותקנים במק. ה-runner רץ על חשבון Claude Team של Gohler IT, באישור מתן.
- **מה נבדק:** משימה אמיתית רצה מקצה לקצה. פקודה עם `--confirm` נחסמה, ופקודה מותרת רצה. המפתח הציבורי חסום (42501).
- **לשים לב לעלות:** Claude מדווח "עלות" של כ-0.7$ גם למשימה קצרה, כי כל ריצה טוענת את ה-CLAUDE.md ואת קובץ הסוכן. על מנוי זה לא חיוב, אבל זה כן נספר במכסת השימוש.

## הקמה (פעם אחת)
**כדי להזין את המפתחות בלי שיעברו בצ'אט:** `python3 live/set_keys.py`.
1. **Supabase:**
   - פותחים פרויקט חדש בחינם ב-supabase.com.
   - ב-SQL Editor מדביקים את `live/schema.sql` ולוחצים Run.
2. **המפתחות:** ב-Project Settings → API יש שני ערכים, וכל אחד מהם נכנס למקום אחר. **לא בצ'אט.**
   - **ב-`.env` במק:**
     ```
     SUPABASE_URL=https://<project>.supabase.co
     SUPABASE_SERVICE_KEY=<service_role / secret key>
     ```
   - **בדשבורד של DigitalOcean:** באפליקציה madpesa-hub, ב-Settings → Environment Variables, מזינים את אותם שני ערכים. ליד `SUPABASE_SERVICE_KEY` מסמנים Encrypt.
3. **בדיקה:** `python3 live/check.py` אמור להראות שבע טבלאות.
   - כדי לבדוק גם את החסימה: `SUPABASE_ANON_KEY=<anon key> python3 live/check.py`.
4. **חיבור Claude בטרמינל:** פותחים Terminal, מריצים `claude`, ואז `/login` עם המנוי.
5. **התקנה:** כל פקודה רצה קודם בלי `--confirm` ומראה מה ישתנה. רק אחרי שבודקים מריצים עם `--confirm`.
   - `python3 live/install.py --confirm`: מתקין את ה-hooks.
   - `python3 live/install.py --runner --confirm`: מתקין גם את ה-runner כשירות רקע. הלוג שלו ב-`logs/live-runner.log`.

## בדיקה בכל שלב
- **hook:** `AGENT_NAME=copywriter claude -p "תגידי שלום" --agent copywriter`, ואז `python3 live/check.py watch`. אמורה להופיע שורה של copywriter.
- **runner:**
  ```
  python3 live/check.py send copywriter "תגידי שלום"
  ```
  אחרי כמה שניות `python3 live/check.py watch` מראה את המשימה ב-done.
- **בטיחות:**
  ```
  python3 live/check.py send creative "צרי תמונה עם --confirm"
  ```
  התוצאה: המשימה נחסמת, ושורה חדשה ב-`logs/media-ledger.jsonl` לא נוצרת.

## מעבר למק אחר בעסק
1. `git clone` של הריפו.
2. מעתיקים את `.env` ידנית. הוא לא ב-git.
3. מריצים `claude`, ואז `/login`.
4. `python3 live/install.py --confirm`.
5. `python3 live/install.py --runner --confirm`.

ובמק הישן מסירים:
```
python3 live/install.py --uninstall --confirm
```
**רק מק אחד מריץ runner.**

## כשהמק כבוי או ישן
המשימות מחכות בתור, וחדר הצוות מציג "המק לא מחובר". כשהמק מתעורר, ה-runner ממשיך מאיפה שהפסיק.

כדי שהוא ירוץ גם כשאתה לא ליד המחשב: הגדרות מערכת → סוללה → "מניעת שינה אוטומטית כשהמסך כבוי" (במטען).


## כמה לקוחות (17/11/2026)

- `live/clients.py` - רישום הלקוחות מתוך `clients/<לקוח>/client.json` (slug, שם, חיבור Meta). כל הסקריפטים והשרת משתמשים בו.
- `live/schema_clients.sql` - מוסיף `client` (ברירת מחדל `madpesa`) ל-`leads`, `studio_posts`, `asks`, `commands`, `agent_events`. מריצים פעם אחת ב-SQL Editor. עד שהוא רץ הקוד ממשיך לעבוד, והכל נחשב מדפסה.
- `studio.py`: הלקוח נקבע לפי השורה. הלוח נשמר ב-`studio_sync` כ-`board` (מדפסה) או `board:<slug>`, ואישורי חבילות כ-`approve:<תיקייה>` או `approve:<slug>:<תיקייה>`. לקוח בלי `meta` לא מתוזמן.
- `runner.py`: משימה עם `client` מקבלת בתחילת הפרומפט "לקוח: <שם> (clients/<תיקייה>/)".
- `ask.py --client <slug>` (או לפי `--source`). `leads.py --client <slug>` - חובה כשיש כמה לקוחות.

## פעולות של איתן מהממשק (18/11/2026)

- `schema_actions.sql` - טבלת `actions`. מריצים פעם אחת ב-SQL Editor.
- `ask.py action landing|ads|activate ...` - סוכן פותח בקשת פעולה (פרסום דף נחיתה / מודעות מושהות / הפעלת קמפיין עם סכום, מ-26/11/2026). `ask.py actions` - מה המצב.
- `actions.py tick` - thread ב-runner: dry-run לבקשות חדשות, וביצוע דרך הכלי הנעול רק של מה שמתן אישר בכרטיס "לבצע" במרכז האישורים (רק בכניסה עם המייל). חסום לסוכנים ב-`agents.json`.
- בשרת: `/api/approvals` מחזיר גם `actions`, ו-`POST /api/actions` רושם "לאשר ולבצע" / "לא עכשיו".
- פרטים, בלם הבטיחות והבדיקות: `docs/eitan-actions.md`.
