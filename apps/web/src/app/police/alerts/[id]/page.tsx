"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { ArrowLeft } from "lucide-react";

import { ApiError } from "@/lib/api";
import { ALERT_STATUS_STYLE, getAlert, resolveAlert } from "@/lib/police";
import { Banner, Button, Card, Spinner } from "@/components/ui";
import { cn } from "@/lib/utils";

function fmtDateTime(iso: string | null): string {
  return iso ? new Date(iso).toLocaleString() : "—";
}

function Row({ label, value }: { label: string; value: string | null }) {
  return (
    <div className="flex items-start justify-between gap-4 py-1.5 text-sm">
      <span className="shrink-0 text-slate-500">{label}</span>
      <span className="text-right font-medium text-slate-800">{value ?? "—"}</span>
    </div>
  );
}

export default function PoliceAlertDetailPage() {
  const params = useParams<{ id: string }>();
  const alertId = params.id;
  const qc = useQueryClient();
  const [note, setNote] = useState("");

  // This view decrypts identity server-side and is audited per view.
  const q = useQuery({
    queryKey: ["police-alert", alertId],
    queryFn: () => getAlert(alertId),
    enabled: !!alertId,
  });

  const resolveMut = useMutation({
    mutationFn: () => resolveAlert(alertId, note.trim()),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["police-alert", alertId] });
      qc.invalidateQueries({ queryKey: ["police-alerts"] });
      qc.invalidateQueries({ queryKey: ["police-summary"] });
    },
  });

  const a = q.data;
  const resolveErr =
    resolveMut.error instanceof ApiError
      ? resolveMut.error.message
      : resolveMut.error
        ? "Couldn't resolve the alert."
        : null;

  return (
    <div className="mx-auto max-w-lg">
      <Link
        href="/police/alerts"
        className="mb-4 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-700"
      >
        <ArrowLeft size={15} /> All alerts
      </Link>

      {q.isError ? (
        <Banner tone="error">Couldn&apos;t load this alert.</Banner>
      ) : q.isLoading || !a ? (
        <div className="flex items-center gap-2 py-10 text-sm text-slate-400">
          <Spinner /> Loading…
        </div>
      ) : (
        <Card>
          <div className="flex items-center justify-between">
            <h1 className="font-mono text-xl font-semibold text-slate-900">{a.registry_number}</h1>
            <span
              className={cn("rounded px-2 py-1 text-xs font-medium", ALERT_STATUS_STYLE[a.status])}
            >
              {a.status}
            </span>
          </div>
          <p className="mt-1 text-sm text-slate-500">{a.reason}</p>
          <p className="mt-1 text-[11px] text-slate-400">
            Viewing this detail is recorded in the police audit log.
          </p>

          <div className="mt-4 border-t border-slate-100 pt-3">
            <h2 className="mb-1 text-xs font-semibold uppercase tracking-widest text-slate-500">
              Guest
            </h2>
            <Row label="Name" value={a.guest_name} />
            <Row label="Phone" value={a.guest_phone} />
            <Row label="Stay status" value={a.stay_status} />
            <Row label="Checked in" value={fmtDateTime(a.check_in_at)} />
            <Row label="Checked out" value={fmtDateTime(a.check_out_at)} />
          </div>

          <div className="mt-4 border-t border-slate-100 pt-3">
            <h2 className="mb-1 text-xs font-semibold uppercase tracking-widest text-slate-500">
              Location
            </h2>
            <Row label="Hotel" value={a.hotel_name} />
            <Row label="Room" value={a.room_number ? `Room ${a.room_number}` : null} />
            <Row label="City" value={a.hotel_city} />
            <Row label="Address" value={a.hotel_address} />
            <Row label="Hotel phone" value={a.hotel_phone} />
            <Row label="Matched at" value={fmtDateTime(a.matched_at)} />
          </div>

          {a.status === "resolved" ? (
            <div className="mt-5 space-y-2 border-t border-slate-100 pt-4">
              <Banner tone="success">Resolved {fmtDateTime(a.resolved_at)}.</Banner>
              {a.resolution_note && (
                <p className="text-sm text-slate-600">Note: {a.resolution_note}</p>
              )}
            </div>
          ) : (
            <form
              className="mt-5 space-y-3 border-t border-slate-100 pt-4"
              onSubmit={(e) => {
                e.preventDefault();
                if (note.trim()) resolveMut.mutate();
              }}
            >
              <h2 className="text-sm font-semibold text-slate-700">Resolve alert</h2>
              <textarea
                rows={2}
                value={note}
                onChange={(e) => setNote(e.target.value)}
                placeholder="Action taken / outcome (required)"
                className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-400 focus:ring-2 focus:ring-indigo-100"
              />
              {resolveErr && <Banner tone="error">{resolveErr}</Banner>}
              <Button type="submit" loading={resolveMut.isPending} disabled={!note.trim()}>
                Resolve
              </Button>
            </form>
          )}
        </Card>
      )}
    </div>
  );
}
