"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";

import { ApiError } from "@/lib/api";
import { downloadRegistrationsExcel, listRegistrations } from "@/lib/police";
import { Banner, Button, Card, PageHeader, Spinner } from "@/components/ui";

function fmtDateTime(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function PoliceRegistrationsPage() {
  const q = useQuery({ queryKey: ["police-registrations"], queryFn: listRegistrations });
  const exportMut = useMutation({ mutationFn: downloadRegistrationsExcel });

  const forbidden = q.error instanceof ApiError && q.error.status === 403;

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader
        eyebrow="Police"
        title="Registrations"
        description="Every guest registration nationwide. Viewing and exporting are audited."
        actions={
          !forbidden && (
            <Button
              variant="secondary"
              loading={exportMut.isPending}
              onClick={() => exportMut.mutate()}
            >
              <Download size={15} /> Download Excel
            </Button>
          )
        }
      />

      {exportMut.isError && (
        <div className="mb-4">
          <Banner tone="error">Couldn&apos;t download the export. Try again.</Banner>
        </div>
      )}

      {forbidden ? (
        <Banner tone="info">This feed is available to police administrators only.</Banner>
      ) : q.isError ? (
        <Banner tone="error">Couldn&apos;t load registrations.</Banner>
      ) : q.isLoading ? (
        <div className="flex items-center gap-2 py-10 text-sm text-slate-400">
          <Spinner /> Loading…
        </div>
      ) : (q.data?.items.length ?? 0) === 0 ? (
        <Card className="py-12 text-center text-sm text-slate-400">No registrations yet.</Card>
      ) : (
        <Card className="p-0">
          <div className="border-b border-slate-100 px-5 py-3 text-sm font-semibold text-slate-700">
            Registrations{" "}
            <span className="text-xs font-normal tabular-nums text-slate-400">
              {q.data!.total}
            </span>
          </div>
          <ul className="divide-y divide-slate-100">
            {q.data!.items.map((r) => (
              <li key={r.id} className="flex items-center justify-between gap-4 px-5 py-3">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-sm font-medium text-slate-800">
                      {r.registry_number}
                    </span>
                    {r.guest_name && (
                      <span className="truncate text-sm text-slate-600">{r.guest_name}</span>
                    )}
                    {r.matched && (
                      <span className="shrink-0 rounded bg-rose-100 px-1.5 py-0.5 text-xs font-semibold text-rose-700">
                        MATCH
                      </span>
                    )}
                  </div>
                  <div className="truncate text-xs text-slate-400">
                    {r.hotel_name ?? "—"}
                    {r.hotel_city ? ` · ${r.hotel_city}` : ""}
                    {r.room_number ? ` · Room ${r.room_number}` : ""}
                    {r.guest_phone ? ` · ${r.guest_phone}` : ""}
                  </div>
                </div>
                <span className="shrink-0 text-xs tabular-nums text-slate-400">
                  {fmtDateTime(r.registered_at)}
                </span>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}
