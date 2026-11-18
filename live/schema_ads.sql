-- כפתורי הקמפיינים - תוספת 18/11/2026 (docs/ads-control.md, שלב 1: השהיה ותאריך סיום).
-- מריצים פעם אחת ב-SQL Editor של Supabase (פרויקט madpesa-live). בטוח להריץ שוב.
--
-- כל לחיצה של מתן על "להשהות" או "תאריך סיום" בדף הקמפיינים = שורה כאן. השרת כותב אותה (המייל מהכניסה, לא מהדף),
-- וה-runner במק (live/ads.py) מריץ את הכלי הנעול tools/meta-ads-control.py רק לשורות כאלה.
-- status: requested (נלחץ, מחכה למק) · working (המק מבצע) · done (בוצע) · failed (Meta החזירה שגיאה)
--         · refused (הכלי סירב - הסיבה ב-error) · expired (המק לא לקח בזמן - ללחוץ שוב)
-- params:   {end: "YYYY-MM-DD"} לתאריך סיום.
-- expected: מה שמתן ראה בדף כשלחץ {end_before} - אם Meta השתנתה מאז, הכלי מסרב.
-- אין delete: ההיסטוריה של הלחיצות נשמרת.

create table if not exists public.ads_actions (
  id              bigint generated always as identity primary key,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now(),
  client          text not null,
  created_by      text not null check (char_length(created_by) between 1 and 200),
  action          text not null check (action in ('pause', 'set_end')),
  campaign_id     text not null check (campaign_id ~ '^\d{6,25}$'),
  campaign_folder text not null,
  campaign_label  text,
  params          jsonb not null default '{}'::jsonb,
  expected        jsonb,
  status          text not null default 'requested'
                  check (status in ('requested', 'working', 'done', 'failed', 'refused', 'expired')),
  "check"         jsonb,
  result          jsonb,
  error           text,
  done_at         timestamptz
);
create index if not exists ads_actions_status on public.ads_actions (status, created_at);
create index if not exists ads_actions_client on public.ads_actions (client, id desc);

grant select, insert, update on public.ads_actions to service_role;
grant usage, select on all sequences in schema public to service_role;
revoke all on public.ads_actions from anon, authenticated;
alter table public.ads_actions enable row level security;

do $$
begin
  if not exists (select 1 from pg_publication_tables
                 where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = 'ads_actions') then
    alter publication supabase_realtime add table public.ads_actions;
  end if;
end $$;
