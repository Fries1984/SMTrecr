import { createClient } from "@/lib/supabase/server";
import { getCompanies } from "@/lib/queries/companies";
import type { ScrapeRun } from "@/lib/types/database";
import { hasDedicatedScraper } from "@/lib/scrapers";
import { CompanyForm } from "./company-form";
import { CompanyCard } from "./company-card";
import { ScrapeAllButton } from "./scrape-all-button";

export const dynamic = "force-dynamic";

interface VacancyCountRow {
  company_id: string;
}

export default async function ConcurrentenPage() {
  const supabase = await createClient();
  const [companies, { data: activeVacancies }, { data: lastRuns }] = await Promise.all([
    getCompanies(supabase),
    supabase
      .from("vacancies")
      .select("company_id")
      .eq("is_active", true)
      .neq("classification_status", "excluded")
      .returns<VacancyCountRow[]>(),
    supabase
      .from("scrape_runs")
      .select("*")
      .order("started_at", { ascending: false })
      .returns<ScrapeRun[]>(),
  ]);

  const countByCompany = new Map<string, number>();
  for (const row of activeVacancies ?? []) {
    countByCompany.set(row.company_id, (countByCompany.get(row.company_id) ?? 0) + 1);
  }

  const lastRunByCompany = new Map<string, ScrapeRun>();
  for (const run of lastRuns ?? []) {
    if (!lastRunByCompany.has(run.company_id)) lastRunByCompany.set(run.company_id, run);
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-(--text-primary)">Concurrenten</h1>
          <p className="mt-1 text-sm text-(--text-secondary)">
            Beheer SMT en de gevolgde concurrenten: gegevens bewerken, scrapes starten en de
            status van de laatste run bekijken.
          </p>
        </div>
        <ScrapeAllButton />
      </div>

      <CompanyForm />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {companies.map((company) => (
          <CompanyCard
            key={company.id}
            company={company}
            activeVacancyCount={countByCompany.get(company.id) ?? 0}
            lastRun={lastRunByCompany.get(company.id) ?? null}
            isScrapable={hasDedicatedScraper(company.slug)}
          />
        ))}
      </div>
    </div>
  );
}
