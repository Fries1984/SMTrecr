-- AI fallback classification (see scraper/src/scraper/ai_classify.py):
-- only invoked for vacancy titles the rule-based normalizer and relevance
-- check both fail to resolve. A new 'ai_classified' status keeps this
-- distinct from a deterministic rule match ('auto') or a human
-- correction ('manual') - it behaves identically everywhere in the
-- dashboard (never hidden, unlike 'excluded'), but stays visibly
-- distinguishable and auditable via ai_reason, exactly like an automatic
-- exclusion is auditable via excluded_reason.

alter table public.vacancies drop constraint if exists vacancies_classification_status_check;
alter table public.vacancies add constraint vacancies_classification_status_check
  check (classification_status in ('pending', 'auto', 'manual', 'needs_review', 'excluded', 'ai_classified'));

alter table public.vacancies add column if not exists ai_reason text;

comment on column public.vacancies.ai_reason is 'Gemini''s explanation for a classification_status = ''ai_classified'' functiegroep pick - null for every other status. An AI-driven exclusion instead sets excluded_reason (prefixed "ai: ") the same way a keyword-driven one does.';
