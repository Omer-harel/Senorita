# אירוח דפי הנחיתה — go.madpesa.co.il (DigitalOcean)

דפי הנחיתה של הקמפיינים מתארחים בתת-דומיין **`go.madpesa.co.il`** כאפליקציה **נפרדת לגמרי** מהאתר הראשי
של מדפסה. האתר הראשי (`madpesa.co.il`, `app.`, `www.`, `needbak.co.il`) יושב באפליקציית DO אחרת
(`oyster-app-ee4e8`) ובריפו אחר (`MadpesaApp`) — **שום דבר כאן לא נוגע בו ולא פורס אותו מחדש.**

| | האתר של מדפסה | דפי הנחיתה |
|---|---|---|
| אפליקציה ב-DigitalOcean | `oyster-app-ee4e8` | **`madpesa-go`** |
| ריפו ב-GitHub | `MadpesaApp` | **`Marketing-For-Madpesa`** |
| דומיין | `madpesa.co.il`, `app.`, `www.` | **`go.madpesa.co.il`** |
| זמן פריסה | דקות ארוכות (build של Next.js) | **כדקה** (אתר סטטי, בלי build) |

## איך זה עובד
- **רק תיקיית `public/` מוגשת לציבור.** כל השאר בריפו (בריפים, קופי, תוכניות, דוחות, `.env`) לא נגיש
  מהאינטרנט. **לעולם לא שמים ב-`public/` שום דבר שאינו דף נחיתה ציבורי.**
- כתובת של דף: **`https://go.madpesa.co.il/<slug>/`** (תמיד עם `/` בסוף). למשל `.../hitech-tshirts/`.
- `public/accessibility/` הוא דף הצהרת הנגישות המשותף לכל דפי הנחיתה (מאסטר: `clients/Madpesa/landing-shared/accessibility/index.html`; מועתק ידנית, בלי כלי הפרסום - אין בו פיקסל). כל דף נחיתה מקשר אליו בפוטר. לידו `site-tools.js` - תפריט התאמות הנגישות והודעת העוגיות של כל הדפים (מאסטר באותה תיקייה ב-`landing-shared/accessibility/`, מועתק ידנית גם הוא; כל דף טוען `/accessibility/site-tools.js` ב-`<head>`). שינוי בו חל על כל הדפים בבת אחת.
- `public/index.html` מפנה ל-madpesa.co.il, `public/404.html` הוא עמוד "לא נמצא", `public/robots.txt`
  מתיר סריקה (החסימה מגוגל היא `noindex` בתוך כל דף — כדי שהסורק של Meta עדיין יוכל לקרוא את הדף
  לאישור המודעה ולתצוגה מקדימה בוואטסאפ).
- **כל push ל-`main` = פריסה אוטומטית** של `public/` (`deploy_on_push` ב-`.do/app.yaml`).
- ה-spec של האפליקציה: `.do/app.yaml`. עריכה שלו לא משנה כלום ב-DO עד `doctl apps update`.

## פרסום דף נחיתה (הזרימה הרגילה)
1. ה-`landing-builder` בונה את הדף ב-`clients/<לקוח>/campaigns/<קמפיין>/landing/` (זה ה-master).
2. **dry-run:** `python3 tools/publish-landing.py <קמפיין>` — מראה מה יועתק, כמה התמונות יכווצו
   (PNG/JPG כבדים → WebP, בלי לגעת במקור), אזהרות (פיקסל, Lead, noindex, og:image), והכתובת.
3. אחרי "כן" מפורש: אותה פקודה עם `--confirm` → נכתב ל-`public/<slug>/`.
4. `git status` → "כן" נוסף → `git add public/<slug>` + commit + **push** (ה-push הוא הפריסה).
   **אף פעם לא `git add -A`** — בעץ העבודה יש לפעמים עבודה לא-שמורה של סשנים אחרים.
5. הקמפיינר שם את הכתובת ב-`link_url` של `plan.json`.

הכלי לא עושה commit/push ולא נוגע ב-DO. הערכים היחידים מ-`.env` שנכנסים לדף הם `META_PIXEL_ID`
(מחליף את `__META_PIXEL_ID__` רק בעותק המפורסם; הכלי לא מדפיס אותו) ו-`LEAD_ENDPOINT` (לא סודי,
כתובת שרת ה-hub שמחליפה את `__LEAD_ENDPOINT__`).
- **רישום פניות (מ-04/11/2026, `docs/leads.md`):** כל דף טוען את `lead.js` המשותף
  (`clients/Madpesa/landing-shared/lead.js`), והכלי מעתיק אותו לדף בפרסום (שורת "משותף lead.js" ב-dry-run).
  dry-run מזהיר כשחסר `lead.js` או כשהדף לא קורא ל-`madpesaLead` לפני הוואטסאפ.

## בינתיים - בלי הדומיין (הכתובת הזמנית של DO)
כל עוד `go.madpesa.co.il` לא ACTIVE (ה-CNAME ב-Box עוד לא הוסף), הדף מוגש ב-**`https://madpesa-go-8mwnt.ondigitalocean.app/<slug>/`** - HTTPS תקין, בלי מגבלת ה-HSTS (לא תחת madpesa.co.il), ואפשר להשתמש בה כ-`link_url` במודעה. כדי שהתצוגה המקדימה בוואטסאפ/פייסבוק תעבוד, מפרסמים עם הדגל:
```bash
python3 tools/publish-landing.py <קמפיין> --base-url https://madpesa-go-8mwnt.ondigitalocean.app
```
הדגל משכתב את `og:url` / `og:image` **רק בעותק המפורסם**; דף המקור נשאר על הכתובת הקבועה. כשהדומיין יעלה: לפרסם שוב בלי הדגל, commit, push - וזהו. החיסרון היחיד של הכתובת הזמנית: הקישור במודעה נראה פחות ממותג (`ondigitalocean.app` במקום `madpesa.co.il`).

## הקמה חד-פעמית (כבר בוצעה? ראו "סטטוס" בתחתית)
### א. טוקן של DigitalOcean
DigitalOcean → API → **Generate New Token** → היקף מינימלי: **Apps (create / read / update)** בלבד,
תוקף 90 יום. להדביק ב-`.env` בשורש הפרויקט:
```
DIGITALOCEAN_ACCESS_TOKEN=...
```
**לא לשלוח את הטוקן בצ'אט.** `doctl` קורא את המשתנה הזה ישירות. לא משתמשים ב-`doctl auth init`
(הוא שומר את הטוקן בקובץ קונפיג מחוץ לפרויקט) ולא ב-`source .env` (מייצא גם את טוקן Meta).

### ב. יצירת האפליקציה (בלי דומיין בשלב הזה)
```bash
cd "/Users/madpesa2/code/madpesa-marketing-studio"
export DIGITALOCEAN_ACCESS_TOKEN="$(grep '^DIGITALOCEAN_ACCESS_TOKEN=' .env | cut -d= -f2- | tr -d '"'"'"'')"
doctl account get --format Email,UUID        # רק מאמת שהטוקן עובד
doctl apps spec validate .do/app.yaml         # בדיקת סכמה
doctl apps propose --spec .do/app.yaml        # dry-run בצד DO: גישה לריפו + עלות ($0)
doctl apps create --spec .do/app.yaml --wait --format ID,DefaultIngress
unset DIGITALOCEAN_ACCESS_TOKEN
```
- `propose` נכשל על "repository not accessible"? ה-GitHub App של DigitalOcean לא רואה את הריפו:
  https://github.com/settings/installations → DigitalOcean → Repository access → להוסיף
  `Marketing-For-Madpesa`, ואז להריץ שוב.
- שם תפוס? לשנות ב-`.do/app.yaml` ל-`madpesa-landing`.
- `doctl` מסרב בכלל? דשבורד DO → Create App → GitHub → `Marketing-For-Madpesa` / `main` /
  Static Site / source `/` / output `public` / Starter (חינם) / Frankfurt. אותה תוצאה.
- אם הפריסה הראשונה נכשלת על output dir: לשנות ל-`source_dir: public` בלי `output_dir`.
  אם דורש build: `build_command: "true"`.

`DefaultIngress` (`https://madpesa-go-xxxxx.ondigitalocean.app`) הוא הכתובת הזמנית — ובה בודקים הכל
לפני הדומיין (ראו "אימות").

### ג. הדומיין go.madpesa.co.il (רק אחרי שהאימות בכתובת הזמנית עבר)
1. להסיר את ה-`#` מבלוק ה-`domains:` ב-`.do/app.yaml` → `doctl apps update <app-id> --spec .do/app.yaml`
   (אותה טעינת טוקן כמו למעלה). בלי `zone` — ה-DNS של madpesa.co.il מנוהל ב-**Box**, לא ב-DO.
2. בממשק Box, ב-DNS של `madpesa.co.il`: רשומת **CNAME** בשם `go` שמצביעה ל-`<DefaultIngress-host>.`
   (אותו מבנה כמו `www` → `oyster-app-ee4e8.ondigitalocean.app`). בלי `www.go`, בלי הפניות.
3. DO מאמת ומנפיק תעודת TLS (Let's Encrypt) — דקות עד שעה. מעקב:
   `doctl apps get <app-id> -o json | grep -A2 '"phase"'` עד `ACTIVE`.
4. **⚠️ עד ACTIVE — הכתובת לא נכנסת למודעה ולא נשלחת בוואטסאפ.** האתר הראשי שולח HSTS עם
   `includeSubDomains`, כך שדפדפן שביקר ב-madpesa.co.il יסרב לפתוח את `go.` בלי תעודה תקינה.

### ד. פיקסל Meta (אחרי ACTIVE)
Events Manager → Test events על `go.madpesa.co.il`: `PageView` בטעינה, `Lead` בלחיצה על וואטסאפ.
אימות דומיין: `madpesa.co.il` מאומת כשורש ומכסה תת-דומיינים — אין אימות נוסף. אם `Lead` לא מופיע
תחת אירועי הדומיין — להוסיף פעם אחת ב-Aggregated Event Measurement.

## אימות אחרי פריסה (קריאה בלבד)
```bash
H=https://<DefaultIngress-host>        # ואחר כך: H=https://go.madpesa.co.il
curl -sI $H/hitech-tshirts/ | head -3   # 200, text/html
curl -sI $H/robots.txt | head -1        # 200
# פרטיות - כולם חייבים 404:
for p in /.env /CLAUDE.md /package.json /clients/Madpesa/brief.md /tools/meta-upload.js /.do/app.yaml /.git/HEAD; do
  printf "%-32s " "$p"; curl -s -o /dev/null -w "%{http_code}\n" "$H$p"; done
```
ובדפדפן במובייל (375px): RTL, תמונות נטענות, כפתור וואטסאפ פותח `wa.me`, גודל דף מתחת ל-2MB.

## פקודות שימושיות (קריאה בלבד, עם הטוקן בסביבה)
```bash
doctl apps list --format ID,Spec.Name,DefaultIngress,ActiveDeployment.Phase
doctl apps list-deployments <app-id>
doctl apps logs <app-id> --type build
```

## עלות
אתר סטטי Starter: **חינמי** (עד 3 בחשבון) עם מכסת תעבורה חודשית קטנה. דף של ~1MB ≈ 1,000 ביקורים
ל-GiB. באלפי קליקים בחודש: סנטים עד ~3$. לבדוק ב-Billing אחרי החודש הראשון.

## סטטוס ההקמה
- [x] טוקן ב-`.env` (28/10/2026, תוקף 90 יום - לחדש עד סוף ינואר 2027)
- [x] אפליקציה `madpesa-go` נוצרה (ID: `ae099292-8c22-41f9-9e9d-c01aa75be912` · DefaultIngress: `https://madpesa-go-8mwnt.ondigitalocean.app`)
- [x] אימות בכתובת הזמנית עבר (28/10/2026: כל הנתיבים הציבוריים 200, כל הפרטיים 404, פיקסל מוזרק)
- [x] דומיין נוסף ב-DO + CNAME ב-Box (`go` → `madpesa-go-8mwnt.ondigitalocean.app`) → ACTIVE (08/11/2026; 4 הדפים פורסמו מחדש בלי --base-url)
- [ ] פיקסל נבדק ב-Events Manager

## מטמון אחרי עדכון דף (נמצא 20/11/2026, afula)
ה-CDN של DO מחזיק כל כתובת עד 24 שעות (`cache-control: s-maxage=86400`). פרסום ראשון של דף חדש מופיע תוך כ-2 דקות, אבל **עדכון של דף קיים לא נראה בכתובת הנקייה (`/afula/`) עד שהמטמון פג.** כל כתובת עם פרמטרים (`?utm_...`, `?v=b`) מקבלת את הגרסה החדשה מיד - ולכן תנועה ממודעות, שתמיד מגיעה עם utm, רואה את העדכון. לבדיקה אחרי עדכון: `curl -s "https://go.madpesa.co.il/<slug>/?t=$(date +%s)"`.
