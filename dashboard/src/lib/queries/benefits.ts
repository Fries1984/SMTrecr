import type { SupabaseClient } from "@supabase/supabase-js";
import type { BenefitDetection, Company } from "@/lib/types/database";
import type { ArbeidsvoorwaardenFilters } from "@/lib/validation/schemas";
import { ALL_BENEFIT_KEYS } from "@/lib/benefits-taxonomy";
import { daysAgo } from "@/lib/utils/format";

// Below this many relevant vacancies, a percentage is one or two postings
// away from being noise - same threshold/philosophy as
// queries/benchmark.ts's MIN_SAMPLE_SIZE, applied here per-company-cell and
// for the market column.
const MIN_SAMPLE_SIZE = 3;

export type BenefitCellStatus = "offered" | "not_offered" | "not_mentioned" | "insufficient_data";

export interface BenefitMatrixCell {
  status: BenefitCellStatus;
  offeredCount: number;
  notOfferedCount: number;
  relevantCount: number;
}

export interface BenefitMatrixRow {
  key: string;
  cellsByCompany: Record<string, BenefitMatrixCell>;
  /** Percentage of *all* relevant market (non-SMT) vacancies that mention
   * this benefit as offered - null when the market sample is below
   * MIN_SAMPLE_SIZE (never fabricate a benchmark off one or two postings). */
  marketPercentage: number | null;
  marketSampleSize: number;
}

export interface BenefitComparisonMatrix {
  companies: Company[];
  rows: BenefitMatrixRow[];
  /** Total relevant (filtered, non-excluded) vacancies considered, so the
   * page can show "gebaseerd op N vacatures" - sample size is always
   * visible, never hidden behind a bare percentage. */
  totalVacancyCount: number;
}

interface VacancyBenefitRow {
  company_id: string;
  benefits_detail: Record<string, BenefitDetection> | null;
}

function cellStatus(offered: number, notOffered: number, relevant: number): BenefitCellStatus {
  if (relevant === 0) return "insufficient_data";
  if (offered > 0) return "offered";
  if (notOffered > 0) return "not_offered";
  return "not_mentioned";
}

export async function getBenefitComparisonMatrix(
  supabase: SupabaseClient,
  filters: ArbeidsvoorwaardenFilters
): Promise<BenefitComparisonMatrix> {
  const [companiesRes, vacanciesRes] = await Promise.all([
    supabase
      .from("companies")
      .select("*")
      .eq("is_active", true)
      .order("is_smt", { ascending: false })
      .order("name")
      .returns<Company[]>(),
    (() => {
      let query = supabase
        .from("vacancies")
        .select("company_id, benefits_detail")
        .neq("classification_status", "excluded");

      if (filters.active_only !== "false") query = query.eq("is_active", true);
      if (filters.job_family_id) query = query.eq("job_family_id", filters.job_family_id);
      if (filters.company_id) query = query.eq("company_id", filters.company_id);
      if (filters.province) query = query.eq("province", filters.province);
      if (filters.since_days) query = query.gte("last_seen_at", daysAgo(filters.since_days));

      return query.returns<VacancyBenefitRow[]>();
    })(),
  ]);

  if (companiesRes.error) throw companiesRes.error;
  if (vacanciesRes.error) throw vacanciesRes.error;

  const companies = companiesRes.data ?? [];
  const vacancies = vacanciesRes.data ?? [];
  const companyIds = new Set(companies.map((c) => c.id));
  const smtCompanyIds = new Set(companies.filter((c) => c.is_smt).map((c) => c.id));

  const marketVacancies = vacancies.filter(
    (v) => companyIds.has(v.company_id) && !smtCompanyIds.has(v.company_id)
  );

  const rows: BenefitMatrixRow[] = ALL_BENEFIT_KEYS.map((key) => {
    const cellsByCompany: Record<string, BenefitMatrixCell> = {};

    for (const company of companies) {
      const companyVacancies = vacancies.filter((v) => v.company_id === company.id);
      let offered = 0;
      let notOffered = 0;
      for (const v of companyVacancies) {
        const entry = v.benefits_detail?.[key];
        if (!entry || entry.offered === null || entry.offered === undefined) continue;
        if (entry.offered) offered += 1;
        else notOffered += 1;
      }
      cellsByCompany[company.id] = {
        status: cellStatus(offered, notOffered, companyVacancies.length),
        offeredCount: offered,
        notOfferedCount: notOffered,
        relevantCount: companyVacancies.length,
      };
    }

    const marketOffered = marketVacancies.filter((v) => v.benefits_detail?.[key]?.offered === true)
      .length;
    const marketSampleSize = marketVacancies.length;
    const marketPercentage =
      marketSampleSize >= MIN_SAMPLE_SIZE ? marketOffered / marketSampleSize : null;

    return { key, cellsByCompany, marketPercentage, marketSampleSize };
  });

  return { companies, rows, totalVacancyCount: vacancies.length };
}
