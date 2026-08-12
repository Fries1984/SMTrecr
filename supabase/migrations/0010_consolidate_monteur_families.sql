-- SMT explicitly only recruits 4 monteur-type functiegroepen: Monteur in
-- opleiding, Werkplaatsmonteur, Servicemonteur buitendienst, Werkvoorbereider.
-- The five finer-grained families the scraper used to classify monteur
-- roles into (Allround monteur, Opbouwmonteur, Lasser, Technisch
-- specialist, Voorman techniek) are retired - every reference to them is
-- reassigned to the appropriate one of the 4 (workshop-based work ->
-- Werkplaatsmonteur, field/diagnosis work -> Servicemonteur buitendienst)
-- before the now-empty job_families rows are deleted. See
-- scraper/src/scraper/normalization.py for the alias consolidation this
-- mirrors.
--
-- Idempotent: safe to re-run against a database where this has already
-- been applied (the family lookups simply find no matching row).

do $$
declare
  werkplaatsmonteur_id uuid;
  servicemonteur_id uuid;
  old_id uuid;
  old_name text;
begin
  select id into werkplaatsmonteur_id from public.job_families where name = 'Werkplaatsmonteur';
  select id into servicemonteur_id from public.job_families where name = 'Servicemonteur buitendienst';

  for old_name, old_id in
    select name, id from public.job_families
    where name in ('Allround monteur', 'Opbouwmonteur', 'Lasser', 'Voorman techniek', 'Technisch specialist')
  loop
    declare
      target_id uuid := case when old_name = 'Technisch specialist' then servicemonteur_id else werkplaatsmonteur_id end;
    begin
      update public.title_aliases set job_family_id = target_id where job_family_id = old_id;
      update public.vacancies set job_family_id = target_id where job_family_id = old_id;
      update public.manual_classification_rules set job_family_id = target_id where job_family_id = old_id;

      -- A snapshot row is a daily (company, functiegroep) aggregate - the
      -- unique constraint on (company_id, job_family_id, snapshot_date)
      -- can collide with an existing target-family row for the same day,
      -- since scrapes already ran before this migration. Drop the
      -- old-family row in that case rather than fail the migration; the
      -- next scrape recomputes a correct merged snapshot going forward.
      update public.job_family_salary_snapshots s
        set job_family_id = target_id
        where s.job_family_id = old_id
          and not exists (
            select 1 from public.job_family_salary_snapshots s2
            where s2.company_id = s.company_id
              and s2.job_family_id = target_id
              and s2.snapshot_date = s.snapshot_date
          );
      delete from public.job_family_salary_snapshots where job_family_id = old_id;

      delete from public.job_families where id = old_id;
    end;
  end loop;
end $$;
