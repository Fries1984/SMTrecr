"use client";

import { useTransition } from "react";
import { toggleCompanyActive } from "./actions";

export function ActiveToggle({
  companyId,
  isActive,
}: {
  companyId: string;
  isActive: boolean;
}) {
  const [pending, startTransition] = useTransition();

  return (
    <button
      type="button"
      disabled={pending}
      onClick={() => startTransition(() => toggleCompanyActive(companyId, !isActive))}
      className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
        isActive
          ? "bg-(--status-good)/15 text-(--status-good)"
          : "bg-(--text-muted)/15 text-(--text-muted)"
      }`}
    >
      {isActive ? "Actief" : "Inactief"}
    </button>
  );
}
