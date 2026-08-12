export function StatCard({
  label,
  value,
  sublabel,
  accent,
}: {
  label: string;
  value: string;
  sublabel?: string;
  accent?: string;
}) {
  return (
    <div className="rounded-xl border border-(--border-hairline) bg-(--surface-1) p-5">
      <p className="text-sm font-medium text-(--text-secondary)">{label}</p>
      <p
        className="mt-2 text-3xl font-semibold tabular-nums text-(--text-primary)"
        style={accent ? { color: accent } : undefined}
      >
        {value}
      </p>
      {sublabel && <p className="mt-1 text-xs text-(--text-muted)">{sublabel}</p>}
    </div>
  );
}
