"use client";
import { POLICE_NAV, type Role } from "@/lib/auth";
import { Shell } from "./Shell";

// Deliberately distinct styling; this layout is never rendered for hotel users
// (the /police route group only admits police roles).
export function PoliceLayout({ role, children }: { role: Role; children: React.ReactNode }) {
  return (
    <Shell brand="Police Portal" tag="Matching & alerts" accent="text-indigo-700"
      activeBg="bg-indigo-50 text-indigo-700" nav={POLICE_NAV} role={role} restricted>
      {children}
    </Shell>
  );
}
