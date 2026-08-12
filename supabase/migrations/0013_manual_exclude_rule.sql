-- A reviewer can now mark a vacancy as "not relevant to SMT" directly from
-- /controle, saved as a reusable rule (rule_type = 'exclude') the same way
-- a functiegroep/senioriteit/locatie/salaris correction already is - so a
-- title the automatic keyword list and AI fallback both missed only ever
-- needs correcting once, not every time it's re-scraped. No new columns:
-- an exclude rule doesn't need job_family_id/seniority_level/etc, they
-- just stay null (see scraper/src/scraper/manual_rules.py).

alter table public.manual_classification_rules
  drop constraint if exists manual_classification_rules_rule_type_check;
alter table public.manual_classification_rules
  add constraint manual_classification_rules_rule_type_check
  check (rule_type in (
    'title_to_family', 'seniority_override', 'location_override', 'salary_override', 'exclude'
  ));
