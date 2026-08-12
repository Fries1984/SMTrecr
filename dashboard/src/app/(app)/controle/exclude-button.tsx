"use client";

import { useActionState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { excludeVacancy, type CorrectionState } from "./actions";

const initialState: CorrectionState = {};

export function ExcludeButton({
  vacancyId,
  originalTitle,
}: {
  vacancyId: string;
  originalTitle: string;
}) {
  const [state, formAction, pending] = useActionState(excludeVacancy, initialState);
  const router = useRouter();

  // See correction-form.tsx - belt-and-braces refresh so the excluded
  // vacancy's card never lingers in a queue it no longer belongs to.
  useEffect(() => {
    if (state.success) router.refresh();
  }, [state, router]);

  if (state.success) {
    return <p className="text-sm font-medium text-(--status-good)">Uitgesloten.</p>;
  }

  return (
    <form action={formAction} className="flex flex-wrap items-center gap-3">
      <input type="hidden" name="vacancy_id" value={vacancyId} />
      <input type="hidden" name="original_title" value={originalTitle} />
      <label className="flex items-center gap-1.5 text-xs font-medium text-(--text-secondary)">
        <input type="checkbox" name="save_as_rule" />
        Ook toekomstige vacatures met deze titel uitsluiten
      </label>
      <button
        type="submit"
        disabled={pending}
        title="Verbergt deze vacature overal (dashboard, /vacatures, benchmark) - terug te vinden via de 'Toon uitgesloten vacatures' filter."
        className="rounded-md border border-(--status-critical) px-3 py-1.5 text-sm font-medium text-(--status-critical) hover:bg-(--status-critical) hover:text-white disabled:opacity-60"
      >
        {pending ? "Bezig..." : "Niet relevant voor SMT"}
      </button>
      {state.error && <p className="w-full text-sm text-(--status-critical)">{state.error}</p>}
    </form>
  );
}
