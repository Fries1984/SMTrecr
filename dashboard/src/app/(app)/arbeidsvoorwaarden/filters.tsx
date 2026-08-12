"use client";

import { useRouter, usePathname, useSearchParams } from "next/navigation";
import type { Company, JobFamily } from "@/lib/types/database";

export function ArbeidsvoorwaardenFilters({
  companies,
  jobFamilies,
  provinces,
}: {
  companies: Company[];
  jobFamilies: JobFamily[];
  provinces: string[];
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
    <div className="flex flex-wrap items-end gap-3 rounded-xl border border-(--border-hairline) bg-(--surface-1) p-4">
      <FilterSelect
        label="Functiegroep"
        value={searchParams.get("job_family_id") ?? ""}
        onChange={(v) => setParam("job_family_id", v)}
        options={[
          { value: "", label: "Alle functiegroepen" },
          ...jobFamilies.map((f) => ({ value: f.id, label: f.name })),
        ]}
      />
      <FilterSelect
        label="Werkgever"
        value={searchParams.get("company_id") ?? ""}
        onChange={(v) => setParam("company_id", v)}
        options={[
          { value: "", label: "Alle werkgevers" },
          ...companies.map((c) => ({ value: c.id, label: c.name })),
        ]}
      />
      <FilterSelect
        label="Provincie"
        value={searchParams.get("province") ?? ""}
        onChange={(v) => setParam("province", v)}
        options={[
          { value: "", label: "Alle provincies" },
          ...provinces.map((p) => ({ value: p, label: p })),
        ]}
      />
      <FilterSelect
        label="Periode"
        value={searchParams.get("since_days") ?? ""}
        onChange={(v) => setParam("since_days", v)}
        options={[
          { value: "", label: "Alle periodes" },
          { value: "30", label: "Laatste 30 dagen" },
          { value: "90", label: "Laatste 90 dagen" },
        ]}
      />
      <label className="flex items-center gap-2 pb-1.5 text-sm text-(--text-secondary)">
        <input
          type="checkbox"
          checked={searchParams.get("active_only") !== "false"}
          onChange={(e) => setParam("active_only", e.target.checked ? "" : "false")}
          className="h-4 w-4 rounded border-(--border-hairline)"
        />
        Alleen actieve vacatures
      </label>
      <button
        type="button"
        onClick={() => router.push(pathname)}
        className="rounded-md px-3 py-1.5 text-sm font-medium text-(--text-secondary) hover:text-(--text-primary)"
      >
        Filters wissen
      </button>
    </div>
  );
}

function FilterSelect({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: { value: string; label: string }[];
}) {
  return (
    <div className="flex flex-col gap-1">
      <label className="text-xs font-medium text-(--text-secondary)">{label}</label>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="rounded-md border border-(--border-hairline) bg-(--background) px-2 py-1.5 text-sm"
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  );
}
