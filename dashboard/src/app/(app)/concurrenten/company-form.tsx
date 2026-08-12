"use client";

import { useActionState } from "react";
import { createCompany, type CompanyFormState } from "./actions";

const initialState: CompanyFormState = {};

export function CompanyForm() {
  const [state, formAction, pending] = useActionState(createCompany, initialState);

  return (
    <form
      action={formAction}
      className="flex flex-wrap items-end gap-3 rounded-xl border border-(--border-hairline) bg-(--surface-1) p-4"
    >
      <Field label="Naam" name="name" placeholder="bijv. Kuipers Kraanverhuur" required />
      <Field label="Slug" name="slug" placeholder="kuipers-kraanverhuur" required />
      <Field label="Website" name="website_url" placeholder="https://..." />
      <Field label="Vacaturepagina" name="careers_url" placeholder="https://.../vacatures" />
      <label className="flex items-center gap-1.5 pb-2 text-xs font-medium text-(--text-secondary)">
        <input type="checkbox" name="is_smt" />
        Dit is SMT Netherlands zelf
      </label>
      <button
        type="submit"
        disabled={pending}
        className="rounded-md bg-(--brand-primary) px-3 py-1.5 text-sm font-medium text-white disabled:opacity-60"
      >
        {pending ? "Toevoegen..." : "Bedrijf toevoegen"}
      </button>
      {state.error && <p className="w-full text-sm text-(--status-critical)">{state.error}</p>}
      {state.success && (
        <p className="w-full text-sm text-(--status-good)">Bedrijf toegevoegd.</p>
      )}
    </form>
  );
}

function Field({
  label,
  name,
  placeholder,
  required,
}: {
  label: string;
  name: string;
  placeholder?: string;
  required?: boolean;
}) {
  return (
    <div className="flex flex-col gap-1">
      <label className="text-xs font-medium text-(--text-secondary)">{label}</label>
      <input
        name={name}
        placeholder={placeholder}
        required={required}
        className="w-52 rounded-md border border-(--border-hairline) bg-(--background) px-2 py-1.5 text-sm"
      />
    </div>
  );
}
