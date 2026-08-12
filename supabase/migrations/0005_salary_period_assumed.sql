-- Tracks when salary_period was assumed (defaulted to "month" because the
-- source published an amount but never stated a period) rather than read
-- directly off the page. Lets the UI mark these clearly instead of
-- presenting an assumption as a stated fact.

alter table public.vacancies
  add column if not exists salary_period_assumed boolean not null default false;

comment on column public.vacancies.salary_period_assumed is
  'True when salary_period was defaulted to "month" for a plausible monthly amount because the source never stated a period, rather than read from the text.';
