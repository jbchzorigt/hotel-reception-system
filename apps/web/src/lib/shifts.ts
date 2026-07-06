// Reception shifts: open/close, live totals, and finding the caller's open shift
// (needed to attach cash payments — see the billing M3 auto-link).

import { apiGet, apiPost } from "./api";

export type ShiftStatus = "open" | "pending_handover" | "closed" | "approved" | "disputed";

export const SHIFT_STATUS_LABELS: Record<ShiftStatus, string> = {
  open: "Open",
  pending_handover: "Pending handover",
  closed: "Closed",
  approved: "Approved",
  disputed: "Disputed",
};

export const SHIFT_STATUS_STYLE: Record<ShiftStatus, string> = {
  open: "bg-emerald-100 text-emerald-700",
  pending_handover: "bg-amber-100 text-amber-800",
  closed: "bg-slate-100 text-slate-600",
  approved: "bg-indigo-100 text-indigo-700",
  disputed: "bg-rose-100 text-rose-700",
};

export interface ShiftTotals {
  cash_total: string;
  card_total: string;
  qpay_total: string;
  room_charge_total: string;
  minibar_total: string;
}

export interface Shift {
  id: string;
  tenant_id: string;
  hotel_id: string;
  opened_by_user_id: string | null;
  closed_by_user_id: string | null;
  handover_to_user_id: string | null;
  status: ShiftStatus;
  opened_at: string;
  closed_at: string | null;
  expected_cash_total: string;
  actual_cash_total: string | null;
  cash_difference: string | null;
  notes: string | null;
  totals: ShiftTotals;
}

export interface ShiftListResponse {
  items: Shift[];
  total: number;
}

export function listShifts(hotelId: string): Promise<ShiftListResponse> {
  return apiGet<ShiftListResponse>(`/api/v1/hotels/${hotelId}/shifts`);
}

export function openShift(hotelId: string): Promise<Shift> {
  return apiPost<Shift>(`/api/v1/hotels/${hotelId}/shifts/open`);
}

export interface CloseShiftInput {
  actual_cash_total: string;
  notes?: string;
}

export function closeShift(shiftId: string, input: CloseShiftInput): Promise<Shift> {
  return apiPost<Shift>(`/api/v1/shifts/${shiftId}/close`, input);
}

// The caller's own currently-open shift at a hotel, if any.
export function findMyOpenShift(shifts: Shift[], userId: string): Shift | undefined {
  return shifts.find((s) => s.status === "open" && s.opened_by_user_id === userId);
}
