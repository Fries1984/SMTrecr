"use client";

import { useActionState } from "react";
import { startScrape, type StartScrapeState } from "./actions";

const initialState: StartScrapeState = {};

export function StartScrapeButton({ companySlug }: { companySlug: string }) {
  const [state, formAction, pending] = useActionState(startScrape, initialState);

  return (
    <form action={formAction} className="flex flex-col items-start gap-1">
      <input type="hidden" name="company_slug" value={companySlug} />
      <button
        type="submit"
        disabled={pending}
        className="rounded-md bg-(--brand-primary) px-3 py-1.5 text-xs font-medium text-white disabled:opacity-60"
      >
        {pending ? "Starten..." : "Scrape starten"}
      </button>
      {state.message && (
        <p className="max-w-xs text-xs text-(--status-good)">{state.message}</p>
      )}
      {state.error && (
        <p className="max-w-xs text-xs text-(--status-critical)">{state.error}</p>
      )}
    </form>
  );
}
