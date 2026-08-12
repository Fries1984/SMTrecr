import type { SupabaseClient } from "@supabase/supabase-js";
import type { VacancyWithRelations } from "@/lib/types/database";
import type { VacancyFilters } from "@/lib/validation/schemas";

const RELATIONS_SELECT =
  "*, companies(id, name, slug, is_smt), job_families(id, name)";

export async function getFilteredVacancies(
  supabase: SupabaseClient,
  filters: VacancyFilters
): Promise<VacancyWithRelations[]> {
  let query = supabase.from("vacancies").select(RELATIONS_SELECT);

  if (filters.include_excluded !== "true")
    query = query.neq("classification_status", "excluded");

  if (filters.status === "active") query = query.eq("is_active", true);
  if (filters.status === "closed") query = query.eq("is_active", false);

  if (filters.company_id) query = query.eq("company_id", filters.company_id);
  if (filters.job_family_id)
    query = query.eq("job_family_id", filters.job_family_id);
  if (filters.location) query = query.ilike("location", `%${filters.location}%`);
  if (filters.province) query = query.eq("province", filters.province);
  if (filters.salary_published)
    query = query.eq("salary_published", filters.salary_published === "true");
  if (filters.min_salary !== undefined)
    query = query.gte("salary_min_fte", filters.min_salary);
  if (filters.q) query = query.ilike("original_title", `%${filters.q}%`);

  const { data, error } = await query
    .order("last_seen_at", { ascending: false })
    .limit(500)
    .returns<VacancyWithRelations[]>();

  if (error) throw error;
  return data ?? [];
}

export async function getVacancyById(
  supabase: SupabaseClient,
  id: string
): Promise<VacancyWithRelations | null> {
  const { data, error } = await supabase
    .from("vacancies")
    .select(RELATIONS_SELECT)
    .eq("id", id)
    .maybeSingle()
    .returns<VacancyWithRelations[]>();
  if (error) throw error;
  return (data as unknown as VacancyWithRelations) ?? null;
}

export async function getDistinctLocations(
  supabase: SupabaseClient
): Promise<{ location: string; province: string | null }[]> {
  const { data, error } = await supabase
    .from("vacancies")
    .select("location, province")
    .eq("is_active", true)
    .not("location", "is", null);
  if (error) throw error;

  const seen = new Map<string, { location: string; province: string | null }>();
  for (const row of (data ?? []) as { location: string; province: string | null }[]) {
    if (!seen.has(row.location)) seen.set(row.location, row);
  }
  return Array.from(seen.values()).sort((a, b) => a.location.localeCompare(b.location));
}
