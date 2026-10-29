# 🎛️ כלי ההפקה - Runway ו-ElevenLabs

מה מחובר, איך קוראים לכל כלי, וכמה הוא עולה. סוכן הווידאו קורא את המסמך הזה לפני כל הפקה.
**מצב (28/10/2026): שני המחברים מחוברים (Runway - 40 כלים, ElevenLabs - 163 כלים), ממופים ב-`config/media-pricing.json`, והשער נבדק מולם בלי כסף. עוד לא רצה אף יצירה בתשלום.**

---

## החיבור

| מחבר | כתובת | התחברות | מנוי |
|---|---|---|---|
| `runway` | `https://mcp.runwayml.com/mcp` | OAuth בחשבון Runway | **Pro** (בערך 2,250 קרדיטים בחודש) |
| `elevenlabs` | `https://api.us.elevenlabs.io/v1/mcp` | OAuth בחשבון ElevenLabs | **Starter** (רישיון מסחרי - החינמי לא מתאים למודעות) |

- רשומים ב-`.mcp.json` בשורש הפרויקט (רמת פרויקט).
- **התחברות (פעם אחת):** באפליקציה - להקליד `/mcp` בתיבת ההודעות ← בחלון "MCP servers" לגלול לשורה עם התווית **Project** ← **Connect** ← התחברות בדפדפן. אחרי ההתחברות לוקח רגע עד שהכלים מופיעים בסשן.
- **לא לבלבל עם מחבר ElevenLabs שבהגדרות ← Connectors:** זה מחבר אחר (ElevenAgents, סוכנים קוליים) שהכלים שלו לא עוברים דרך השער. לא משתמשים בו.
- **שימו לב לכתובת של ElevenLabs:** `api.us.elevenlabs.io` ולא `api.elevenlabs.io` - הכתובת בלי `us` מחזירה מטא-דאטה של הכתובת עם `us`, וה-OAuth נכשל על אי-ההתאמה (נבדק 28/10/2026).
- **טעינה אוטומטית של קרדיטים - כבויה** בשני החשבונות. כך המנוי עצמו הוא תקרה קשיחה, מעבר לשער.

---

## שער הבטיחות

כל קריאה ל-`mcp__runway__*` או `mcp__elevenlabs__*` עוברת קודם דרך `.claude/hooks/media_guard.py` (מוגדר ב-`.claude/settings.json`):

| מצב | מה קורה |
|---|---|
| כלי קריאה (רשימות, סטטוס) | עובר |
| יצירה בתוך התקרות | **חלון אישור עם המחיר** - רק לחיצה של מתן מאשרת |
| מודל לא מורשה, קליפ ארוך מ-`maxClipSeconds`, עלות מעל `maxVideoCostUsd`, או מעבר לתקרה החודשית | **חסימה** עם הסבר |
| מודל בלי תעריף ב-`config/media-pricing.json` | **חסימה** - לא מאשרים יצירה בלי מחיר |
| כלי שלא מופה ונראה כמו יצירה | חלון אישור עם אזהרה "עלות לא ידועה" |
| תקלה בשער עצמו | **חסימה** |

- **יומן ההוצאות:** `logs/media-ledger.jsonl` - כל קריאה בתשלום, עם הקרדיטים המשוערים. ממנו נספר סכום החודש.
- **בדיקה מחדש בלי כסף:** הבדיקות של השער רצות על עותק מבודד עם קריאות מדומות (ראו "אימות" בתוכנית ההפקה).
- **אל תריצו הפקה במצב שמדלג על אישורים** - החלון של השער הוא האישור הטרי שהכלל דורש.

---

## מי עושה מה

| צורך | מאיפה | למה |
|---|---|---|
| קליפ וידאו ריאליסטי | Runway `generate_video` | המודלים המורשים זמינים שם עם `model` + `duration` מפורשים, והשער מתמחר לפי שנייה |
| מוזיקת רקע | Runway `generate_music` | כולל את `eleven-music-v2.5` (אורך מדויק + `forceInstrumental`) ב-10 קרדיטים ל-30 שניות. **לכן אין צורך ב-`generate_music.py`** |
| קריינות עברית | ElevenLabs `creative_generate_speech` או Runway `generate_speech` | שניהם מריצים את מודלי ElevenLabs. ב-ElevenLabs יש ספריית קולות מלאה עם סינון `languages: ["he"]`; ב-Runway הקולות המוכנים באנגלית, וקולות מהספרייה (`search_voices`) רק עם `eleven_v4`. ההכרעה - במבחן הקול |
| תמונות | **לא דרך המחברים** | חוק 8 - רק הסקיל `generate-image`. השער חוסם את כלי התמונה בשני המחברים |
| חיבור קליפים, כתוביות, מיקס | מקומית בסקיל `generate-video` | $0 |

---

## Runway - הכלים

כל הכלים מקבלים גם `rationale` (למה קוראים לכלי). "סוג" = הסוג במפה של השער.

### יצירה (בתשלום)

| כלי (`mcp__runway__...`) | מה עושה | פרמטרים עיקריים | סוג | עלות |
|---|---|---|---|---|
| `generate_video` | וידאו מטקסט / מתמונה / עריכת וידאו | `promptText`, `model`, `duration`, `ratio`, `resolution`, `startFrame`, `endFrame`, `generateAudio` | video | לפי מודל × שניות (טבלה למטה) |
| `generate_music` | מוזיקה (MP3) | `promptText`, `model` (`lyria-3-clip` / `lyria-3-pro` / `eleven-music-v2.5`), `durationSeconds`, `forceInstrumental` | fixed 196 | בפועל 4 / 8 / 10 ל-30 שניות. השער מחשב את המקרה היקר (10 דקות) |
| `generate_speech` | קריינות (MP3) | `text`, `model` (`eleven_v3` / `eleven_multilingual_v2` / `eleven_v4`...), `voice` או `voiceId`, `languageCode` (`he`), `speed` | tts 0.02 לתו | קרדיט ל-50 תווים (v4: 5 ל-1,000) |
| `generate_multishot_video` | 3-5 סצנות מחוברות (Kling 3.0) | `storyPrompt` או `shots`, `duration` 5/10/15, `aspectRatio`, `resolution` | fixed 255 | Kling 3.0 Pro עם סאונד, 15 שניות |
| `generate_sound_effect` | אפקט קול | `promptText`, `duration`, `model` | fixed 1200 - **נחסם** | רגיל: קרדיט לשנייה (עד 30). mirelo: 2 לשנייה עד 600 |
| `generate_image` | תמונה | `promptText`, `model`, `count` | image - **נחסם** | חוק 8 |
| `generate_product_marketing_video` | פרסומת מוצר אוטומטית | `promptText`, `productImages`/`productUrl`, `duration` | fixed 641 - **נחסם** | לא פורסם; הערכה |
| `edit_video` / `expand_video` | עריכה / שינוי יחס (Aleph 2.0) | `promptText`/`targetRatio`, `video` | fixed 840 - **נחסם** | 28 לשנייה של המקור (מינימום 56) |
| `enhance_video_draft` | טיוטת Seedance 2.5 ל-1080p | `taskId` | fixed 2040 - **נחסם** | 68 לשנייה |
| `upscale_video` | הגדלת רזולוציה | `video` | fixed 1440 - **נחסם** | 0.7-1.2 לפריים |
| `convert_video_to_hdr` | HDR | `video`, `outputFormat` | fixed 1200 - **נחסם** | 20-40 לשנייה |
| `upscale_image` | הגדלת תמונה | `image`, `scaleFactor`, `flavor` | fixed 150 | 25 (150 מעל 4096px) |
| `enhance_frame_rate` | שינוי קצב פריימים | `video`, `targetFrameRate` | fixed 150 | קרדיט ל-2 שניות |
| `remove_video_background` | הסרת רקע מווידאו | `video`, `subject` | fixed 60 | קרדיט לשנייה |
| `stitch_videos` | חיבור קליפים | `clips`, `transition` | fixed 30 | קרדיט ל-20 שניות (עדיף מקומית - $0) |
| `localize_ad` | תרגום טקסט במודעה | `image`, `targetLanguage` | fixed 21 | עברית לא נתמכת |
| `remove_image_background` | חיתוך רקע | `image`, `subject` | fixed 1 | 1 |
| `run_workflow` | הרצת workflow שמור | `workflow_id` | לא ממופה - אזהרה | תלוי בגרף (`validate_workflow_graph` מעריך) |
| `import-claude-motion-from-url` | ייבוא MP4 מכתובת | `url`, `download_token` | לא ממופה - אזהרה | לא פורסם |

### חינם

- **עוברים בלי חלון:** `whoami` (גם רשימת המודלים הזמינים בחשבון), `show_plans_and_credits` (יתרת קרדיטים), `get_task`, `list_recent`, `search_voices`, `list_workspaces`, `list_brand_kits`, `get_brand_kit`, `get_skill`, `list_workflows`, `get_workflow`, `validate_workflow_graph`, `init_upload`, `complete_upload`.
- **חלון אישור ב-0 קרדיטים** (משנים משהו בחשבון): `create_workflow`, `save_workflow_version`, `feedback`.

### איך מעבירים תמונת פתיחה (image-to-video)

המחבר רץ בענן ולא רואה קבצים מקומיים, אז מעלים קודם (חינם, בלי חלון):
1. `wc -c < "<קובץ>"` ו-`file --mime-type -b "<קובץ>"` - גודל וסוג.
2. `init_upload` עם `filename`, `fileSize`, `mimeType` (png / jpeg / webp / gif) - מחזיר כתובת העלאה זמנית ופקודת curl.
3. מריצים את ה-curl (PUT) ושומרים את ה-`etag` מהתשובה.
4. `complete_upload` עם `uploadId` ו-`parts: [{partNumber: 1, etag}]` - מחזיר כתובת נכס של Runway.
5. `generate_video` עם `startFrame: {url: "<הכתובת>"}` (ואופציונלית `endFrame`). כתובת חתומה (`_jwt=`) מעתיקים כמו שהיא.

### תעריפים (קרדיטים לשנייה; קרדיט = $0.01)

מקור: עמוד התמחור של Runway (docs.dev.runwayml.com/guides/pricing), תואם למספרים שבתיאורי הכלים. השער מחשב לפי הגרסה היקרה של כל מודל, כי הוא לא קורא רזולוציה וסאונד.

| מודל (`model`) | קרדיטים לשנייה | 5 שניות | אורכים | הערות |
|---|---|---|---|---|
| `gen-4.5` | 12 | 60 (~$0.60) | 2-10 | בלי סאונד. בלי תמונת פתיחה - רק 16:9 |
| `veo-3.1` | 40 עם סאונד / 20 בלי | 200 (~$2.00)* | 4 / 6 / 8 | 1080p רק ב-8 שניות. 8 שניות = $3.20 - **מעל התקרה לקריאה** |
| `seedance-2.5` | 68 ב-1080p / 30 ב-720p / 20 ב-480p | 340 (~$3.40) - **נחסם** | 4-30 | מינימום 80 לקליפ. השער מתמחר לפי 1080p, אז עובר רק עד 4 שניות |
| `kling-3-pro` | 17 עם סאונד / 12 בלי | 85 (~$0.85) | 5 / 10 / 15 | 1080p. ב-`allowedVideoModels` (תוקן מ-`kling3.0` ב-28/10/2026) |
| `kling-3-standard` | 13 עם סאונד / 9 בלי | 65 (~$0.65) | 3-15 | 720p. גם הוא לא ברשימה המורשית |

\* Veo 3.1 לא מקבל 5 שניות - 4 שניות = 160, 6 שניות = 240.

- **בלי `model`** המחבר בוחר `seedance-2` - לא ברשימה, אז השער חוסם. תמיד להעביר `model` ו-`duration` במפורש.
- **מנוי Pro:** 2,250 קרדיטים בחודש (התקרה ב-`maxRunwayCreditsPerMonth`).
- **נבדק ב-`whoami` (28/10/2026):** חשבון אישי, 2,250 קרדיטים, אין מודלים שעומדים לצאת משימוש. זמינים: `veo-3.1`, `seedance-2.5`, `kling-3-pro`, `gen-4.5` (ועוד), מוזיקה `eleven-music-v2.5` / `lyria-3-*`, קריינות `eleven_v3` / `eleven_v4` / `eleven_multilingual_v2`.

---

## ElevenLabs - הכלים

163 כלים בשתי משפחות. **`agents_*`** (כ-120 כלים) - סוכנים קוליים לטלפון ולצ'אט. לא בשימוש במכונה; כלי קריאה (`agents_get_*`, `agents_list_*`) עוברים, וכל השאר (כולל מחיקות) מקבלים חלון אישור עם אזהרה. **`creative_*`** - ההפקה. כל יצירה נוחתת על "flow" (קנבס עם קישור לעריכה). כל הכלים מקבלים `context` (למה קוראים לכלי).

| כלי (`mcp__elevenlabs__...`) | מה עושה | פרמטרים עיקריים | סוג במפה |
|---|---|---|---|
| `creative_generate_speech` | קריינות | `prompt` (הטקסט), `model_id` (`eleven_v3` / `eleven_v4` / `eleven_multilingual_v2` / flash / turbo), `voice_id`, `generations_count` (ברירת מחדל 2, עד 4), `estimate_only` | tts - 4 לתו (קרדיט לתו × עד 4 גרסאות) |
| `creative_list_voices` | חיפוש קולות | `languages: ["he"]`, `gender`, `age`, `use_cases`, `search` | קריאה |
| `creative_design_voice` + `creative_save_designed_voice` | עיצוב קול חדש מתיאור, ושמירה | תיאור קול, שורה לדוגמה, שפה | לא ממופה - אזהרה / 0 |
| `creative_generate_video` | וידאו | `prompt`, `model_id`, `connect_from` | video - **נחסם** (שמות המודלים לא ברשימה המורשית, ואין פרמטר אורך) |
| `creative_generate_in_flow` | כל סוג צומת: `music`, `sfx`, `video-to-music`, `dubbing`... | `node_type`, `model_id`, `prompt` | fixed 30,000 - **נחסם** (מחיר לא חסום) |
| `creative_run_flow_nodes` | הרצת צמתים על הקנבס | `flow_id`, צמתים | fixed 30,000 - **נחסם** |
| `creative_generate_image` / `creative_edit_image` | תמונות | `prompt`, `model_id` | image - **נחסם** (חוק 8) |
| `creative_transcribe_audio` | תמלול | `connect_from` | לא ממופה - אזהרה |
| `creative_create_flow`, `creative_add_flow_node`, `creative_connect_flow_nodes`, `creative_upload_flow_reference`, `creative_attach_reference_file`, brand kit... | עבודה על הקנבס בלי להריץ | | fixed 0 (חלון אישור) |
| `creative_get_*`, `creative_list_*`, `creative_show_flow_results` | קריאה, סטטוס, מדריכי מודלים | | קריאה |

- **תעריף:** מנוי Starter = 30,000 קרדיטים ב-$6 (קרדיט ≈ $0.0002). קריינות: קרדיט לתו (פורסם ל-multilingual v2; ל-v3/v4 לא פורסם - מניחים אותו דבר). מוזיקה: 900 קרדיטים לדקה.
- **`estimate_only: true`** מחזיר מחיר בלי לייצר - אבל השער עדיין מתייחס לקריאה כיצירה (חלון אישור, ונרשם ביומן).
- **קריינות עברית:** מודל `eleven_v3` (או `eleven_v4`), קול מ-`creative_list_voices` עם `languages: ["he"]`. קול המותג: voice id ב-`clients/<לקוח>/style.md` (⏳ אחרי מבחן הקול).
- **מוזיקה - נבדק:** אין כלי מוזיקה ייעודי. יש צומת `music` (`eleven_music_v2_5`) דרך `creative_generate_in_flow`, אבל השער חוסם אותו כי הכלי כללי. **מוזיקה מייצרים ב-Runway** (`generate_music` עם `eleven-music-v2.5`) - אותו מודל, מתומחר בשער, ובלי `generate_music.py`.

---

## HyperFrames - מושן-גרפיקס מקומי ($0)

לא מחבר ולא בתשלום: CLI מקומי שמרנדר HTML לווידאו (heygen-com/hyperframes). **מופעל רק דרך `python3 .claude/skills/hyperframes-video/hf.py`** (גרסה קבועה, Node 22 מ-nvm, בלי טלמטריה, בלי מפתחות בסביבה). ההכרעות המלאות: `docs/hyperframes.md`.

| מותר דרך `hf.py` | חסום |
|---|---|
| `init`, `render` (dry-run ← `--confirm`), ו-`run -- check / lint / validate / snapshot / timeline / keyframes / inspect / compositions / info / docs / doctor / catalog / add / media-treatment / compare / grade-compare` | `publish`, `auth`, `cloud` / `lambda` / `cloudrun`, `tts`, `transcribe`, `models`, `remove-background`, `capture`, `preview` / `present` / `open` / `catch-up`, `skills`, `upgrade`, `clean`, `beats` / `audio` / `normalize-audio`, `feedback`, וכל `npx hyperframes` ישיר |

**החלקים בתשלום של HeyGen** (רינדור בענן, קול ומוזיקה של HeyGen, אווטארים) - לא בשימוש, ואין חשבון. סאונד לסרטון HyperFrames: ה-mp4 נכנס כ-`clip` ל-`generate-video`, וקול/מוזיקה מ-ElevenLabs/Runway דרך השער.

## לקחי מבחן ההשוואה

**סבב ראשון (28/10/2026, ריל caps-embroidery):** כל מודל קיבל סצנה אחרת, אז זו לא השוואה מלאה. Kling 3.0 Pro נתן את התקריב המשכנע ביותר ב-85 קרדיטים בלבד. Veo 3.1 שמר יפה על פריים רחב, אבל הסאונד שלו חלש, ובצילום שאינו 9:16 הוסיף פסים שחורים. Seedance 2.5 ב-1080p נתן את הקליפ החד ביותר והכי יקר (272). המבחן המלא (אותו פריים בשלושתם) עוד פתוח. פירוט ב-`docs/video-styles.md` (סבב 2).

**המבחן המלא (עוד פתוח):** (אותה תמונת פתיחה ואותו פרומפט ב-Veo 3.1 / Kling 3.0 / Seedance 2.5 - מי ניצח ולמה. המנצח נכנס ל-`allowedVideoModels` כברירת מחדל.)
