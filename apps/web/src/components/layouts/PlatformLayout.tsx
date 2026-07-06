"use client";
import { PLATFORM_NAV, type Role } from "@/lib/auth";
import { Shell } from "./Shell";

export function PlatformLayout({ role, children }: { role: Role; children: React.ReactNode }) {
  return (
    <Shell brand="Platform" tag="Owners & subscriptions" accent="text-blue-700"
      activeBg="bg-blue-50 text-blue-700" nav={PLATFORM_NAV} role={role}>
      {children}
    </Shell>
  );
}
