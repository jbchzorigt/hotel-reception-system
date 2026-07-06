// Auth types, role→realm/home mapping, and role-filtered navigation.
// Backend enforces every one of these permissions server-side; the frontend
// mirrors them only to route users and hide menu items they can't use.

import { apiGet, apiPost, clearToken, setToken } from "./api";

export type Role =
  | "platform_admin"
  | "system_admin"
  | "tenant_super_admin"
  | "admin"
  | "manager"
  | "reception"
  | "cleaner"
  | "police_admin"
  | "police_officer";

export type Realm = "platform" | "hotel" | "police";

export interface CurrentUser {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  realm: Realm;
}

export const ROLE_LABELS: Record<Role, string> = {
  platform_admin: "Platform Admin",
  system_admin: "System Admin",
  tenant_super_admin: "Super Admin",
  admin: "Admin",
  manager: "Manager",
  reception: "Reception",
  cleaner: "Housekeeping",
  police_admin: "Police Admin",
  police_officer: "Police Officer",
};

// Where a role lands after login / when it hits an area it can't access.
export function roleHome(role: Role): string {
  switch (role) {
    case "platform_admin":
    case "system_admin":
      return "/platform/owners";
    case "cleaner":
      return "/cleaner/tasks";
    case "police_admin":
    case "police_officer":
      return "/police/dashboard";
    default:
      return "/hotel/dashboard";
  }
}

// Section access lists (mirror backend realm + role guards).
export const PLATFORM_ROLES: Role[] = ["platform_admin", "system_admin"];
export const HOTEL_ROLES: Role[] = ["tenant_super_admin", "admin", "manager", "reception"];
export const CLEANER_ROLES: Role[] = ["cleaner"];
export const POLICE_ROLES: Role[] = ["police_admin", "police_officer"];

export interface NavItem {
  label: string;
  href: string;
  roles: Role[];
}

export const PLATFORM_NAV: NavItem[] = [
  { label: "Owners", href: "/platform/owners", roles: ["platform_admin", "system_admin"] },
  { label: "Subscriptions", href: "/platform/subscriptions", roles: ["platform_admin"] },
  { label: "Tenants", href: "/platform/tenants", roles: ["platform_admin", "system_admin"] },
];

export const HOTEL_NAV: NavItem[] = [
  { label: "Dashboard", href: "/hotel/dashboard", roles: ["tenant_super_admin", "admin", "manager", "reception"] },
  { label: "Hotels & rooms", href: "/hotel/hotels", roles: ["tenant_super_admin", "manager"] },
  { label: "Room board", href: "/hotel/rooms/board", roles: ["tenant_super_admin", "admin", "manager", "reception"] },
  { label: "Check-in", href: "/hotel/check-in", roles: ["reception"] },
  { label: "Check-out", href: "/hotel/check-out", roles: ["reception", "manager"] },
  { label: "Shifts", href: "/hotel/shifts", roles: ["tenant_super_admin", "admin", "manager", "reception"] },
  { label: "Minibar", href: "/hotel/minibar", roles: ["tenant_super_admin", "manager", "reception"] },
  { label: "Reports", href: "/hotel/reports", roles: ["tenant_super_admin", "admin", "manager"] },
  { label: "Staff", href: "/hotel/staff", roles: ["tenant_super_admin", "admin"] },
];

export const CLEANER_NAV: NavItem[] = [
  { label: "My tasks", href: "/cleaner/tasks", roles: ["cleaner"] },
];

export const POLICE_NAV: NavItem[] = [
  { label: "Dashboard", href: "/police/dashboard", roles: ["police_admin", "police_officer"] },
  { label: "Wanted persons", href: "/police/watchlist", roles: ["police_admin", "police_officer"] },
  { label: "Alerts", href: "/police/alerts", roles: ["police_admin", "police_officer"] },
  { label: "Registrations", href: "/police/registrations", roles: ["police_admin"] },
  { label: "Audit", href: "/police/audit", roles: ["police_admin", "police_officer"] },
];

export function visibleNav(items: NavItem[], role: Role): NavItem[] {
  return items.filter((i) => i.roles.includes(role));
}

// Capability role-sets, mirroring the backend permission map. UI convenience only
// (hide controls the user can't use); the API still enforces every permission.
export const MINIBAR_MANAGE_ROLES: Role[] = ["tenant_super_admin", "manager"];
export const MINIBAR_CONSUME_ROLES: Role[] = ["tenant_super_admin", "manager", "reception"];
export const REPORT_FINANCIAL_ROLES: Role[] = ["tenant_super_admin", "admin"];
export const REPORT_OPERATIONAL_ROLES: Role[] = ["tenant_super_admin", "admin", "manager"];
// Only the Tenant Super Admin can create/deactivate staff (backend-enforced).
export const STAFF_MANAGE_ROLES: Role[] = ["tenant_super_admin"];
export const STAFF_VIEW_ROLES: Role[] = ["tenant_super_admin", "admin"];
// Hotel/room setup: only TSA creates hotels; TSA + manager manage rooms.
export const HOTEL_CREATE_ROLES: Role[] = ["tenant_super_admin"];
export const ROOM_MANAGE_ROLES: Role[] = ["tenant_super_admin", "manager"];

export function roleIn(role: Role | undefined, roles: Role[]): boolean {
  return role !== undefined && roles.includes(role);
}

// ---- API calls ----
export async function login(email: string, password: string): Promise<CurrentUser> {
  const res = await apiPost<{ access_token: string }>("/api/v1/auth/login", { email, password });
  setToken(res.access_token);
  return fetchMe();
}

export function fetchMe(): Promise<CurrentUser> {
  return apiGet<CurrentUser>("/api/v1/auth/me");
}

export async function logout(): Promise<void> {
  try {
    await apiPost("/api/v1/auth/logout");
  } catch {
    /* best effort */
  }
  clearToken();
}
