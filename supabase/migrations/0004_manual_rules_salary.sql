-- Adds salary correction support to manual_classification_rules, so a
-- reviewer can fix a wrong/missing salary on /controle and have it
-- reapplied automatically on every future scrape.

alter table public.manual_classification_rules
  drop constraint if exists manual_classification_rules_rule_type_check;

alter table public.manual_classification_rules
  add constraint manual_classification_rules_rule_type_check
  check (rule_type in ('title_to_family', 'seniority_override', 'location_override', 'salary_override'));

alter table public.manual_classification_rules
  add column if not exists salary_min_override numeric(10,2),
  add column if not exists salary_max_override numeric(10,2),
  add column if not exists salary_period_override text check (salary_period_override in ('hour', 'four_weeks', 'month', 'year')),
  add column if not exists salary_published_override boolean;

comment on column public.manual_classification_rules.salary_published_override is
  'When a salary_override rule sets this to false, it clears a wrongly-parsed salary rather than fixing an amount.';
