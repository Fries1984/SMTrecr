import type { SupabaseClient } from "@supabase/supabase-js";

// Below this many closed vacancies for a company+functiegroep combination,
// an average "days open" is one or two postings away from being noise -
// dropped from the table entirely rather than shown as a shaky number.
const MIN_CLOSED_SAMPLE_SIZE = 3;

export interface VacancyCountPoint {
  date: string;
  count: number;
}

export interface SalaryTrendPoint {
  date: string;
  jobFamilyId: string;
  jobFamilyName: string;
  avgMin: number | null;
  avgMax: number | null;
  vacancyCount: number;
}

export interface TimeToFillRow {
  jobFamilyId: string;
  jobFamilyName: string;
  closedCount: number;
  avgDaysOpen: number;
}

interface CompanySnapshotRow {
  snapshot_date: string;
  active_vacancy_count: number;
}

/** Daily active-vacancy-count history for one company, oldest first - the
 * basis for a "is this competitor growing or shrinking?" line chart. */
export async function getVacancyCountTrend(
  supabase: SupabaseClient,
  companyId: string
): Promise<VacancyCountPoint[]> {
  const { data, error } = await supabase
    .from("company_snapshots")
    .select("snapshot_date, active_vacancy_count")
    .eq("company_id", companyId)
    .order("snapshot_date", { ascending: true })
    .returns<CompanySnapshotRow[]>();
  if (error) throw error;

  return (data ?? []).map((row) => ({
    date: row.snapshot_date,
    count: row.active_vacancy_count,
  }));
}

interface SalarySnapshotRow {
  snapshot_date: string;
  job_family_id: string;
  vacancy_count: number;
  avg_salary_min_fte: number | null;
  avg_salary_max_fte: number | null;
  job_families: { name: string } | null;
}

/** Daily average published-salary history for one company, per job family,
 * oldest first. A family with no salary-published vacancy on a given day
 * simply has no point that day rather than an interpolated guess. */
export async function getSalaryTrend(
  supabase: SupabaseClient,
  companyId: string
): Promise<SalaryTrendPoint[]> {
  const { data, error } = await supabase
    .from("job_family_salary_snapshots")
    .select(
      "snapshot_date, job_family_id, vacancy_count, avg_salary_min_fte, avg_salary_max_fte, job_families(name)"
    )
    .eq("company_id", companyId)
    .order("snapshot_date", { ascending: true })
    .returns<SalarySnapshotRow[]>();
  if (error) throw error;

  return (data ?? [])
    .filter((row) => row.job_families !== null)
    .map((row) => ({
      date: row.snapshot_date,
      jobFamilyId: row.job_family_id,
      jobFamilyName: row.job_families!.name,
      avgMin: row.avg_salary_min_fte,
      avgMax: row.avg_salary_max_fte,
      vacancyCount: row.vacancy_count,
    }));
}

interface ClosedVacancyRow {
  job_family_id: string | null;
  first_seen_at: string;
  closed_at: string | null;
  job_families: { name: string } | null;
}

/** Average days between first_seen_at and closed_at for vacancies that have
 * since closed, per job family - a live-computed proxy for "how fast does
 * this competitor fill a role", not a snapshot (closing is a one-time event,
 * so there is nothing to snapshot - the full closed history is always
 * available). Only "closed" here means "no longer found by the scraper";
 * it does not distinguish a genuine hire from a listing that was pulled. */
export async function getTimeToFill(
  supabase: SupabaseClient,
  companyId: string
): Promise<TimeToFillRow[]> {
  const { data, error } = await supabase
    .from("vacancies")
    .select("job_family_id, first_seen_at, closed_at, job_families(name)")
    .eq("company_id", companyId)
    .eq("is_active", false)
    .neq("classification_status", "excluded")
    .not("closed_at", "is", null)
    .not("job_family_id", "is", null)
    .returns<ClosedVacancyRow[]>();
  if (error) throw error;

  const byFamily = new Map<string, { name: string; daysOpen: number[] }>();
  for (const row of data ?? []) {
    if (!row.job_family_id || !row.job_families || !row.closed_at) continue;
    const days =
      (new Date(row.closed_at).getTime() - new Date(row.first_seen_at).getTime()) /
      (1000 * 60 * 60 * 24);
    if (days < 0) continue;

    const entry = byFamily.get(row.job_family_id) ?? {
      name: row.job_families.name,
      daysOpen: [],
    };
    entry.daysOpen.push(days);
    byFamily.set(row.job_family_id, entry);
  }

  const rows: TimeToFillRow[] = [];
  for (const [jobFamilyId, entry] of byFamily) {
    if (entry.daysOpen.length < MIN_CLOSED_SAMPLE_SIZE) continue;
    const avg = entry.daysOpen.reduce((sum, d) => sum + d, 0) / entry.daysOpen.length;
    rows.push({
      jobFamilyId,
      jobFamilyName: entry.name,
      closedCount: entry.daysOpen.length,
      avgDaysOpen: Math.round(avg),
    });
  }

  return rows.sort((a, b) => a.jobFamilyName.localeCompare(b.jobFamilyName));
}
