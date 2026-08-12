-- Vacancies that have nothing to do with SMT's own business (corporate
-- IT/HR/marketing/finance roles at a competitor, say) should never sit in
-- the review queue or pollute dashboard counts waiting for a human to
-- notice. A new 'excluded' classification_status, set automatically by a
-- keyword rule (see scraper/src/scraper/relevance.py), keeps them out of
-- default views while staying fully auditable via excluded_reason and an
-- explicit "show excluded" filter - nothing is silently deleted.

alter table public.vacancies drop constraint if exists vacancies_classification_status_check;
alter table public.vacancies add constraint vacancies_classification_status_check
  check (classification_status in ('pending', 'auto', 'manual', 'needs_review', 'excluded'));

alter table public.vacancies add column if not exists excluded_reason text;

comment on column public.vacancies.excluded_reason is 'The keyword that triggered automatic exclusion (classification_status = ''excluded''), e.g. "marketing" - null for every other status.';
