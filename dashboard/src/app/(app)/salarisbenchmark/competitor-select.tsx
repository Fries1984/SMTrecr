"use client";

import { useRouter, usePathname, useSearchParams } from "next/navigation";
import type { Company } from "@/lib/types/database";

export function CompetitorSelect({ competitors }: { competitors: Company[] }) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  function handleChange(value: string) {
    const params = new URLSearchParams(searchParams.toString());
    if (value) params.set("competitor", value);
    else params.delete("competitor");
    router.push(`${pathname}?${params.toString()}`);
  }

  return (
    <div className="flex flex-col gap-1">
      <label className="text-xs font-medium text-(--text-secondary)">Vergelijken met</label>
      <select
        value={searchParams.get("competitor") ?? ""}
        onChange={(e) => handleChange(e.target.value)}
        className="rounded-md border border-(--border-hairline) bg-(--background) px-2 py-1.5 text-sm"
      >
        <option value="">Alle concurrenten (marktgemiddelde)</option>
        {competitors.map((c) => (
          <option key={c.id} value={c.id}>
            {c.name}
          </option>
        ))}
      </select>
    </div>
  );
}
