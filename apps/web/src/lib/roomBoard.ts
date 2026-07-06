// Room board types mirror the backend response, plus the status color system
// (color encodes operational meaning — the board's signature).

import { apiGet } from "./api";

export type OccupancyStatus = "vacant" | "occupied" | "reserved";
export type CleaningStatus =
  | "clean"
  | "dirty"
  | "cleaning_in_progress"
  | "inspection_required";
export type MinibarStatus =
  | "unchecked"
  | "full"
  | "missing_items"
  | "not_applicable";
export type OperationalStatus = "active" | "maintenance" | "blocked";

export interface RoomBoardItem {
  id: string;
  room_number: string;
  floor: number | null;
  room_type_id: string;
  room_type_name: string | null;
  occupancy_status: OccupancyStatus | null;
  cleaning_status: CleaningStatus;
  minibar_status: MinibarStatus;
  operational_status: OperationalStatus;
  ready_status: boolean;
}

export interface RoomBoardSummary {
  total: number;
  ready: number;
  dirty: number;
  cleaning: number;
  minibar_missing: number;
  maintenance: number;
  vacant: number | null;
  occupied: number | null;
}

export interface RoomBoardResponse {
  hotel_id: string;
  limited: boolean;
  summary: RoomBoardSummary;
  rooms: RoomBoardItem[];
}

export function getRoomBoard(hotelId: string): Promise<RoomBoardResponse> {
  return apiGet<RoomBoardResponse>(`/api/v1/hotels/${hotelId}/room-board`);
}

type Style = { label: string; cls: string };

export const OCCUPANCY_STYLE: Record<OccupancyStatus, Style> = {
  vacant: { label: "Vacant", cls: "bg-slate-100 text-slate-600" },
  occupied: { label: "Occupied", cls: "bg-indigo-100 text-indigo-700" },
  reserved: { label: "Reserved", cls: "bg-violet-100 text-violet-700" },
};
export const CLEANING_STYLE: Record<CleaningStatus, Style> = {
  clean: { label: "Clean", cls: "bg-emerald-100 text-emerald-700" },
  dirty: { label: "Dirty", cls: "bg-amber-100 text-amber-800" },
  cleaning_in_progress: { label: "Cleaning", cls: "bg-sky-100 text-sky-700" },
  inspection_required: { label: "Inspect", cls: "bg-fuchsia-100 text-fuchsia-700" },
};
export const MINIBAR_STYLE: Record<MinibarStatus, Style> = {
  unchecked: { label: "Unchecked", cls: "bg-slate-100 text-slate-500" },
  full: { label: "Full", cls: "bg-emerald-100 text-emerald-700" },
  missing_items: { label: "Missing", cls: "bg-rose-100 text-rose-700" },
  not_applicable: { label: "N/A", cls: "bg-slate-100 text-slate-400" },
};
export const OPERATIONAL_STYLE: Record<OperationalStatus, Style> = {
  active: { label: "Active", cls: "bg-emerald-100 text-emerald-700" },
  maintenance: { label: "Maintenance", cls: "bg-orange-100 text-orange-700" },
  blocked: { label: "Blocked", cls: "bg-red-100 text-red-700" },
};

// The left-edge accent gives an at-a-glance read of the room's most urgent state.
export function cardAccent(r: RoomBoardItem): string {
  if (r.operational_status === "maintenance" || r.operational_status === "blocked")
    return "border-l-red-400";
  if (r.ready_status) return "border-l-emerald-400";
  if (r.cleaning_status === "dirty") return "border-l-amber-400";
  if (r.minibar_status === "missing_items") return "border-l-rose-400";
  if (r.cleaning_status === "cleaning_in_progress") return "border-l-sky-400";
  if (r.occupancy_status === "occupied") return "border-l-indigo-400";
  return "border-l-slate-200";
}

export type FilterKey =
  | "all"
  | "ready"
  | "occupied"
  | "vacant"
  | "dirty"
  | "cleaning"
  | "minibar_missing"
  | "maintenance";

export interface FilterDef {
  key: FilterKey;
  label: string;
  predicate: (r: RoomBoardItem) => boolean;
  summaryKey?: keyof RoomBoardSummary;
}

export const FILTERS: FilterDef[] = [
  { key: "all", label: "All", predicate: () => true, summaryKey: "total" },
  { key: "ready", label: "Ready", predicate: (r) => r.ready_status, summaryKey: "ready" },
  {
    key: "occupied",
    label: "Occupied",
    predicate: (r) => r.occupancy_status === "occupied",
    summaryKey: "occupied",
  },
  {
    key: "vacant",
    label: "Vacant",
    predicate: (r) => r.occupancy_status === "vacant",
    summaryKey: "vacant",
  },
  {
    key: "dirty",
    label: "Dirty",
    predicate: (r) => r.cleaning_status === "dirty",
    summaryKey: "dirty",
  },
  {
    key: "cleaning",
    label: "Cleaning",
    predicate: (r) => r.cleaning_status === "cleaning_in_progress",
    summaryKey: "cleaning",
  },
  {
    key: "minibar_missing",
    label: "Minibar missing",
    predicate: (r) => r.minibar_status === "missing_items",
    summaryKey: "minibar_missing",
  },
  {
    key: "maintenance",
    label: "Maintenance",
    predicate: (r) => r.operational_status === "maintenance",
    summaryKey: "maintenance",
  },
];

export function groupByFloor(rooms: RoomBoardItem[]): [number | null, RoomBoardItem[]][] {
  const map = new Map<number | null, RoomBoardItem[]>();
  for (const r of rooms) {
    const arr = map.get(r.floor) ?? [];
    arr.push(r);
    map.set(r.floor, arr);
  }
  return [...map.entries()].sort((a, b) => {
    if (a[0] === null) return 1;
    if (b[0] === null) return -1;
    return a[0] - b[0];
  });
}
