export function StatusPill({
  label,
  value,
  cls,
}: {
  label: string;
  value: string;
  cls: string;
}) {
  return (
    <div className="flex flex-col gap-0.5">
      <span className="text-[10px] uppercase tracking-wide text-slate-400">
        {label}
      </span>
      <span className={`rounded px-1.5 py-0.5 text-xs font-medium ${cls}`}>
        {value}
      </span>
    </div>
  );
}
