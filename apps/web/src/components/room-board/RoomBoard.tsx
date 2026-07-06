"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";

import { ApiError, apiGet, getHotelId, getToken, setHotelId, setToken } from "@/lib/api";
import {
  FILTERS,
  groupByFloor,
  type FilterKey,
  type RoomBoardResponse,
} from "@/lib/roomBoard";
import { FilterBar } from "./FilterBar";
import { Legend } from "./Legend";
import { RoomCard } from "./RoomCard";
import { SetupBar } from "./SetupBar";

export function RoomBoard() {
  const [hotelId, setHid] = useState("");
  const [ready, setReady] = useState(false);
  const [filter, setFilter] = useState<FilterKey>("all");

  // Hydrate stored hotel id / token on the client.
  useEffect(() => {
    setHid(getHotelId());
    setReady(true);
  }, []);

  const query = useQuery({
    queryKey: ["room-board", hotelId],
    queryFn: () =>
      apiGet<RoomBoardResponse>(`/api/v1/hotels/${hotelId}/room-board`),
    enabled: ready && !!hotelId && !!getToken(),
  });

  const board = query.data;
  const filterDef = FILTERS.find((f) => f.key === filter) ?? FILTERS[0];
  const floors = useMemo(() => {
    if (!board) return [];
    return groupByFloor(board.rooms.filter(filterDef.predicate));
  }, [board, filterDef]);

  function applyConnection(newHotelId: string, token: string) {
    if (token) setToken(token);
    setHotelId(newHotelId);
    setHid(newHotelId);
    query.refetch();
  }

  return (
    <main className="mx-auto max-w-6xl px-6 py-8">
      <header className="mb-6">
        <p className="text-xs font-medium uppercase tracking-widest text-slate-400">
          Reception
        </p>
        <h1 className="text-2xl font-semibold text-slate-900">Room board</h1>
        <p className="mt-1 text-sm text-slate-500">
          Live status by floor. Refreshes automatically every 30 seconds.
        </p>
      </header>

      <div className="mb-5">
        <SetupBar hotelId={hotelId} onApply={applyConnection} />
      </div>

      {board?.limited && (
        <div className="mb-4 rounded border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
          Limited view — occupancy is hidden for housekeeping.
        </div>
      )}

      {query.isError && (
        <div className="rounded border border-rose-200 bg-rose-50 px-4 py-6 text-sm text-rose-700">
          {query.error instanceof ApiError && query.error.status === 403
            ? "You don't have access to this hotel's board."
            : query.error instanceof ApiError && query.error.status === 404
              ? "Hotel not found in your tenant."
              : "Couldn't load the board. Check the hotel ID and token, then try again."}
        </div>
      )}

      {!hotelId && !query.isError && (
        <div className="rounded border border-slate-200 bg-white px-4 py-10 text-center text-sm text-slate-500">
          Enter a hotel ID and access token above to load the board.
        </div>
      )}

      {board && (
        <>
          <div className="sticky top-0 z-10 -mx-6 mb-6 border-b border-slate-100 bg-white/90 px-6 py-3 backdrop-blur">
            <FilterBar
              active={filter}
              onChange={setFilter}
              summary={board.summary}
              limited={board.limited}
            />
            <div className="mt-2">
              <Legend />
            </div>
          </div>

          {floors.length === 0 ? (
            <div className="rounded border border-slate-200 bg-white px-4 py-10 text-center text-sm text-slate-500">
              No rooms match this filter.
            </div>
          ) : (
            <div className="space-y-8">
              {floors.map(([floor, rooms]) => (
                <section key={String(floor)}>
                  <div className="mb-3 flex items-baseline gap-2">
                    <h2 className="text-xs font-semibold uppercase tracking-widest text-slate-500">
                      {floor === null ? "Unassigned floor" : `Floor ${floor}`}
                    </h2>
                    <span className="text-xs tabular-nums text-slate-400">
                      {rooms.length}
                    </span>
                  </div>
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
                    {rooms.map((room) => (
                      <RoomCard key={room.id} room={room} />
                    ))}
                  </div>
                </section>
              ))}
            </div>
          )}
        </>
      )}
    </main>
  );
}
