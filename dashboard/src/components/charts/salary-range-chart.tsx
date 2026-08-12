"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

interface SalaryDatum {
  family: string;
  avgMinFte: number;
  avgMaxFte: number;
  count: number;
}

export function SalaryRangeChart({ data }: { data: SalaryDatum[] }) {
  if (data.length === 0) {
    return (
      <p className="text-sm text-(--text-muted)">
        Nog geen vacatures met een gepubliceerd salaris.
      </p>
    );
  }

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
          dataKey="family"
          width={160}
          stroke="var(--baseline)"
          tick={{ fill: "var(--text-primary)", fontSize: 13 }}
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
        <Legend
          wrapperStyle={{ fontSize: 13, color: "var(--text-secondary)" }}
        />
        <Bar
          dataKey="avgMinFte"
          name="Gem. minimum (per maand, 40u)"
          fill="var(--series-1)"
          radius={[4, 4, 4, 4]}
          maxBarSize={16}
        />
        <Bar
          dataKey="avgMaxFte"
          name="Gem. maximum (per maand, 40u)"
          fill="var(--series-2)"
          radius={[4, 4, 4, 4]}
          maxBarSize={16}
        />
      </BarChart>
    </ResponsiveContainer>
  );
}
