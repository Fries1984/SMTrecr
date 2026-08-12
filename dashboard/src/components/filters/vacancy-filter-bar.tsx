"use client";

import { useRouter, useSearchParams, usePathname } from "next/navigation";
import { useTransition } from "react";
import type { Company, JobFamily } from "@/lib/types/database";

export function VacancyFilterBar({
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
  const [, startTransition] = useTransition();

  function updateParam(key: string, value: string) {
    const params = new URLSearchParams(searchParams.toString());
    if (value) params.set(key, value);
    else params.delete(key);
    startTransition(() => {
      router.push(`${pathname}?${params.toString()}`);
    });
  }

  return (
    <div className="flex flex-wrap items-end gap-3 rounded-xl border border-(--border-hairline) bg-(--surface-1) p-4">
      <FilterSelect
        label="Werkgever"
        value={searchParams.get("company_id") ?? ""}
        onChange={(v) => updateParam("company_id", v)}
        options={[
          { value: "", label: "Alle werkgevers" },
          ...companies.map((c) => ({ value: c.id, label: c.name })),
        ]}
      />
      <FilterSelect
        label="Functiegroep"
        value={searchParams.get("job_family_id") ?? ""}
        onChange={(v) => updateParam("job_family_id", v)}
        options={[
          { value: "", label: "Alle functiegroepen" },
          ...jobFamilies.map((f) => ({ value: f.id, label: f.name })),
        ]}
      />
      <FilterSelect
        label="Provincie"
        value={searchParams.get("province") ?? ""}
        onChange={(v) => updateParam("province", v)}
        options={[
          { value: "", label: "Alle provincies" },
          ...provinces.map((p) => ({ value: p, label: p })),
        ]}
      />
      <FilterSelect
        label="Salaris gepubliceerd"
        value={searchParams.get("salary_published") ?? ""}
        onChange={(v) => updateParam("salary_published", v)}
        options={[
          { value: "", label: "Alles" },
          { value: "true", label: "Alleen met salaris" },
          { value: "false", label: "Alleen zonder salaris" },
        ]}
      />
      <FilterSelect
        label="Status"
        value={searchParams.get("status") ?? "active"}
        onChange={(v) => updateParam("status", v)}
        options={[
          { value: "active", label: "Actief" },
          { value: "closed", label: "Gesloten" },
          { value: "all", label: "Alles" },
        ]}
      />
      <div className="flex flex-col gap-1">
        <label className="text-xs font-medium text-(--text-secondary)">
          Min. salaris (per maand)
        </label>
        <input
          type="number"
          min={0}
          step={100}
          defaultValue={searchParams.get("min_salary") ?? ""}
          onBlur={(e) => updateParam("min_salary", e.target.value)}
          className="w-36 rounded-md border border-(--border-hairline) bg-(--background) px-2 py-1.5 text-sm"
          placeholder="bijv. 3000"
        />
      </div>
      <div className="flex flex-col gap-1">
        <label className="text-xs font-medium text-(--text-secondary)">Zoeken</label>
        <input
          type="text"
          defaultValue={searchParams.get("q") ?? ""}
          onBlur={(e) => updateParam("q", e.target.value)}
          className="w-48 rounded-md border border-(--border-hairline) bg-(--background) px-2 py-1.5 text-sm"
          placeholder="Titel bevat..."
        />
      </div>
      <label
        className="flex items-center gap-2 pb-1.5 text-sm text-(--text-secondary)"
        title="Vacatures die automatisch zijn uitgesloten omdat ze niks met SMT te maken hebben (bijv. IT/marketing/HR bij een concurrent) zijn standaard verborgen."
      >
        <input
          type="checkbox"
          checked={searchParams.get("include_excluded") === "true"}
          onChange={(e) => updateParam("include_excluded", e.target.checked ? "true" : "")}
          className="h-4 w-4 rounded border-(--border-hairline)"
        />
        Toon uitgesloten vacatures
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
