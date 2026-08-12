import type { SupabaseClient } from "@supabase/supabase-js";
import { daysAgo } from "@/lib/utils/format";

interface ActiveVacancyRow {
  id: string;
  company_id: string;
  job_family_id: string | null;
  salary_published: boolean;
  salary_min_fte: number | null;
  salary_max_fte: number | null;
  first_seen_at: string;
  companies: { name: string; is_smt: boolean } | null;
  job_families: { name: string } | null;
}

export interface DashboardStats {
  totalActive: number;
  technicalActive: number;
  salaryPublishedPct: number;
  benchmarkReadyPct: number;
  benchmarkReadyCount: number;
  newLast7Days: number;
  closedLast30Days: number;
  perCompetitor: { name: string; count: number; isSmt: boolean }[];
  salaryPerFamily: {
    family: string;
    avgMinFte: number;
    avgMaxFte: number;
    count: number;
  }[];
}

export async function getDashboardStats(
  supabase: SupabaseClient
): Promise<DashboardStats> {
  const { data: activeRows, error: activeError } = await supabase
    .from("vacancies")
    .select(
      "id, company_id, job_family_id, salary_published, salary_min_fte, salary_max_fte, first_seen_at, companies(name, is_smt), job_families(name)"
    )
    .eq("is_active", true)
    .neq("classification_status", "excluded")
    .returns<ActiveVacancyRow[]>();
  if (activeError) throw activeError;

  const rows = activeRows ?? [];

  const { count: closedLast30Days, error: closedError } = await supabase
    .from("vacancies")
    .select("id", { count: "exact", head: true })
    .eq("is_active", false)
    .neq("classification_status", "excluded")
    .gte("closed_at", daysAgo(30));
  if (closedError) throw closedError;

  const totalActive = rows.length;
  const technicalActive = rows.filter((r) => r.job_family_id !== null).length;

  const salaryPublishedCount = rows.filter((r) => r.salary_published).length;
  const salaryPublishedPct = totalActive > 0 ? salaryPublishedCount / totalActive : 0;

  // "Geschikt voor benchmarking": salaris en functiegroep moeten allebei
  // bekend zijn - exact wat de salarisbenchmark-pagina nodig heeft om een
  // vacature mee te nemen.
  const benchmarkReadyCount = rows.filter(
    (r) => r.salary_published && r.job_family_id !== null
  ).length;
  const benchmarkReadyPct = totalActive > 0 ? benchmarkReadyCount / totalActive : 0;

  const sevenDaysAgo = daysAgo(7);
  const newLast7Days = rows.filter((r) => r.first_seen_at >= sevenDaysAgo).length;

  const competitorMap = new Map<string, { name: string; count: number; isSmt: boolean }>();
  for (const row of rows) {
    const name = row.companies?.name ?? "Onbekend";
    const entry = competitorMap.get(name) ?? { name, count: 0, isSmt: row.companies?.is_smt ?? false };
    entry.count += 1;
    competitorMap.set(name, entry);
  }
  const perCompetitor = Array.from(competitorMap.values()).sort((a, b) => b.count - a.count);

  const familyMap = new Map<
    string,
    { family: string; sumMin: number; sumMax: number; count: number }
  >();
  for (const row of rows) {
    if (!row.job_families?.name || row.salary_min_fte === null || row.salary_max_fte === null) {
      continue;
    }
    const family = row.job_families.name;
    const entry = familyMap.get(family) ?? { family, sumMin: 0, sumMax: 0, count: 0 };
    entry.sumMin += row.salary_min_fte;
    entry.sumMax += row.salary_max_fte;
    entry.count += 1;
    familyMap.set(family, entry);
  }
  const salaryPerFamily = Array.from(familyMap.values())
    .map((e) => ({
      family: e.family,
      avgMinFte: Math.round(e.sumMin / e.count),
      avgMaxFte: Math.round(e.sumMax / e.count),
      count: e.count,
    }))
    .sort((a, b) => b.avgMaxFte - a.avgMaxFte);

  return {
    totalActive,
    technicalActive,
    salaryPublishedPct,
    benchmarkReadyPct,
    benchmarkReadyCount,
    newLast7Days,
    closedLast30Days: closedLast30Days ?? 0,
    perCompetitor,
    salaryPerFamily,
  };
}
