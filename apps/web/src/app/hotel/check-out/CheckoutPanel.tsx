"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { checkOut, guestName, type GuestStay } from "@/lib/guests";
import {
  INVOICE_STATUS_LABELS,
  INVOICE_STATUS_STYLE,
  PAYMENT_METHOD_LABELS,
  createPayment,
  getInvoice,
  remainingDue,
  type GuestPaymentMethod,
} from "@/lib/billing";
import { confirmMissingReport, listMissingReports } from "@/lib/minibar";
import { findMyOpenShift, listShifts } from "@/lib/shifts";
import { formatMoney } from "@/lib/money";
import { Banner, Button, Card, Field, Input, Select, Spinner } from "@/components/ui";
import { cn } from "@/lib/utils";

function Line({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <div className="flex items-center justify-between py-1 text-sm">
      <span className={cn("text-slate-500", strong && "font-medium text-slate-700")}>{label}</span>
      <span className={cn("tabular-nums text-slate-700", strong && "font-semibold text-slate-900")}>
        {value}
      </span>
    </div>
  );
}

/** Housekeeping's pending minibar reports for this stay: confirm each onto the
 * bill before the final settlement. Polls so the cleaner's report shows up. */
function PendingMinibarReports({
  hotelId,
  stayId,
  invoiceId,
}: {
  hotelId: string;
  stayId: string;
  invoiceId: string;
}) {
  const qc = useQueryClient();
  const reports = useQuery({
    queryKey: ["missing-reports", hotelId],
    queryFn: () => listMissingReports(hotelId, "pending"),
    refetchInterval: 10_000,
  });

  const confirmMut = useMutation({
    mutationFn: (reportId: string) => confirmMissingReport(reportId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["missing-reports", hotelId] });
      qc.invalidateQueries({ queryKey: ["invoice", invoiceId] });
      qc.invalidateQueries({ queryKey: ["invoices", hotelId] });
      qc.invalidateQueries({ queryKey: ["minibar-items", hotelId] });
    },
  });

  const mine = (reports.data?.items ?? []).filter((r) => r.guest_stay_id === stayId);

  return (
    <div className="mt-4 rounded-md border border-slate-100 bg-slate-50 p-3">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
          Housekeeping minibar check
        </span>
        {reports.isFetching && <Spinner />}
      </div>
      {mine.length === 0 ? (
        <p className="mt-2 text-xs text-slate-400">
          No pending reports — waiting for housekeeping to check the room (updates automatically).
        </p>
      ) : (
        <ul className="mt-2 space-y-2">
          {mine.map((r) => (
            <li
              key={r.id}
              className="flex items-center justify-between gap-2 rounded bg-white px-3 py-2 text-sm"
            >
              <span className="text-slate-700">
                {r.item_name ?? "Item"} × {r.quantity}
                {r.unit_price && (
                  <span className="ml-2 text-xs tabular-nums text-slate-400">
                    {formatMoney(Number(r.unit_price) * r.quantity)}
                  </span>
                )}
              </span>
              <Button
                variant="secondary"
                loading={confirmMut.isPending && confirmMut.variables === r.id}
                onClick={() => confirmMut.mutate(r.id)}
              >
                Add to bill
              </Button>
            </li>
          ))}
        </ul>
      )}
      {confirmMut.isError && (
        <div className="mt-2">
          <Banner tone="error">Couldn&apos;t confirm the report.</Banner>
        </div>
      )}
    </div>
  );
}

export function CheckoutPanel({
  hotelId,
  stay,
  initialInvoiceId = null,
  onDone,
}: {
  hotelId: string;
  stay: GuestStay;
  initialInvoiceId?: string | null;
  onDone: () => void;
}) {
  const qc = useQueryClient();
  const { user } = useAuth();
  // Parent remounts this panel via `key` on selection change, so plain initial
  // state is enough (also lets the unpaid-invoices list reopen a settlement).
  const [invoiceId, setInvoiceId] = useState<string | null>(initialInvoiceId);
  const [method, setMethod] = useState<GuestPaymentMethod>("cash");
  const [amount, setAmount] = useState("");

  const checkoutMut = useMutation({
    mutationFn: () => checkOut(stay.id),
    onSuccess: (res) => {
      setInvoiceId(res.invoice.id);
      qc.invalidateQueries({ queryKey: ["stays", hotelId] });
      qc.invalidateQueries({ queryKey: ["room-board", hotelId] });
      qc.invalidateQueries({ queryKey: ["invoices", hotelId] });
    },
  });

  const invoiceQ = useQuery({
    queryKey: ["invoice", invoiceId],
    queryFn: () => getInvoice(invoiceId!),
    enabled: !!invoiceId,
    refetchInterval: 15_000, // totals grow as minibar reports are confirmed
  });

  const shiftsQ = useQuery({
    queryKey: ["shifts", hotelId],
    queryFn: () => listShifts(hotelId),
    enabled: !!invoiceId,
  });
  const openShift = user ? findMyOpenShift(shiftsQ.data?.items ?? [], user.id) : undefined;

  const inv = invoiceQ.data;
  const due = inv ? remainingDue(inv) : 0;

  const payMut = useMutation({
    mutationFn: () =>
      createPayment(invoiceId!, {
        method,
        amount: amount || String(due),
        shift_id: method === "cash" ? openShift?.id : undefined,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["invoice", invoiceId] });
      qc.invalidateQueries({ queryKey: ["invoices", hotelId] });
      qc.invalidateQueries({ queryKey: ["shifts", hotelId] });
    },
  });

  const cashNeedsShift = method === "cash" && !openShift;

  const checkoutErr =
    checkoutMut.error instanceof ApiError
      ? checkoutMut.error.message
      : checkoutMut.error
        ? "Check-out failed. Please try again."
        : null;
  const payErr =
    payMut.error instanceof ApiError
      ? payMut.error.message
      : payMut.error
        ? "Payment failed. Please try again."
        : null;

  // ---- Phase 1: confirm check-out (bill waits for housekeeping) ----
  if (!invoiceId) {
    return (
      <Card>
        <h2 className="text-sm font-semibold text-slate-700">Check out</h2>
        <p className="mt-3 text-sm text-slate-600">
          <span className="font-medium text-slate-800">{guestName(stay.guest)}</span> · The room is
          released and housekeeping is notified. The bill stays open until their minibar check is
          added — then take the final payment.
        </p>
        {checkoutErr && (
          <div className="mt-4">
            <Banner tone="error">{checkoutErr}</Banner>
          </div>
        )}
        <div className="mt-5">
          <Button onClick={() => checkoutMut.mutate()} loading={checkoutMut.isPending}>
            Check out &amp; create bill
          </Button>
        </div>
      </Card>
    );
  }

  // ---- Phase 2: bill + housekeeping reports + final settlement ----
  return (
    <Card>
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold text-slate-700">Bill</h2>
        {inv && (
          <span
            className={cn(
              "rounded px-2 py-1 text-xs font-medium",
              INVOICE_STATUS_STYLE[inv.payment_status],
            )}
          >
            {INVOICE_STATUS_LABELS[inv.payment_status]}
          </span>
        )}
      </div>

      {invoiceQ.isLoading || !inv ? (
        <div className="flex items-center gap-2 py-8 text-sm text-slate-400">
          <Spinner /> Loading bill…
        </div>
      ) : (
        <>
          <p className="mt-1 text-xs text-slate-400">
            {guestName(stay.guest)} · {inv.nights} night{inv.nights === 1 ? "" : "s"}
          </p>

          <div className="mt-4 border-t border-slate-100 pt-2">
            <Line label="Room charge" value={formatMoney(inv.room_charge, inv.currency)} />
            <Line label="Minibar" value={formatMoney(inv.minibar_charge, inv.currency)} />
            {Number(inv.discount_amount) > 0 && (
              <Line label="Discount" value={`- ${formatMoney(inv.discount_amount, inv.currency)}`} />
            )}
            <div className="mt-1 border-t border-slate-100 pt-1">
              <Line label="Total" value={formatMoney(inv.total_amount, inv.currency)} strong />
            </div>
            <Line label="Remaining due" value={formatMoney(due, inv.currency)} />
          </div>

          {inv.payment_status !== "paid" && (
            <PendingMinibarReports hotelId={hotelId} stayId={stay.id} invoiceId={invoiceId} />
          )}

          {inv.payment_status === "paid" ? (
            <div className="mt-5 space-y-4">
              <Banner tone="success">Paid in full. Check-out complete.</Banner>
              <Button variant="secondary" onClick={onDone}>
                Done
              </Button>
            </div>
          ) : (
            <form
              className="mt-5 space-y-4 border-t border-slate-100 pt-4"
              onSubmit={(e) => {
                e.preventDefault();
                if (!cashNeedsShift) payMut.mutate();
              }}
            >
              <h3 className="text-sm font-semibold text-slate-700">Final settlement</h3>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <Field label="Method" htmlFor="method">
                  <Select
                    id="method"
                    value={method}
                    onChange={(e) => setMethod(e.target.value as GuestPaymentMethod)}
                  >
                    {(Object.keys(PAYMENT_METHOD_LABELS) as GuestPaymentMethod[]).map((m) => (
                      <option key={m} value={m}>
                        {PAYMENT_METHOD_LABELS[m]}
                      </option>
                    ))}
                  </Select>
                </Field>
                <Field label="Amount" htmlFor="amount" hint={`Due: ${formatMoney(due, inv.currency)}`}>
                  <Input
                    id="amount"
                    inputMode="decimal"
                    placeholder={String(due)}
                    value={amount}
                    onChange={(e) => setAmount(e.target.value)}
                  />
                </Field>
              </div>

              {cashNeedsShift && (
                <Banner tone="info">
                  Cash payments need an open shift. Open one on the Shifts page, or use Card/QPay.
                </Banner>
              )}
              {payErr && <Banner tone="error">{payErr}</Banner>}

              <div className="flex items-center gap-2">
                <Button type="submit" loading={payMut.isPending} disabled={cashNeedsShift}>
                  Take payment
                </Button>
                <Button type="button" variant="ghost" onClick={onDone}>
                  Settle later
                </Button>
              </div>
            </form>
          )}
        </>
      )}
    </Card>
  );
}
