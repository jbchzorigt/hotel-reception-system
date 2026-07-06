import {
  CLEANING_STYLE,
  MINIBAR_STYLE,
  OCCUPANCY_STYLE,
  OPERATIONAL_STYLE,
  cardAccent,
  type RoomBoardItem,
} from "@/lib/roomBoard";
import { StatusPill } from "./StatusPill";

export function RoomCard({ room }: { room: RoomBoardItem }) {
  const occ = room.occupancy_status
    ? OCCUPANCY_STYLE[room.occupancy_status]
    : null;

  return (
    <div
      className={`relative rounded-lg border border-l-4 border-slate-200 bg-white p-3 shadow-sm transition hover:shadow-md ${cardAccent(
        room,
      )}`}
    >
      {room.ready_status && (
        <span className="absolute right-2 top-2 rounded-full bg-emerald-500 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-white">
          Ready
        </span>
      )}
      <div className="mb-2">
        <div className="font-mono text-2xl font-semibold tabular-nums text-slate-900">
          {room.room_number}
        </div>
        <div className="truncate text-xs text-slate-500">
          {room.room_type_name ?? "—"}
        </div>
      </div>
      <div className="grid grid-cols-2 gap-2">
        {occ && (
          <StatusPill label="Occupancy" value={occ.label} cls={occ.cls} />
        )}
        <StatusPill
          label="Cleaning"
          value={CLEANING_STYLE[room.cleaning_status].label}
          cls={CLEANING_STYLE[room.cleaning_status].cls}
        />
        <StatusPill
          label="Minibar"
          value={MINIBAR_STYLE[room.minibar_status].label}
          cls={MINIBAR_STYLE[room.minibar_status].cls}
        />
        <StatusPill
          label="Operational"
          value={OPERATIONAL_STYLE[room.operational_status].label}
          cls={OPERATIONAL_STYLE[room.operational_status].cls}
        />
      </div>
    </div>
  );
}
