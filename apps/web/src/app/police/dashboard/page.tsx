"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";

import { getSummary } from "@/lib/police";
import { Banner, Card, PageHeader, Spinner, Stat } from "@/components/ui";

export default function PoliceDashboardPage() {
  const q = useQuery({
    queryKey: ["police-summary"],
    queryFn: getSummary,
    refetchInterval: 30_000, // listing also drains the match queue
  });

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader
        eyebrow="Police"
        title="Dashboard"
        description="National registry matching — overview."
      />

      {q.isError ? (
        <Banner tone="error">Couldn&apos;t load the summary. Try signing in again.</Banner>
      ) : q.isLoading || !q.data ? (
        <div className="flex items-center gap-2 py-10 text-sm text-slate-400">
          <Spinner /> Loading…
        </div>
      ) : (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            <Stat
              label="Open alerts"
              value={q.data.alerts_open}
              accent={q.data.alerts_open > 0 ? "text-rose-600" : "text-emerald-600"}
            />
            <Stat label="Resolved alerts" value={q.data.alerts_resolved} />
            <Stat label="Active watchlist" value={q.data.watchlist_active} />
            <Stat label="Registrations matched" value={q.data.events_processed} />
            <Stat label="Queue (pending)" value={q.data.events_queued} />
          </div>

          {q.data.alerts_open > 0 && (
            <Card className="border-rose-200 bg-rose-50">
              <div className="flex items-center justify-between">
                <p className="text-sm font-medium text-rose-800">
                  {q.data.alerts_open} open alert{q.data.alerts_open === 1 ? "" : "s"} need
                  attention.
                </p>
                <Link
                  href="/police/alerts"
                  className="rounded-md bg-rose-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-rose-700"
                >
                  View alerts →
                </Link>
              </div>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
