import type { BenefitCellStatus, BenefitMatrixCell } from "@/lib/queries/benefits";

// Four distinct states, deliberately never collapsed into one another -
// "niet vermeld" (we have no signal) must always read differently from
// "niet aangeboden" (an explicit negation was detected). See
// benefits_taxonomy.py's module docstring for the same contract on the
// scraper side.
const STATUS_LABEL: Record<BenefitCellStatus, string> = {
  offered: "Ja",
  not_offered: "Nee",
  not_mentioned: "?",
  insufficient_data: "-",
};

const STATUS_COLOR: Record<BenefitCellStatus, string> = {
  offered: "var(--status-good)",
  not_offered: "var(--status-critical)",
  not_mentioned: "var(--text-muted)",
  insufficient_data: "var(--text-muted)",
};

const STATUS_TITLE: Record<BenefitCellStatus, string> = {
  offered: "Wordt aangeboden volgens minstens één vacaturetekst.",
  not_offered: "Wordt expliciet niet aangeboden volgens minstens één vacaturetekst.",
  not_mentioned: "Geen enkele vacaturetekst noemt dit - niet hetzelfde als 'niet aangeboden'.",
  insufficient_data: "Geen relevante vacatures binnen de huidige filters.",
};

export function BenefitCell({ cell }: { cell: BenefitMatrixCell }) {
  const title =
    cell.status === "insufficient_data"
      ? STATUS_TITLE.insufficient_data
      : `${STATUS_TITLE[cell.status]} (${cell.offeredCount} ja / ${cell.notOfferedCount} nee / ${cell.relevantCount} vacatures totaal)`;

  return (
    <span
      title={title}
      className="font-medium tabular-nums"
      style={{ color: STATUS_COLOR[cell.status] }}
    >
      {STATUS_LABEL[cell.status]}
    </span>
  );
}
