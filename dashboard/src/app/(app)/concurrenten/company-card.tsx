"use client";

import { useActionState, useState, useTransition } from "react";
import Link from "next/link";
import { updateCompany, deleteCompany, type CompanyFormState } from "./actions";
import { ActiveToggle } from "./active-toggle";
import { StartScrapeButton } from "./start-scrape-button";
import type { Company, ScrapeRun } from "@/lib/types/database";
import { formatDate } from "@/lib/utils/format";

const initialState: CompanyFormState = {};

const STATUS_COLOR: Record<string, string> = {
  success: "var(--status-good)",
  partial: "var(--status-warning)",
  failed: "var(--status-critical)",
  running: "var(--series-1)",
};

export function CompanyCard({
  company,
  activeVacancyCount,
  lastRun,
  isScrapable,
}: {
  company: Company;
  activeVacancyCount: number;
  lastRun: ScrapeRun | null;
  isScrapable: boolean;
}) {
  const [editing, setEditing] = useState(false);
  const [state, formAction, pending] = useActionState(updateCompany, initialState);
  const [deleting, startDeleteTransition] = useTransition();
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const [prevState, setPrevState] = useState(state);
  if (state !== prevState) {
    setPrevState(state);
    if (state.success) setEditing(false);
  }

  function handleDelete() {
    const vacancyNote =
      activeVacancyCount > 0
        ? ` Dit verwijdert ook ${activeVacancyCount} bijbehorende vacature${
            activeVacancyCount === 1 ? "" : "s"
          } en de scrape-geschiedenis.`
        : " Dit verwijdert ook de scrape-geschiedenis.";
    const confirmed = window.confirm(
      `Weet je zeker dat je "${company.name}" wilt verwijderen?${vacancyNote} Dit kan niet ongedaan worden gemaakt.`
    );
    if (!confirmed) return;

    setDeleteError(null);
    startDeleteTransition(async () => {
      const result = await deleteCompany(company.id);
      if (result.error) setDeleteError(result.error);
    });
  }

  return (
    <div className="rounded-xl border border-(--border-hairline) bg-(--surface-1) p-5">
      <div className="flex items-start justify-between gap-3">
        <h2 className="font-semibold text-(--text-primary)">
          {company.name}
          {company.is_smt && (
            <span className="ml-2 rounded-full bg-(--brand-accent) px-2 py-0.5 text-xs text-white">
              SMT
            </span>
          )}
        </h2>
        <ActiveToggle companyId={company.id} isActive={company.is_active} />
      </div>

      {editing ? (
        <form action={formAction} className="mt-4 flex flex-col gap-3">
          <input type="hidden" name="company_id" value={company.id} />
          <div className="flex flex-wrap gap-3">
            <Field label="Naam" name="name" defaultValue={company.name} required />
            <Field label="Slug" name="slug" defaultValue={company.slug} required />
          </div>
          <div className="flex flex-wrap gap-3">
            <Field
              label="Website"
              name="website_url"
              defaultValue={company.website_url ?? ""}
              placeholder="https://..."
            />
            <Field
              label="Vacaturepagina"
              name="careers_url"
              defaultValue={company.careers_url ?? ""}
              placeholder="https://.../vacatures"
            />
          </div>
          <label className="flex items-center gap-1.5 text-xs font-medium text-(--text-secondary)">
            <input type="checkbox" name="is_smt" defaultChecked={company.is_smt} />
            Dit is SMT Netherlands zelf
          </label>
          {isScrapable && (
            <p className="text-xs text-(--status-warning)">
              Let op: deze scraper koppelt via de slug (&quot;{company.slug}&quot;). Wijzig de
              slug alleen als je ook de scraperconfiguratie aanpast.
            </p>
          )}
          {state.error && <p className="text-sm text-(--status-critical)">{state.error}</p>}
          <div className="flex gap-3">
            <button
              type="submit"
              disabled={pending}
              className="rounded-md bg-(--brand-primary) px-3 py-1.5 text-sm font-medium text-white disabled:opacity-60"
            >
              {pending ? "Opslaan..." : "Opslaan"}
            </button>
            <button
              type="button"
              onClick={() => setEditing(false)}
              className="rounded-md px-3 py-1.5 text-sm font-medium text-(--text-secondary) hover:text-(--text-primary)"
            >
              Annuleren
            </button>
            {!company.is_smt && (
              <button
                type="button"
                onClick={handleDelete}
                disabled={deleting}
                className="ml-auto rounded-md px-3 py-1.5 text-sm font-medium text-(--status-critical) hover:underline disabled:opacity-60"
              >
                {deleting ? "Verwijderen..." : "Bedrijf verwijderen"}
              </button>
            )}
          </div>
          {deleteError && <p className="text-sm text-(--status-critical)">{deleteError}</p>}
        </form>
      ) : (
        <>
          <div className="mt-2 flex flex-col gap-0.5 text-sm">
            <UrlLine label="Website" url={company.website_url} />
            <UrlLine label="Vacaturepagina" url={company.careers_url} />
          </div>

          <div className="mt-4 grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
            <Stat label="Actieve vacatures">
              <Link
                href={`/vacatures?company_id=${company.id}`}
                className="font-medium text-(--brand-primary) hover:underline"
              >
                {activeVacancyCount}
              </Link>
            </Stat>
            <Stat label="Laatste scrape">
              {lastRun ? formatDate(lastRun.started_at) : "-"}
            </Stat>
            <Stat label="Status">
              {lastRun ? (
                <span className="inline-flex items-center gap-1.5 font-medium text-(--text-primary)">
                  <span
                    className="h-2 w-2 rounded-full"
                    style={{ backgroundColor: STATUS_COLOR[lastRun.status] ?? "var(--text-muted)" }}
                  />
                  {lastRun.status}
                </span>
              ) : (
                "-"
              )}
            </Stat>
            <Stat label="Gevonden / nieuw / gesloten">
              {lastRun
                ? `${lastRun.vacancies_found} / ${lastRun.vacancies_created} / ${lastRun.vacancies_closed}`
                : "-"}
            </Stat>
          </div>

          <div className="mt-4 flex items-center gap-4">
            <button
              type="button"
              onClick={() => setEditing(true)}
              className="text-sm font-medium text-(--brand-primary) hover:underline"
            >
              Bewerken
            </button>
            {company.careers_url || isScrapable ? (
              <StartScrapeButton companySlug={company.slug} />
            ) : (
              <span className="text-xs text-(--text-muted)">Geen vacaturepagina-URL</span>
            )}
          </div>
        </>
      )}
    </div>
  );
}

function UrlLine({ label, url }: { label: string; url: string | null }) {
  return (
    <p className="text-(--text-secondary)">
      <span className="text-(--text-muted)">{label}: </span>
      {url ? (
        <a
          href={url}
          target="_blank"
          rel="noopener noreferrer"
          className="text-(--brand-primary) hover:underline"
        >
          {url}
        </a>
      ) : (
        <span className="text-(--text-muted)">-</span>
      )}
    </p>
  );
}

function Stat({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <p className="text-xs text-(--text-muted)">{label}</p>
      <p className="mt-0.5 tabular-nums text-(--text-secondary)">{children}</p>
    </div>
  );
}

function Field({
  label,
  name,
  defaultValue,
  placeholder,
  required,
}: {
  label: string;
  name: string;
  defaultValue: string;
  placeholder?: string;
  required?: boolean;
}) {
  return (
    <div className="flex flex-col gap-1">
      <label className="text-xs font-medium text-(--text-secondary)">{label}</label>
      <input
        name={name}
        defaultValue={defaultValue}
        placeholder={placeholder}
        required={required}
        className="w-56 rounded-md border border-(--border-hairline) bg-(--background) px-2 py-1.5 text-sm"
      />
    </div>
  );
}
