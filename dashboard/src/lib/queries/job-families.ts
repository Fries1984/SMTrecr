import type { SupabaseClient } from "@supabase/supabase-js";
import type { JobFamily } from "@/lib/types/database";

export async function getJobFamilies(
  supabase: SupabaseClient
): Promise<JobFamily[]> {
  const { data, error } = await supabase
    .from("job_families")
    .select("*")
    .order("sort_order")
    .returns<JobFamily[]>();
  if (error) throw error;
  return data ?? [];
}
