"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { ApiError } from "@/lib/api";
import { formatMoney } from "@/lib/money";
import {
  PLAN_MONTHS,
  SUBSCRIPTION_STATUS_STYLE,
  createSubscription,
  getSubscriptionStatus,
  mockPay,
  type PlanMonths,
  type SubscriptionInvoice,
} from "@/lib/subscriptions";
import { Banner, Button, Card, Field, Select, Spinner, Stat } from "@/components/ui";
import { cn } from "@/lib/utils";

function fmtDate(iso: string | null): string {
  return iso ? new Date(iso).toLocaleDateString() : "—";
}

export function SubscriptionManager({ tenantId }: { tenantId: string }) {
  const qc = useQueryClient();
  const [months, setMonths] = useState<PlanMonths>(3);
  const [invoice, setInvoice] = useState<SubscriptionInvoice | null>(null);

  useEffect(() => setInvoice(null), [tenantId]);

  const statusQ = useQuery({
    queryKey: ["subscription-status", tenantId],
    queryFn: () => getSubscriptionStatus(tenantId),
    enabled: !!tenantId,
  });

  const createMut = useMutation({
    mutationFn: () => createSubscription(tenantId, months),
    onSuccess: (res) => {
      setInvoice(res.invoice);
      qc.invalidateQueries({ queryKey: ["subscription-status", tenantId] });
    },
  });

  const payMut = useMutation({
    mutationFn: (invoiceId: string) => mockPay(invoiceId),
    onSuccess: () => {
      setInvoice(null);
      qc.invalidateQueries({ queryKey: ["subscription-status", tenantId] });
    },
  });

  const s = statusQ.data;
  const err = (e: unknown) =>
    e instanceof ApiError ? e.message : e ? "Something went wrong." : null;

  return (
    <Card>
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold text-slate-700">Subscription</h2>
        {s?.status && (
          <span
            className={cn(
              "rounded px-2 py-1 text-xs font-medium",
              SUBSCRIPTION_STATUS_STYLE[s.status],
            )}
          >
            {s.status}
          </span>
        )}
      </div>

      {statusQ.isLoading ? (
        <div className="flex items-center gap-2 py-8 text-sm text-slate-400">
          <Spinner /> Loading…
        </div>
      ) : statusQ.isError || !s ? (
        <div className="mt-4">
          <Banner tone="error">Couldn&apos;t load subscription status.</Banner>
        </div>
      ) : (
        <>
          {s.is_active && s.plan && (
            <div className="mt-4 grid grid-cols-3 gap-3">
              <Stat label="Plan" value={s.plan.name} />
              <Stat label="Active until" value={fmtDate(s.ends_at)} accent="text-emerald-600" />
              <Stat label="Price" value={formatMoney(s.plan.price_amount, s.plan.currency)} />
            </div>
          )}

          {/* A just-created invoice awaiting (mock) payment */}
          {invoice && (
            <div className="mt-5 space-y-3 border-t border-slate-100 pt-4">
              <Banner tone="info">
                Invoice created for {formatMoney(invoice.amount, invoice.currency)} — status{" "}
                {invoice.status}. Mark it paid to activate the subscription.
              </Banner>
              {err(payMut.error) && <Banner tone="error">{err(payMut.error)}</Banner>}
              <Button loading={payMut.isPending} onClick={() => payMut.mutate(invoice.id)}>
                Mark paid (mock QPay)
              </Button>
            </div>
          )}

          {/* Create a new subscription (renew or first-time) */}
          {!invoice && (
            <form
              className="mt-5 space-y-4 border-t border-slate-100 pt-4"
              onSubmit={(e) => {
                e.preventDefault();
                createMut.mutate();
              }}
            >
              <h3 className="text-sm font-semibold text-slate-700">
                {s.has_subscription ? "Renew / change plan" : "Create subscription"}
              </h3>
              <Field label="Plan" htmlFor="plan">
                <Select
                  id="plan"
                  value={months}
                  onChange={(e) => setMonths(Number(e.target.value) as PlanMonths)}
                >
                  {PLAN_MONTHS.map((m) => (
                    <option key={m} value={m}>
                      {m} months
                    </option>
                  ))}
                </Select>
              </Field>
              {err(createMut.error) && <Banner tone="error">{err(createMut.error)}</Banner>}
              <Button type="submit" loading={createMut.isPending}>
                Create subscription
              </Button>
            </form>
          )}
        </>
      )}
    </Card>
  );
}
