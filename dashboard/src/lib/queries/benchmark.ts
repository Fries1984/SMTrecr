import type { SupabaseClient } from "@supabase/supabase-js";

// Within this band around the market average, we call it "in line with the
// market" rather than over/under - avoids a misleading red/green flip on a
// 0.4% difference that's really just noise in a handful of postings.
const NEUTRAL_BAND = 0.03;

// Below this many data points per side, the average is one or two postings
// away from being noise - flagged as low-confidence rather than hidden, so
// the reader decides for themselves whether to trust it.
const MIN_SAMPLE_SIZE = 3;

export type BenchmarkStatus = "above" | "inline" | "below";
export type BenchmarkConfidence = "low" | "ok";

// The functiegroepen SMT itself actually recruits for - the only ones a
// "SMT vs. concurrent" comparison is meaningfully about. Every other
// functiegroep (Allround monteur, Verkoper machines, ...) still shows up
// on the page, but in a separate "overige/marktbreed" section so a handful
// of loosely-related postings never dilute the core read.
export const CORE_SMT_JOB_FAMILIES = [
  "Monteur in opleiding",
  "Werkplaatsmonteur",
  "Servicemonteur buitendienst",
  "Werkvoorbereider",
  "Partsmedewerker",
] as const;

export function isCoreSmtFamily(jobFamilyName: string): boolean {
  return (CORE_SMT_JOB_FAMILIES as readonly string[]).includes(jobFamilyName);
}

export interface UnmatchedGroup {
  jobFamilyName: string;
  /** Which side has zero data, so no comparison could be made. */
  missingSide: "smt" | "market";
  /** How many vacatures exist on the side that DOES have data. */
  count: number;
}

export interface BenchmarkResult {
  rows: BenchmarkRow[];
  /** Functiegroepen with a gepubliceerd salaris on only one side - SMT or
   * the market, never both - so no comparison could be made without
   * fabricating one. Surfaced so "why isn't X in the benchmark" has a
   * concrete, honest answer instead of just fewer rows than expected. */
  unmatched: UnmatchedGroup[];
  /** Every vacature with a published salary and a functiegroep - the full
   * pool this benchmark draws from, regardless of competitor filter or
   * which of them end up in `rows`. */
  eligibleCount: number;
}

export interface BenchmarkRow {
  jobFamilyId: string;
  jobFamilyName: string;
  smtAvg: number;
  marketAvg: number;
  diff: number;
  percentDiff: number;
  smtCount: number;
  marketCount: number;
  smtAssumedPeriod: boolean;
  marketAssumedPeriod: boolean;
  status: BenchmarkStatus;
  confidence: BenchmarkConfidence;
}

interface BenchmarkSourceRow {
  job_family_id: string | null;
  salary_min_fte: number | null;
  salary_max_fte: number | null;
  salary_period_assumed: boolean;
  company_id: string;
  job_families: { name: string } | null;
  companies: { is_smt: boolean } | null;
}

interface GroupAccumulator {
  jobFamilyId: string;
  jobFamilyName: string;
  smtValues: number[];
  marketValues: number[];
  smtAssumedPeriod: boolean;
  marketAssumedPeriod: boolean;
}

function midpoint(min: number | null, max: number | null): number | null {
  if (min === null && max === null) return null;
  if (min === null) return max;
  if (max === null) return min;
  return (min + max) / 2;
}

function average(values: number[]): number {
  return values.reduce((sum, v) => sum + v, 0) / values.length;
}

function statusFor(percentDiff: number): BenchmarkStatus {
  if (percentDiff >= NEUTRAL_BAND) return "above";
  if (percentDiff <= -NEUTRAL_BAND) return "below";
  return "inline";
}

function toBenchmarkRow(group: GroupAccumulator): BenchmarkRow {
  const smtAvg = average(group.smtValues);
  const marketAvg = average(group.marketValues);
  const diff = smtAvg - marketAvg;
  const percentDiff = diff / marketAvg;
  const confidence: BenchmarkConfidence =
    group.smtValues.length < MIN_SAMPLE_SIZE || group.marketValues.length < MIN_SAMPLE_SIZE
      ? "low"
      : "ok";

  return {
    jobFamilyId: group.jobFamilyId,
    jobFamilyName: group.jobFamilyName,
    smtAvg: Math.round(smtAvg),
    marketAvg: Math.round(marketAvg),
    diff: Math.round(diff),
    percentDiff,
    smtCount: group.smtValues.length,
    marketCount: group.marketValues.length,
    smtAssumedPeriod: group.smtAssumedPeriod,
    marketAssumedPeriod: group.marketAssumedPeriod,
    status: statusFor(percentDiff),
    confidence,
  };
}

/**
 * Compares SMT's own published salaries against either the combined
 * competitor average or one specific competitor, grouped by job family. A
 * row is only produced when both sides have at least one published salary
 * - never fabricates an average from zero data points. Every functiegroep
 * that has data on only one side is reported back via `unmatched` instead
 * of just silently having no row.
 */
export async function getSalaryBenchmark(
  supabase: SupabaseClient,
  options: { competitorCompanyId?: string } = {}
): Promise<BenchmarkResult> {
  const { data, error } = await supabase
    .from("vacancies")
    .select(
      "job_family_id, salary_min_fte, salary_max_fte, salary_period_assumed, company_id, job_families(name), companies(is_smt)"
    )
    .eq("is_active", true)
    .eq("salary_published", true)
    .not("job_family_id", "is", null)
    .neq("classification_status", "excluded")
    .returns<BenchmarkSourceRow[]>();

  if (error) throw error;

  const sourceRows = data ?? [];
  const { competitorCompanyId } = options;

  function classifySide(row: BenchmarkSourceRow): "smt" | "market" | "skip" {
    if (row.companies?.is_smt) return "smt";
    if (competitorCompanyId) {
      return row.company_id === competitorCompanyId ? "market" : "skip";
    }
    return "market";
  }

  const groups = new Map<string, GroupAccumulator>();
  for (const row of sourceRows) {
    const value = midpoint(row.salary_min_fte, row.salary_max_fte);
    if (value === null || !row.job_family_id || !row.job_families) continue;
    const side = classifySide(row);
    if (side === "skip") continue;

    const group =
      groups.get(row.job_family_id) ??
      ({
        jobFamilyId: row.job_family_id,
        jobFamilyName: row.job_families.name,
        smtValues: [],
        marketValues: [],
        smtAssumedPeriod: false,
        marketAssumedPeriod: false,
      } as GroupAccumulator);

    if (side === "smt") {
      group.smtValues.push(value);
      group.smtAssumedPeriod = group.smtAssumedPeriod || row.salary_period_assumed;
    } else {
      group.marketValues.push(value);
      group.marketAssumedPeriod = group.marketAssumedPeriod || row.salary_period_assumed;
    }
    groups.set(row.job_family_id, group);
  }

  const finalRows: BenchmarkRow[] = [];
  const unmatchedGroups: GroupAccumulator[] = [];

  for (const group of groups.values()) {
    if (group.smtValues.length === 0 || group.marketValues.length === 0) {
      unmatchedGroups.push(group);
      continue;
    }
    finalRows.push(toBenchmarkRow(group));
  }

  const rows = finalRows.sort((a, b) => a.jobFamilyName.localeCompare(b.jobFamilyName));

  const unmatched: UnmatchedGroup[] = unmatchedGroups
    .map((group) => ({
      jobFamilyName: group.jobFamilyName,
      missingSide: (group.smtValues.length === 0 ? "smt" : "market") as "smt" | "market",
      count: group.smtValues.length === 0 ? group.marketValues.length : group.smtValues.length,
    }))
    .sort((a, b) => b.count - a.count);

  // Scoped to the same SMT+market pool the rows/unmatched above draw from
  // - when a specific competitor is selected, a vacancy at some other
  // competitor is just as absent from the count as it is from the rows.
  const eligibleCount = sourceRows.filter(
    (row) => row.job_family_id && row.job_families && classifySide(row) !== "skip"
  ).length;

  return { rows, unmatched, eligibleCount };
}
