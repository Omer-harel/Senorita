-- חדר הצוות החי - הסכמה ב-Supabase. מריצים פעם אחת ב-SQL Editor של הפרויקט.
-- שלוש טבלאות: agents (מצב נוכחי לכל סוכן), agent_events (לוג), commands (תור משימות מהממשק).
-- אבטחה: RLS מופעל בלי שום policy - anon ו-authenticated לא רואים ולא כותבים כלום.
-- רק service_role (ה-hook, ה-runner ושרת ה-hub, כולם בצד השרת) עובד מול הטבלאות.

create table if not exists public.agents (
  name         text primary key,
  status       text not null default 'offline'
               check (status in ('idle', 'working', 'waiting_approval', 'error', 'offline')),
  current_task text,
  current_tool text,
  session_id   text,
  updated_at   timestamptz not null default now()
);

create table if not exists public.agent_events (
  id          bigint generated always as identity primary key,
  agent_name  text not null,
  session_id  text,
  event       text not null,
  tool_name   text,
  message     text,
  payload     jsonb,
  created_at  timestamptz not null default now()
);
create index if not exists agent_events_agent_time on public.agent_events (agent_name, created_at desc);
create index if not exists agent_events_time on public.agent_events (created_at desc);

create table if not exists public.commands (
  id          bigint generated always as identity primary key,
  agent_name  text not null,
  prompt      text not null check (char_length(prompt) between 1 and 4000),
  resume      boolean not null default false,
  status      text not null default 'pending'
              check (status in ('pending', 'running', 'done', 'failed')),
  result      text,
  session_id  text,
  cost_usd    numeric,
  created_at  timestamptz not null default now(),
  started_at  timestamptz,
  finished_at timestamptz
);
create index if not exists commands_pending on public.commands (created_at) where status = 'pending';

-- הרשאות מפורשות: רק service_role. anon ו-authenticated לא מקבלים כלום, גם אם הפרויקט חושף טבלאות אוטומטית.
grant usage on schema public to service_role;
grant select, insert, update, delete on public.agents, public.agent_events, public.commands to service_role;
grant usage, select on all sequences in schema public to service_role;
revoke all on public.agents, public.agent_events, public.commands from anon, authenticated;

alter table public.agents       enable row level security;
alter table public.agent_events enable row level security;
alter table public.commands     enable row level security;

-- Realtime - לשימוש עתידי (היום הדף שואל את שרת ה-hub כל 3 שניות)
do $$
declare t text;
begin
  foreach t in array array['agents', 'agent_events', 'commands'] loop
    if not exists (select 1 from pg_publication_tables
                   where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = t) then
      execute format('alter publication supabase_realtime add table public.%I', t);
    end if;
  end loop;
end $$;

-- ===== בקשות למתן ("מחכה לך") - ראו schema_asks.sql =====
create table if not exists public.asks (
  id          bigint generated always as identity primary key,
  agent_name  text not null,
  kind        text not null check (kind in ('approve', 'reply', 'multi', 'paid')),
  title       text not null check (char_length(title) between 1 and 200),
  body        text,
  items       jsonb not null default '[]'::jsonb,
  source      text,
  status      text not null default 'open' check (status in ('open', 'answered', 'forwarded', 'declined')),
  answer      jsonb not null default '{}'::jsonb,
  created_at  timestamptz not null default now(),
  answered_at timestamptz
);
create index if not exists asks_open on public.asks (created_at desc) where status = 'open';

grant select, insert, update, delete on public.asks to service_role;
grant usage, select on all sequences in schema public to service_role;
revoke all on public.asks from anon, authenticated;
alter table public.asks enable row level security;

do $$
begin
  if not exists (select 1 from pg_publication_tables
                 where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = 'asks') then
    alter publication supabase_realtime add table public.asks;
  end if;
end $$;


-- ===== לידים מדפי הנחיתה - ראו schema_leads.sql =====

create table if not exists public.leads (
  id                bigint generated always as identity primary key,
  code              text not null check (char_length(code) between 4 and 8),
  created_at        timestamptz not null default now(),
  kind              text not null check (kind in ('form', 'whatsapp', 'phone', 'manual')),
  slug              text not null check (slug ~ '^[a-z0-9][a-z0-9-]{0,60}$'),
  campaign          text,
  utm_source        text,
  utm_medium        text,
  utm_content       text,
  utm_term          text,
  fbclid            text,
  referrer          text,
  name              text,
  phone             text,
  email             text,
  message           text,
  status            text not null default 'new'
                    check (status in ('new', 'replied', 'quote', 'won', 'lost')),
  note              text,
  deal_value_ils    numeric(12,2) check (deal_value_ils is null or deal_value_ils >= 0),
  status_changed_at timestamptz,
  updated_at        timestamptz not null default now(),
  ip_hash           text,
  user_agent        text
);
create unique index if not exists leads_code on public.leads (code);
create index if not exists leads_time on public.leads (created_at desc);
create index if not exists leads_status on public.leads (status, created_at desc);
create index if not exists leads_campaign on public.leads (campaign, created_at desc);

grant select, insert, update, delete on public.leads to service_role;
grant usage, select on all sequences in schema public to service_role;
revoke all on public.leads from anon, authenticated;
alter table public.leads enable row level security;

do $$
begin
  if not exists (select 1 from pg_publication_tables
                 where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = 'leads') then
    alter publication supabase_realtime add table public.leads;
  end if;
end $$;


-- ===== הסטודיו (live/schema_studio.sql) =====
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
