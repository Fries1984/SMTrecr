-- Historical snapshots, written by the scraper at the end of every run for
-- that company, so trends (growth, salary movement) can be shown instead of
-- only ever seeing the current moment. One row per company per calendar
-- day (upserted - a second run the same day overwrites that day's snapshot
-- rather than creating a noisy duplicate).

create table if not exists public.company_snapshots (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  snapshot_date date not null,
  active_vacancy_count integer not null default 0,
  created_at timestamptz not null default now(),
  unique (company_id, snapshot_date)
);

comment on table public.company_snapshots is 'Daily snapshot of a company''s total active vacancy count, written at the end of each scrape run - the basis for "is this competitor growing?" trend charts.';

create index if not exists idx_company_snapshots_company_date on public.company_snapshots(company_id, snapshot_date);

alter table public.company_snapshots enable row level security;

create policy "company_snapshots_select_authenticated" on public.company_snapshots
  for select to authenticated using (true);

-- =======================================================================

create table if not exists public.job_family_salary_snapshots (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  job_family_id uuid not null references public.job_families(id) on delete cascade,
  snapshot_date date not null,
  vacancy_count integer not null default 0,
  avg_salary_min_fte numeric(10,2),
  avg_salary_max_fte numeric(10,2),
  created_at timestamptz not null default now(),
  unique (company_id, job_family_id, snapshot_date)
);

comment on table public.job_family_salary_snapshots is 'Daily snapshot of average published salary per job family per company (gross/month, 40h basis) - the basis for salary-movement trend charts. Only covers vacancies with a published, FTE-converted salary; a family with none that day gets no row rather than a fabricated average.';

create index if not exists idx_salary_snapshots_company_family on public.job_family_salary_snapshots(company_id, job_family_id, snapshot_date);

alter table public.job_family_salary_snapshots enable row level security;

create policy "salary_snapshots_select_authenticated" on public.job_family_salary_snapshots
  for select to authenticated using (true);
