"use client";

import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { VacancyCountPoint } from "@/lib/queries/trends";
import { formatDateShort } from "@/lib/utils/format";

export function VacancyCountChart({ points }: { points: VacancyCountPoint[] }) {
  if (points.length < 2) {
    return (
      <p className="text-sm text-(--text-muted)">
        Nog niet genoeg dagen met data - kom terug nadat de scraper op meerdere dagen is
        gedraaid om een trend te zien.
      </p>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={240}>
      <LineChart data={points} margin={{ left: 8, right: 24, top: 8 }}>
        <CartesianGrid vertical={false} stroke="var(--gridline)" />
        <XAxis
          dataKey="date"
          tickFormatter={formatDateShort}
          stroke="var(--baseline)"
          tick={{ fill: "var(--text-muted)", fontSize: 12 }}
        />
        <YAxis
          allowDecimals={false}
          stroke="var(--baseline)"
          tick={{ fill: "var(--text-muted)", fontSize: 12 }}
          width={32}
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
          formatter={(value) => [`${value} vacatures`, "Actief"]}
        />
        <Line
          type="monotone"
          dataKey="count"
          name="Actieve vacatures"
          stroke="var(--series-1)"
          strokeWidth={2}
          dot={{ r: 3, fill: "var(--series-1)" }}
          activeDot={{ r: 5 }}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
