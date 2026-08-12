import type { BenchmarkStatus } from "@/lib/queries/benchmark";

// Fixed categorical order (CSS custom properties defined in globals.css,
// theme-aware). Never cycle past slot 8 - fold overflow into "Overig".
export const SERIES_VARS = [
  "var(--series-1)",
  "var(--series-2)",
  "var(--series-3)",
  "var(--series-4)",
  "var(--series-5)",
  "var(--series-6)",
  "var(--series-7)",
  "var(--series-8)",
] as const;

export const MAX_SERIES_SLOTS = SERIES_VARS.length;

// Status colors are reserved for state (never reused as a chart series
// color) - fixed traffic-light meaning wherever a benchmark result appears.
export const BENCHMARK_STATUS_COLOR: Record<BenchmarkStatus, string> = {
  above: "var(--status-good)",
  inline: "var(--status-warning)",
  below: "var(--status-critical)",
};

export const BENCHMARK_STATUS_LABEL: Record<BenchmarkStatus, string> = {
  above: "Bovengemiddeld",
  inline: "Rond marktgemiddelde",
  below: "Onder marktgemiddelde",
};
