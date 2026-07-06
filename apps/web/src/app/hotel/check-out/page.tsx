"use client";

import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";

import { HotelPicker, useActiveHotel } from "@/components/HotelPicker";
import { Banner, Card, PageHeader, Spinner } from "@/components/ui";
import { listHotelInvoices } from "@/lib/billing";
import { guestName, listStays, type GuestStay } from "@/lib/guests";
import { formatMoney } from "@/lib/money";
import { cn } from "@/lib/utils";
import { CheckoutList } from "./CheckoutList";
import { CheckoutPanel } from "./CheckoutPanel";

type Selection =
  | { kind: "stay"; stay: GuestStay }
  | { kind: "invoice"; stay: GuestStay; invoiceId: string };

/** Checked-out but not fully paid bills — waiting on housekeeping's minibar
 * check and the final settlement. */
function AwaitingSettlement({
  hotelId,
  selectedInvoiceId,
  onSelect,
}: {
  hotelId: string;
  selectedInvoiceId: string | null;
  onSelect: (stay: GuestStay, invoiceId: string) => void;
}) {
  const invoices = useQuery({
    queryKey: ["invoices", hotelId],
    queryFn: () => listHotelInvoices(hotelId),
    refetchInterval: 15_000,
  });
  const stays = useQuery({
    queryKey: ["stays", hotelId],
    queryFn: () => listStays(hotelId),
  });

  const stayById = useMemo(
    () => new Map((stays.data?.items ?? []).map((s) => [s.id, s])),
    [stays.data],
  );
  const unpaid = (invoices.data?.items ?? []).filter((i) => i.payment_status !== "paid");

  if (invoices.isLoading || unpaid.length === 0) return null;

  return (
    <Card className="p-0">
      <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
        <h2 className="text-sm font-semibold text-slate-700">
          Awaiting settlement
          <span className="ml-2 text-xs font-normal tabular-nums text-slate-400">
            {unpaid.length}
          </span>
        </h2>
        {invoices.isFetching && <Spinner />}
      </div>
      <ul className="divide-y divide-slate-100">
        {unpaid.map((inv) => {
          const stay = stayById.get(inv.guest_stay_id);
          const active = inv.id === selectedInvoiceId;
          return (
            <li key={inv.id}>
              <button
                onClick={() => stay && onSelect(stay, inv.id)}
                disabled={!stay}
                className={cn(
                  "flex w-full items-center justify-between gap-4 px-5 py-3 text-left transition",
                  active ? "bg-amber-50" : "hover:bg-slate-50",
                )}
              >
                <div className="min-w-0">
                  <div className="truncate text-sm font-medium text-slate-800">
                    {stay ? guestName(stay.guest) : "Guest"}
                  </div>
                  <div className="truncate text-xs text-slate-400">
                    {inv.payment_status === "partially_paid" ? "Partially paid" : "Unpaid"} · checked
                    out
                  </div>
                </div>
                <span className="shrink-0 text-sm font-semibold tabular-nums text-amber-700">
                  {formatMoney(inv.total_amount, inv.currency)}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </Card>
  );
}

export default function CheckOutPage() {
  const { hotelId, hotels, isLoading, isError, select } = useActiveHotel();
  const [selected, setSelected] = useState<Selection | null>(null);

  const panelKey =
    selected?.kind === "invoice" ? selected.invoiceId : (selected?.stay.id ?? "none");

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader
        eyebrow="Reception"
        title="Check-out"
        description="Release the room, wait for housekeeping's minibar check, then settle the final bill."
        actions={
          !isError && (
            <HotelPicker hotelId={hotelId} hotels={hotels} isLoading={isLoading} onSelect={select} />
          )
        }
      />

      {isError ? (
        <Banner tone="error">Couldn&apos;t load your hotels. Try signing in again.</Banner>
      ) : !isLoading && hotels.length === 0 ? (
        <Banner tone="info">Your account isn&apos;t assigned to any hotel yet.</Banner>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {hotelId && (
            <div className="space-y-6">
              <CheckoutList
                hotelId={hotelId}
                selectedId={selected?.kind === "stay" ? selected.stay.id : null}
                onSelect={(stay) => setSelected({ kind: "stay", stay })}
              />
              <AwaitingSettlement
                hotelId={hotelId}
                selectedInvoiceId={selected?.kind === "invoice" ? selected.invoiceId : null}
                onSelect={(stay, invoiceId) => setSelected({ kind: "invoice", stay, invoiceId })}
              />
            </div>
          )}
          {hotelId &&
            (selected ? (
              <CheckoutPanel
                key={panelKey}
                hotelId={hotelId}
                stay={selected.stay}
                initialInvoiceId={selected.kind === "invoice" ? selected.invoiceId : null}
                onDone={() => setSelected(null)}
              />
            ) : (
              <Card className="flex items-center justify-center py-16 text-center text-sm text-slate-400">
                Select a guest to check out, or an unsettled bill to finish.
              </Card>
            ))}
        </div>
      )}
    </div>
  );
}
