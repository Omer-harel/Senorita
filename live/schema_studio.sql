-- הסטודיו - תוספת 04/11/2026: הפוסטים האורגניים של מתן עצמו, מהטלפון, בלי להיכנס ל-Meta (docs/organic-studio-plan.md).
-- נכתב משרת ה-hub (מתן מהדף, אחרי כניסה) ומ-live/studio.py במק (ה-runner). מריצים פעם אחת ב-SQL Editor.
-- status: draft (טיוטה) · ready (מתן לחץ "לתזמון" - מחכה למק) · working (המק מעבד/מתזמן עכשיו) ·
--         scheduled (תוזמן דרך tools/meta-organic.py) · failed (ה-dry-run נכשל - הכרטיס מראה למה) · cancelled (בוטל)
-- time: שעון ישראל, YYYY-MM-DDTHH:MM - אותו פורמט כמו schedule.json.
-- images: רשימת {path, name, size, processed} - path = הקובץ המקורי בדלי, processed = הגרסה 4:5 עם מגירת הלוגו (המק מכין).
-- check: תוצאת ה-dry-run האחרונה מהמק {hash, ok, errors[], warnings[], at}. result: מה נוצר {folder, key, fb, ig, pushed}.
-- הלחיצה "לתזמון" מאחורי הכניסה היא ה"כן" של מתן לפוסט שלו (הכרעה ב: 04/11/2026). המק מריץ --confirm רק לשורות ready כאן.

create table if not exists public.studio_posts (
  id                bigint generated always as identity primary key,
  created_at        timestamptz not null default now(),
  updated_at        timestamptz not null default now(),
  created_by        text,
  title             text,
  caption_facebook  text,
  caption_instagram text,
  same_caption      boolean not null default true,
  platforms         jsonb not null default '["facebook","instagram"]'::jsonb,
  time              text check (time is null or time ~ '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$'),
  alt_text          text,
  images            jsonb not null default '[]'::jsonb,
  status            text not null default 'draft'
                    check (status in ('draft', 'ready', 'working', 'scheduled', 'failed', 'cancelled')),
  ready_at          timestamptz,
  cancel_requested  boolean not null default false,
  "check"           jsonb,
  result            jsonb,
  error             text
);
create index if not exists studio_posts_time on public.studio_posts (time);
create index if not exists studio_posts_status on public.studio_posts (status, updated_at desc);

-- תמונת מצב של הלוח (הפוסטים של מאיה, מה מתוזמן בפייסבוק) - המק כותב פעם בשעה, השרת קורא.
create table if not exists public.studio_sync (
  id          text primary key,
  data        jsonb not null default '{}'::jsonb,
  updated_at  timestamptz not null default now()
);

grant select, insert, update, delete on public.studio_posts, public.studio_sync to service_role;
grant usage, select on all sequences in schema public to service_role;
revoke all on public.studio_posts, public.studio_sync from anon, authenticated;
alter table public.studio_posts enable row level security;
alter table public.studio_sync enable row level security;

-- דלי Storage פרטי לתמונות (המקור מהטלפון + הגרסה המעובדת). עד 10MB לקובץ. רק service_role.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('studio', 'studio', false, 10485760, array['image/jpeg', 'image/png', 'image/webp', 'image/heic', 'image/heif'])
on conflict (id) do nothing;

do $$
begin
  if not exists (select 1 from pg_publication_tables
                 where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = 'studio_posts') then
    alter publication supabase_realtime add table public.studio_posts;
  end if;
end $$;
