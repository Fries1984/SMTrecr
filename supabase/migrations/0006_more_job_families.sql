-- Additional job families and aliases, added after real scraping across
-- multiple competitors surfaced recurring technical roles beyond the
-- original set (e.g. "Werkvoorbereider" and "Onderhoudsmonteur" turned out
-- to be very common titles that had no matching family/alias yet).
--
-- Deliberately NOT added: corporate/back-office roles that also showed up
-- unassigned (HR, Marketing, Finance, Product Manager, IT/Dynamics
-- consultants, HSE Manager, Recruiter). Those are correctly out of scope -
-- this platform tracks *technical* vacancies, and giving them a
-- functiegroep would corrupt the "technische vacatures" KPI and dilute the
-- salary benchmark with non-comparable roles.

insert into public.job_families (name, description, sort_order) values
  ('Opbouwmonteur', 'Bouwt en monteert opbouw/aanbouwdelen (werktuigen, attachments) op basismachines.', 45),
  ('Werkvoorbereider', 'Bereidt service-, onderhouds- en opbouwwerkzaamheden voor en plant deze in.', 65),
  ('Lasser', 'Lassen en constructiewerk aan machines en werktuigen.', 25),
  ('Technisch engineer', 'HBO/WO-niveau ontwikkel- en testfuncties (werktuigbouwkundig, elektrotechnisch, hydrauliek).', 110)
on conflict (name) do nothing;

do $$
declare
  fam_werkplaats uuid := (select id from public.job_families where name = 'Werkplaatsmonteur');
  fam_buitendienst uuid := (select id from public.job_families where name = 'Servicemonteur buitendienst');
  fam_allround uuid := (select id from public.job_families where name = 'Allround monteur');
  fam_voorman uuid := (select id from public.job_families where name = 'Voorman techniek');
  fam_parts uuid := (select id from public.job_families where name = 'Partsmedewerker');
  fam_verkoper uuid := (select id from public.job_families where name = 'Verkoper machines');
  fam_opbouw uuid := (select id from public.job_families where name = 'Opbouwmonteur');
  fam_werkvoorbereider uuid := (select id from public.job_families where name = 'Werkvoorbereider');
  fam_lasser uuid := (select id from public.job_families where name = 'Lasser');
  fam_engineer uuid := (select id from public.job_families where name = 'Technisch engineer');
begin
  insert into public.title_aliases (job_family_id, alias, alias_normalized) values
    -- more real-world variants of existing families
    (fam_buitendienst, 'onderhoudsmonteur', 'onderhoudsmonteur'),
    (fam_buitendienst, 'buitendienst monteur', 'buitendienst monteur'),
    (fam_werkplaats, 'monteur pdi', 'monteur pdi'),
    (fam_werkplaats, 'afleverwerkplaats', 'afleverwerkplaats'),
    (fam_parts, 'magazijnmedewerker', 'magazijnmedewerker'),
    (fam_parts, 'logistiek medewerker', 'logistiek medewerker'),
    (fam_verkoper, 'demonstrateur', 'demonstrateur'),
    (fam_verkoper, 'vertegenwoordiger', 'vertegenwoordiger'),
    (fam_verkoper, 'accountmanager', 'accountmanager'),
    (fam_allround, 'cat monteur', 'cat monteur'),
    (fam_allround, 'r&d monteur', 'r d monteur'),
    (fam_voorman, 'technisch trainer', 'technisch trainer'),

    -- new families
    (fam_opbouw, 'monteur opbouw', 'monteur opbouw'),
    (fam_opbouw, 'opbouwmonteur', 'opbouwmonteur'),
    (fam_opbouw, 'monteur worktools', 'monteur worktools'),

    (fam_werkvoorbereider, 'werkvoorbereider', 'werkvoorbereider'),
    (fam_werkvoorbereider, 'work preparer', 'work preparer'),

    (fam_lasser, 'lasser', 'lasser'),

    (fam_engineer, 'engineer', 'engineer')
  on conflict (alias_normalized) do nothing;
end $$;
