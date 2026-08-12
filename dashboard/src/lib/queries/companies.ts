import type { SupabaseClient } from "@supabase/supabase-js";
import type { Company } from "@/lib/types/database";

export async function getCompanies(
  supabase: SupabaseClient
): Promise<Company[]> {
  const { data, error } = await supabase
    .from("companies")
    .select("*")
    .order("name")
    .returns<Company[]>();
  if (error) throw error;
  return data ?? [];
}
