-- Row Level Security
-- MVP model: any authenticated Supabase user may read/manage data through the
-- dashboard. Access to the Supabase project itself is restricted by disabling
-- public sign-up and only inviting @<ALLOWED_EMAIL_DOMAIN> SMT accounts (see
-- README "Security"). The scraper writes through the service-role key, which
-- bypasses RLS by design and must never be exposed to the browser.

alter table public.companies enable row level security;
alter table public.job_families enable row level security;
alter table public.title_aliases enable row level security;
alter table public.manual_classification_rules enable row level security;
alter table public.vacancies enable row level security;
alter table public.scrape_runs enable row level security;

-- companies ---------------------------------------------------------------
create policy "companies_select_authenticated" on public.companies
  for select to authenticated using (true);
create policy "companies_write_authenticated" on public.companies
  for insert to authenticated with check (true);
create policy "companies_update_authenticated" on public.companies
  for update to authenticated using (true) with check (true);
create policy "companies_delete_authenticated" on public.companies
  for delete to authenticated using (true);

-- job_families --------------------------------------------------------------
create policy "job_families_select_authenticated" on public.job_families
  for select to authenticated using (true);
create policy "job_families_write_authenticated" on public.job_families
  for insert to authenticated with check (true);
create policy "job_families_update_authenticated" on public.job_families
  for update to authenticated using (true) with check (true);
create policy "job_families_delete_authenticated" on public.job_families
  for delete to authenticated using (true);

-- title_aliases ---------------------------------------------------------
create policy "title_aliases_select_authenticated" on public.title_aliases
  for select to authenticated using (true);
create policy "title_aliases_write_authenticated" on public.title_aliases
  for insert to authenticated with check (true);
create policy "title_aliases_update_authenticated" on public.title_aliases
  for update to authenticated using (true) with check (true);
create policy "title_aliases_delete_authenticated" on public.title_aliases
  for delete to authenticated using (true);

-- manual_classification_rules --------------------------------------------
create policy "manual_rules_select_authenticated" on public.manual_classification_rules
  for select to authenticated using (true);
create policy "manual_rules_write_authenticated" on public.manual_classification_rules
  for insert to authenticated with check (true);
create policy "manual_rules_update_authenticated" on public.manual_classification_rules
  for update to authenticated using (true) with check (true);
create policy "manual_rules_delete_authenticated" on public.manual_classification_rules
  for delete to authenticated using (true);

-- vacancies -----------------------------------------------------------------
-- Read-only from the browser/dashboard; all writes happen via the scraper's
-- service-role key (which bypasses RLS entirely), except manual corrections
-- made from /controle which authenticated users are allowed to apply.
create policy "vacancies_select_authenticated" on public.vacancies
  for select to authenticated using (true);
create policy "vacancies_update_authenticated" on public.vacancies
  for update to authenticated using (true) with check (true);

-- scrape_runs ------------------------------------------------------------
-- Read-only from the dashboard; only the scraper (service role) creates runs.
create policy "scrape_runs_select_authenticated" on public.scrape_runs
  for select to authenticated using (true);
