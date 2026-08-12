"use client";

import { useActionState } from "react";
import { importVacancyByUrl, type ImportVacancyState } from "./import-actions";
import { formatSalaryValue } from "@/lib/utils/format";

const initialState: ImportVacancyState = {};

export function ImportVacancyForm() {
  const [state, formAction, pending] = useActionState(importVacancyByUrl, initialState);

  return (
    <div className="rounded-xl border border-(--border-hairline) bg-(--surface-1) p-5">
      <h2 className="text-sm font-semibold text-(--text-primary)">Vacature toevoegen via URL</h2>
      <p className="mt-1 text-xs text-(--text-secondary)">
        Plak de link naar één vacature (bijv. gevonden via Google Jobs). Wordt alleen
        opgeslagen als de pagina zelf een bedrijfsnaam <em>en</em> een salaris vermeldt - er
        wordt nooit iets geraden.
      </p>
      <form action={formAction} className="mt-3 flex flex-wrap items-end gap-3">
        <input
          type="url"
          name="url"
          required
          placeholder="https://..."
          className="w-96 max-w-full rounded-md border border-(--border-hairline) bg-(--background) px-2 py-1.5 text-sm"
        />
        <button
          type="submit"
          disabled={pending}
          className="rounded-md bg-(--brand-primary) px-3 py-1.5 text-sm font-medium text-white disabled:opacity-60"
        >
          {pending ? "Ophalen..." : "Vacature toevoegen"}
        </button>
      </form>
      {state.error && <p className="mt-2 text-sm text-(--status-critical)">{state.error}</p>}
      {state.result && (
        <p className="mt-2 text-sm text-(--status-good)">
          Toegevoegd: <strong>{state.result.title}</strong> bij {state.result.company_name} -{" "}
          {formatSalaryValue(state.result.salary_min, state.result.salary_period)}
          {state.result.salary_max !== state.result.salary_min && (
            <> t/m {formatSalaryValue(state.result.salary_max, state.result.salary_period)}</>
          )}
        </p>
      )}
    </div>
  );
}
