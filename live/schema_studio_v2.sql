-- הסטודיו - תוספת 06/11/2026: סטוריז ורילים מהטלפון (docs/organic-studio-plan.md, שלבים ב׳-ג׳).
-- מריצים פעם אחת ב-SQL Editor של Supabase, אחרי schema_studio.sql. בטוח להריץ שוב (if not exists / do nothing).
--
-- kind:  post (פוסט לפיד, ברירת המחדל - כל השורות הקיימות) · story (סטורי 9:16, 24 שעות, בלי כיתוב) · reel (ריל, וידאו 9:16 עם כיתוב)
-- video: {path, name, size, kind: mp4|mov, processed, cover, duration, width, height, error} - path = הסרטון המקורי מהטלפון בדלי,
--        processed = הגרסה שהמק המיר (1080×1920 H.264, עד 50MB), cover = פריים לכריכה (jpg). המק ממלא.
-- cta:   הקריאה לפעולה שנצרבת בתמונת הסטורי (ל-API של Meta אין סטיקרים). ריק = בלי.
-- publish_now: "עכשיו" (אושר 06/11/2026) - במקום שעה: המק מפרסם מיד אחרי הלחיצה, דרך אותו כלי נעול (time: "now").

alter table public.studio_posts
  add column if not exists kind  text not null default 'post' check (kind in ('post', 'story', 'reel')),
  add column if not exists video jsonb,
  add column if not exists cta   text,
  add column if not exists publish_now boolean not null default false;

-- הדלי: עד 50MB לקובץ (סרטון), וגם mp4 / mov. בלי תוכנית בתשלום Supabase מגבילה קובץ ל-50MB - זו גם תקרת הריל בריפו.
update storage.buckets
   set file_size_limit = 52428800,
       allowed_mime_types = array['image/jpeg', 'image/png', 'image/webp', 'image/heic', 'image/heif', 'video/mp4', 'video/quicktime']
 where id = 'studio';
