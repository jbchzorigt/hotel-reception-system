"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError } from "@/lib/api";
import {
  addWatchlistEntry,
  deactivateWatchlistEntry,
  listWatchlist,
  type WatchlistEntry,
} from "@/lib/police";
import { Banner, Button, Card, Field, Input, PageHeader, Spinner } from "@/components/ui";
import { cn } from "@/lib/utils";

function AddEntryForm() {
  const qc = useQueryClient();
  const [registry, setRegistry] = useState("");
  const [reason, setReason] = useState("");
  const [ok, setOk] = useState<string | null>(null);

  const mut = useMutation({
    mutationFn: () => addWatchlistEntry({ registry_number: registry.trim(), reason: reason.trim() }),
    onSuccess: (entry) => {
      setOk(
        `${entry.registry_number} registered. You'll get an alert when they check in at any hotel.`,
      );
      setRegistry("");
      setReason("");
      qc.invalidateQueries({ queryKey: ["police-watchlist"] });
      qc.invalidateQueries({ queryKey: ["police-alerts"] });
      qc.invalidateQueries({ queryKey: ["police-summary"] });
    },
  });

  const err =
    mut.error instanceof ApiError ? mut.error.message : mut.error ? "Couldn't add the entry." : null;
  const disabled = !registry.trim() || !reason.trim();

  return (
    <Card>
      <h2 className="text-sm font-semibold text-slate-700">Register a wanted person</h2>
      <p className="mb-4 mt-0.5 text-xs text-slate-400">
        No alert is created now — one is raised the moment this person checks in at any hotel. A
        reason is required and the action is audited.
      </p>

      {ok && (
        <div className="mb-4">
          <Banner tone="success">{ok}</Banner>
        </div>
      )}
      {err && (
        <div className="mb-4">
          <Banner tone="error">{err}</Banner>
        </div>
      )}

      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          setOk(null);
          if (!disabled) mut.mutate();
        }}
      >
        <Field label="Registry number" htmlFor="registry" required>
          <Input
            id="registry"
            autoComplete="off"
            placeholder="AA00112233"
            value={registry}
            onChange={(e) => setRegistry(e.target.value)}
          />
        </Field>
        <Field label="Reason" htmlFor="reason" required>
          <textarea
            id="reason"
            rows={2}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-400 focus:ring-2 focus:ring-indigo-100"
          />
        </Field>
        <Button type="submit" loading={mut.isPending} disabled={disabled}>
          Add entry
        </Button>
      </form>
    </Card>
  );
}

function EntryRow({ entry }: { entry: WatchlistEntry }) {
  const qc = useQueryClient();
  const deactivate = useMutation({
    mutationFn: () => deactivateWatchlistEntry(entry.id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["police-watchlist"] }),
  });

  return (
    <li className="flex flex-wrap items-center justify-between gap-3 px-5 py-3">
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <span className="font-mono text-sm font-medium text-slate-800">
            {entry.registry_number}
          </span>
          <span
            className={cn(
              "rounded px-2 py-0.5 text-xs font-medium",
              entry.status === "active"
                ? "bg-indigo-100 text-indigo-700"
                : "bg-slate-100 text-slate-500",
            )}
          >
            {entry.status}
          </span>
          {entry.open_alert_count > 0 && (
            <span className="rounded bg-rose-100 px-2 py-0.5 text-xs font-medium text-rose-700">
              {entry.open_alert_count} open alert{entry.open_alert_count === 1 ? "" : "s"}
            </span>
          )}
        </div>
        <div className="truncate text-xs text-slate-400">{entry.reason}</div>
      </div>
      {entry.status === "active" && (
        <Button variant="ghost" loading={deactivate.isPending} onClick={() => deactivate.mutate()}>
          Deactivate
        </Button>
      )}
    </li>
  );
}

export default function PoliceWatchlistPage() {
  const q = useQuery({ queryKey: ["police-watchlist"], queryFn: listWatchlist });

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader
        eyebrow="Police"
        title="Wanted persons"
        description="Register wanted persons here — when one checks in at any hotel, an alert appears on the Alerts tab."
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <AddEntryForm />
        <Card className="p-0">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
            <h2 className="text-sm font-semibold text-slate-700">
              Entries
              {q.data && (
                <span className="ml-2 text-xs font-normal tabular-nums text-slate-400">
                  {q.data.total}
                </span>
              )}
            </h2>
            {q.isFetching && <Spinner />}
          </div>
          {q.isError ? (
            <div className="p-5">
              <Banner tone="error">Couldn&apos;t load the watchlist.</Banner>
            </div>
          ) : q.isLoading ? (
            <div className="flex items-center gap-2 px-5 py-10 text-sm text-slate-400">
              <Spinner /> Loading…
            </div>
          ) : (q.data?.items.length ?? 0) === 0 ? (
            <div className="px-5 py-10 text-center text-sm text-slate-400">
              No watchlist entries yet.
            </div>
          ) : (
            <ul className="divide-y divide-slate-100">
              {q.data!.items.map((e) => (
                <EntryRow key={e.id} entry={e} />
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  );
}
