-- Reverts 0010_consolidate_monteur_families.sql. Forcing every monteur
-- posting into just 4 functiegroepen collapsed real distinctions (a
-- Voorman techniek team lead and a Technisch specialist diagnosing
-- storingen are not the same job as a regular monteur) and made the
-- resulting breakdown hard to trust - explicit request to go back to the
-- original 14-family taxonomy. Recreates the 5 retired job_families rows
-- and leaves title_aliases/vacancies/manual_classification_rules
-- reassignment to the scraper's normalization pass (see
-- scraper/src/scraper/normalization.py, restored to its pre-0010 shape)
-- and the accompanying one-off backfill run alongside this migration -
-- unlike a pure alias merge, moving vacancies back needs the same
-- title-matching logic normalization.py already implements, not a SQL
-- id-swap.
--
-- Idempotent: `on conflict (name) do nothing` skips rows that already
-- exist (e.g. if this is re-run, or a fresh database applies 0010 and
-- 0011 back to back).

insert into public.job_families (name, description, sort_order) values
  ('Lasser', 'Lassen en constructiewerk aan machines en werktuigen.', 25),
  ('Allround monteur', 'Breed inzetbare monteur, werkplaats en buitendienst.', 40),
  ('Opbouwmonteur', 'Bouwt en monteert opbouw/aanbouwdelen (werktuigen, attachments) op basismachines.', 45),
  ('Technisch specialist', 'Gespecialiseerd in complexe diagnoses en storingen.', 50),
  ('Voorman techniek', 'Leidinggevende/coachende rol binnen het technisch team.', 60)
on conflict (name) do nothing;
