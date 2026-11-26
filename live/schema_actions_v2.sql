-- פעולות של איתן מהממשק - תוספת 26/11/2026: הפעלת קמפיין (activate_ads) בכרטיס "לבצע".
-- מריצים פעם אחת ב-SQL Editor של Supabase (פרויקט madpesa-live), אחרי live/schema_actions.sql. בטוח להריץ שוב.
--
-- activate_ads: tools/meta-ads-control.py activate (אושר ע"י מתן 26/11/2026). הכרטיס מציג את הסכום מה-dry-run
--               (check.expect), מתן לוחץ "להפעיל, עד X ₪", והמק מריץ --confirm --action <id>.

alter table public.actions drop constraint if exists actions_kind_check;
alter table public.actions add constraint actions_kind_check
  check (kind in ('publish_landing', 'create_ads', 'activate_ads'));
