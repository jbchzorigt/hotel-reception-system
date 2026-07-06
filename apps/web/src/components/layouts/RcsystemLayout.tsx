"use client";
import { HOTEL_NAV, type Role } from "@/lib/auth";
import { Shell } from "./Shell";

// RCSYSTEM shell — the hotel dashboard layout for reception/manager/admin/super admin.
export function RcsystemLayout({ role, children }: { role: Role; children: React.ReactNode }) {
  return (
    <Shell brand="RCSYSTEM" tag="Reception system" accent="text-emerald-700"
      activeBg="bg-emerald-50 text-emerald-700" nav={HOTEL_NAV} role={role}>
      {children}
    </Shell>
  );
}
