export function formatCurrency(value: number | null | undefined): string {
  if (value === null || value === undefined) return "-";
  return new Intl.NumberFormat("nl-NL", {
    style: "currency",
    currency: "EUR",
    maximumFractionDigits: 0,
  }).format(value);
}

export function formatSalaryValue(
  value: number | null,
  period: string | null
): string {
  if (value === null) return "-";
  const periodLabel = SALARY_PERIOD_LABEL[period ?? ""] ?? "";
  return `${formatCurrency(value)}${periodLabel ? " " + periodLabel : ""}`;
}

export const SALARY_PERIOD_LABEL: Record<string, string> = {
  hour: "per uur",
  four_weeks: "per 4 weken",
  month: "per maand",
  year: "per jaar",
};

export function formatDate(value: string | null | undefined): string {
  if (!value) return "-";
  return new Intl.DateTimeFormat("nl-NL", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).format(new Date(value));
}

export function formatDateShort(value: string | null | undefined): string {
  if (!value) return "-";
  return new Intl.DateTimeFormat("nl-NL", {
    day: "2-digit",
    month: "short",
  }).format(new Date(value));
}

export function formatPercentage(value: number): string {
  return new Intl.NumberFormat("nl-NL", {
    style: "percent",
    maximumFractionDigits: 0,
  }).format(value);
}

export function formatSignedPercentage(value: number, fractionDigits = 1): string {
  return new Intl.NumberFormat("nl-NL", {
    style: "percent",
    minimumFractionDigits: fractionDigits,
    maximumFractionDigits: fractionDigits,
    signDisplay: "exceptZero",
  }).format(value);
}

export function formatSignedCurrency(value: number): string {
  const formatted = formatCurrency(Math.abs(value));
  if (value > 0) return `+${formatted}`;
  if (value < 0) return `-${formatted}`;
  return formatted;
}

export function daysAgo(days: number): string {
  const date = new Date();
  date.setDate(date.getDate() - days);
  return date.toISOString();
}
