import {
  FILTERS,
  type FilterKey,
  type RoomBoardSummary,
} from "@/lib/roomBoard";

export function FilterBar({
  active,
  onChange,
  summary,
  limited,
}: {
  active: FilterKey;
  onChange: (k: FilterKey) => void;
  summary: RoomBoardSummary;
  limited: boolean;
}) {
  return (
    <div className="flex flex-wrap gap-2">
      {FILTERS.map((f) => {
        // On the limited (cleaner) board, occupancy-based filters are unavailable.
        if (limited && (f.key === "occupied" || f.key === "vacant")) return null;
        const count = f.summaryKey ? summary[f.summaryKey] : undefined;
        const isActive = active === f.key;
        return (
          <button
            key={f.key}
            onClick={() => onChange(f.key)}
            className={`rounded-full border px-3 py-1 text-sm transition ${
              isActive
                ? "border-slate-900 bg-slate-900 text-white"
                : "border-slate-200 bg-white text-slate-600 hover:border-slate-300"
            }`}
          >
            {f.label}
            {count !== undefined && count !== null && (
              <span
                className={`ml-1.5 tabular-nums ${
                  isActive ? "text-slate-300" : "text-slate-400"
                }`}
              >
                {count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
