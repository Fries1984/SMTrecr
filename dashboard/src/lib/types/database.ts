export type SeniorityLevel = "starter" | "medior" | "senior" | "onbekend";
export type SalaryPeriod = "hour" | "four_weeks" | "month" | "year";
export type ClassificationStatus =
  | "pending"
  | "auto"
  | "manual"
  | "needs_review"
  | "excluded"
  | "ai_classified";
export type ScrapeRunStatus = "running" | "success" | "failed" | "partial";
export type ManualRuleType =
  | "title_to_family"
  | "seniority_override"
  | "location_override"
  | "salary_override"
  | "exclude"
  | "benefit_override";
export type MatchField =
  | "original_title"
  | "normalized_title"
  | "vacancy_url"
  | "company_id";
export type MatchOperator = "equals" | "contains" | "starts_with";
export type BenefitDetectionMethod = "regex" | "gemini" | "manual";

/** One entry of vacancies.benefits_detail, keyed by canonical benefit key
 * (see lib/benefits-taxonomy.ts). Tri-state contract: the key being absent
 * from benefits_detail means "not mentioned" - never conflated with an
 * explicit `offered: false` (a detected negation). Category-specific extra
 * fields (amount, days, name, ...) ride along on the same object - see
 * scraper/src/scraper/benefits_taxonomy.py for the authoritative shape. */
export interface BenefitDetection {
  offered: boolean | null;
  confidence: number;
  source_text: string | null;
  detection_method: BenefitDetectionMethod;
  conflicting?: boolean;
  amount?: number;
  days?: number;
  name?: string;
  [extra: string]: unknown;
}

export interface Company {
  id: string;
  name: string;
  slug: string;
  website_url: string | null;
  careers_url: string | null;
  is_smt: boolean;
  is_active: boolean;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface JobFamily {
  id: string;
  name: string;
  description: string | null;
  sort_order: number;
  created_at: string;
  updated_at: string;
}

export interface TitleAlias {
  id: string;
  job_family_id: string;
  alias: string;
  alias_normalized: string;
  created_at: string;
}

export interface ManualClassificationRule {
  id: string;
  rule_type: ManualRuleType;
  match_field: MatchField;
  match_value: string;
  match_operator: MatchOperator;
  job_family_id: string | null;
  seniority_level: SeniorityLevel | null;
  location_override: string | null;
  province_override: string | null;
  salary_min_override: number | null;
  salary_max_override: number | null;
  salary_period_override: SalaryPeriod | null;
  salary_published_override: boolean | null;
  benefit_key: string | null;
  benefit_override: BenefitDetection | null;
  is_active: boolean;
  created_by: string | null;
  created_at: string;
  updated_at: string;
}

export interface Vacancy {
  id: string;
  company_id: string;
  external_id: string | null;

  original_title: string;
  normalized_title: string | null;
  job_family_id: string | null;

  seniority_level: SeniorityLevel;
  seniority_confidence: number;
  seniority_reason: string | null;

  location: string | null;
  province: string | null;

  hours_min: number | null;
  hours_max: number | null;

  salary_min: number | null;
  salary_max: number | null;
  salary_period: SalaryPeriod | null;
  salary_period_assumed: boolean;
  salary_min_fte: number | null;
  salary_max_fte: number | null;
  salary_text: string | null;
  salary_published: boolean;

  education_level: string | null;
  experience_min_years: number | null;

  description: string | null;
  requirements: string | null;
  benefits: string | null;
  benefit_bonus: boolean;
  benefit_travel_allowance: boolean;
  benefit_pension: boolean;
  benefit_training_budget: boolean;
  benefit_lease_car: boolean;
  benefit_shift_allowance: boolean;
  vacation_days: number | null;
  benefits_detail: Record<string, BenefitDetection>;

  vacancy_url: string;
  published_at: string | null;
  first_seen_at: string;
  last_seen_at: string;
  closed_at: string | null;
  is_active: boolean;

  content_hash: string;
  classification_status: ClassificationStatus;
  excluded_reason: string | null;
  ai_reason: string | null;

  raw_data: Record<string, unknown> | null;

  created_at: string;
  updated_at: string;
}

export interface ScrapeRun {
  id: string;
  company_id: string;
  scraper_name: string;
  status: ScrapeRunStatus;
  started_at: string;
  finished_at: string | null;
  vacancies_found: number;
  vacancies_created: number;
  vacancies_updated: number;
  vacancies_closed: number;
  errors_count: number;
  error_log: string[] | null;
  created_at: string;
}

export interface VacancyWithRelations extends Vacancy {
  companies: Pick<Company, "id" | "name" | "slug" | "is_smt"> | null;
  job_families: Pick<JobFamily, "id" | "name"> | null;
}

export interface CompanySnapshot {
  id: string;
  company_id: string;
  snapshot_date: string;
  active_vacancy_count: number;
  created_at: string;
}

export interface JobFamilySalarySnapshot {
  id: string;
  company_id: string;
  job_family_id: string;
  snapshot_date: string;
  vacancy_count: number;
  avg_salary_min_fte: number | null;
  avg_salary_max_fte: number | null;
  created_at: string;
}
