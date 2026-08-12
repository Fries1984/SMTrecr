-- Rich, structured arbeidsvoorwaarden (benefits) model, layered on top of
-- the simple boolean flags from 0014 rather than replacing them: those 6
-- columns keep working exactly as before (the scraper now derives them
-- automatically from this new model, see
-- scraper/src/scraper/benefits_classify.py), while this JSONB column
-- carries ~50 categories with tri-state offered/not-offered/not-mentioned
-- semantics plus confidence/source/detection metadata.
--
-- Tri-state contract (never collapse "not mentioned" into "not offered"):
--   key absent, or "offered": null  -> not mentioned (no signal either way)
--   "offered": false               -> an explicit negation was detected
--   "offered": true                -> detected as offered
--
-- Example entry:
-- {
--   "company_vehicle": {
--     "offered": true,
--     "confidence": 0.92,
--     "source_text": "Je rijdt met een volledig uitgeruste bedrijfsbus.",
--     "detection_method": "regex",
--     "conflicting": false,
--     "private_use": true
--   }
-- }

alter table public.vacancies
  add column if not exists benefits_detail jsonb not null default '{}'::jsonb;

comment on column public.vacancies.benefits_detail is
  'Rijk arbeidsvoorwaardenmodel per canonieke benefit-key (zie scraper/src/scraper/benefits_taxonomy.py): tri-state offered (true/false/null=niet vermeld) + confidence/source_text/detection_method. De 6 benefit_* boolean-kolommen en vacation_days blijven bestaan en worden automatisch afgeleid uit dit veld.';

create index if not exists idx_vacancies_benefits_detail
  on public.vacancies using gin (benefits_detail);

-- Allow /controle corrections on individual benefit detections to be saved
-- as a reusable rule, same mechanism as title_to_family/location_override/
-- salary_override (see scraper/src/scraper/manual_rules.py).
alter table public.manual_classification_rules
  drop constraint if exists manual_classification_rules_rule_type_check;

alter table public.manual_classification_rules
  add constraint manual_classification_rules_rule_type_check
  check (rule_type in (
    'title_to_family', 'seniority_override', 'location_override',
    'salary_override', 'exclude', 'benefit_override'
  ));

alter table public.manual_classification_rules
  add column if not exists benefit_key text,
  add column if not exists benefit_override jsonb;

comment on column public.manual_classification_rules.benefit_key is
  'Only set for rule_type = benefit_override: the canonical benefits_detail key this rule corrects.';
comment on column public.manual_classification_rules.benefit_override is
  'Only set for rule_type = benefit_override: the replacement value for benefits_detail[benefit_key], always written with detection_method "manual" and confidence 1.0 by the app.';
