"use client";

import { useActionState, useRef } from "react";
import { applyCorrection, type CorrectionState } from "@/app/(app)/controle/actions";
import type { JobFamily } from "@/lib/types/database";

const initialState: CorrectionState = {};

export function JobFamilySelect({
  vacancyId,
  jobFamilies,
  currentJobFamilyId,
}: {
  vacancyId: string;
  jobFamilies: JobFamily[];
  currentJobFamilyId: string | null;
}) {
  const [state, formAction, pending] = useActionState(applyCorrection, initialState);
  const formRef = useRef<HTMLFormElement>(null);

  return (
    <form ref={formRef} action={formAction} className="flex flex-col gap-0.5">
      <input type="hidden" name="vacancy_id" value={vacancyId} />
      <select
        name="job_family_id"
        defaultValue={currentJobFamilyId ?? ""}
        disabled={pending}
        onChange={() => formRef.current?.requestSubmit()}
        className="rounded-md border border-(--border-hairline) bg-(--surface-1) px-2 py-1 text-sm text-(--text-primary) disabled:opacity-60"
      >
        <option value="">Niet toegewezen</option>
        {jobFamilies.map((jf) => (
          <option key={jf.id} value={jf.id}>
            {jf.name}
          </option>
        ))}
      </select>
      {state.error && <p className="text-xs text-(--status-critical)">{state.error}</p>}
    </form>
  );
}
