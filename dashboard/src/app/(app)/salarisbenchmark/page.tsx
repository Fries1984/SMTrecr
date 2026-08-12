import { createClient } from "@/lib/supabase/server";
import {
  getSalaryBenchmark,
  isCoreSmtFamily,
  type BenchmarkRow,
  type UnmatchedGroup,
} from "@/lib/queries/benchmark";
import { getCompanies } from "@/lib/queries/companies";
import { BenchmarkChart } from "@/components/charts/benchmark-chart";
import { BenchmarkStatusBadge } from "@/components/ui/badge";
import { CompetitorSelect } from "./competitor-select";
import {
  formatCurrency,
  formatSignedCurrency,
  formatSignedPercentage,
} from "@/lib/utils/format";

export const dynamic = "force-dynamic";

type SearchParams = Record<string, string | string[] | undefined>;

export default async function SalarisBenchmarkPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const params = await searchParams;
  const competitorParam = params.competitor;
  const competitorCompanyId =
    typeof competitorParam === "string" && competitorParam ? competitorParam : undefined;

  const supabase = await createClient();
  const [companies, benchmark] = await Promise.all([
    getCompanies(supabase),
    getSalaryBenchmark(supabase, { competitorCompanyId }),
  ]);
  const { rows, unmatched, eligibleCount } = benchmark;

  const competitors = companies.filter((c) => !c.is_smt && c.is_active);
  const selectedCompetitor = competitorCompanyId
    ? companies.find((c) => c.id === competitorCompanyId)
    : undefined;
  const marketLabel = selectedCompetitor ? selectedCompetitor.name : "Marktgemiddelde";

  const coreRows = rows.filter((r) => isCoreSmtFamily(r.jobFamilyName));
  const otherRows = rows.filter((r) => !isCoreSmtFamily(r.jobFamilyName));
  const comparedCount = rows.reduce((sum, r) => sum + r.smtCount + r.marketCount, 0);

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold text-(--text-primary)">Salarisbenchmark</h1>
        <p className="mt-1 text-sm text-(--text-secondary)">
          Hoe verhoudt het salaris van SMT zich tot{" "}
          {selectedCompetitor ? selectedCompetitor.name : "het gemiddelde van concurrenten"},
          voor de vijf functiegroepen die SMT zelf werft. Alleen gebaseerd op vacatures met een
          gepubliceerd salaris - geen schattingen.
        </p>
        <p className="mt-1 text-xs text-(--text-muted)">
          {eligibleCount} vacature{eligibleCount === 1 ? "" : "s"} met salaris en
          functiegroep{selectedCompetitor ? ` bij SMT of ${selectedCompetitor.name}` : ""} - daarvan
          worden er {comparedCount} daadwerkelijk vergeleken.{" "}
          {unmatched.length > 0 &&
            "De rest heeft geen tegenhanger (zie “Geen vergelijking mogelijk” onderaan)."}
        </p>
      </div>

      <CompetitorSelect competitors={competitors} />

      <div className="rounded-xl border border-(--border-hairline) bg-(--surface-1) p-5">
        <h2 className="text-sm font-semibold text-(--text-primary)">
          SMT vs. {marketLabel} (bruto per maand, 40u)
        </h2>
        <div className="mt-4">
          <BenchmarkChart rows={coreRows} marketLabel={marketLabel} />
        </div>
        {coreRows.some((r) => r.confidence === "low") && (
          <p className="mt-3 text-xs text-(--text-muted)">
            Lichter gekleurde balken hebben minder dan 3 vacatures aan een kant - vertrouw
            niet blind op één enkele waarneming.
          </p>
        )}
      </div>

      <BenchmarkTable rows={coreRows} marketLabel={marketLabel} />

      <section className="flex flex-col gap-3">
        <div>
          <h2 className="text-base font-semibold text-(--text-primary)">
            Overige functiegroepen (marktbreed)
          </h2>
          <p className="text-sm text-(--text-muted)">
            Functiegroepen die {selectedCompetitor ? selectedCompetitor.name : "concurrenten"}{" "}
            wel werven maar SMT zelf niet (of niet als apart geworven functie) - ter oriëntatie
            op de bredere markt, los van de kernvergelijking hierboven.
          </p>
        </div>
        {otherRows.length === 0 ? (
          <p className="text-sm text-(--text-muted)">
            Geen andere functiegroepen met genoeg data.
          </p>
        ) : (
          <BenchmarkTable rows={otherRows} marketLabel={marketLabel} />
        )}
      </section>

      {unmatched.length > 0 && (
        <section className="flex flex-col gap-3">
          <div>
            <h2 className="text-base font-semibold text-(--text-primary)">
              Geen vergelijking mogelijk
            </h2>
            <p className="text-sm text-(--text-muted)">
              Wel een gepubliceerd salaris, maar alleen bij SMT of alleen bij{" "}
              {selectedCompetitor ? selectedCompetitor.name : "de markt"} - nooit bij allebei, dus
              geen eerlijke vergelijking te maken zonder te gokken.
            </p>
          </div>
          <div className="overflow-x-auto rounded-xl border border-(--border-hairline) bg-(--surface-1)">
            <table className="w-full min-w-[600px] text-left text-sm">
              <thead>
                <tr className="border-b border-(--border-hairline) text-xs font-medium text-(--text-muted)">
                  <th className="px-4 py-3">Functiegroep</th>
                  <th className="px-4 py-3">Ontbreekt bij</th>
                  <th className="px-4 py-3">Beschikbare vacatures</th>
                </tr>
              </thead>
              <tbody>
                {unmatched.map((group) => (
                  <UnmatchedRow
                    key={group.jobFamilyName}
                    group={group}
                    marketLabel={marketLabel}
                  />
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {rows.some((r) => r.smtAssumedPeriod || r.marketAssumedPeriod) && (
        <p className="text-xs text-(--text-muted)">
          <span className="text-(--status-warning)">*</span> Bevat vacatures waarbij de
          werkgever geen expliciete periode noemde bij het salaris - automatisch bepaald (uit
          de context, of aangenomen als &quot;per maand&quot;).
        </p>
      )}
    </div>
  );
}

function BenchmarkTable({ rows, marketLabel }: { rows: BenchmarkRow[]; marketLabel: string }) {
  if (rows.length === 0) return null;

  return (
    <div className="overflow-x-auto rounded-xl border border-(--border-hairline) bg-(--surface-1)">
      <table className="w-full min-w-[900px] text-left text-sm">
        <thead>
          <tr className="border-b border-(--border-hairline) text-xs font-medium text-(--text-muted)">
            <th className="px-4 py-3">Functiegroep</th>
            <th className="px-4 py-3">{marketLabel}</th>
            <th className="px-4 py-3">Eigen salaris (SMT)</th>
            <th className="px-4 py-3">Verschil</th>
            <th className="px-4 py-3">Status</th>
            <th className="px-4 py-3">Betrouwbaarheid</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={row.jobFamilyId}
              className={`border-b border-(--border-hairline) last:border-0 ${
                row.confidence === "low" ? "opacity-70" : ""
              }`}
            >
              <td className="px-4 py-3 font-medium text-(--text-primary)">
                {row.jobFamilyName}
              </td>
              <td className="px-4 py-3 tabular-nums text-(--text-secondary)">
                {formatCurrency(row.marketAvg)}
                {row.marketAssumedPeriod && <AssumedMark />}
                <span className="ml-1 text-xs text-(--text-muted)">
                  ({row.marketCount} vacature{row.marketCount === 1 ? "" : "s"})
                </span>
              </td>
              <td className="px-4 py-3 tabular-nums text-(--text-secondary)">
                {formatCurrency(row.smtAvg)}
                {row.smtAssumedPeriod && <AssumedMark />}
                <span className="ml-1 text-xs text-(--text-muted)">
                  ({row.smtCount} vacature{row.smtCount === 1 ? "" : "s"})
                </span>
              </td>
              <td className="px-4 py-3 tabular-nums text-(--text-primary)">
                {formatSignedCurrency(row.diff)}
                <span className="ml-1 text-(--text-muted)">
                  ({formatSignedPercentage(row.percentDiff)})
                </span>
              </td>
              <td className="px-4 py-3">
                <BenchmarkStatusBadge status={row.status} />
              </td>
              <td className="px-4 py-3">
                {row.confidence === "low" ? (
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-dashed border-(--text-muted) px-2.5 py-0.5 text-xs text-(--text-muted)">
                    Beperkte data
                  </span>
                ) : (
                  <span className="text-xs text-(--text-muted)">Voldoende data</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function UnmatchedRow({ group, marketLabel }: { group: UnmatchedGroup; marketLabel: string }) {
  const missingSideLabel = group.missingSide === "smt" ? "SMT" : marketLabel;
  const availableSideLabel = group.missingSide === "smt" ? marketLabel : "SMT";
  return (
    <tr className="border-b border-(--border-hairline) last:border-0">
      <td className="px-4 py-3 font-medium text-(--text-primary)">{group.jobFamilyName}</td>
      <td className="px-4 py-3 text-(--text-secondary)">{missingSideLabel}</td>
      <td className="px-4 py-3 tabular-nums text-(--text-secondary)">
        {group.count} bij {availableSideLabel}
      </td>
    </tr>
  );
}

function AssumedMark() {
  return (
    <span
      title="Bevat een salaris waarvan de periode niet expliciet vermeld was - automatisch bepaald (uit de context, of aangenomen als 'per maand')."
      className="ml-1 cursor-help text-xs text-(--status-warning)"
    >
      *
    </span>
  );
}
