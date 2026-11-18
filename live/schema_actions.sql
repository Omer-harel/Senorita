-- פעולות של איתן מהממשק - תוספת 18/11/2026 (docs/eitan-actions.md).
-- מריצים פעם אחת ב-SQL Editor של Supabase (פרויקט madpesa-live). בטוח להריץ שוב.
--
-- איתן (או סוכן אחר) מכין פעולה ופותח בקשה (python3 live/ask.py action ...). המק (live/actions.py, thread ב-runner)
-- מריץ dry-run של הכלי הנעול ושומר כאן מה יקרה וטביעת אצבע. מתן רואה כרטיס במרכז האישורים ולוחץ "לאשר ולבצע" -
-- השרת רושם את האישור (המייל מהכניסה, לא מהדף). המק מבצע רק שורה מאושרת, רק אם טביעת האצבע לא השתנתה.
--
-- kind:   publish_landing (tools/publish-landing.py ← push של public/<slug>)
--         create_ads      (tools/meta-upload.js - תמיד PAUSED; הפעלה רק ידנית ב-Ads Manager)
-- status: pending  (נפתחה, המק עוד לא בדק)      · invalid  (ה-dry-run נכשל - הסיבה ב-error)
--         ready    (מחכה ללחיצה של מתן)          · declined (מתן לחץ "לא עכשיו")
--         approved (מתן אישר, מחכה למק)           · working  (המק מבצע)
--         done     (בוצע)  · failed (נכשל באמצע)  · refused (המק סירב - השתנה / כפול / פג)  · expired (לא נענתה בזמן)
-- check:  {ok, hash, lines, summary, warnings, at} - ה-dry-run שמתן ראה.
-- אין delete: ההיסטוריה נשמרת.

create table if not exists public.actions (
  id             bigint generated always as identity primary key,
  created_at     timestamptz not null default now(),
  updated_at     timestamptz not null default now(),
  client         text not null default 'madpesa',
  agent_name     text not null,
  kind           text not null check (kind in ('publish_landing', 'create_ads')),
  params         jsonb not null default '{}'::jsonb,
  title          text not null check (char_length(title) between 1 and 200),
  body           text,
  status         text not null default 'pending'
                 check (status in ('pending', 'invalid', 'ready', 'declined', 'approved', 'working',
                                   'done', 'failed', 'refused', 'expired')),
  "check"        jsonb,
  approved_by    text,
  approved_at    timestamptz,
  approved_hash  text,
  result         jsonb,
  error          text,
  done_at        timestamptz
);
create index if not exists actions_status on public.actions (status, created_at);
create index if not exists actions_client on public.actions (client, id desc);

grant select, insert, update on public.actions to service_role;
grant usage, select on all sequences in schema public to service_role;
revoke all on public.actions from anon, authenticated;
alter table public.actions enable row level security;

do $$
begin
  if not exists (select 1 from pg_publication_tables
                 where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = 'actions') then
    alter publication supabase_realtime add table public.actions;
  end if;
end $$;
