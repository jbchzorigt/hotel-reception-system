const ITEMS: { label: string; cls: string }[] = [
  { label: "Ready", cls: "bg-emerald-400" },
  { label: "Occupied", cls: "bg-indigo-400" },
  { label: "Dirty", cls: "bg-amber-400" },
  { label: "Cleaning", cls: "bg-sky-400" },
  { label: "Minibar missing", cls: "bg-rose-400" },
  { label: "Maintenance", cls: "bg-red-400" },
];

export function Legend() {
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-1">
      {ITEMS.map((i) => (
        <span key={i.label} className="flex items-center gap-1.5 text-xs text-slate-500">
          <span className={`h-2.5 w-2.5 rounded-full ${i.cls}`} />
          {i.label}
        </span>
      ))}
    </div>
  );
}
