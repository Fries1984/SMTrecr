import { createClient } from "@/lib/supabase/server";
import { getJobFamilies } from "@/lib/queries/job-families";
import Link from "next/link";

export const dynamic = "force-dynamic";

interface AliasRow {
  id: string;
  alias: string;
  job_family_id: string;
}

interface VacancyCountRow {
  job_family_id: string | null;
}

export default async function FunctiesPage() {
  const supabase = await createClient();
  const [jobFamilies, { data: aliases }, { data: activeVacancies }] = await Promise.all([
    getJobFamilies(supabase),
    supabase.from("title_aliases").select("id, alias, job_family_id").returns<AliasRow[]>(),
    supabase
      .from("vacancies")
      .select("job_family_id")
      .eq("is_active", true)
      .returns<VacancyCountRow[]>(),
  ]);

  const aliasesByFamily = new Map<string, string[]>();
  for (const alias of aliases ?? []) {
    const list = aliasesByFamily.get(alias.job_family_id) ?? [];
    list.push(alias.alias);
    aliasesByFamily.set(alias.job_family_id, list);
  }

  const countByFamily = new Map<string, number>();
  for (const row of activeVacancies ?? []) {
    if (!row.job_family_id) continue;
    countByFamily.set(row.job_family_id, (countByFamily.get(row.job_family_id) ?? 0) + 1);
  }

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold text-(--text-primary)">Functies</h1>
        <p className="mt-1 text-sm text-(--text-secondary)">
          Gestandaardiseerde functiegroepen en de herkende titelvarianten.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {jobFamilies.map((family) => (
          <div
            key={family.id}
            className="rounded-xl border border-(--border-hairline) bg-(--surface-1) p-5"
          >
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-(--text-primary)">{family.name}</h2>
              <Link
                href={`/vacatures?job_family_id=${family.id}`}
                className="text-sm font-medium text-(--brand-primary) hover:underline"
              >
                {countByFamily.get(family.id) ?? 0} actief
              </Link>
            </div>
            {family.description && (
              <p className="mt-1 text-sm text-(--text-secondary)">{family.description}</p>
            )}
            <div className="mt-3 flex flex-wrap gap-1.5">
              {(aliasesByFamily.get(family.id) ?? []).map((alias) => (
                <span
                  key={alias}
                  className="rounded-full bg-(--background) px-2 py-0.5 text-xs text-(--text-muted)"
                >
                  {alias}
                </span>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
