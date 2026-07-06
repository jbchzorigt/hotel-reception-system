"use client";
import { useQuery } from "@tanstack/react-query";

import { POLICE_NAV, type Role } from "@/lib/auth";
import { getSummary } from "@/lib/police";
import { Shell } from "./Shell";

// Deliberately distinct styling; this layout is never rendered for hotel users
// (the /police route group only admits police roles).
export function PoliceLayout({ role, children }: { role: Role; children: React.ReactNode }) {
  // Open-alert count for the nav badge. Polling also drains the match queue
  // server-side, so new registrations surface as alerts without a page visit.
  // Shares the ["police-summary"] cache with the dashboard; resolving an alert
  // invalidates it, so the badge updates immediately.
  const summary = useQuery({
    queryKey: ["police-summary"],
    queryFn: getSummary,
    refetchInterval: 30_000,
  });

  return (
    <Shell brand="Police Portal" tag="Matching & alerts" accent="text-indigo-700"
      activeBg="bg-indigo-50 text-indigo-700" nav={POLICE_NAV} role={role} restricted
      badges={{ "/police/alerts": summary.data?.alerts_open }}>
      {children}
    </Shell>
  );
}
