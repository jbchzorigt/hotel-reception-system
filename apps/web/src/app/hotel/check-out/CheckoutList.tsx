"use client";

import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";

import { guestName, listStays, type GuestStay } from "@/lib/guests";
import { listRooms } from "@/lib/rooms";
import { Banner, Card, Spinner } from "@/components/ui";
import { cn } from "@/lib/utils";

export function CheckoutList({
  hotelId,
  selectedId,
  onSelect,
}: {
  hotelId: string;
  selectedId: string | null;
  onSelect: (stay: GuestStay) => void;
}) {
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
    .sort((a, b) => a.check_in_at.localeCompare(b.check_in_at));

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
          No guests to check out.
        </div>
      ) : (
        <ul className="divide-y divide-slate-100">
          {inHouse.map((s) => {
            const active = s.id === selectedId;
            return (
              <li key={s.id}>
                <button
                  onClick={() => onSelect(s)}
                  className={cn(
                    "flex w-full items-center justify-between gap-4 px-5 py-3 text-left transition",
                    active ? "bg-indigo-50" : "hover:bg-slate-50",
                  )}
                >
                  <div className="min-w-0">
                    <div className="truncate text-sm font-medium text-slate-800">
                      {guestName(s.guest)}
                    </div>
                    <div className="truncate text-xs text-slate-400">{s.guest.registry_masked}</div>
                  </div>
                  <span
                    className={cn(
                      "shrink-0 rounded px-2 py-1 text-xs font-medium",
                      active ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-600",
                    )}
                  >
                    Room {roomNumber.get(s.room_id) ?? "—"}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}
