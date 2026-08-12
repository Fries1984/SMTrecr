-- Reference data: job families, title aliases, and the first tracked companies.
-- This is "real" seed data (not test fixtures) - it is required for the
-- normalization layer to function and is safe to run in every environment.

insert into public.job_families (name, description, sort_order) values
  ('Monteur in opleiding', 'Leerling/BBL monteurs die nog worden opgeleid.', 10),
  ('Werkplaatsmonteur', 'Onderhoud en reparatie van machines in de werkplaats.', 20),
  ('Servicemonteur buitendienst', 'Onderhoud en reparatie bij de klant op locatie.', 30),
  ('Allround monteur', 'Breed inzetbare monteur, werkplaats en buitendienst.', 40),
  ('Technisch specialist', 'Gespecialiseerd in complexe diagnoses en storingen.', 50),
  ('Voorman techniek', 'Leidinggevende/coachende rol binnen het technisch team.', 60),
  ('Servicecoordinator', 'Plant en coordineert service- en onderhoudswerkzaamheden.', 70),
  ('Partsmedewerker', 'Onderdelenmagazijn en parts-verkoop.', 80),
  ('Verkoper machines', 'Verkoop van nieuwe en gebruikte machines.', 90),
  ('Verhuurmedewerker', 'Verhuur van machines en materieel.', 100)
on conflict (name) do nothing;

-- Title aliases -------------------------------------------------------------
do $$
declare
  fam_opleiding uuid := (select id from public.job_families where name = 'Monteur in opleiding');
  fam_werkplaats uuid := (select id from public.job_families where name = 'Werkplaatsmonteur');
  fam_buitendienst uuid := (select id from public.job_families where name = 'Servicemonteur buitendienst');
  fam_allround uuid := (select id from public.job_families where name = 'Allround monteur');
  fam_specialist uuid := (select id from public.job_families where name = 'Technisch specialist');
  fam_voorman uuid := (select id from public.job_families where name = 'Voorman techniek');
  fam_coordinator uuid := (select id from public.job_families where name = 'Servicecoordinator');
  fam_parts uuid := (select id from public.job_families where name = 'Partsmedewerker');
  fam_verkoper uuid := (select id from public.job_families where name = 'Verkoper machines');
  fam_verhuur uuid := (select id from public.job_families where name = 'Verhuurmedewerker');
begin
  insert into public.title_aliases (job_family_id, alias, alias_normalized) values
    (fam_opleiding, 'leerling monteur', 'leerling monteur'),
    (fam_opleiding, 'monteur in opleiding', 'monteur in opleiding'),
    (fam_opleiding, 'bbl monteur', 'bbl monteur'),
    (fam_opleiding, 'bbl-monteur', 'bbl monteur'),
    (fam_opleiding, 'aankomend monteur', 'aankomend monteur'),
    (fam_opleiding, 'stagiair monteur', 'stagiair monteur'),

    (fam_werkplaats, 'werkplaatsmonteur', 'werkplaatsmonteur'),
    (fam_werkplaats, 'monteur binnendienst', 'monteur binnendienst'),
    (fam_werkplaats, 'monteur werkplaats', 'monteur werkplaats'),

    (fam_buitendienst, 'servicemonteur', 'servicemonteur'),
    (fam_buitendienst, 'servicemonteur buitendienst', 'servicemonteur buitendienst'),
    (fam_buitendienst, 'buitendienstmonteur', 'buitendienstmonteur'),
    (fam_buitendienst, 'field service engineer', 'field service engineer'),
    (fam_buitendienst, 'service technician', 'service technician'),
    (fam_buitendienst, 'monteur buitendienst', 'monteur buitendienst'),

    (fam_allround, 'allround monteur', 'allround monteur'),
    (fam_allround, 'diagnosemonteur', 'diagnosemonteur'),
    (fam_allround, 'allround servicemonteur', 'allround servicemonteur'),

    (fam_specialist, 'technisch specialist', 'technisch specialist'),
    (fam_specialist, 'specialist monteur', 'specialist monteur'),
    (fam_specialist, 'diagnose specialist', 'diagnose specialist'),

    (fam_voorman, 'voorman techniek', 'voorman techniek'),
    (fam_voorman, 'meewerkend voorman', 'meewerkend voorman'),
    (fam_voorman, 'voorman monteur', 'voorman monteur'),
    (fam_voorman, 'voorman werkplaats', 'voorman werkplaats'),

    (fam_coordinator, 'servicecoordinator', 'servicecoordinator'),
    (fam_coordinator, 'service coordinator', 'service coordinator'),
    (fam_coordinator, 'planner service', 'planner service'),

    (fam_parts, 'partsmedewerker', 'partsmedewerker'),
    (fam_parts, 'medewerker onderdelen', 'medewerker onderdelen'),
    (fam_parts, 'magazijnmedewerker parts', 'magazijnmedewerker parts'),

    (fam_verkoper, 'verkoper machines', 'verkoper machines'),
    (fam_verkoper, 'sales machines', 'sales machines'),
    (fam_verkoper, 'accountmanager machines', 'accountmanager machines'),

    (fam_verhuur, 'verhuurmedewerker', 'verhuurmedewerker'),
    (fam_verhuur, 'medewerker verhuur', 'medewerker verhuur'),
    (fam_verhuur, 'rental coordinator', 'rental coordinator')
  on conflict (alias_normalized) do nothing;
end $$;

-- Companies -------------------------------------------------------------
insert into public.companies (name, slug, website_url, careers_url, is_smt, is_active) values
  ('SMT Netherlands', 'smt-netherlands', 'https://www.smt.co.uk', null, true, true),
  ('Zeppelin CAT', 'zeppelin-cat', 'https://www.zeppelin-cat.nl', 'https://www.zeppelin-cat.nl/nl/werken-bij/vacatures/', false, true)
on conflict (name) do nothing;
