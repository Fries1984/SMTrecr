-- Recruitment Intelligence Platform - initial schema
-- SMT Netherlands
-- Extensions -----------------------------------------------------------
create extension if not exists "pgcrypto";

-- =======================================================================
-- companies
-- =======================================================================
create table if not exists public.companies (
  id uuid primary key default gen_random_uuid(),
  name text not null unique,
  slug text not null unique,
  website_url text,
  careers_url text,
  is_smt boolean not null default false,
  is_active boolean not null default true,
  notes text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

comment on table public.companies is 'SMT Netherlands and its competitors that are scraped for vacancies.';
comment on column public.companies.is_smt is 'True for SMT Netherlands itself, false for competitors.';

-- =======================================================================
-- job_families
-- =======================================================================
create table if not exists public.job_families (
  id uuid primary key default gen_random_uuid(),
  name text not null unique,
  description text,
  sort_order integer not null default 0,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

comment on table public.job_families is 'Standardized job groups, e.g. Werkplaatsmonteur, Servicecoordinator.';

-- =======================================================================
-- title_aliases
-- =======================================================================
create table if not exists public.title_aliases (
  id uuid primary key default gen_random_uuid(),
  job_family_id uuid not null references public.job_families(id) on delete cascade,
  alias text not null,
  alias_normalized text not null,
  created_at timestamptz not null default now(),
  unique (alias_normalized)
);

comment on table public.title_aliases is 'Known raw title variants that map to a job_family (rule-based normalization).';

create index if not exists idx_title_aliases_job_family on public.title_aliases(job_family_id);

-- =======================================================================
-- manual_classification_rules
-- =======================================================================
create table if not exists public.manual_classification_rules (
  id uuid primary key default gen_random_uuid(),
  rule_type text not null check (rule_type in ('title_to_family', 'seniority_override', 'location_override')),
  match_field text not null check (match_field in ('original_title', 'normalized_title', 'vacancy_url', 'company_id')),
  match_value text not null,
  match_operator text not null default 'equals' check (match_operator in ('equals', 'contains', 'starts_with')),
  job_family_id uuid references public.job_families(id) on delete set null,
  seniority_level text check (seniority_level in ('starter', 'medior', 'senior', 'onbekend')),
  location_override text,
  province_override text,
  is_active boolean not null default true,
  created_by uuid references auth.users(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

comment on table public.manual_classification_rules is 'Reusable corrections created from the /controle page; re-applied on every scrape/classification run.';

create index if not exists idx_manual_rules_active on public.manual_classification_rules(is_active);

-- =======================================================================
-- vacancies
-- =======================================================================
create table if not exists public.vacancies (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  external_id text,

  original_title text not null,
  normalized_title text,
  job_family_id uuid references public.job_families(id) on delete set null,

  seniority_level text not null default 'onbekend' check (seniority_level in ('starter', 'medior', 'senior', 'onbekend')),
  seniority_confidence numeric(3,2) not null default 0 check (seniority_confidence >= 0 and seniority_confidence <= 1),
  seniority_reason text,

  location text,
  province text,

  hours_min numeric(5,2),
  hours_max numeric(5,2),

  salary_min numeric(10,2),
  salary_max numeric(10,2),
  salary_period text check (salary_period in ('hour', 'four_weeks', 'month', 'year')),
  salary_min_fte numeric(10,2),
  salary_max_fte numeric(10,2),
  salary_text text,
  salary_published boolean not null default false,

  education_level text,
  experience_min_years numeric(4,1),

  description text,
  requirements text,
  benefits text,

  vacancy_url text not null,
  published_at timestamptz,
  first_seen_at timestamptz not null default now(),
  last_seen_at timestamptz not null default now(),
  closed_at timestamptz,
  is_active boolean not null default true,

  content_hash text not null,

  classification_status text not null default 'pending' check (classification_status in ('pending', 'auto', 'manual', 'needs_review')),

  raw_data jsonb,

  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),

  unique (company_id, vacancy_url)
);

comment on table public.vacancies is 'Individual scraped job vacancies, deduplicated per company_id + vacancy_url.';
comment on column public.vacancies.content_hash is 'Hash of title + description + salary text, used to detect real content changes.';
comment on column public.vacancies.salary_min_fte is 'salary_min converted to gross per month based on a 40 hour work week.';
comment on column public.vacancies.salary_max_fte is 'salary_max converted to gross per month based on a 40 hour work week.';

create index if not exists idx_vacancies_company on public.vacancies(company_id);
create index if not exists idx_vacancies_job_family on public.vacancies(job_family_id);
create index if not exists idx_vacancies_seniority on public.vacancies(seniority_level);
create index if not exists idx_vacancies_active on public.vacancies(is_active);
create index if not exists idx_vacancies_province on public.vacancies(province);
create index if not exists idx_vacancies_classification_status on public.vacancies(classification_status);
create index if not exists idx_vacancies_last_seen on public.vacancies(last_seen_at);
create index if not exists idx_vacancies_external_id on public.vacancies(company_id, external_id);

-- =======================================================================
-- scrape_runs
-- =======================================================================
create table if not exists public.scrape_runs (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies(id) on delete cascade,
  scraper_name text not null,
  status text not null default 'running' check (status in ('running', 'success', 'failed', 'partial')),
  started_at timestamptz not null default now(),
  finished_at timestamptz,
  vacancies_found integer not null default 0,
  vacancies_created integer not null default 0,
  vacancies_updated integer not null default 0,
  vacancies_closed integer not null default 0,
  errors_count integer not null default 0,
  error_log jsonb,
  created_at timestamptz not null default now()
);

comment on table public.scrape_runs is 'One row per scraper execution; used to determine when a missing vacancy should be closed (needs 2 consecutive successful runs without it).';

create index if not exists idx_scrape_runs_company on public.scrape_runs(company_id);
create index if not exists idx_scrape_runs_status on public.scrape_runs(status);

-- =======================================================================
-- updated_at triggers
-- =======================================================================
create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists trg_companies_updated_at on public.companies;
create trigger trg_companies_updated_at before update on public.companies
  for each row execute function public.set_updated_at();

drop trigger if exists trg_job_families_updated_at on public.job_families;
create trigger trg_job_families_updated_at before update on public.job_families
  for each row execute function public.set_updated_at();

drop trigger if exists trg_manual_rules_updated_at on public.manual_classification_rules;
create trigger trg_manual_rules_updated_at before update on public.manual_classification_rules
  for each row execute function public.set_updated_at();

drop trigger if exists trg_vacancies_updated_at on public.vacancies;
create trigger trg_vacancies_updated_at before update on public.vacancies
  for each row execute function public.set_updated_at();
