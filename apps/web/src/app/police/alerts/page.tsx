"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { Download } from "lucide-react";

import { ALERT_STATUS_STYLE, downloadMatchesExcel, listAlerts } from "@/lib/police";
import { Banner, Button, Card, PageHeader, Spinner } from "@/components/ui";
import { cn } from "@/lib/utils";

function fmtDateTime(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function PoliceAlertsPage() {
  // Listing alerts also drains the pending match-event queue server-side.
  const q = useQuery({
    queryKey: ["police-alerts"],
    queryFn: listAlerts,
    refetchInterval: 30_000,
  });

  const exportMut = useMutation({ mutationFn: downloadMatchesExcel });

  const items = q.data?.items ?? [];
  const open = items.filter((a) => a.status === "open");
  const resolved = items.filter((a) => a.status === "resolved");

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader
        eyebrow="Police"
        title="Alerts"
        description="Watchlist matches from guest registrations. Refreshes every 30 seconds."
        actions={
          <Button
            variant="secondary"
            loading={exportMut.isPending}
            onClick={() => exportMut.mutate()}
          >
            <Download size={15} /> Download Excel
          </Button>
        }
      />

      {exportMut.isError && (
        <div className="mb-4">
          <Banner tone="error">Couldn&apos;t download the export. Try again.</Banner>
        </div>
      )}

      {q.isError ? (
        <Banner tone="error">Couldn&apos;t load alerts.</Banner>
      ) : q.isLoading ? (
        <div className="flex items-center gap-2 py-10 text-sm text-slate-400">
          <Spinner /> Loading…
        </div>
      ) : items.length === 0 ? (
        <Card className="py-12 text-center text-sm text-slate-400">No alerts.</Card>
      ) : (
        <div className="space-y-6">
          {[
            ["Open", open],
            ["Resolved", resolved],
          ].map(([label, list]) =>
            (list as typeof items).length === 0 ? null : (
              <section key={label as string}>
                <h2 className="mb-2 text-xs font-semibold uppercase tracking-widest text-slate-500">
                  {label as string}{" "}
                  <span className="tabular-nums text-slate-400">
                    {(list as typeof items).length}
                  </span>
                </h2>
                <Card className="p-0">
                  <ul className="divide-y divide-slate-100">
                    {(list as typeof items).map((a) => (
                      <li key={a.id}>
                        <Link
                          href={`/police/alerts/${a.id}`}
                          className="flex items-center justify-between gap-3 px-5 py-3 transition hover:bg-slate-50"
                        >
                          <div className="min-w-0">
                            <div className="flex items-center gap-2">
                              <span className="font-mono text-sm font-medium text-slate-800">
                                {a.registry_number}
                              </span>
                              {a.guest_name && (
                                <span className="truncate text-sm text-slate-600">
                                  {a.guest_name}
                                </span>
                              )}
                              {a.room_number && (
                                <span className="shrink-0 rounded bg-indigo-50 px-1.5 py-0.5 text-xs font-medium text-indigo-700">
                                  Room {a.room_number}
                                </span>
                              )}
                            </div>
                            <div className="truncate text-xs text-slate-400">
                              {a.hotel_name ?? "Unknown hotel"}
                              {a.hotel_city ? ` · ${a.hotel_city}` : ""}
                              {a.guest_phone ? ` · ${a.guest_phone}` : ""} ·{" "}
                              {fmtDateTime(a.matched_at)}
                            </div>
                          </div>
                          <span
                            className={cn(
                              "shrink-0 rounded px-2 py-1 text-xs font-medium",
                              ALERT_STATUS_STYLE[a.status],
                            )}
                          >
                            {a.status}
                          </span>
                        </Link>
                      </li>
                    ))}
                  </ul>
                </Card>
              </section>
            ),
          )}
        </div>
      )}
    </div>
  );
}
