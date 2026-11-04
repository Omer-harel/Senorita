-- מעקב לידים - תוספת 04/11/2026: פניות מדפי הנחיתה (go.madpesa.co.il) והזנה ידנית מחדר הצוות.
-- נכתב רק משרת ה-hub (service_role). מריצים פעם אחת ב-SQL Editor (גם נכלל ב-schema.sql להתקנה חדשה).
-- kind: form (טופס) · whatsapp (לחיצה על וואטסאפ) · phone (לחיצה על טלפון) · manual (הזנה ידנית בחדר הצוות)
-- status: new (חדש) · replied (נענה) · quote (הצעה) · won (נסגר) · lost (לא רלוונטי)
-- code: קוד פנייה קצר שמוצמד להודעת הוואטסאפ של הלקוח - ככה מתאימים שיחה לכרטיס.
-- campaign: ה-utm_campaign מקישור המודעה (למשל hitech-tshirts-a). המיפוי לשם הקמפיין ב-Meta - ב-plan*.json.
-- ip_hash: sha256 של IP + מלח יומי, רק להגבלת קצב. ה-IP עצמו לא נשמר.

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
