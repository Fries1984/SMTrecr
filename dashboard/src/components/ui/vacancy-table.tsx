import type { JobFamily, VacancyWithRelations } from "@/lib/types/database";
import { ClassificationStatusBadge } from "@/components/ui/badge";
import { formatSalaryValue, formatDate } from "@/lib/utils/format";
import { JobFamilySelect } from "@/components/ui/job-family-select";
import { ExcludeButton } from "@/app/(app)/controle/exclude-button";

export function VacancyTable({
  vacancies,
  jobFamilies,
}: {
  vacancies: VacancyWithRelations[];
  jobFamilies: JobFamily[];
}) {
  if (vacancies.length === 0) {
    return (
      <p className="rounded-xl border border-(--border-hairline) bg-(--surface-1) p-6 text-sm text-(--text-muted)">
        Geen vacatures gevonden voor deze filters.
      </p>
    );
  }

  return (
    <div className="overflow-x-auto rounded-xl border border-(--border-hairline) bg-(--surface-1)">
      <table className="w-full min-w-[1000px] text-left text-sm">
        <thead>
          <tr className="border-b border-(--border-hairline) text-xs font-medium text-(--text-muted)">
            <th className="px-4 py-3">Titel</th>
            <th className="px-4 py-3">Werkgever</th>
            <th className="px-4 py-3">Functiegroep</th>
            <th className="px-4 py-3">Locatie</th>
            <th className="px-4 py-3">Min. salaris</th>
            <th className="px-4 py-3">Max. salaris</th>
            <th className="px-4 py-3">Status</th>
            <th className="px-4 py-3">Laatst gezien</th>
            <th className="px-4 py-3">Acties</th>
          </tr>
        </thead>
        <tbody>
          {vacancies.map((v) => (
            <tr
              key={v.id}
              className="border-b border-(--border-hairline) last:border-0 hover:bg-(--background)"
            >
              <td className="px-4 py-3">
                <a
                  href={v.vacancy_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="font-medium text-(--text-primary) hover:underline"
                >
                  {v.original_title}
                </a>
                {!v.is_active && (
                  <span className="ml-2 text-xs text-(--text-muted)">(gesloten)</span>
                )}
              </td>
              <td className="px-4 py-3 text-(--text-secondary)">
                {v.companies?.name ?? "-"}
              </td>
              <td className="px-4 py-3 text-(--text-secondary)">
                {v.job_families?.name ?? (
                  <span className="text-(--status-warning)">Niet toegewezen</span>
                )}
              </td>
              <td className="px-4 py-3 text-(--text-secondary)">
                {v.location ?? "Nederland"}
                {v.province ? ` (${v.province})` : ""}
              </td>
              <td className="px-4 py-3 tabular-nums text-(--text-secondary)">
                {formatSalaryValue(v.salary_min, v.salary_period)}
                {v.salary_period_assumed && <AssumedMark />}
              </td>
              <td className="px-4 py-3 tabular-nums text-(--text-secondary)">
                {formatSalaryValue(v.salary_max, v.salary_period)}
                {v.salary_period_assumed && <AssumedMark />}
              </td>
              <td className="px-4 py-3">
                <ClassificationStatusBadge
                  status={v.classification_status}
                  excludedReason={v.excluded_reason}
                  aiReason={v.ai_reason}
                />
              </td>
              <td className="px-4 py-3 tabular-nums text-(--text-muted)">
                {formatDate(v.last_seen_at)}
              </td>
              <td className="px-4 py-3">
                <div className="flex flex-col gap-2">
                  <JobFamilySelect
                    vacancyId={v.id}
                    jobFamilies={jobFamilies}
                    currentJobFamilyId={v.job_family_id}
                  />
                  {v.classification_status === "excluded" ? (
                    <span className="text-xs text-(--text-muted)">Niet relevant</span>
                  ) : (
                    <ExcludeButton vacancyId={v.id} originalTitle={v.original_title} />
                  )}
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function AssumedMark() {
  return (
    <span
      title="Periode niet expliciet vermeld door de werkgever - automatisch bepaald (uit de context, of aangenomen als 'per maand')."
      className="ml-1 cursor-help text-xs text-(--status-warning)"
    >
      *
    </span>
  );
}
