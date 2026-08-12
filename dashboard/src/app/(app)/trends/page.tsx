import { createClient } from "@/lib/supabase/server";
import { getCompanies } from "@/lib/queries/companies";
import { getJobFamilies } from "@/lib/queries/job-families";
import { getVacancyCountTrend, getSalaryTrend, getTimeToFill } from "@/lib/queries/trends";
import { VacancyCountChart } from "@/components/charts/vacancy-count-chart";
import { SalaryTrendChart } from "@/components/charts/salary-trend-chart";
import { TrendFilters } from "./trend-filters";

export const dynamic = "force-dynamic";

type SearchParams = Record<string, string | string[] | undefined>;

export default async function TrendsPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const params = await searchParams;
  const supabase = await createClient();
  const [companies, jobFamilies] = await Promise.all([
    getCompanies(supabase),
    getJobFamilies(supabase),
  ]);

  const companyParam = typeof params.company === "string" ? params.company : undefined;
  const selectedCompany =
    companies.find((c) => c.id === companyParam) ??
    companies.find((c) => !c.is_smt) ??
    companies[0];

  const familyParam = typeof params.family === "string" ? params.family : undefined;
  const selectedFamily = jobFamilies.find((f) => f.id === familyParam) ?? jobFamilies[0];

  if (!selectedCompany) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className="text-2xl font-semibold text-(--text-primary)">Trends</h1>
        <p className="text-sm text-(--text-muted)">
          Nog geen bedrijven aangemaakt - voeg eerst SMT en concurrenten toe via Concurrenten.
        </p>
      </div>
    );
  }

  const [vacancyCountPoints, salaryPoints, timeToFillRows] = await Promise.all([
    getVacancyCountTrend(supabase, selectedCompany.id),
    getSalaryTrend(supabase, selectedCompany.id),
    getTimeToFill(supabase, selectedCompany.id),
  ]);

  const salaryChartPoints = selectedFamily
    ? salaryPoints.filter((p) => p.jobFamilyId === selectedFamily.id)
    : [];

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold text-(--text-primary)">Trends</h1>
        <p className="mt-1 text-sm text-(--text-secondary)">
          Ontwikkeling over tijd per bedrijf: aantal openstaande vacatures, gemiddeld salaris
          per functiegroep, en hoe lang vacatures gemiddeld open blijven staan. Gebaseerd op
          dagelijkse momentopnamen die de scraper wegschrijft na elke run.
        </p>
      </div>

      <TrendFilters companies={companies} jobFamilies={jobFamilies} />

      <div className="rounded-xl border border-(--border-hairline) bg-(--surface-1) p-5">
        <h2 className="text-sm font-semibold text-(--text-primary)">
          Aantal actieve vacatures - {selectedCompany.name}
        </h2>
        <div className="mt-4">
          <VacancyCountChart points={vacancyCountPoints} />
        </div>
      </div>

      <div className="rounded-xl border border-(--border-hairline) bg-(--surface-1) p-5">
        <h2 className="text-sm font-semibold text-(--text-primary)">
          Gemiddeld salaris - {selectedCompany.name}
          {selectedFamily ? ` · ${selectedFamily.name}` : ""} (bruto per maand, 40u)
        </h2>
        <div className="mt-4">
          <SalaryTrendChart points={salaryChartPoints} />
        </div>
      </div>

      <div className="rounded-xl border border-(--border-hairline) bg-(--surface-1) p-5">
        <h2 className="text-sm font-semibold text-(--text-primary)">
          Vervullingssnelheid - {selectedCompany.name}
        </h2>
        <p className="mt-1 text-xs text-(--text-muted)">
          Gemiddeld aantal dagen tussen de eerste keer dat een vacature werd gezien en het
          moment dat de scraper hem niet meer aantrof (niet per se een aanname van vervulling -
          een vacature kan ook zijn ingetrokken). Alleen functiegroepen met minstens 3 gesloten
          vacatures worden getoond.
        </p>
        {timeToFillRows.length === 0 ? (
          <p className="mt-4 text-sm text-(--text-muted)">
            Nog niet genoeg gesloten vacatures met een bekende functiegroep voor dit bedrijf.
          </p>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[500px] text-left text-sm">
              <thead>
                <tr className="border-b border-(--border-hairline) text-xs font-medium text-(--text-muted)">
                  <th className="px-4 py-2">Functiegroep</th>
                  <th className="px-4 py-2">Gesloten vacatures</th>
                  <th className="px-4 py-2">Gem. dagen open</th>
                </tr>
              </thead>
              <tbody>
                {timeToFillRows.map((row) => (
                  <tr
                    key={row.jobFamilyId}
                    className="border-b border-(--border-hairline) last:border-0"
                  >
                    <td className="px-4 py-2 font-medium text-(--text-primary)">
                      {row.jobFamilyName}
                    </td>
                    <td className="px-4 py-2 tabular-nums text-(--text-secondary)">
                      {row.closedCount}
                    </td>
                    <td className="px-4 py-2 tabular-nums text-(--text-secondary)">
                      {row.avgDaysOpen} dagen
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
