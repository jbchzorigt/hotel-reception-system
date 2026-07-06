"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { X } from "lucide-react";

import { ApiError } from "@/lib/api";
import { getRoomMinibar, listItems, setRoomMinibarItem } from "@/lib/minibar";
import { listRooms } from "@/lib/rooms";
import { formatMoney } from "@/lib/money";
import { Banner, Button, Card, Field, Input, Select, Spinner } from "@/components/ui";

export function RoomMinibarPanel({ hotelId }: { hotelId: string }) {
  const qc = useQueryClient();
  const [roomId, setRoomId] = useState("");
  const [itemId, setItemId] = useState("");
  const [qty, setQty] = useState("1");

  const rooms = useQuery({
    queryKey: ["rooms", hotelId],
    queryFn: () => listRooms(hotelId),
    enabled: !!hotelId,
  });
  const catalog = useQuery({
    queryKey: ["minibar-items", hotelId],
    queryFn: () => listItems(hotelId),
    enabled: !!hotelId,
  });
  const contents = useQuery({
    queryKey: ["room-minibar", roomId],
    queryFn: () => getRoomMinibar(roomId),
    enabled: !!roomId,
  });

  const setMut = useMutation({
    mutationFn: (input: { item_id: string; quantity: number }) =>
      setRoomMinibarItem(roomId, input),
    onSuccess: () => {
      setQty("1");
      qc.invalidateQueries({ queryKey: ["room-minibar", roomId] });
      qc.invalidateQueries({ queryKey: ["minibar-items", hotelId] }); // storeroom stock changed
    },
  });

  const roomList = (rooms.data?.items ?? [])
    .slice()
    .sort((a, b) => a.room_number.localeCompare(b.room_number, undefined, { numeric: true }));
  const activeItems = (catalog.data?.items ?? []).filter((i) => i.status === "active");
  const inRoom = new Map((contents.data?.items ?? []).map((i) => [i.item_id, i.quantity]));

  const err =
    setMut.error instanceof ApiError
      ? setMut.error.message
      : setMut.error
        ? "Couldn't update the room's minibar."
        : null;

  function addOrUpdate() {
    const current = inRoom.get(itemId) ?? 0;
    setMut.mutate({ item_id: itemId, quantity: current + Math.max(1, Number(qty) || 1) });
  }

  return (
    <Card>
      <h2 className="text-sm font-semibold text-slate-700">Room minibar setup</h2>
      <p className="mb-4 mt-0.5 text-xs text-slate-400">
        Pick a room, then choose which catalog products go into its minibar. Quantities move out of
        the storeroom stock (and back when removed).
      </p>

      {roomList.length === 0 && !rooms.isLoading ? (
        <Banner tone="info">
          No rooms yet — create them on <b>Hotels &amp; rooms</b> first.
        </Banner>
      ) : (
        <div className="space-y-4">
          <Field label="Room" htmlFor="mb-room" required>
            <Select id="mb-room" value={roomId} onChange={(e) => setRoomId(e.target.value)}>
              <option value="" disabled>
                {rooms.isLoading ? "Loading rooms…" : "Select a room"}
              </option>
              {roomList.map((r) => (
                <option key={r.id} value={r.id}>
                  Room {r.room_number}
                  {r.floor != null ? ` · Floor ${r.floor}` : ""}
                </option>
              ))}
            </Select>
          </Field>

          {roomId && (
            <>
              {/* Current contents */}
              <div className="rounded-md border border-slate-100">
                <div className="border-b border-slate-100 bg-slate-50 px-3 py-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  In this room
                </div>
                {contents.isLoading ? (
                  <div className="flex items-center gap-2 px-3 py-4 text-sm text-slate-400">
                    <Spinner /> Loading…
                  </div>
                ) : (contents.data?.items.length ?? 0) === 0 ? (
                  <div className="px-3 py-4 text-sm text-slate-400">Empty — add products below.</div>
                ) : (
                  <ul className="divide-y divide-slate-100">
                    {contents.data!.items.map((i) => (
                      <li key={i.item_id} className="flex items-center justify-between gap-2 px-3 py-2 text-sm">
                        <span className="text-slate-700">{i.name}</span>
                        <span className="flex items-center gap-3">
                          <span className="tabular-nums text-slate-500">
                            {i.quantity} × {formatMoney(i.price)}
                          </span>
                          <button
                            title="Remove from room (returns to storeroom)"
                            onClick={() => setMut.mutate({ item_id: i.item_id, quantity: 0 })}
                            className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                          >
                            <X size={14} />
                          </button>
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              {/* Add from catalog */}
              <form
                className="flex flex-wrap items-end gap-2"
                onSubmit={(e) => {
                  e.preventDefault();
                  if (itemId) addOrUpdate();
                }}
              >
                <div className="min-w-[12rem] flex-1">
                  <Field label="Product" htmlFor="mb-item">
                    <Select id="mb-item" value={itemId} onChange={(e) => setItemId(e.target.value)}>
                      <option value="" disabled>
                        {catalog.isLoading
                          ? "Loading…"
                          : activeItems.length
                            ? "Select a product"
                            : "No products — add them in the catalog"}
                      </option>
                      {activeItems.map((i) => (
                        <option key={i.id} value={i.id} disabled={i.stock_quantity <= 0}>
                          {i.name} · {formatMoney(i.price)} · left {i.stock_quantity}
                        </option>
                      ))}
                    </Select>
                  </Field>
                </div>
                <div className="w-20">
                  <Field label="Qty" htmlFor="mb-qty">
                    <Input id="mb-qty" inputMode="numeric" value={qty} onChange={(e) => setQty(e.target.value)} />
                  </Field>
                </div>
                <Button type="submit" loading={setMut.isPending} disabled={!itemId}>
                  Add to room
                </Button>
              </form>

              {err && <Banner tone="error">{err}</Banner>}
            </>
          )}
        </div>
      )}
    </Card>
  );
}
