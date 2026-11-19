# דף הבית וחדר הצוות אונליין - hub.madpesa.co.il

**מ-17/11/2026 האתר משרת כמה לקוחות:** `/` = שער המכונה (`machine/hub/portal.html`), `/c/<slug>/` = השער של כל לקוח, `/c/<slug>/hub/...` = הדפים שלו (מתוך `clients/<לקוח>/hub/`), ו-`/machine/...` = הדפים המשותפים (חדר הצוות, מרכז הבקרה, המנויים - מתוך `machine/hub/`). הכתובות הישנות `/hub/...` מפנות למדפסה. ה-slug מגיע מ-`clients/<לקוח>/client.json`.

דף הבית של כל לקוח וחדר הצוות נפתחים מכל מקום, גם מהטלפון. יש שתי דרכים להיכנס:
- **שם משתמש וסיסמה** (מ-03/11/2026). עובד בכל כתובת, כולל הזמנית של DigitalOcean.
- **כניסת Google של מערכת מדפסה.** עובדת רק ב-`hub.madpesa.co.il`, ורק למייל שברשימה.

| | דפי הנחיתה | הדפים הפנימיים | מערכת מדפסה |
|---|---|---|---|
| אפליקציה ב-DigitalOcean | `madpesa-go` (ציבורי) | **`madpesa-hub`** (מאחורי כניסה) | `oyster-app-ee4e8` |
| מה מוגש | `public/` בלבד | `clients/<לקוח>/` (דרך `/c/<slug>/`) ו-`machine/hub/` | - |
| דומיין | `go.madpesa.co.il` | **`hub.madpesa.co.il`** | `app.madpesa.co.il` |
| ה-spec | `.do/app.yaml` | **`.do/hub.yaml`** | בריפו `MadpesaApp` |
| עלות | חינם | כ-5$ לחודש | - |

**לעולם לא שמים את הדפים הפנימיים ב-`public/`.** הם מוגשים רק דרך `madpesa-hub`, אחרי כניסה.

## סטטוס
| שלב | מצב |
|---|---|
| קוד ב-GitHub | ✓ 03/11/2026 |
| אפליקציה `madpesa-hub` | ✓ נוצרה 03/11/2026 · App ID `f672f34a-d208-4130-bc42-e4976144f40b` · `https://madpesa-hub-6z7k4.ondigitalocean.app` · כ-5$ לחודש |
| בדיקה בכתובת הזמנית | ✓ `/healthz` מחזיר ok, כל דף מפנה לכניסה של מדפסה, נתיבים חסומים |
| `HUB_USER` ו-`HUB_PASSWORD` בדשבורד (כניסה עם סיסמה) | ✓ 08/11/2026 (הוזנו מחדש אחרי שה-update מהקובץ מחק אותם) |
| `HUB_ALLOWED_EMAILS` (כניסת Google, אחרי Box) ו-`GITHUB_TOKEN` (שליחה מהטלפון) | ✓ HUB_ALLOWED_EMAILS=office@madpesa.co.il (08/11/2026) · GITHUB_TOKEN אופציונלי, לא הוזן |
| רשומות `hub` ו-`go` ב-Box | ✓ 08/11/2026 |
| הדומיין בבלוק `domains` ב-`.do/hub.yaml` | ✓ 08/11/2026 · hub.madpesa.co.il ACTIVE |
| חדר הצוות החי (`SUPABASE_URL`, `SUPABASE_SERVICE_KEY`) | ✓ 04/11/2026 · פרויקט `madpesa-live` בארגון Free "Madpesa Agents" · המפתחות ב-DO וב-`.env` · anon חסום · ה-runner רץ ברקע במק · הקמה ב-`live/README.md` · התצוגה החיה ב-team.html - אחרי סשן ה-CTO |

## הדפים באתר
- `/` - **דף השער** (מ-05/11/2026, `hub/portal.html` מ-`portal_page.py`): "סטודיו השיווק של מדפסה" - תמונת הרקע, הכותרת ושבעה כרטיסים לכל דף. **ציבורי בלי כניסה** (מעטפת בלי שום נתון; גם `/hub/portal.html` ו-`/hub/assets/portal-*`). **העיצוב (הגרסה השנייה, 05/11/2026):** מתן שלח קומפוננטת Next.js (`madpesa-studio-home.zip`, לא בריפו) ו-`portal_page.py` הוא ההעברה שלה ל-HTML רגיל - מסך אחד בלי גלילה, לוגו מדפסה, ארבעה כפתורי קישור חיצוניים (פייסבוק, אינסטגרם, Business Suite, האתר), שבעה אריחי זכוכית. **הכניסה נפתחת כמודאל** (`<dialog>`) מתוך הדף ושולחת `POST /login` עם `next`; בלי JS הקישורים מובילים ל-`/login` כרגיל. האריחים "כבויים" עם מנעול ולחיצה עליהם פותחת את אותו מודאל עם `next=<הדף>`; אחרי כניסה הדף שואל `GET /api/me` (200 = מחובר, 401 = לא, בלי נתונים) ופותח אותם לקישור ישיר, הכפתור הופך ל"לדף הבית" ומופיע "יציאה מהמערכת". `/logout` מחזיר אליו.
- `/hub/` - דף הבית (קמפיינים, אורגני, דוחות, הוצאות).
- `/hub/team.html` - חדר הצוות (המשרד, הלוח, קו הייצור; תיבת "כתיבה לצוות" רק בטאב קו הייצור).
- `/hub/leads.html` - **הלידים** (מ-06/11/2026 דף בפני עצמו, קודם טאב בחדר הצוות): רק אונליין, אחרי כניסה. `team.html#leads` מפנה לכאן.
- `/hub/studio.html` - **הסטודיו** (מ-04/11/2026): הפוסטים של מתן לפייסבוק ולאינסטגרם מהטלפון, רק אונליין. ה-API: `/api/studio*` (`docs/organic-studio-plan.md`). התמונות בדלי Storage פרטי `studio` ב-`madpesa-live`, מוגשות דרך `/api/studio/file` אחרי כניסה.
- `/s/<share_token>` - **הדף של לקוח עם קישור סודי** (מ-19/11/2026, לירז סויסה): `clients/<לקוח>/hub/share.html` מ-`share_page.py` - התוכנית החודשית המאושרת בלבד (מה לצלם, עד מתי, כפתור לדרייב), בלי בריפים, הוצאות או הערות לצוות. בלי כניסה; הטוקן ב-`share_token` ב-`client.json`, ולהחלפת הקישור מחליפים אותו, בונים ודוחפים.
- `POST /api/lead` - הנתיב הציבורי היחיד, בלי כניסה: דפי הנחיתה רושמים דרכו פניות (`docs/leads.md`). שאר ה-API מאחורי הכניסה.
- `/hub/subscriptions.html` - **המנויים** (מ-04/11/2026): כל השירותים, מה עולה כמה, יתרות, תוקף טוקנים. הנתונים מ-`subscriptions.py` ו-`config/subscriptions.json`; פרטים בסקיל `campaign-hub`.
- `/hub/control.html` - **מרכז הבקרה** (מ-03/11/2026): עלויות AI לפי יום, סוכן וקמפיין, תקרות החודש, עלויות קבועות, תקלות ובריאות המערכת. הנתונים מ-`.claude/skills/campaign-hub/control.py`, הדף מ-`control_page.py` (סקיצה א׳ "דוח החודש").

## איך זה עובד
- **השרת** `hub_server/server.py` (Python, ספריית התקן בלבד) מגיש קבצים רק מתוך תיקיות הלקוחות (`/c/<slug>/...`) ומ-`machine/hub/` (`/machine/...`). בתוך לקוח הכתובת היא הנתיב בתיקייה שלו, ולכן הקישורים היחסיים בדפים עובדים כמו במק. כל API מקבל לקוח (`?client=<slug>`, או לפי הדף ששלח את הבקשה) ומחזיר רק את השורות שלו.
- **כניסה עם סיסמה:** דף `/login` (כהה כמו דף השער מ-05/11/2026, בלי קבצים חיצוניים). אחרי כניסה מתקבלת עוגייה חתומה ל-30 יום. אחרי 5 ניסיונות שגויים - נעילה של רבע שעה לאותה כתובת. החלפת `HUB_PASSWORD` מנתקת את כל הכניסות. יציאה: `/logout`.
- **כניסה דרך מערכת מדפסה:** מערכת מדפסה שומרת את ה-session בעוגייה של `.madpesa.co.il`, והעוגייה מגיעה לכל תת-דומיין. השרת שולח רק אותה ל-`app.madpesa.co.il/api/auth/me` ובודק את המייל מול `HUB_ALLOWED_EMAILS`.
  - **כל חשבון Google יכול להיכנס למערכת מדפסה** (כלקוח), ולכן הבדיקה היא לפי מייל ולא רק לפי session.
  - בלי כניסה - הפניה לדף `/login`. ב-`hub.madpesa.co.il` יש שם גם כפתור לכניסה עם Google. מייל לא מורשה מקבל 403.
- **חסום תמיד:** קבצים שמתחילים בנקודה, `inbox/` (התיבה ב-iCloud) וכל מה שמחוץ לתיקיית הלקוח המבוקש או ל-`machine/hub/`. גם ה-`.env` לא בריפו בכלל.
- **מה לא יופיע אונליין:** תמונות מלאות של `creatives/` (לא שמורות ב-git) והתיבה. אונליין מופיעות רק התמונות הממוזערות.
- **עדכון:** `python3 .claude/skills/campaign-hub/publish_hub.py`. איתן מריץ אותו בסוף כל משימה (מתן אישר מראש).
  - הסקריפט בונה, עושה commit **רק** לקבצי `hub/` ישר על הגרסה האחרונה ב-GitHub, ודוחף.
  - DigitalOcean פורס תוך כ-2 דקות.
  - **מה מתעדכן בלי המק:** רק מצב האינסטגרם של הפוסטים. שעון האינסטגרם בענן דוחף `queue.json`, DigitalOcean פורס מחדש, ודף הבית טוען את
    `/organic/queue.json` (אחרי כניסה) בכל פתיחה ומעדכן "בתור / פורסם / פוספס" לבד (מ-05/11/2026). היומנים ב-`logs/` לא ב-git, ולכן
    בנייה מלאה בענן הייתה מוחקת מהדף את מצב הפייסבוק ואת העלויות - לכן לא בונים שם.
  - אם ב-main המקומי יש commit אחר שלא נדחף - הסקריפט עוצר ושואל.
- **תיבת הכתיבה בדף אונליין:** שולחת ל-`/api/tasks`, והשרת פותח issue בריפו עם התווית `משימה-מהדף`. `team.py tasks` אוסף את ה-issues לתיבה המקומית, ו-`team.py done gh-<מספר> --answer "..."` סוגר את ה-issue עם התשובה.
  - **אין מסד נתונים** - ה-issues הם התיבה.

## הקמה (חד-פעמית)
### א. טוקן ל-GitHub (מתן)
github.com → Settings → Developer settings → Personal access tokens → **Fine-grained tokens** → Generate:
- Repository access: **Only select repositories** → `Marketing-For-Madpesa`
- Permissions: **Issues - Read and write** (שום דבר אחר)
- תוקף: שנה

**לא מדביקים את הטוקן בצ'אט.** הוא נכנס רק לדשבורד של DigitalOcean (שלב ג׳).

### ב. יצירת האפליקציה (dry-run, "כן", ואז יצירה)
הקוד חייב להיות ב-`main` ב-GitHub לפני היצירה (DigitalOcean בונה משם).
```bash
cd "/Users/madpesa2/code/madpesa-marketing-studio"
export DIGITALOCEAN_ACCESS_TOKEN="$(grep '^DIGITALOCEAN_ACCESS_TOKEN=' .env | cut -d= -f2- | tr -d '"'"'"'')"
doctl apps spec validate .do/hub.yaml
doctl apps propose --spec .do/hub.yaml       # dry-run: גישה לריפו + עלות חודשית
doctl apps create --spec .do/hub.yaml --wait --format ID,DefaultIngress    # רק אחרי "כן" של מתן
unset DIGITALOCEAN_ACCESS_TOKEN
```
- `tls: failed to verify certificate ... ezxcess.antlabs.com`: רשת ה-WiFi (מלון) חוסמת את api.digitalocean.com. לא עוקפים את בדיקת האבטחה - מחכים לרשת אחרת או לנקודה חמה מהטלפון.
- "repository not accessible": ה-GitHub App של DigitalOcean צריכה גישה לריפו (כמו ב-`docs/landing-hosting.md`).

### ג. משתני הסביבה (מתן, בדשבורד)
DigitalOcean → Apps → `madpesa-hub` → Settings → `hub` → Environment Variables:
- `HUB_USER` = שם משתמש לבחירתך.
- `HUB_PASSWORD` = סיסמה חזקה, לפחות 12 תווים, עם **Encrypt**. **לא לכתוב אותה בצ'אט עם קלוד.**
- `HUB_ALLOWED_EMAILS` = המייל של מתן. כמה מיילים - מופרדים בפסיק.
- `GITHUB_TOKEN` = הטוקן משלב א׳, עם **Encrypt**.
- `SUPABASE_URL` ו-`SUPABASE_SERVICE_KEY` (עם **Encrypt**) = חדר הצוות החי, אותם ערכים כמו ב-`.env` במק. בלעדיהם הדף נשאר סטטי. פרטים: `live/README.md`.
- `LEAD_ALLOWED_ORIGINS` (אופציונלי, לא סודי) = מי רשאי לשלוח לידים ל-`/api/lead`, מופרד בפסיק. ברירת המחדל: `go.madpesa.co.il` והכתובת הזמנית של `madpesa-go`. פרטים: `docs/leads.md`.

אחרי השמירה DigitalOcean פורס מחדש.

### ד. בדיקה בכתובת הזמנית
`https://<DefaultIngress>/healthz` מחזיר `ok`. כל דף אחר מפנה ל-`/login`, ושם נכנסים עם שם המשתמש והסיסמה. כניסת Google לא תעבוד בכתובת הזמנית - העוגייה של מדפסה מגיעה רק ל-`*.madpesa.co.il`.

### ה. הדומיין hub.madpesa.co.il
1. ✅ נעשה 08/11/2026 - הדומיין hub.madpesa.co.il נוסף. **אבל** ה-update מ-`.do/hub.yaml` מחק את משתני הסביבה של האפליקציה (הם לא כתובים בקובץ), ומתן הזין אותם מחדש בדשבורד. **מעכשיו לא מעדכנים מהקובץ:** `doctl apps spec get <id>` → עריכה → update, או בדשבורד.
2. ב-**Box**, ב-DNS של `madpesa.co.il`: רשומת **CNAME** בשם `hub` → `madpesa-hub-6z7k4.ondigitalocean.app.`
   באותה הזדמנות - גם `go` → `madpesa-go-8mwnt.ondigitalocean.app.` לדפי הנחיתה, שעוד חסרה.
3. לחכות שהדומיין יהיה ACTIVE ב-DO (תעודת HTTPS אוטומטית), ולהיכנס מהטלפון ומהמחשב.

## תחזוקה
- **להחליף סיסמה:** לעדכן את `HUB_PASSWORD` בדשבורד. אחרי הפריסה (כ-2 דקות) כל הכניסות הקודמות מתנתקות.
- **להוסיף מייל:** לעדכן את `HUB_ALLOWED_EMAILS` בדשבורד.
- **לחסום מיידית:** למחוק את המייל מהרשימה. כניסה שכבר נבדקה נשמרת עד דקה.
- **הטוקן פג:** טוקן חדש בשלב א׳ ועדכון `GITHUB_TOKEN`. בלי טוקן הדפים עובדים, ורק השליחה מהדף אונליין מחזירה הודעה מסודרת.
- **בדיקה מקומית של השרת:**
  ```bash
  HUB_BIND=127.0.0.1 PORT=8791 HUB_DEV_USER=<מייל> HUB_ALLOWED_EMAILS=<מייל> python3 hub_server/server.py
  ```
  `HUB_DEV_USER` עוקף את הכניסה, והשרת מסרב לעלות איתו על כתובת שאינה 127.0.0.1.
