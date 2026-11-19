-- הזמנות אונליין - תוספת 19/11/2026: הקיוסק של לקוח (go.madpesa.co.il/<slug>/) ומסך המטבח (hub.madpesa.co.il/k/<token>).
-- נכתב ונקרא רק משרת ה-hub (service_role), דרך hub_server/orders.py. מריצים פעם אחת ב-SQL Editor של madpesa-live.
-- בטוח להריץ שוב (if not exists). פרטים: docs/orders.md.
--
-- status:   awaiting_payment (מחכה לתשלום - המטבח לא רואה) · new (הזמנה חדשה) · preparing (בהכנה) · ready (מוכן)
--           · hold (בהשהייה) · done (נמסרה) · cancelled (בוטלה)
-- place:    takeaway (לקחת) · dinein (לשבת במקום)        source: phone (הטלפון של הלקוח) · kiosk (טאבלט על הדלפק)
-- pay_mode: counter (משלמים בקופה באיסוף) · demo (תשלום לדוגמה, בדיקות בלבד) · card (סליקה - עוד לא מחובר)
-- number:   מספר ההזמנה של היום (1, 2, 3...) - זה מה שקוראים ללקוח. ייחודי ללקוח וליום.
-- token:    מזהה אקראי לדף המעקב של הלקוח. מי שמחזיק בו רואה רק את ההזמנה הזו.
-- items:    [{id, name, qty, unit, sum, opts: [{group, label, choice, name, add, default}]}] - כפי שהשרת חישב מהתפריט.
-- אין כאן פרטי אשראי, ולא יהיו: סליקה תהיה בדף של חברת הסליקה, וכאן יישמר רק מזהה העסקה (pay_ref).

create table if not exists public.orders (
  id          bigint generated always as identity primary key,
  client      text not null check (client ~ '^[a-z0-9][a-z0-9-]{0,40}$'),
  token       text not null check (char_length(token) between 16 and 64),
  number      integer not null check (number > 0),
  day         date not null,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  status      text not null default 'new'
              check (status in ('awaiting_payment', 'new', 'preparing', 'ready', 'hold', 'done', 'cancelled')),
  place       text not null check (place in ('takeaway', 'dinein')),
  source      text not null default 'phone' check (source in ('phone', 'kiosk')),
  name        text not null check (char_length(name) between 2 and 40),
  phone       text,
  note        text,
  items       jsonb not null,
  total_ils   numeric(10,2) not null check (total_ils >= 0),
  pay_mode    text not null check (pay_mode in ('counter', 'demo', 'card')),
  paid        boolean not null default false,
  paid_at     timestamptz,
  pay_ref     text,
  ready_at    timestamptz,
  done_at     timestamptz
);
create unique index if not exists orders_token on public.orders (token);
create unique index if not exists orders_day_number on public.orders (client, day, number);
create index if not exists orders_kitchen on public.orders (client, day, status, created_at);

grant select, insert, update, delete on public.orders to service_role;
grant usage, select on all sequences in schema public to service_role;
revoke all on public.orders from anon, authenticated;
alter table public.orders enable row level security;
