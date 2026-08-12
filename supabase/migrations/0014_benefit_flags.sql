-- Structured arbeidsvoorwaarden (benefits) flags on vacancies, extracted
-- from the free-text description/requirements/benefits fields (see
-- scraper/src/scraper/benefits_classify.py) so competitors can be compared
-- side by side on a fixed set of categories instead of only free text.

alter table public.vacancies
  add column if not exists benefit_bonus boolean not null default false,
  add column if not exists benefit_travel_allowance boolean not null default false,
  add column if not exists benefit_pension boolean not null default false,
  add column if not exists benefit_training_budget boolean not null default false,
  add column if not exists benefit_lease_car boolean not null default false,
  add column if not exists benefit_shift_allowance boolean not null default false,
  add column if not exists vacation_days integer;

comment on column public.vacancies.benefit_bonus is 'Vacaturetekst noemt een bonus, winstuitkering of 13e maand.';
comment on column public.vacancies.benefit_travel_allowance is 'Vacaturetekst noemt een reiskosten- of kilometervergoeding.';
comment on column public.vacancies.benefit_pension is 'Vacaturetekst noemt een pensioenregeling.';
comment on column public.vacancies.benefit_training_budget is 'Vacaturetekst noemt een opleidingsbudget of opleidingsmogelijkheden.';
comment on column public.vacancies.benefit_lease_car is 'Vacaturetekst noemt een leaseauto/auto van de zaak.';
comment on column public.vacancies.benefit_shift_allowance is 'Vacaturetekst noemt een ploegen- of onregelmatigheidstoeslag.';
comment on column public.vacancies.vacation_days is 'Aantal vakantiedagen (o.b.v. volledige werkweek) zoals expliciet genoemd in de vacaturetekst; null als niet genoemd.';
