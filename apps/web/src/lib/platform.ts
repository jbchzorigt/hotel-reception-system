// Platform owners + their tenant accounts (PLATFORM_ADMIN only).

import { apiGet, apiPost } from "./api";

export type OwnerType = "organization" | "individual";
export type OwnerStatus = "pending" | "active" | "suspended";
export type TenantStatus = "pending" | "active" | "suspended";

export const OWNER_STATUS_STYLE: Record<OwnerStatus, string> = {
  pending: "bg-amber-100 text-amber-800",
  active: "bg-emerald-100 text-emerald-700",
  suspended: "bg-rose-100 text-rose-700",
};

export const TENANT_STATUS_STYLE: Record<TenantStatus, string> = OWNER_STATUS_STYLE;

export interface TenantAccount {
  id: string;
  owner_id: string;
  status: TenantStatus;
  activated_at: string | null;
  suspended_at: string | null;
}

export interface Owner {
  id: string;
  owner_type: OwnerType;
  organization_name: string | null;
  individual_full_name: string | null;
  registration_number: string | null;
  phone: string;
  email: string;
  status: OwnerStatus;
  created_at: string;
  tenant_account: TenantAccount | null;
  contacts: { id: string; contact_type: string; full_name: string; phone: string | null; email: string | null }[];
}

export interface OwnerListResponse {
  items: Owner[];
  total: number;
  limit: number;
  offset: number;
}

export interface CreateOwnerInput {
  owner_type: OwnerType;
  organization_name?: string;
  individual_full_name?: string;
  registration_number?: string;
  phone: string;
  email: string;
}

export function listOwners(limit = 50, offset = 0): Promise<OwnerListResponse> {
  return apiGet<OwnerListResponse>(`/api/v1/platform/owners?limit=${limit}&offset=${offset}`);
}

export function createOwner(input: CreateOwnerInput): Promise<Owner> {
  return apiPost<Owner>("/api/v1/platform/owners", input);
}

export function activateOwner(ownerId: string): Promise<Owner> {
  return apiPost<Owner>(`/api/v1/platform/owners/${ownerId}/activate`);
}

export function suspendOwner(ownerId: string): Promise<Owner> {
  return apiPost<Owner>(`/api/v1/platform/owners/${ownerId}/suspend`);
}

export interface OwnerAdminResponse {
  user: { id: string; email: string; full_name: string; role: string; tenant_id: string | null; is_active: boolean };
  temporary_password: string;
}

// Provision the owner's tenant-admin (TENANT_SUPER_ADMIN) login. Platform admin
// bootstrap; the temp password is returned once.
export function provisionOwnerAdmin(ownerId: string): Promise<OwnerAdminResponse> {
  return apiPost<OwnerAdminResponse>(`/api/v1/platform/owners/${ownerId}/admin-user`);
}

export function ownerName(o: Owner): string {
  return o.organization_name || o.individual_full_name || o.email;
}
