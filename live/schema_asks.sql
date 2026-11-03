-- חדר הצוות החי - תוספת 04/11/2026: בקשות של סוכנים למתן ("מחכה לך") עם כפתורים ותשובות.
-- מריצים פעם אחת ב-SQL Editor (גם נכלל ב-schema.sql להתקנה חדשה).
-- kind: approve (מאשר/לא מאשר) · reply (תיבת תשובה) · multi (כמה סעיפים) · paid (עולה כסף - רק להעביר לאיתן במק או לא עכשיו)
-- items (ל-multi): [{"id":"1","title":"...","text":"...","options":["..."],"note":true}]
-- answer: {"decision":"approve|reject|forward|later","note":"...","items":{"1":{"choice":"...","text":"..."}}}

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
