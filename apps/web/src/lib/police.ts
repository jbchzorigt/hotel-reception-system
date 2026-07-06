// Police realm: watchlist, match alerts, audit. Isolated from all hotel screens;
// every endpoint here requires a police-realm token (hotel/platform get 403).

import { API_BASE, ApiError, apiGet, apiPost, getToken } from "./api";

export type WatchlistStatus = "active" | "inactive";
export type AlertStatus = "open" | "resolved";

export const ALERT_STATUS_STYLE: Record<AlertStatus, string> = {
  open: "bg-rose-100 text-rose-700",
  resolved: "bg-emerald-100 text-emerald-700",
};

export interface WatchlistEntry {
  id: string;
  registry_number: string; // full — police screens show it plainly
  registry_masked: string;
  reason: string;
  status: WatchlistStatus;
  created_at: string;
  deactivated_at: string | null;
  open_alert_count: number;
}

export interface Alert {
  id: string;
  watchlist_entry_id: string;
  registry_number: string; // full
  registry_masked: string;
  guest_name: string | null;
  guest_phone: string | null; // full
  hotel_name: string | null;
  hotel_city: string | null;
  room_number: string | null; // which room the guest went into
  status: AlertStatus;
  matched_at: string;
  resolved_at: string | null;
}

export interface AlertDetail extends Alert {
  reason: string;
  hotel_address: string | null;
  hotel_phone: string | null;
  stay_status: string | null;
  check_in_at: string | null;
  check_out_at: string | null;
  resolution_note: string | null;
}

export interface PoliceSummary {
  watchlist_active: number;
  alerts_open: number;
  alerts_resolved: number;
  events_queued: number;
  events_processed: number;
}

export interface PoliceAuditEntry {
  id: string;
  action: string;
  actor_user_id: string | null;
  actor_name: string | null;
  registry_number: string | null; // full — resolved server-side
  entity_type: string | null;
  entity_id: string | null;
  context: Record<string, unknown> | null;
  created_at: string;
}

export function getSummary(): Promise<PoliceSummary> {
  return apiGet<PoliceSummary>("/api/v1/police/summary");
}

export function listWatchlist(): Promise<{ items: WatchlistEntry[]; total: number }> {
  return apiGet("/api/v1/police/watchlist");
}

export function addWatchlistEntry(input: {
  registry_number: string;
  reason: string;
}): Promise<WatchlistEntry> {
  return apiPost<WatchlistEntry>("/api/v1/police/watchlist", input);
}

export function deactivateWatchlistEntry(entryId: string): Promise<WatchlistEntry> {
  return apiPost<WatchlistEntry>(`/api/v1/police/watchlist/${entryId}/deactivate`);
}

export function listAlerts(): Promise<{ items: Alert[]; total: number }> {
  return apiGet("/api/v1/police/alerts");
}

export function getAlert(alertId: string): Promise<AlertDetail> {
  return apiGet<AlertDetail>(`/api/v1/police/alerts/${alertId}`);
}

export function resolveAlert(alertId: string, note: string): Promise<Alert> {
  return apiPost<Alert>(`/api/v1/police/alerts/${alertId}/resolve`, { note });
}

export function listPoliceAudit(): Promise<{ items: PoliceAuditEntry[]; total: number }> {
  return apiGet("/api/v1/police/audit");
}

// Download an .xlsx export. Uses fetch (a plain link can't carry the bearer
// token) and triggers a browser download from the blob.
async function downloadXlsx(path: string, fallbackName: string): Promise<void> {
  const token = getToken();
  const res = await fetch(`${API_BASE}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) throw new ApiError(res.status, res.statusText);
  const blob = await res.blob();
  const disposition = res.headers.get("content-disposition") ?? "";
  const filename = /filename="([^"]+)"/.exec(disposition)?.[1] ?? fallbackName;
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function downloadAuditExcel(): Promise<void> {
  return downloadXlsx("/api/v1/police/audit/export", "police-audit.xlsx");
}

export function downloadMatchesExcel(): Promise<void> {
  return downloadXlsx("/api/v1/police/matches/export", "police-matches.xlsx");
}

export function downloadRegistrationsExcel(): Promise<void> {
  return downloadXlsx("/api/v1/police/registrations/export", "police-registrations.xlsx");
}

// ---- registrations (nationwide feed, police ADMIN only) ----
export interface Registration {
  id: string;
  registry_number: string;
  guest_name: string | null;
  guest_phone: string | null;
  hotel_name: string | null;
  hotel_city: string | null;
  room_number: string | null;
  registered_at: string;
  matched: boolean;
}

export function listRegistrations(): Promise<{ items: Registration[]; total: number }> {
  return apiGet("/api/v1/police/registrations");
}
