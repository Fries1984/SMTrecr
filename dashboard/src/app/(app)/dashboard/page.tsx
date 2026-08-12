import { createClient } from "@/lib/supabase/server";
import { getDashboardStats } from "@/lib/queries/dashboard";
import { StatCard } from "@/components/ui/stat-card";
import { CompetitorBarChart } from "@/components/charts/competitor-bar-chart";
import { SalaryRangeChart } from "@/components/charts/salary-range-chart";
import { formatPercentage } from "@/lib/utils/format";

export const dynamic = "force-dynamic";

export default async function DashboardPage() {
  const supabase = await createClient();
  const stats = await getDashboardStats(supabase);

  return (
    <div className="flex flex-col gap-8">
      <div>
        <h1 className="text-2xl font-semibold text-(--text-primary)">Dashboard SMT</h1>
        <p className="mt-1 text-sm text-(--text-secondary)">
          Overzicht van actieve technische vacatures bij SMT en concurrenten.
        </p>
      </div>

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Totaal actieve vacatures" value={String(stats.totalActive)} />
        <StatCard
          label="Technische vacatures"
          value={String(stats.technicalActive)}
          sublabel={`${formatPercentage(
            stats.totalActive > 0 ? stats.technicalActive / stats.totalActive : 0
          )} van totaal`}
        />
        <StatCard
          label="Salaris gepubliceerd"
          value={formatPercentage(stats.salaryPublishedPct)}
        />
        <StatCard
          label="Geschikt voor benchmarking"
          value={formatPercentage(stats.benchmarkReadyPct)}
          sublabel={`${stats.benchmarkReadyCount} van ${stats.totalActive} - salaris en functiegroep bekend`}
        />
        <StatCard label="Nieuw in 7 dagen" value={String(stats.newLast7Days)} />
        <StatCard label="Gesloten in 30 dagen" value={String(stats.closedLast30Days)} />
      </section>

      <section className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-(--border-hairline) bg-(--surface-1) p-5">
          <h2 className="text-sm font-semibold text-(--text-primary)">
            Vacatures per concurrent
          </h2>
          <div className="mt-4">
            <CompetitorBarChart data={stats.perCompetitor} />
          </div>
        </div>
        <div className="rounded-xl border border-(--border-hairline) bg-(--surface-1) p-5">
          <h2 className="text-sm font-semibold text-(--text-primary)">
            Salarisspreiding per functiegroep
          </h2>
          <div className="mt-4">
            <SalaryRangeChart data={stats.salaryPerFamily} />
          </div>
        </div>
      </section>
    </div>
  );
}
