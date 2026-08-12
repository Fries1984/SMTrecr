"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { SERIES_VARS, MAX_SERIES_SLOTS } from "@/lib/chart-colors";

interface CompetitorDatum {
  name: string;
  count: number;
  isSmt: boolean;
}

export function CompetitorBarChart({ data }: { data: CompetitorDatum[] }) {
  const shaped = data.slice(0, MAX_SERIES_SLOTS).map((d, i) => ({
    ...d,
    fill: SERIES_VARS[i % MAX_SERIES_SLOTS],
  }));

  if (shaped.length === 0) {
    return (
      <p className="text-sm text-(--text-muted)">Nog geen actieve vacatures.</p>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={Math.max(160, shaped.length * 44)}>
      <BarChart data={shaped} layout="vertical" margin={{ left: 8, right: 24 }}>
        <CartesianGrid
          horizontal={false}
          stroke="var(--gridline)"
          strokeDasharray="0"
        />
        <XAxis
          type="number"
          allowDecimals={false}
          stroke="var(--baseline)"
          tick={{ fill: "var(--text-muted)", fontSize: 12 }}
        />
        <YAxis
          type="category"
          dataKey="name"
          width={140}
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
          formatter={(value) => [`${value} vacatures`, ""]}
        />
        <Bar dataKey="count" radius={[0, 4, 4, 0]} maxBarSize={22}>
          {shaped.map((entry) => (
            <Cell key={entry.name} fill={entry.fill} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
