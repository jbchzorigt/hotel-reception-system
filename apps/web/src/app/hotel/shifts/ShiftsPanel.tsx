"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import {
  SHIFT_STATUS_LABELS,
  SHIFT_STATUS_STYLE,
  closeShift,
  findMyOpenShift,
  listShifts,
  openShift,
  type Shift,
} from "@/lib/shifts";
import { formatMoney } from "@/lib/money";
import { Banner, Button, Card, Field, Input, Spinner } from "@/components/ui";
import { cn } from "@/lib/utils";

function fmtDateTime(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function StatusBadge({ status }: { status: Shift["status"] }) {
  return (
    <span className={cn("rounded px-2 py-1 text-xs font-medium", SHIFT_STATUS_STYLE[status])}>
      {SHIFT_STATUS_LABELS[status]}
    </span>
  );
}

function TotalsGrid({ shift }: { shift: Shift }) {
  const t = shift.totals;
  const cells: [string, string][] = [
    ["Cash", t.cash_total],
    ["Card", t.card_total],
    ["QPay", t.qpay_total],
    ["Room charges", t.room_charge_total],
    ["Minibar", t.minibar_total],
  ];
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
      {cells.map(([label, val]) => (
        <div key={label} className="rounded-md border border-slate-100 bg-slate-50 px-3 py-2">
          <div className="text-[11px] uppercase tracking-wide text-slate-400">{label}</div>
          <div className="mt-0.5 text-sm font-semibold tabular-nums text-slate-800">
            {formatMoney(val)}
          </div>
        </div>
      ))}
    </div>
  );
}

function CloseShiftForm({ shift, hotelId }: { shift: Shift; hotelId: string }) {
  const qc = useQueryClient();
  const [actual, setActual] = useState("");
  const [notes, setNotes] = useState("");

  const expected = Number(shift.totals.cash_total);
  const actualNum = actual === "" ? null : Number(actual);
  const difference = actualNum === null ? null : actualNum - expected;
  const noteRequired = difference !== null && difference !== 0;

  const mut = useMutation({
    mutationFn: () => closeShift(shift.id, { actual_cash_total: actual, notes: notes || undefined }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["shifts", hotelId] }),
  });

  const err =
    mut.error instanceof ApiError ? mut.error.message : mut.error ? "Couldn't close the shift." : null;

  return (
    <form
      className="mt-5 space-y-4 border-t border-slate-100 pt-4"
      onSubmit={(e) => {
        e.preventDefault();
        if (actual !== "" && !(noteRequired && !notes.trim())) mut.mutate();
      }}
    >
      <h3 className="text-sm font-semibold text-slate-700">Close shift</h3>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Field label="Expected cash" htmlFor="expected">
          <Input id="expected" value={formatMoney(expected)} disabled />
        </Field>
        <Field
          label="Counted cash"
          htmlFor="actual"
          required
          error={
            difference !== null && difference !== 0
              ? `${difference > 0 ? "Over" : "Short"} by ${formatMoney(Math.abs(difference))}`
              : undefined
          }
        >
          <Input
            id="actual"
            inputMode="decimal"
            value={actual}
            onChange={(e) => setActual(e.target.value)}
            placeholder="0"
          />
        </Field>
      </div>

      <Field
        label="Note"
        htmlFor="notes"
        required={noteRequired}
        hint={noteRequired ? "A note is required when cash doesn't reconcile." : "Optional"}
      >
        <textarea
          id="notes"
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          rows={2}
          className="w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 outline-none focus:border-indigo-400 focus:ring-2 focus:ring-indigo-100"
        />
      </Field>

      {err && <Banner tone="error">{err}</Banner>}

      <Button
        type="submit"
        variant="danger"
        loading={mut.isPending}
        disabled={actual === "" || (noteRequired && !notes.trim())}
      >
        Close shift
      </Button>
    </form>
  );
}

export function ShiftsPanel({ hotelId }: { hotelId: string }) {
  const qc = useQueryClient();
  const { user } = useAuth();

  const shiftsQ = useQuery({
    queryKey: ["shifts", hotelId],
    queryFn: () => listShifts(hotelId),
    enabled: !!hotelId,
  });

  const openMut = useMutation({
    mutationFn: () => openShift(hotelId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["shifts", hotelId] }),
  });

  const shifts = shiftsQ.data?.items ?? [];
  const mine = user ? findMyOpenShift(shifts, user.id) : undefined;
  const recent = [...shifts]
    .sort((a, b) => b.opened_at.localeCompare(a.opened_at))
    .slice(0, 8);

  const openErr =
    openMut.error instanceof ApiError
      ? openMut.error.message
      : openMut.error
        ? "Couldn't open a shift."
        : null;

  return (
    <div className="space-y-6">
      {/* Current shift */}
      <Card>
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-700">Your shift</h2>
          {shiftsQ.isFetching && <Spinner />}
        </div>

        {shiftsQ.isError ? (
          <div className="mt-4">
            <Banner tone="error">Couldn&apos;t load shifts.</Banner>
          </div>
        ) : shiftsQ.isLoading ? (
          <div className="flex items-center gap-2 py-8 text-sm text-slate-400">
            <Spinner /> Loading…
          </div>
        ) : mine ? (
          <div className="mt-4">
            <div className="mb-3 flex items-center gap-3 text-xs text-slate-400">
              <StatusBadge status={mine.status} />
              <span>Opened {fmtDateTime(mine.opened_at)}</span>
            </div>
            <TotalsGrid shift={mine} />
            <CloseShiftForm shift={mine} hotelId={hotelId} />
          </div>
        ) : (
          <div className="mt-4 space-y-4">
            <p className="text-sm text-slate-500">You don&apos;t have an open shift.</p>
            {openErr && <Banner tone="error">{openErr}</Banner>}
            <Button onClick={() => openMut.mutate()} loading={openMut.isPending}>
              Open shift
            </Button>
          </div>
        )}
      </Card>

      {/* Recent shifts */}
      <Card className="p-0">
        <div className="border-b border-slate-100 px-5 py-3">
          <h2 className="text-sm font-semibold text-slate-700">Recent shifts</h2>
        </div>
        {recent.length === 0 ? (
          <div className="px-5 py-10 text-center text-sm text-slate-400">No shifts yet.</div>
        ) : (
          <ul className="divide-y divide-slate-100">
            {recent.map((s) => (
              <li key={s.id} className="flex items-center justify-between gap-4 px-5 py-3">
                <div className="flex items-center gap-3">
                  <StatusBadge status={s.status} />
                  <div className="text-xs text-slate-500">
                    {fmtDateTime(s.opened_at)}
                    {s.closed_at ? ` → ${fmtDateTime(s.closed_at)}` : ""}
                  </div>
                </div>
                <div className="text-right text-xs tabular-nums text-slate-500">
                  Cash {formatMoney(s.totals.cash_total)}
                  {s.cash_difference != null && Number(s.cash_difference) !== 0 && (
                    <span className="ml-2 text-rose-600">
                      ({Number(s.cash_difference) > 0 ? "+" : ""}
                      {formatMoney(s.cash_difference)})
                    </span>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
