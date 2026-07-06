"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";

import { HotelPicker, useActiveHotel } from "@/components/HotelPicker";
import { useAuth } from "@/context/AuthContext";
import { REPORT_FINANCIAL_ROLES, roleIn, visibleNav, HOTEL_NAV } from "@/lib/auth";
import { getRoomBoard } from "@/lib/roomBoard";
import { findMyOpenShift, listShifts } from "@/lib/shifts";
import { dailySummary } from "@/lib/reports";
import { formatMoney } from "@/lib/money";
import { Banner, Card, PageHeader, Spinner, Stat } from "@/components/ui";

function RoomStats({ hotelId }: { hotelId: string }) {
  const q = useQuery({
    queryKey: ["room-board", hotelId],
    queryFn: () => getRoomBoard(hotelId),
    enabled: !!hotelId,
  });
  if (q.isLoading)
    return (
      <div className="flex items-center gap-2 py-6 text-sm text-slate-400">
        <Spinner /> Loading rooms…
      </div>
    );
  if (q.isError || !q.data) return <Banner tone="error">Couldn&apos;t load room status.</Banner>;
  const s = q.data.summary;
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      <Stat label="Total rooms" value={s.total} />
      <Stat label="Ready" value={s.ready} accent="text-emerald-600" />
      <Stat label="Occupied" value={s.occupied ?? "—"} accent="text-indigo-600" />
      <Stat label="Dirty" value={s.dirty} accent="text-amber-600" />
    </div>
  );
}

function TodayStats({ hotelId }: { hotelId: string }) {
  const q = useQuery({
    queryKey: ["report-daily", hotelId],
    queryFn: () => dailySummary(hotelId),
    enabled: !!hotelId,
  });
  if (q.isLoading || q.isError || !q.data) return null; // financial-only; hide otherwise
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      <Stat label="Check-ins today" value={q.data.check_ins} />
      <Stat label="Check-outs today" value={q.data.check_outs} />
      <Stat
        label="Revenue today"
        value={formatMoney(q.data.payments.revenue_total)}
        accent="text-emerald-600"
      />
      <Stat label="Cash today" value={formatMoney(q.data.payments.cash_total)} />
    </div>
  );
}

function OpenShiftCard({ hotelId, userId }: { hotelId: string; userId: string }) {
  const q = useQuery({
    queryKey: ["shifts", hotelId],
    queryFn: () => listShifts(hotelId),
    enabled: !!hotelId,
  });
  const mine = findMyOpenShift(q.data?.items ?? [], userId);
  return (
    <Card>
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-slate-700">Your shift</h3>
        <Link href="/hotel/shifts" className="text-xs font-medium text-indigo-600 hover:underline">
          Manage →
        </Link>
      </div>
      {q.isLoading ? (
        <div className="mt-3 flex items-center gap-2 text-sm text-slate-400">
          <Spinner /> Loading…
        </div>
      ) : mine ? (
        <div className="mt-3 grid grid-cols-3 gap-3">
          <Stat label="Cash" value={formatMoney(mine.totals.cash_total)} />
          <Stat label="Card" value={formatMoney(mine.totals.card_total)} />
          <Stat label="QPay" value={formatMoney(mine.totals.qpay_total)} />
        </div>
      ) : (
        <p className="mt-3 text-sm text-slate-500">No open shift. Open one to take cash payments.</p>
      )}
    </Card>
  );
}

export default function DashboardPage() {
  const { hotelId, hotels, isLoading, isError, select } = useActiveHotel();
  const { user } = useAuth();
  const canFinancial = roleIn(user?.role, REPORT_FINANCIAL_ROLES);
  const links = user ? visibleNav(HOTEL_NAV, user.role).filter((l) => l.href !== "/hotel/dashboard") : [];

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader
        eyebrow="Hotel"
        title={`Welcome${user ? `, ${user.full_name}` : ""}`}
        description="Today at your hotel."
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
        hotelId && (
          <div className="space-y-6">
            <RoomStats hotelId={hotelId} />
            {canFinancial && <TodayStats hotelId={hotelId} />}
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              {user && <OpenShiftCard hotelId={hotelId} userId={user.id} />}
              <Card>
                <h3 className="mb-3 text-sm font-semibold text-slate-700">Quick actions</h3>
                <div className="flex flex-wrap gap-2">
                  {links.map((l) => (
                    <Link
                      key={l.href}
                      href={l.href}
                      className="rounded-md border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 transition hover:bg-slate-50"
                    >
                      {l.label}
                    </Link>
                  ))}
                </div>
              </Card>
            </div>
          </div>
        )
      )}
    </div>
  );
}
