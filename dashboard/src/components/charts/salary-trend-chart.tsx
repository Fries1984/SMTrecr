"use client";

import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { SalaryTrendPoint } from "@/lib/queries/trends";
import { formatCurrency, formatDateShort } from "@/lib/utils/format";

export function SalaryTrendChart({ points }: { points: SalaryTrendPoint[] }) {
  if (points.length < 2) {
    return (
      <p className="text-sm text-(--text-muted)">
        Nog niet genoeg dagen met salarisdata voor deze functiegroep - kom terug nadat de
        scraper op meerdere dagen is gedraaid.
      </p>
    );
  }

  const data = points.map((p) => ({
    date: p.date,
    min: p.avgMin,
    max: p.avgMax,
  }));

  return (
    <ResponsiveContainer width="100%" height={240}>
      <LineChart data={data} margin={{ left: 8, right: 24, top: 8 }}>
        <CartesianGrid vertical={false} stroke="var(--gridline)" />
        <XAxis
          dataKey="date"
          tickFormatter={formatDateShort}
          stroke="var(--baseline)"
          tick={{ fill: "var(--text-muted)", fontSize: 12 }}
        />
        <YAxis
          tickFormatter={(v: number) => `€${Math.round(v / 100) / 10}k`}
          stroke="var(--baseline)"
          tick={{ fill: "var(--text-muted)", fontSize: 12 }}
          width={48}
        />
        <Tooltip
          labelFormatter={(v) => formatDateShort(String(v))}
          contentStyle={{
            background: "var(--surface-1)",
            border: "1px solid var(--border-hairline)",
            borderRadius: 8,
            fontSize: 13,
            color: "var(--text-primary)",
          }}
          formatter={(value) => formatCurrency(Number(value))}
        />
        <Legend wrapperStyle={{ fontSize: 13, color: "var(--text-secondary)" }} />
        <Line
          type="monotone"
          dataKey="min"
          name="Gem. minimum"
          stroke="var(--series-1)"
          strokeWidth={2}
          dot={{ r: 3, fill: "var(--series-1)" }}
          connectNulls
        />
        <Line
          type="monotone"
          dataKey="max"
          name="Gem. maximum"
          stroke="var(--series-2)"
          strokeWidth={2}
          dot={{ r: 3, fill: "var(--series-2)" }}
          connectNulls
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
