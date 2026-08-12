import { createClient } from "@/lib/supabase/server";
import { getBenefitComparisonMatrix, type BenefitMatrixRow } from "@/lib/queries/benefits";
import { getCompanies } from "@/lib/queries/companies";
import { getJobFamilies } from "@/lib/queries/job-families";
import { getDistinctLocations } from "@/lib/queries/vacancies";
import { arbeidsvoorwaardenFiltersSchema } from "@/lib/validation/schemas";
import { BENEFIT_CATEGORIES, CATEGORY_LABELS, BENEFIT_LABELS } from "@/lib/benefits-taxonomy";
import { formatPercentage } from "@/lib/utils/format";
import { ArbeidsvoorwaardenFilters } from "./filters";
import { BenefitCell } from "./benefit-cell";

export const dynamic = "force-dynamic";

type SearchParams = Record<string, string | string[] | undefined>;

export default async function ArbeidsvoorwaardenPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const rawParams = await searchParams;
  const flatParams: Record<string, string> = {};
  for (const [key, value] of Object.entries(rawParams)) {
    if (typeof value === "string" && value !== "") flatParams[key] = value;
  }

  const parsed = arbeidsvoorwaardenFiltersSchema.safeParse(flatParams);
  const filters = parsed.success ? parsed.data : { active_only: "true" as const };

  const supabase = await createClient();
  const [matrix, companies, jobFamilies, locations] = await Promise.all([
    getBenefitComparisonMatrix(supabase, filters),
    getCompanies(supabase),
    getJobFamilies(supabase),
    getDistinctLocations(supabase),
  ]);

  const provinces = Array.from(
    new Set(locations.map((l) => l.province).filter((p): p is string => Boolean(p)))
  ).sort();

  const smtCompanies = matrix.companies.filter((c) => c.is_smt);
  const competitorCompanies = matrix.companies.filter((c) => !c.is_smt);
  const orderedCompanies = [...smtCompanies, ...competitorCompanies];

  const rowsByKey = new Map(matrix.rows.map((row) => [row.key, row]));

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold text-(--text-primary)">Arbeidsvoorwaarden</h1>
        <p className="mt-1 text-sm text-(--text-secondary)">
          Vergelijking op basis van {matrix.totalVacancyCount} vacature
          {matrix.totalVacancyCount === 1 ? "" : "s"} binnen de huidige filters. &quot;?&quot;
          betekent dat geen enkele vacaturetekst dit noemt - dat is nadrukkelijk niet hetzelfde
          als &quot;niet aangeboden&quot;.
        </p>
      </div>

      <ArbeidsvoorwaardenFilters
        companies={companies}
        jobFamilies={jobFamilies}
        provinces={provinces}
      />

      {orderedCompanies.length === 0 ? (
        <p className="text-sm text-(--text-muted)">Geen werkgevers gevonden.</p>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-(--border-hairline) bg-(--surface-1)">
          <table className="w-full min-w-[900px] text-left text-sm">
            <thead>
              <tr className="border-b border-(--border-hairline) text-xs font-medium text-(--text-muted)">
                <th className="px-4 py-3">Arbeidsvoorwaarde</th>
                {orderedCompanies.map((company) => (
                  <th key={company.id} className="px-4 py-3 text-center">
                    {company.name}
                    {company.is_smt && (
                      <span className="ml-1.5 rounded-full bg-(--brand-accent) px-1.5 py-0.5 text-[10px] font-medium text-white">
                        SMT
                      </span>
                    )}
                  </th>
                ))}
                <th className="px-4 py-3 text-right">Markt</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(BENEFIT_CATEGORIES).map(([category, keys]) => (
                <CategorySection
                  key={category}
                  category={category}
                  keys={keys}
                  columnCount={orderedCompanies.length + 2}
                  rowsByKey={rowsByKey}
                  companies={orderedCompanies}
                />
              ))}
            </tbody>
          </table>
        </div>
      )}

      <p className="text-xs text-(--text-muted)">
        &quot;Markt&quot; is het percentage van alle relevante vacatures bij concurrenten (niet
        SMT) dat deze arbeidsvoorwaarde als aangeboden noemt. Bij minder dan 3 relevante
        vacatures wordt geen percentage getoond - te weinig data om iets zinnigs over te zeggen.
      </p>
    </div>
  );
}

function CategorySection({
  category,
  keys,
  columnCount,
  rowsByKey,
  companies,
}: {
  category: string;
  keys: string[];
  columnCount: number;
  rowsByKey: Map<string, BenefitMatrixRow>;
  companies: { id: string; is_smt: boolean }[];
}) {
  return (
    <>
      <tr>
        <td
          colSpan={columnCount}
          className="bg-(--background) px-4 py-2 text-xs font-semibold uppercase tracking-wide text-(--text-muted)"
        >
          {CATEGORY_LABELS[category] ?? category}
        </td>
      </tr>
      {keys.map((key) => {
        const row = rowsByKey.get(key);
        return (
          <tr key={key} className="border-b border-(--border-hairline) last:border-0">
            <td className="px-4 py-2.5 text-(--text-secondary)">{BENEFIT_LABELS[key] ?? key}</td>
            {companies.map((company) => (
              <td key={company.id} className="px-4 py-2.5 text-center">
                {row ? <BenefitCell cell={row.cellsByCompany[company.id]} /> : "-"}
              </td>
            ))}
            <td className="px-4 py-2.5 text-right tabular-nums text-(--text-secondary)">
              {row && row.marketPercentage !== null ? (
                formatPercentage(row.marketPercentage)
              ) : (
                <span className="text-(--text-muted)">onvoldoende data</span>
              )}
            </td>
          </tr>
        );
      })}
    </>
  );
}
