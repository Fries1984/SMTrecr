"use client";

import { useActionState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { applyBenefitCorrection, type CorrectionState } from "./actions";
import { BENEFIT_LABELS } from "@/lib/benefits-taxonomy";
import type { BenefitFlag, BenefitFlagReason } from "@/lib/queries/controle";

const initialState: CorrectionState = {};

const REASON_LABEL: Record<BenefitFlagReason, string> = {
  low_confidence: "lage confidence",
  conflicting: "conflicterende herkenning",
  unconfirmed_ai: "AI-detectie, nog niet bevestigd",
};

export function BenefitCorrectionForm({
  vacancyId,
  originalTitle,
  flag,
}: {
  vacancyId: string;
  originalTitle: string;
  flag: BenefitFlag;
}) {
  const [state, formAction, pending] = useActionState(applyBenefitCorrection, initialState);
  const router = useRouter();

  useEffect(() => {
    if (state.success) router.refresh();
  }, [state, router]);

  const label = BENEFIT_LABELS[flag.key] ?? flag.key;
  const reasons = flag.reasons.map((r) => REASON_LABEL[r]).join(", ");

  if (state.success) {
    return (
      <p className="text-sm font-medium text-(--status-good)">
        {label}: correctie opgeslagen.
      </p>
    );
  }

  return (
    <form
      action={formAction}
      className="flex flex-wrap items-center gap-2 rounded-md border border-(--border-hairline) bg-(--background) px-3 py-2"
    >
      <input type="hidden" name="vacancy_id" value={vacancyId} />
      <input type="hidden" name="original_title" value={originalTitle} />
      <input type="hidden" name="benefit_key" value={flag.key} />

      <div className="flex flex-col gap-0.5">
        <span className="text-sm font-medium text-(--text-primary)">{label}</span>
        <span className="text-xs text-(--text-muted)">
          huidig: {flag.entry.offered ? "aangeboden" : "niet aangeboden"} · confidence{" "}
          {flag.entry.confidence.toFixed(2)} · {reasons}
          {flag.entry.source_text ? ` · "${flag.entry.source_text}"` : ""}
        </span>
      </div>

      <label className="ml-auto flex items-center gap-1.5 text-xs font-medium text-(--text-secondary)">
        <input type="checkbox" name="save_as_rule" />
        Ook toekomstige vacatures met deze titel
      </label>

      <button
        type="submit"
        name="offered"
        value="true"
        disabled={pending}
        className="rounded-md bg-(--status-good) px-2.5 py-1 text-xs font-medium text-white disabled:opacity-60"
      >
        Bevestig: aangeboden
      </button>
      <button
        type="submit"
        name="offered"
        value="false"
        disabled={pending}
        className="rounded-md bg-(--status-critical) px-2.5 py-1 text-xs font-medium text-white disabled:opacity-60"
      >
        Bevestig: niet aangeboden
      </button>

      {state.error && <p className="w-full text-sm text-(--status-critical)">{state.error}</p>}
    </form>
  );
}
