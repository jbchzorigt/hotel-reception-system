// Hotel list + active-hotel selection. Reception-facing screens are scoped to one
// hotel at a time; the selection is remembered in localStorage (HOTEL_KEY).

import { apiGet, apiPost } from "./api";

export interface Hotel {
  id: string;
  tenant_id: string;
  owner_id: string;
  name: string;
}

export interface HotelListResponse {
  items: Hotel[];
  total: number;
}

export function listHotels(): Promise<HotelListResponse> {
  return apiGet<HotelListResponse>("/api/v1/hotels");
}

export interface CreateHotelInput {
  name: string;
  city?: string;
  phone?: string;
  address?: string;
}

export function createHotel(input: CreateHotelInput): Promise<Hotel> {
  return apiPost<Hotel>("/api/v1/hotels", input);
}
