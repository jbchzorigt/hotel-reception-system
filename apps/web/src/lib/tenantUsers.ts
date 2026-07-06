// Tenant staff management (Tenant Super Admin). Creates ADMIN/MANAGER/RECEPTION/
// CLEANER accounts within the caller's tenant; the backend enforces the role rules.

import { apiGet, apiPost } from "./api";
import type { Role } from "./auth";

export type CreatableRole = "admin" | "manager" | "reception" | "cleaner";

export const CREATABLE_ROLE_LABELS: Record<CreatableRole, string> = {
  admin: "Admin",
  manager: "Manager",
  reception: "Reception",
  cleaner: "Housekeeping",
};

export interface HotelAccess {
  hotel_id: string;
  role_in_hotel: Role | null;
}

export interface TenantUser {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  tenant_id: string | null;
  is_active: boolean;
  created_at: string;
  hotel_access: HotelAccess[];
}

export interface TenantUserListResponse {
  items: TenantUser[];
  total: number;
}

export interface TenantUserCreateResponse {
  user: TenantUser;
  temporary_password: string;
}

export interface CreateTenantUserInput {
  email: string;
  full_name: string;
  role: CreatableRole;
  hotel_ids?: string[];
}

export function listTenantUsers(): Promise<TenantUserListResponse> {
  return apiGet<TenantUserListResponse>("/api/v1/tenant/users");
}

export function createTenantUser(input: CreateTenantUserInput): Promise<TenantUserCreateResponse> {
  return apiPost<TenantUserCreateResponse>("/api/v1/tenant/users", input);
}

export function deactivateTenantUser(userId: string): Promise<TenantUser> {
  return apiPost<TenantUser>(`/api/v1/tenant/users/${userId}/deactivate`);
}
