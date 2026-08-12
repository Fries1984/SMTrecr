"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { BenchmarkRow } from "@/lib/queries/benchmark";

export function BenchmarkChart({
  rows,
  marketLabel = "Marktgemiddelde",
}: {
  rows: BenchmarkRow[];
  marketLabel?: string;
}) {
  if (rows.length === 0) {
    return (
      <p className="text-sm text-(--text-muted)">
        Nog niet genoeg data (SMT en de vergeleken partij moeten allebei een gepubliceerd
        salaris hebben voor dezelfde functiegroep).
      </p>
    );
  }

  const data = rows.map((r) => ({
    label: r.jobFamilyName,
    smt: r.smtAvg,
    markt: r.marketAvg,
    lowConfidence: r.confidence === "low",
  }));

  return (
    <ResponsiveContainer width="100%" height={Math.max(200, data.length * 48)}>
      <BarChart data={data} layout="vertical" margin={{ left: 8, right: 24 }} barGap={2}>
        <CartesianGrid horizontal={false} stroke="var(--gridline)" />
        <XAxis
          type="number"
          tickFormatter={(v: number) => `€${Math.round(v / 100) / 10}k`}
          stroke="var(--baseline)"
          tick={{ fill: "var(--text-muted)", fontSize: 12 }}
        />
        <YAxis
          type="category"
          dataKey="label"
          width={240}
          stroke="var(--baseline)"
          tick={{ fill: "var(--text-primary)", fontSize: 12 }}
        />
        <Tooltip
          cursor={{ fill: "var(--gridline)", opacity: 0.4 }}
          contentStyle={{
            background: "var(--surface-1)",
            border: "1px solid var(--border-hairline)",
            borderRadius: 8,
            fontSize: 13,
            color: "var(--text-primary)",
          }}
          formatter={(value) =>
            new Intl.NumberFormat("nl-NL", {
              style: "currency",
              currency: "EUR",
              maximumFractionDigits: 0,
            }).format(Number(value))
          }
        />
        <Legend wrapperStyle={{ fontSize: 13, color: "var(--text-secondary)" }} />
        <Bar dataKey="smt" name="SMT" radius={[4, 4, 4, 4]} maxBarSize={16}>
          {data.map((d, i) => (
            <Cell
              key={i}
              fill="var(--series-1)"
              fillOpacity={d.lowConfidence ? 0.35 : 1}
            />
          ))}
        </Bar>
        <Bar dataKey="markt" name={marketLabel} radius={[4, 4, 4, 4]} maxBarSize={16}>
          {data.map((d, i) => (
            <Cell
              key={i}
              fill="var(--series-2)"
              fillOpacity={d.lowConfidence ? 0.35 : 1}
            />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
