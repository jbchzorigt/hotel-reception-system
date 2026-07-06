// Room list (for pickers). Mirrors the backend RoomOut shape.

import { apiGet, apiPost } from "./api";
import type {
  CleaningStatus,
  MinibarStatus,
  OccupancyStatus,
  OperationalStatus,
} from "./roomBoard";

export interface Room {
  id: string;
  hotel_id: string;
  room_type_id: string;
  room_number: string;
  floor: number | null;
  occupancy_status: OccupancyStatus;
  cleaning_status: CleaningStatus;
  minibar_status: MinibarStatus;
  operational_status: OperationalStatus;
}

export interface RoomListResponse {
  items: Room[];
  total: number;
}

export function listRooms(hotelId: string): Promise<RoomListResponse> {
  return apiGet<RoomListResponse>(`/api/v1/hotels/${hotelId}/rooms`);
}

// ---- room types ----
export interface RoomType {
  id: string;
  hotel_id: string;
  name: string;
  description: string | null;
  base_price: string;
  capacity_adults: number;
  capacity_children: number;
  bed_type: string | null;
  status: string;
  created_at: string;
}

export interface RoomTypeListResponse {
  items: RoomType[];
  total: number;
}

export function listRoomTypes(hotelId: string): Promise<RoomTypeListResponse> {
  return apiGet<RoomTypeListResponse>(`/api/v1/hotels/${hotelId}/room-types`);
}

export type BedType = "single" | "double" | "twin" | "queen" | "king" | "suite";

export const BED_TYPE_LABELS: Record<BedType, string> = {
  single: "Single (1 bed)",
  double: "Double",
  twin: "Twin (2 beds)",
  queen: "Queen",
  king: "King",
  suite: "Suite",
};

export function createRoomType(
  hotelId: string,
  input: { name: string; base_price: string; bed_type?: BedType },
): Promise<RoomType> {
  return apiPost<RoomType>(`/api/v1/hotels/${hotelId}/room-types`, input);
}

export function createRoom(
  hotelId: string,
  input: { room_type_id: string; room_number: string; floor?: number | null },
): Promise<Room> {
  return apiPost<Room>(`/api/v1/hotels/${hotelId}/rooms`, input);
}
