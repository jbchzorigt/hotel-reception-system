"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useMemo, useState } from "react";

import { ApiError } from "@/lib/api";
import { guestName, listStays, type GuestStay } from "@/lib/guests";
import { addConsumption, listItems } from "@/lib/minibar";
import { listRooms } from "@/lib/rooms";
import { formatMoney } from "@/lib/money";
import { Banner, Button, Card, Field, Input, Select } from "@/components/ui";

export function ChargeGuest({ hotelId }: { hotelId: string }) {
  const qc = useQueryClient();
  const [roomId, setRoomId] = useState("");
  const [itemId, setItemId] = useState("");
  const [qty, setQty] = useState("1");
  const [ok, setOk] = useState<string | null>(null);

  const rooms = useQuery({
    queryKey: ["rooms", hotelId],
    queryFn: () => listRooms(hotelId),
    enabled: !!hotelId,
  });
  const stays = useQuery({
    queryKey: ["stays", hotelId],
    queryFn: () => listStays(hotelId),
    enabled: !!hotelId,
  });
  const items = useQuery({
    queryKey: ["minibar-items", hotelId],
    queryFn: () => listItems(hotelId),
    enabled: !!hotelId,
  });

  // Current checked-in guest per room: the charge lands on that guest's folio.
  const stayByRoom = useMemo(() => {
    const map = new Map<string, GuestStay>();
    for (const s of stays.data?.items ?? []) {
      if (s.status === "checked_in") map.set(s.room_id, s);
    }
    return map;
  }, [stays.data]);

  const roomList = (rooms.data?.items ?? [])
    .slice()
    .sort((a, b) => a.room_number.localeCompare(b.room_number, undefined, { numeric: true }));
  const occupiedCount = roomList.filter((r) => stayByRoom.has(r.id)).length;

  const activeItems = (items.data?.items ?? []).filter((i) => i.status === "active");
  const selectedItem = activeItems.find((i) => i.id === itemId);
  const selectedStay = roomId ? stayByRoom.get(roomId) : undefined;
  const selectedRoom = roomList.find((r) => r.id === roomId);

  const mut = useMutation({
    mutationFn: () =>
      addConsumption(selectedStay!.id, {
        item_id: itemId,
        quantity: Math.max(1, Number(qty) || 1),
      }),
    onSuccess: (c) => {
      setOk(
        `Room ${selectedRoom?.room_number}: charged ${formatMoney(c.total_amount)} to ${guestName(selectedStay!.guest)}'s folio.`,
      );
      setQty("1");
      qc.invalidateQueries({ queryKey: ["minibar-items", hotelId] });
    },
  });

  const err =
    mut.error instanceof ApiError
      ? mut.error.status === 403
        ? "You don't have permission to charge minibar items."
        : mut.error.message
      : mut.error
        ? "Couldn't record the charge."
        : null;

  const disabled = !selectedStay || !itemId;

  return (
    <Card>
      <h2 className="text-sm font-semibold text-slate-700">Charge a room</h2>
      <p className="mb-4 mt-0.5 text-xs text-slate-400">
        Pick the room — the charge goes to its current guest&apos;s folio and settles at check-out.
      </p>

      {ok && (
        <div className="mb-4">
          <Banner tone="success">{ok}</Banner>
        </div>
      )}
      {err && (
        <div className="mb-4">
          <Banner tone="error">{err}</Banner>
        </div>
      )}

      {!rooms.isLoading && roomList.length === 0 ? (
        <Banner tone="info">
          No rooms yet — create them on <b>Hotels &amp; rooms</b> first.
        </Banner>
      ) : !stays.isLoading && occupiedCount === 0 ? (
        <Banner tone="info">
          No rooms have a checked-in guest yet. Minibar charges go to a guest&apos;s folio —{" "}
          <Link href="/hotel/check-in" className="font-medium text-indigo-700 underline">
            check a guest in
          </Link>{" "}
          first.
        </Banner>
      ) : (
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            setOk(null);
            if (!disabled) mut.mutate();
          }}
        >
          <Field
            label="Room"
            htmlFor="room"
            required
            hint={
              roomId && !selectedStay
                ? "This room has no checked-in guest — check one in first."
                : undefined
            }
          >
            <Select id="room" value={roomId} onChange={(e) => setRoomId(e.target.value)}>
              <option value="" disabled>
                {rooms.isLoading || stays.isLoading ? "Loading rooms…" : "Select a room"}
              </option>
              {roomList.map((r) => {
                const stay = stayByRoom.get(r.id);
                return (
                  <option key={r.id} value={r.id} disabled={!stay}>
                    Room {r.room_number}
                    {stay ? ` — ${guestName(stay.guest)}` : " — no guest"}
                  </option>
                );
              })}
            </Select>
          </Field>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="sm:col-span-2">
              <Field label="Item" htmlFor="item" required>
                <Select id="item" value={itemId} onChange={(e) => setItemId(e.target.value)}>
                  <option value="" disabled>
                    {items.isLoading
                      ? "Loading…"
                      : activeItems.length
                        ? "Select an item"
                        : "No items — add them on the right"}
                  </option>
                  {activeItems.map((i) => (
                    <option key={i.id} value={i.id}>
                      {i.name} · {formatMoney(i.price)}
                    </option>
                  ))}
                </Select>
              </Field>
            </div>
            <Field label="Qty" htmlFor="qty" required>
              <Input id="qty" inputMode="numeric" value={qty} onChange={(e) => setQty(e.target.value)} />
            </Field>
          </div>

          {selectedItem && (
            <p className="text-sm text-slate-500">
              Subtotal:{" "}
              <span className="font-medium tabular-nums text-slate-800">
                {formatMoney(Number(selectedItem.price) * (Number(qty) || 0))}
              </span>
            </p>
          )}

          <Button type="submit" loading={mut.isPending} disabled={disabled}>
            Add charge
          </Button>
        </form>
      )}
    </Card>
  );
}
