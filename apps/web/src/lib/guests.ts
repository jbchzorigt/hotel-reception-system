// Guest registration, check-in, and stays. Hotel-facing data is masked by the
// backend (registry shows only the last few chars; never a raw number or hash).

import { apiGet, apiPost } from "./api";

export type GuestSource = "walk_in" | "booking";
export type StayStatus = "checked_in" | "checked_out" | "cancelled";
export type VerificationStatus = "unverified" | "verified" | "rejected";

export const GUEST_SOURCE_LABELS: Record<GuestSource, string> = {
  walk_in: "Walk-in",
  booking: "Booking",
};

export interface Guest {
  id: string;
  registry_masked: string;
  first_name: string | null;
  last_name: string | null;
  phone: string | null;
}

export interface GuestRegistration {
  id: string;
  hotel_id: string;
  room_id: string;
  guest_id: string;
  registered_by_user_id: string | null;
  source: GuestSource;
  verification_status: VerificationStatus;
  created_at: string;
  guest: Guest;
}

export interface GuestStay {
  id: string;
  hotel_id: string;
  room_id: string;
  guest_id: string;
  registration_id: string | null;
  check_in_at: string;
  check_out_at: string | null;
  status: StayStatus;
  shift_id: string | null;
  created_at: string;
  guest: Guest;
}

export interface GuestStayListResponse {
  items: GuestStay[];
  total: number;
}

export interface RegisterGuestInput {
  registry_number: string;
  room_id: string;
  source: GuestSource;
  phone?: string;
  first_name?: string;
  last_name?: string;
}

export function registerGuest(
  hotelId: string,
  input: RegisterGuestInput,
): Promise<GuestRegistration> {
  return apiPost<GuestRegistration>(`/api/v1/hotels/${hotelId}/guest-registrations`, input);
}

export function checkIn(registrationId: string): Promise<GuestStay> {
  return apiPost<GuestStay>(`/api/v1/guest-registrations/${registrationId}/check-in`);
}

export function listStays(hotelId: string): Promise<GuestStayListResponse> {
  return apiGet<GuestStayListResponse>(`/api/v1/hotels/${hotelId}/guest-stays`);
}

// ---- check-out ----
import type { GuestPaymentMethod, InvoicePaymentStatus } from "./billing";

export interface Invoice {
  id: string;
  guest_stay_id: string;
  nights: number;
  room_charge: string;
  minibar_charge: string;
  other_charge: string;
  discount_amount: string;
  total_amount: string;
  currency: string;
  payment_status: InvoicePaymentStatus;
}

export interface CleaningTask {
  id: string;
  room_id: string;
  stay_id: string | null;
  status: string;
  source: string;
  created_at: string;
}

export interface CheckOutResponse {
  stay: GuestStay;
  invoice: Invoice;
  housekeeping_task: CleaningTask;
}

export interface CheckOutInput {
  payment?: { method: GuestPaymentMethod; amount: string };
}

export function checkOut(stayId: string, input?: CheckOutInput): Promise<CheckOutResponse> {
  return apiPost<CheckOutResponse>(`/api/v1/guest-stays/${stayId}/check-out`, input ?? {});
}

// ---- ХУР citizen lookup (auto-fill names from the state registry) ----
export interface CitizenLookupResponse {
  found: boolean;
  registry_number: string;
  last_name: string | null;
  first_name: string | null;
}

export function lookupCitizen(registryNumber: string): Promise<CitizenLookupResponse> {
  return apiGet<CitizenLookupResponse>(
    `/api/v1/citizens/lookup?registry_number=${encodeURIComponent(registryNumber)}`,
  );
}

// Display helper: "Jane Doe" / falls back to the masked registry.
export function guestName(g: Guest): string {
  const name = [g.first_name, g.last_name].filter(Boolean).join(" ").trim();
  return name || g.registry_masked;
}
