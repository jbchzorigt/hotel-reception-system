// Shared types and constants used by apps/web (and mirrored where useful in apps/api).
// Kept empty of business logic for now. Example placeholders below.

export const ROLES = [
  "TENANT_SUPER_ADMIN",
  "ADMIN",
  "MANAGER",
  "RECEPTION",
  "CLEANER",
] as const;

export type Role = (typeof ROLES)[number];
