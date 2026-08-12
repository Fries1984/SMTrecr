"use client";

import { useRouter, usePathname, useSearchParams } from "next/navigation";
import type { Company, JobFamily } from "@/lib/types/database";

export function TrendFilters({
  companies,
  jobFamilies,
}: {
  companies: Company[];
  jobFamilies: JobFamily[];
}) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  function setParam(key: string, value: string) {
    const params = new URLSearchParams(searchParams.toString());
    if (value) params.set(key, value);
    else params.delete(key);
    router.push(`${pathname}?${params.toString()}`);
  }

  return (
    <div className="flex flex-wrap gap-4">
      <div className="flex flex-col gap-1">
        <label className="text-xs font-medium text-(--text-secondary)">Bedrijf</label>
        <select
          value={searchParams.get("company") ?? ""}
          onChange={(e) => setParam("company", e.target.value)}
          className="rounded-md border border-(--border-hairline) bg-(--background) px-2 py-1.5 text-sm"
        >
          {companies.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
              {c.is_smt ? " (SMT)" : ""}
            </option>
          ))}
        </select>
      </div>
      <div className="flex flex-col gap-1">
        <label className="text-xs font-medium text-(--text-secondary)">
          Functiegroep (salaristrend)
        </label>
        <select
          value={searchParams.get("family") ?? ""}
          onChange={(e) => setParam("family", e.target.value)}
          className="rounded-md border border-(--border-hairline) bg-(--background) px-2 py-1.5 text-sm"
        >
          {jobFamilies.map((f) => (
            <option key={f.id} value={f.id}>
              {f.name}
            </option>
          ))}
        </select>
      </div>
    </div>
  );
}
