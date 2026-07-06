"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";

import { downloadAuditExcel, listPoliceAudit } from "@/lib/police";
import { Banner, Button, Card, PageHeader, Spinner } from "@/components/ui";

const ACTION_LABELS: Record<string, string> = {
  "police.watchlist.add": "Watchlist entry added",
  "police.watchlist.deactivate": "Watchlist entry deactivated",
  "police.alert.view": "Alert detail viewed",
  "police.alert.resolve": "Alert resolved",
  "police.audit.export": "Audit log exported",
};

function fmtDateTime(iso: string): string {
  return new Date(iso).toLocaleString();
}

export default function PoliceAuditPage() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["police-audit"], queryFn: listPoliceAudit });

  const exportMut = useMutation({
    mutationFn: downloadAuditExcel,
    // The export writes its own audit row — refresh the list to show it.
    onSuccess: () => qc.invalidateQueries({ queryKey: ["police-audit"] }),
  });

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader
        eyebrow="Police"
        title="Audit log"
        description="Every police action — watchlist changes, alert views, resolutions."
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
        <Banner tone="error">Couldn&apos;t load the audit log.</Banner>
      ) : q.isLoading ? (
        <div className="flex items-center gap-2 py-10 text-sm text-slate-400">
          <Spinner /> Loading…
        </div>
      ) : (q.data?.items.length ?? 0) === 0 ? (
        <Card className="py-12 text-center text-sm text-slate-400">No entries yet.</Card>
      ) : (
        <Card className="p-0">
          <ul className="divide-y divide-slate-100">
            {q.data!.items.map((e) => (
              <li key={e.id} className="flex items-center justify-between gap-4 px-5 py-3">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-medium text-slate-800">
                      {ACTION_LABELS[e.action] ?? e.action}
                    </span>
                    {e.registry_number && (
                      <span className="font-mono text-sm text-slate-700">
                        {e.registry_number}
                      </span>
                    )}
                  </div>
                  <div className="truncate text-xs text-slate-400">
                    {e.actor_name && <span>{e.actor_name}</span>}
                    {typeof e.context?.reason === "string" && ` · ${e.context.reason}`}
                    {typeof e.context?.note === "string" && ` · ${e.context.note}`}
                  </div>
                </div>
                <span className="shrink-0 text-xs tabular-nums text-slate-400">
                  {fmtDateTime(e.created_at)}
                </span>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}
