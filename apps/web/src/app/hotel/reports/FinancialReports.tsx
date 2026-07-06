"use client";

import { useQuery } from "@tanstack/react-query";

import { dailySummary, revenue } from "@/lib/reports";
import { formatMoney } from "@/lib/money";
import { Banner, Card, Spinner, Stat } from "@/components/ui";

function RevenueBars({ hotelId }: { hotelId: string }) {
  const q = useQuery({
    queryKey: ["report-revenue", hotelId],
    queryFn: () => revenue(hotelId),
    enabled: !!hotelId,
  });

  if (q.isLoading)
    return (
      <div className="flex items-center gap-2 py-8 text-sm text-slate-400">
        <Spinner /> Loading revenue…
      </div>
    );
  if (q.isError || !q.data)
    return <Banner tone="info">Revenue report isn&apos;t available for your role.</Banner>;

  const days = q.data.days;
  const max = Math.max(1, ...days.map((d) => Number(d.revenue_total)));

  return (
    <div>
      <div className="flex items-end justify-between gap-2" style={{ height: 140 }}>
        {days.map((d) => {
          const val = Number(d.revenue_total);
          const h = Math.round((val / max) * 120);
          return (
            <div key={d.date} className="flex flex-1 flex-col items-center gap-1">
              <div className="text-[10px] tabular-nums text-slate-400">
                {val > 0 ? Math.round(val / 1000) + "k" : ""}
              </div>
              <div
                className="w-full rounded-t bg-indigo-400"
                style={{ height: Math.max(2, h) }}
                title={formatMoney(d.revenue_total)}
              />
              <div className="text-[10px] text-slate-400">{d.date.slice(5)}</div>
            </div>
          );
        })}
      </div>
      <div className="mt-4 grid grid-cols-3 gap-3">
        <Stat label="Cash" value={formatMoney(q.data.totals.cash_total)} />
        <Stat label="Card" value={formatMoney(q.data.totals.card_total)} />
        <Stat label="QPay" value={formatMoney(q.data.totals.qpay_total)} />
      </div>
    </div>
  );
}

export function FinancialReports({ hotelId }: { hotelId: string }) {
  const today = useQuery({
    queryKey: ["report-daily", hotelId],
    queryFn: () => dailySummary(hotelId),
    enabled: !!hotelId,
  });

  return (
    <section className="space-y-4">
      <h2 className="text-sm font-semibold uppercase tracking-widest text-slate-500">Financial</h2>

      {today.isLoading ? (
        <div className="flex items-center gap-2 py-6 text-sm text-slate-400">
          <Spinner /> Loading…
        </div>
      ) : today.isError || !today.data ? (
        <Banner tone="info">Financial reports aren&apos;t available for your role.</Banner>
      ) : (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Stat label="Check-ins today" value={today.data.check_ins} />
          <Stat label="Check-outs today" value={today.data.check_outs} />
          <Stat
            label="Revenue today"
            value={formatMoney(today.data.payments.revenue_total)}
            accent="text-emerald-600"
          />
          <Stat label="Cash today" value={formatMoney(today.data.payments.cash_total)} />
        </div>
      )}

      <Card>
        <h3 className="mb-4 text-sm font-semibold text-slate-700">Revenue · last 7 days</h3>
        <RevenueBars hotelId={hotelId} />
      </Card>
    </section>
  );
}
