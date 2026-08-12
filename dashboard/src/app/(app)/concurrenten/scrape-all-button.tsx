"use client";

import { useActionState } from "react";
import { startScrapeAll, type StartScrapeState } from "./actions";

const initialState: StartScrapeState = {};

export function ScrapeAllButton() {
  const [state, formAction, pending] = useActionState(startScrapeAll, initialState);

  return (
    <form action={formAction} className="flex flex-col items-start gap-1">
      <button
        type="submit"
        disabled={pending}
        className="rounded-md border border-(--brand-primary) px-3 py-1.5 text-sm font-medium text-(--brand-primary) hover:bg-(--brand-primary) hover:text-white disabled:opacity-60"
      >
        {pending ? "Starten..." : "Alle concurrenten scrapen"}
      </button>
      {state.message && <p className="max-w-md text-xs text-(--status-good)">{state.message}</p>}
      {state.error && <p className="max-w-md text-xs text-(--status-critical)">{state.error}</p>}
    </form>
  );
}
