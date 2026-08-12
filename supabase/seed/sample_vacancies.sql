-- Example vacancy data for a fresh local environment.
-- Not required in production (the Zeppelin scraper populates real data),
-- but useful to see the dashboard, filters and charts populated right
-- after `supabase db reset` / a fresh migration run.
--
-- Run manually if needed:
--   psql "$DATABASE_URL" -f supabase/seed/sample_vacancies.sql

do $$
declare
  zeppelin_id uuid := (select id from public.companies where slug = 'zeppelin-cat');
  smt_id uuid := (select id from public.companies where slug = 'smt-netherlands');
  fam_opleiding uuid := (select id from public.job_families where name = 'Monteur in opleiding');
  fam_werkplaats uuid := (select id from public.job_families where name = 'Werkplaatsmonteur');
  fam_buitendienst uuid := (select id from public.job_families where name = 'Servicemonteur buitendienst');
  fam_voorman uuid := (select id from public.job_families where name = 'Voorman techniek');
  fam_coordinator uuid := (select id from public.job_families where name = 'Servicecoordinator');
begin
  insert into public.vacancies (
    company_id, external_id, original_title, normalized_title, job_family_id,
    seniority_level, seniority_confidence, seniority_reason,
    location, province, hours_min, hours_max,
    salary_min, salary_max, salary_period, salary_min_fte, salary_max_fte,
    salary_text, salary_published,
    education_level, experience_min_years,
    description, requirements, benefits,
    vacancy_url, published_at, content_hash, classification_status, raw_data
  ) values
  (
    smt_id, 'sample-1', 'Leerling Monteur SMT Almere', 'Monteur in opleiding', fam_opleiding,
    'starter', 0.80, 'titel bevat ''leerling''',
    'Almere', 'Flevoland', 32, 40,
    2600, 2600, 'month', 2600, 2600,
    'Een startsalaris van €2.600 bruto per maand op basis van 40 uur.', true,
    'MBO', 0,
    'Als leerling monteur leer je het vak in de praktijk, onder begeleiding van een ervaren monteur.',
    'Je volgt een BBL-opleiding en werkt onder begeleiding.',
    'Opleidingstraject, goede begeleiding en een marktconform startsalaris.',
    'https://example.com/sample/leerling-monteur-smt-almere', now() - interval '3 days',
    'sample-hash-1', 'auto', '{"sample": true}'
  ),
  (
    zeppelin_id, 'sample-2', 'Werkplaatsmonteur Caterpillar Duiven', 'Werkplaatsmonteur', fam_werkplaats,
    'medior', 0.75, 'tekst bevat ''zelfstandig''; 2-5 jaar ervaring genoemd',
    'Duiven', 'Gelderland', 40, 40,
    3200, 3800, 'month', 3200, 3800,
    'Salaris tussen €3.200 en €3.800 bruto per maand, afhankelijk van ervaring.', true,
    'MBO', 2,
    'Je voert zelfstandig onderhoud en reparaties uit aan Caterpillar machines in de werkplaats.',
    'Je hebt 2 tot 5 jaar ervaring en werkt zelfstandig.',
    'Doorgroeimogelijkheden en goede secundaire arbeidsvoorwaarden.',
    'https://example.com/sample/werkplaatsmonteur-duiven', now() - interval '10 days',
    'sample-hash-2', 'auto', '{"sample": true}'
  ),
  (
    zeppelin_id, 'sample-3', 'Servicemonteur Buitendienst Regio Zuid', 'Servicemonteur buitendienst', fam_buitendienst,
    'senior', 0.85, 'minimaal 5 jaar ervaring genoemd; tekst bevat ''complexe diagnoses''',
    'Valkenswaard', 'Noord-Brabant', 40, 40,
    4200, 5000, 'month', 4200, 5000,
    'Een salaris van €4.200 tot €5.000 bruto per maand op basis van 40 uur.', true,
    'MBO', 5,
    'Je lost complexe storingen op bij de klant op locatie door heel Zuid-Nederland.',
    'Minimaal 5 jaar ervaring als servicemonteur buitendienst.',
    'Auto van de zaak, telefoon en laptop.',
    'https://example.com/sample/servicemonteur-buitendienst-zuid', now() - interval '1 days',
    'sample-hash-3', 'auto', '{"sample": true}'
  ),
  (
    smt_id, 'sample-4', 'Voorman Techniek Rotterdam', 'Voorman techniek', fam_voorman,
    'senior', 0.90, 'titel bevat ''voorman''; tekst bevat ''coachen''',
    'Rotterdam', 'Zuid-Holland', 40, 40,
    null, null, null, null, null,
    null, false,
    'HBO', 6,
    'Je coacht een team van monteurs en bent verantwoordelijk voor de planning in de werkplaats.',
    'Ruime ervaring als monteur en aantoonbare coachende vaardigheden.',
    'Marktconform salaris, in overleg te bespreken.',
    'https://example.com/sample/voorman-techniek-rotterdam', now() - interval '20 days',
    'sample-hash-4', 'auto', '{"sample": true}'
  ),
  (
    zeppelin_id, 'sample-5', 'Buitendienstmonteur Trainee', null, null,
    'onbekend', 0.0, 'Onvoldoende signalen in titel en tekst om niveau te bepalen.',
    null, null, null, null,
    null, null, null, null, null,
    null, false,
    null, null,
    'Wij zoeken een monteur voor onze buitendienst.',
    null, null,
    'https://example.com/sample/buitendienstmonteur-trainee', now() - interval '2 days',
    'sample-hash-5', 'needs_review', '{"sample": true}'
  ),
  (
    smt_id, 'sample-6', 'Servicecoordinator Zwolle', 'Servicecoordinator', fam_coordinator,
    'medior', 0.72, 'tekst bevat ''klantcontact''; 2-5 jaar ervaring genoemd',
    'Zwolle', 'Overijssel', 40, 40,
    3400, 3900, 'month', 3400, 3900,
    'Salaris tussen €3.400 en €3.900 bruto per maand.', true,
    'MBO', 3,
    'Je plant en coordineert de service- en onderhoudswerkzaamheden en hebt veel klantcontact.',
    'Je hebt 2 tot 5 jaar ervaring in een coordinerende rol.',
    'Goede werk-privebalans en opleidingsbudget.',
    'https://example.com/sample/servicecoordinator-zwolle', now() - interval '5 days',
    'sample-hash-6', 'auto', '{"sample": true}'
  )
  on conflict (company_id, vacancy_url) do nothing;
end $$;
