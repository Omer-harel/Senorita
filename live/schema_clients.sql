-- כמה לקוחות - תוספת 17/11/2026: לכל שורה יש לקוח (ה-slug מ-clients/<לקוח>/client.json, למשל madpesa / liraz-swisa).
-- מריצים פעם אחת ב-SQL Editor של madpesa-live. בטוח להריץ שוב (if not exists).
-- כל השורות הקיימות מקבלות 'madpesa' - הן אכן של מדפסה, והקוד הישן (שלא שולח client) ממשיך לעבוד.
-- הקוד יודע לעבוד גם לפני שהקובץ הזה הורץ: בלי העמודה הכל נחשב מדפסה.

alter table public.leads        add column if not exists client text not null default 'madpesa';
alter table public.studio_posts add column if not exists client text not null default 'madpesa';
alter table public.asks         add column if not exists client text not null default 'madpesa';
alter table public.commands     add column if not exists client text not null default 'madpesa';
alter table public.agent_events add column if not exists client text not null default 'madpesa';

do $$
begin
  if not exists (select 1 from pg_constraint where conname = 'leads_client_slug') then
    alter table public.leads        add constraint leads_client_slug        check (client ~ '^[a-z0-9][a-z0-9-]{0,40}$');
    alter table public.studio_posts add constraint studio_posts_client_slug check (client ~ '^[a-z0-9][a-z0-9-]{0,40}$');
    alter table public.asks         add constraint asks_client_slug         check (client ~ '^[a-z0-9][a-z0-9-]{0,40}$');
    alter table public.commands     add constraint commands_client_slug     check (client ~ '^[a-z0-9][a-z0-9-]{0,40}$');
    alter table public.agent_events add constraint agent_events_client_slug check (client ~ '^[a-z0-9][a-z0-9-]{0,40}$');
  end if;
end $$;

create index if not exists leads_client_created_idx        on public.leads (client, created_at desc);
create index if not exists studio_posts_client_idx         on public.studio_posts (client);
create index if not exists asks_client_idx                 on public.asks (client);
create index if not exists commands_client_idx             on public.commands (client);

-- studio_sync: בלי עמודה חדשה - המזהה כולל את הלקוח: board (מדפסה), board:<slug>, approve:<slug>:<תיקייה>.
