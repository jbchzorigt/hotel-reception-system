"use client";

import { useQuery } from "@tanstack/react-query";

import { housekeeping, minibarSales, popularRooms } from "@/lib/reports";
import { formatMoney } from "@/lib/money";
import { Banner, Card, Spinner, Stat } from "@/components/ui";

function Housekeeping({ hotelId }: { hotelId: string }) {
  const q = useQuery({
    queryKey: ["report-housekeeping", hotelId],
    queryFn: () => housekeeping(hotelId),
    enabled: !!hotelId,
  });
  if (q.isLoading)
    return (
      <div className="flex items-center gap-2 py-6 text-sm text-slate-400">
        <Spinner /> Loading…
      </div>
    );
  if (q.isError || !q.data) return <Banner tone="info">Not available for your role.</Banner>;

  const r = q.data.room_readiness;
  const t = q.data.task_completion;
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      <Stat label="Ready" value={r.ready} accent="text-emerald-600" sub={`of ${r.total} rooms`} />
      <Stat label="Dirty" value={r.dirty} />
      <Stat label="Cleaning" value={r.cleaning_in_progress} />
      <Stat label="Maintenance" value={r.maintenance} />
      <Stat label="Minibar missing" value={r.minibar_missing} />
      <Stat
        label="Task completion"
        value={`${Math.round(t.completion_rate * 100)}%`}
        sub={`${t.completed}/${t.total} tasks`}
      />
    </div>
  );
}

function MinibarTop({ hotelId }: { hotelId: string }) {
  const q = useQuery({
    queryKey: ["report-minibar", hotelId],
    queryFn: () => minibarSales(hotelId),
    enabled: !!hotelId,
  });
  if (q.isLoading) return <Spinner />;
  if (q.isError || !q.data) return <Banner tone="info">Not available.</Banner>;
  const top = q.data.top_products.slice(0, 5);
  if (top.length === 0)
    return <p className="py-4 text-center text-sm text-slate-400">No minibar sales yet.</p>;
  return (
    <ul className="divide-y divide-slate-100">
      {top.map((p) => (
        <li key={p.item_id} className="flex items-center justify-between py-2 text-sm">
          <span className="text-slate-700">{p.name ?? "—"}</span>
          <span className="text-slate-500">
            <span className="tabular-nums">{p.quantity_sold}×</span>{" "}
            <span className="ml-2 font-medium tabular-nums text-slate-800">
              {formatMoney(p.amount_sold)}
            </span>
          </span>
        </li>
      ))}
    </ul>
  );
}

function PopularRoomTypes({ hotelId }: { hotelId: string }) {
  const q = useQuery({
    queryKey: ["report-popular", hotelId],
    queryFn: () => popularRooms(hotelId),
    enabled: !!hotelId,
  });
  if (q.isLoading) return <Spinner />;
  if (q.isError || !q.data) return <Banner tone="info">Not available.</Banner>;
  const types = q.data.most_demanded_room_types.slice(0, 5);
  if (types.length === 0)
    return <p className="py-4 text-center text-sm text-slate-400">No stays recorded yet.</p>;
  return (
    <ul className="divide-y divide-slate-100">
      {types.map((t) => (
        <li key={t.room_type_id} className="flex items-center justify-between py-2 text-sm">
          <span className="text-slate-700">{t.name ?? "—"}</span>
          <span className="tabular-nums text-slate-500">{t.stay_count} stays</span>
        </li>
      ))}
    </ul>
  );
}

export function OperationalReports({ hotelId }: { hotelId: string }) {
  return (
    <section className="space-y-4">
      <h2 className="text-sm font-semibold uppercase tracking-widest text-slate-500">Operational</h2>
      <Card>
        <h3 className="mb-4 text-sm font-semibold text-slate-700">Housekeeping &amp; readiness</h3>
        <Housekeeping hotelId={hotelId} />
      </Card>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Card>
          <h3 className="mb-2 text-sm font-semibold text-slate-700">Top minibar products</h3>
          <MinibarTop hotelId={hotelId} />
        </Card>
        <Card>
          <h3 className="mb-2 text-sm font-semibold text-slate-700">Most-demanded room types</h3>
          <PopularRoomTypes hotelId={hotelId} />
        </Card>
      </div>
    </section>
  );
}
