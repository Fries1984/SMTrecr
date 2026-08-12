"use client";

import { useActionState, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { applyCorrection, type CorrectionState } from "./actions";
import type { JobFamily, VacancyWithRelations } from "@/lib/types/database";

const initialState: CorrectionState = {};

export function CorrectionForm({
  vacancy,
  jobFamilies,
}: {
  vacancy: VacancyWithRelations;
  jobFamilies: JobFamily[];
}) {
  const [state, formAction, pending] = useActionState(applyCorrection, initialState);
  const [salaryNotPublished, setSalaryNotPublished] = useState(false);
  const router = useRouter();

  // Belt-and-braces: the server action's revalidatePath("/controle") should
  // already refresh this list in the same round trip, but this guarantees
  // the corrected vacancy's card is removed even if that refresh is ever
  // delayed - never leaves a stale "Correctie opgeslagen" card sitting in a
  // queue it no longer belongs to.
  useEffect(() => {
    if (state.success) router.refresh();
  }, [state, router]);

  if (state.success) {
    return (
      <p className="text-sm font-medium text-(--status-good)">
        Correctie opgeslagen.
      </p>
    );
  }

  return (
    <form action={formAction} className="flex flex-wrap items-end gap-3">
      <input type="hidden" name="vacancy_id" value={vacancy.id} />
      <input type="hidden" name="original_title" value={vacancy.original_title} />
      <input type="hidden" name="vacancy_url" value={vacancy.vacancy_url} />
      <input type="hidden" name="company_id" value={vacancy.company_id} />

      <div className="flex flex-col gap-1">
        <label className="text-xs font-medium text-(--text-secondary)">Functiegroep</label>
        <select
          name="job_family_id"
          defaultValue=""
          className="rounded-md border border-(--border-hairline) bg-(--background) px-2 py-1.5 text-sm"
        >
          <option value="">Niet wijzigen</option>
          {jobFamilies.map((f) => (
            <option key={f.id} value={f.id}>
              {f.name}
            </option>
          ))}
        </select>
      </div>

      <div className="flex flex-col gap-1">
        <label className="text-xs font-medium text-(--text-secondary)">Locatie</label>
        <input
          name="location_override"
          defaultValue=""
          placeholder="bijv. Almere"
          className="w-32 rounded-md border border-(--border-hairline) bg-(--background) px-2 py-1.5 text-sm"
        />
      </div>

      <div className="flex flex-col gap-1">
        <label className="text-xs font-medium text-(--text-secondary)">Provincie</label>
        <input
          name="province_override"
          defaultValue=""
          placeholder="bijv. Flevoland"
          className="w-32 rounded-md border border-(--border-hairline) bg-(--background) px-2 py-1.5 text-sm"
        />
      </div>

      <div className="flex flex-col gap-1">
        <label className="text-xs font-medium text-(--text-secondary)">Min. salaris (€)</label>
        <input
          name="salary_min_override"
          type="number"
          min={0}
          step={50}
          defaultValue=""
          disabled={salaryNotPublished}
          placeholder={vacancy.salary_min ? String(vacancy.salary_min) : "bijv. 3000"}
          className="w-28 rounded-md border border-(--border-hairline) bg-(--background) px-2 py-1.5 text-sm disabled:opacity-50"
        />
      </div>

      <div className="flex flex-col gap-1">
        <label className="text-xs font-medium text-(--text-secondary)">Max. salaris (€)</label>
        <input
          name="salary_max_override"
          type="number"
          min={0}
          step={50}
          defaultValue=""
          disabled={salaryNotPublished}
          placeholder={vacancy.salary_max ? String(vacancy.salary_max) : "bijv. 3800"}
          className="w-28 rounded-md border border-(--border-hairline) bg-(--background) px-2 py-1.5 text-sm disabled:opacity-50"
        />
      </div>

      <div className="flex flex-col gap-1">
        <label className="text-xs font-medium text-(--text-secondary)">Periode</label>
        <select
          name="salary_period_override"
          defaultValue={vacancy.salary_period ?? ""}
          disabled={salaryNotPublished}
          className="rounded-md border border-(--border-hairline) bg-(--background) px-2 py-1.5 text-sm disabled:opacity-50"
        >
          <option value="">Niet wijzigen</option>
          <option value="hour">Per uur</option>
          <option value="four_weeks">Per 4 weken</option>
          <option value="month">Per maand</option>
          <option value="year">Per jaar</option>
        </select>
      </div>

      <label className="flex items-center gap-1.5 pb-2 text-xs font-medium text-(--text-secondary)">
        <input
          type="checkbox"
          name="salary_not_published"
          checked={salaryNotPublished}
          onChange={(e) => setSalaryNotPublished(e.target.checked)}
        />
        Geen salaris gepubliceerd (verwijder bedrag)
      </label>

      <label className="flex items-center gap-1.5 pb-2 text-xs font-medium text-(--text-secondary)">
        <input type="checkbox" name="save_as_rule" />
        Opslaan als herbruikbare regel (op basis van titel)
      </label>
      <input type="hidden" name="rule_match_field" value="original_title" />
      <input type="hidden" name="rule_match_operator" value="equals" />

      <button
        type="submit"
        disabled={pending}
        className="rounded-md bg-(--brand-primary) px-3 py-1.5 text-sm font-medium text-white disabled:opacity-60"
      >
        {pending ? "Opslaan..." : "Correctie opslaan"}
      </button>

      {state.error && (
        <p className="w-full text-sm text-(--status-critical)">{state.error}</p>
      )}
    </form>
  );
}
