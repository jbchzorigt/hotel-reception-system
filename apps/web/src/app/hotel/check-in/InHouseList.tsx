"use client";

import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";

import { guestName, listStays } from "@/lib/guests";
import { listRooms } from "@/lib/rooms";
import { Banner, Card, Spinner } from "@/components/ui";

function timeAgo(iso: string): string {
  const then = new Date(iso).getTime();
  const mins = Math.max(0, Math.round((Date.now() - then) / 60000));
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.round(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.round(hrs / 24)}d ago`;
}

export function InHouseList({ hotelId }: { hotelId: string }) {
  const stays = useQuery({
    queryKey: ["stays", hotelId],
    queryFn: () => listStays(hotelId),
    enabled: !!hotelId,
  });
  const rooms = useQuery({
    queryKey: ["rooms", hotelId],
    queryFn: () => listRooms(hotelId),
    enabled: !!hotelId,
  });

  const roomNumber = useMemo(() => {
    const map = new Map<string, string>();
    for (const r of rooms.data?.items ?? []) map.set(r.id, r.room_number);
    return map;
  }, [rooms.data]);

  const inHouse = (stays.data?.items ?? [])
    .filter((s) => s.status === "checked_in")
    .sort((a, b) => b.check_in_at.localeCompare(a.check_in_at));

  return (
    <Card className="p-0">
      <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
        <h2 className="text-sm font-semibold text-slate-700">
          In-house guests
          {stays.data && (
            <span className="ml-2 text-xs font-normal tabular-nums text-slate-400">
              {inHouse.length}
            </span>
          )}
        </h2>
        {stays.isFetching && <Spinner />}
      </div>

      {stays.isError ? (
        <div className="p-5">
          <Banner tone="error">Couldn&apos;t load the current guests.</Banner>
        </div>
      ) : stays.isLoading ? (
        <div className="flex items-center gap-2 px-5 py-10 text-sm text-slate-400">
          <Spinner /> Loading…
        </div>
      ) : inHouse.length === 0 ? (
        <div className="px-5 py-12 text-center text-sm text-slate-400">
          No guests are currently checked in.
        </div>
      ) : (
        <ul className="divide-y divide-slate-100">
          {inHouse.map((s) => (
            <li key={s.id} className="flex items-center justify-between gap-4 px-5 py-3">
              <div className="min-w-0">
                <div className="truncate text-sm font-medium text-slate-800">
                  {guestName(s.guest)}
                </div>
                <div className="truncate text-xs text-slate-400">
                  {s.guest.registry_masked}
                  {s.guest.phone ? ` · ${s.guest.phone}` : ""}
                </div>
              </div>
              <div className="flex shrink-0 items-center gap-3 text-right">
                <span className="rounded bg-indigo-50 px-2 py-1 text-xs font-medium text-indigo-700">
                  Room {roomNumber.get(s.room_id) ?? "—"}
                </span>
                <span className="w-16 text-xs tabular-nums text-slate-400">
                  {timeAgo(s.check_in_at)}
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
