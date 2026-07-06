// Minibar items and guest consumptions.

import { apiGet, apiPost, apiPut } from "./api";

export type MinibarItemStatus = "active" | "inactive";

export interface MinibarItem {
  id: string;
  hotel_id: string;
  name: string;
  description: string | null;
  price: string;
  status: MinibarItemStatus;
  stock_quantity: number;
  created_at: string;
}

export interface MinibarItemListResponse {
  items: MinibarItem[];
  total: number;
}

export interface Consumption {
  id: string;
  guest_stay_id: string;
  item_id: string;
  quantity: number;
  unit_price: string;
  total_amount: string;
  source: string;
  created_at: string;
}

export interface CreateItemInput {
  name: string;
  description?: string;
  price: string;
  stock_quantity?: number;
}

export function listItems(hotelId: string): Promise<MinibarItemListResponse> {
  return apiGet<MinibarItemListResponse>(`/api/v1/hotels/${hotelId}/minibar/items`);
}

export function createItem(hotelId: string, input: CreateItemInput): Promise<MinibarItem> {
  return apiPost<MinibarItem>(`/api/v1/hotels/${hotelId}/minibar/items`, input);
}

export function addConsumption(
  stayId: string,
  input: { item_id: string; quantity: number },
): Promise<Consumption> {
  return apiPost<Consumption>(`/api/v1/guest-stays/${stayId}/minibar/consumptions`, input);
}

// ---- per-room minibar contents (manager setup) ----
export interface RoomMinibarItem {
  item_id: string;
  name: string;
  price: string;
  quantity: number;
}

export interface RoomMinibarResponse {
  room_id: string;
  items: RoomMinibarItem[];
  total: number;
}

export function getRoomMinibar(roomId: string): Promise<RoomMinibarResponse> {
  return apiGet<RoomMinibarResponse>(`/api/v1/rooms/${roomId}/minibar`);
}

// Set one product's quantity in the room; stock moves storeroom↔room.
export function setRoomMinibarItem(
  roomId: string,
  input: { item_id: string; quantity: number },
): Promise<RoomMinibarResponse> {
  return apiPut<RoomMinibarResponse>(`/api/v1/rooms/${roomId}/minibar`, input);
}

// Minibar inspection by housekeeping: either "full" or a missing-items report.
// Missing items become PENDING reports that reception confirms onto the bill.
export function checkMinibar(
  roomId: string,
  input: { result: "full" | "missing_items"; missing_items?: { item_id: string; quantity: number }[]; notes?: string },
): Promise<unknown> {
  return apiPost(`/api/v1/rooms/${roomId}/minibar/check`, {
    result: input.result,
    missing_items: input.missing_items ?? [],
    notes: input.notes,
  });
}

// ---- missing reports (cleaner reports → reception confirms onto the bill) ----
export type MissingReportStatus = "pending" | "confirmed" | "rejected";

export interface MissingReport {
  id: string;
  room_id: string;
  room_number: string | null;
  guest_stay_id: string | null;
  item_id: string;
  item_name: string | null;
  unit_price: string | null;
  quantity: number;
  status: MissingReportStatus;
  created_at: string;
}

export function listMissingReports(
  hotelId: string,
  status?: MissingReportStatus,
): Promise<{ items: MissingReport[]; total: number }> {
  const q = status ? `?status_filter=${status}` : "";
  return apiGet(`/api/v1/hotels/${hotelId}/minibar/missing-reports${q}`);
}

// Confirm a report: charges the stay's invoice and updates its total.
export function confirmMissingReport(reportId: string): Promise<unknown> {
  return apiPost(`/api/v1/minibar/missing-reports/${reportId}/confirm`);
}
