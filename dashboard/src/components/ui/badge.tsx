import type { ClassificationStatus } from "@/lib/types/database";
import type { BenchmarkStatus } from "@/lib/queries/benchmark";
import { BENCHMARK_STATUS_COLOR, BENCHMARK_STATUS_LABEL } from "@/lib/chart-colors";

const STATUS_LABEL: Record<ClassificationStatus, string> = {
  pending: "In behandeling",
  auto: "Automatisch",
  manual: "Handmatig",
  needs_review: "Controle nodig",
  excluded: "Uitgesloten",
  ai_classified: "AI-classificatie",
};

const STATUS_COLOR: Record<ClassificationStatus, string> = {
  pending: "var(--text-muted)",
  auto: "var(--status-good)",
  manual: "var(--series-1)",
  needs_review: "var(--status-warning)",
  excluded: "var(--status-critical)",
  ai_classified: "var(--series-2)",
};

export function ClassificationStatusBadge({
  status,
  excludedReason,
  aiReason,
}: {
  status: ClassificationStatus;
  excludedReason?: string | null;
  aiReason?: string | null;
}) {
  const title =
    status === "excluded" && excludedReason
      ? excludedReason.startsWith("ai:")
        ? `Uitgesloten door Gemini: ${excludedReason.slice(3).trim()}`
        : `Automatisch uitgesloten op trefwoord "${excludedReason}" - waarschijnlijk geen functie die met SMT te vergelijken is.`
      : status === "ai_classified" && aiReason
        ? `Functiegroep bepaald door Gemini (regels kwamen er niet uit): ${aiReason}`
        : undefined;
  return (
    <span
      title={title}
      className="inline-flex items-center gap-1.5 rounded-full border border-(--border-hairline) px-2.5 py-0.5 text-xs font-medium text-(--text-primary)"
    >
      <span
        className="h-2 w-2 rounded-full"
        style={{ backgroundColor: STATUS_COLOR[status] }}
        aria-hidden
      />
      {STATUS_LABEL[status]}
    </span>
  );
}

export function BenchmarkStatusBadge({ status }: { status: BenchmarkStatus }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-(--border-hairline) px-2.5 py-0.5 text-xs font-medium text-(--text-primary)">
      <span
        className="h-2 w-2 rounded-full"
        style={{ backgroundColor: BENCHMARK_STATUS_COLOR[status] }}
        aria-hidden
      />
      {BENCHMARK_STATUS_LABEL[status]}
    </span>
  );
}
