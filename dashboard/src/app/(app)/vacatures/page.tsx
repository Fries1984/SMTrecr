import { createClient } from "@/lib/supabase/server";
import { getFilteredVacancies, getDistinctLocations } from "@/lib/queries/vacancies";
import { getCompanies } from "@/lib/queries/companies";
import { getJobFamilies } from "@/lib/queries/job-families";
import { vacancyFiltersSchema } from "@/lib/validation/schemas";
import { VacancyFilterBar } from "@/components/filters/vacancy-filter-bar";
import { VacancyTable } from "@/components/ui/vacancy-table";

export const dynamic = "force-dynamic";

type SearchParams = Record<string, string | string[] | undefined>;

export default async function VacaturesPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const rawParams = await searchParams;
  const flatParams: Record<string, string> = {};
  for (const [key, value] of Object.entries(rawParams)) {
    if (typeof value === "string" && value !== "") flatParams[key] = value;
  }

  const parsed = vacancyFiltersSchema.safeParse(flatParams);
  const filters = parsed.success
    ? parsed.data
    : { status: "active" as const, include_excluded: "false" as const };

  const supabase = await createClient();
  const [vacancies, companies, jobFamilies, locations] = await Promise.all([
    getFilteredVacancies(supabase, filters),
    getCompanies(supabase),
    getJobFamilies(supabase),
    getDistinctLocations(supabase),
  ]);

  const provinces = Array.from(
    new Set(locations.map((l) => l.province).filter((p): p is string => Boolean(p)))
  ).sort();

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold text-(--text-primary)">Vacatures</h1>
        <p className="mt-1 text-sm text-(--text-secondary)">
          {vacancies.length} vacature{vacancies.length === 1 ? "" : "s"} gevonden.
        </p>
      </div>
      <VacancyFilterBar companies={companies} jobFamilies={jobFamilies} provinces={provinces} />
      <VacancyTable vacancies={vacancies} jobFamilies={jobFamilies} />
      {vacancies.some((v) => v.salary_period_assumed) && (
        <p className="text-xs text-(--text-muted)">
          <span className="text-(--status-warning)">*</span> Werkgever noemde geen expliciete
          periode bij het salaris - automatisch bepaald (uit de context, of aangenomen als
          &quot;per maand&quot;).
        </p>
      )}
    </div>
  );
}
