"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError } from "@/lib/api";
import {
  BED_TYPE_LABELS,
  createRoom,
  createRoomType,
  listRoomTypes,
  listRooms,
  type BedType,
} from "@/lib/rooms";
import { formatMoney } from "@/lib/money";
import { Banner, Button, Card, Field, Input, Select, Spinner } from "@/components/ui";

function RoomTypeForm({ hotelId }: { hotelId: string }) {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [price, setPrice] = useState("");
  const [bedType, setBedType] = useState<BedType | "">("");
  const mut = useMutation({
    mutationFn: () =>
      createRoomType(hotelId, {
        name: name.trim(),
        base_price: price,
        bed_type: bedType || undefined,
      }),
    onSuccess: () => {
      setName("");
      setPrice("");
      setBedType("");
      qc.invalidateQueries({ queryKey: ["room-types", hotelId] });
    },
  });
  const err = mut.error instanceof ApiError ? mut.error.message : mut.error ? "Couldn't add." : null;
  return (
    <form
      className="flex flex-wrap items-end gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        if (name.trim() && price) mut.mutate();
      }}
    >
      <div className="min-w-[8rem] flex-1">
        <Field label="Room type" htmlFor="rtname">
          <Input id="rtname" placeholder="Luxury" value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
      </div>
      <div className="w-36">
        <Field label="Beds" htmlFor="rtbeds">
          <Select id="rtbeds" value={bedType} onChange={(e) => setBedType(e.target.value as BedType | "")}>
            <option value="">—</option>
            {(Object.keys(BED_TYPE_LABELS) as BedType[]).map((b) => (
              <option key={b} value={b}>
                {BED_TYPE_LABELS[b]}
              </option>
            ))}
          </Select>
        </Field>
      </div>
      <div className="w-32">
        <Field label="Base price" htmlFor="rtprice">
          <Input id="rtprice" inputMode="decimal" placeholder="120000" value={price} onChange={(e) => setPrice(e.target.value)} />
        </Field>
      </div>
      <Button type="submit" loading={mut.isPending} disabled={!name.trim() || !price}>
        Add
      </Button>
      {err && <Banner tone="error">{err}</Banner>}
    </form>
  );
}

function RoomForm({ hotelId, typeOptions }: { hotelId: string; typeOptions: { id: string; name: string }[] }) {
  const qc = useQueryClient();
  const [typeId, setTypeId] = useState("");
  const [number, setNumber] = useState("");
  const [floor, setFloor] = useState("");
  const mut = useMutation({
    mutationFn: () =>
      createRoom(hotelId, {
        room_type_id: typeId,
        room_number: number.trim(),
        floor: floor === "" ? null : Number(floor),
      }),
    onSuccess: () => {
      setNumber("");
      qc.invalidateQueries({ queryKey: ["rooms", hotelId] });
      qc.invalidateQueries({ queryKey: ["room-board", hotelId] });
    },
  });
  const err = mut.error instanceof ApiError ? mut.error.message : mut.error ? "Couldn't add." : null;
  return (
    <form
      className="flex flex-wrap items-end gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        if (typeId && number.trim()) mut.mutate();
      }}
    >
      <div className="w-40">
        <Field label="Type" htmlFor="rtype">
          <Select id="rtype" value={typeId} onChange={(e) => setTypeId(e.target.value)}>
            <option value="" disabled>
              {typeOptions.length ? "Select" : "Add a type first"}
            </option>
            {typeOptions.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </Select>
        </Field>
      </div>
      <div className="w-24">
        <Field label="Room #" htmlFor="rnum">
          <Input id="rnum" placeholder="101" value={number} onChange={(e) => setNumber(e.target.value)} />
        </Field>
      </div>
      <div className="w-20">
        <Field label="Floor" htmlFor="rfloor">
          <Input id="rfloor" inputMode="numeric" placeholder="1" value={floor} onChange={(e) => setFloor(e.target.value)} />
        </Field>
      </div>
      <Button type="submit" loading={mut.isPending} disabled={!typeId || !number.trim()}>
        Add
      </Button>
      {err && <Banner tone="error">{err}</Banner>}
    </form>
  );
}

export function HotelRooms({ hotelId, canManage }: { hotelId: string; canManage: boolean }) {
  const types = useQuery({ queryKey: ["room-types", hotelId], queryFn: () => listRoomTypes(hotelId), enabled: !!hotelId });
  const rooms = useQuery({ queryKey: ["rooms", hotelId], queryFn: () => listRooms(hotelId), enabled: !!hotelId });

  const typeOptions = (types.data?.items ?? []).map((t) => ({ id: t.id, name: t.name }));
  const typeName = new Map(typeOptions.map((t) => [t.id, t.name]));
  const roomList = (rooms.data?.items ?? []).slice().sort((a, b) =>
    a.room_number.localeCompare(b.room_number, undefined, { numeric: true }),
  );

  return (
    <div className="space-y-6">
      <Card>
        <h3 className="text-sm font-semibold text-slate-700">Room types</h3>
        {canManage && (
          <div className="mt-3">
            <RoomTypeForm hotelId={hotelId} />
          </div>
        )}
        <div className="mt-4">
          {types.isLoading ? (
            <Spinner />
          ) : typeOptions.length === 0 ? (
            <p className="text-sm text-slate-400">No room types yet.</p>
          ) : (
            <ul className="divide-y divide-slate-100">
              {(types.data?.items ?? []).map((t) => (
                <li key={t.id} className="flex items-center justify-between py-2 text-sm">
                  <span className="text-slate-700">
                    {t.name}
                    {t.bed_type && (
                      <span className="ml-2 rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-500">
                        {BED_TYPE_LABELS[t.bed_type as BedType] ?? t.bed_type}
                      </span>
                    )}
                  </span>
                  <span className="tabular-nums text-slate-500">{formatMoney(t.base_price)}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </Card>

      <Card>
        <h3 className="text-sm font-semibold text-slate-700">
          Rooms
          {rooms.data && <span className="ml-2 text-xs text-slate-400">{rooms.data.total}</span>}
        </h3>
        {canManage && (
          <div className="mt-3">
            <RoomForm hotelId={hotelId} typeOptions={typeOptions} />
          </div>
        )}
        <div className="mt-4">
          {rooms.isLoading ? (
            <Spinner />
          ) : roomList.length === 0 ? (
            <p className="text-sm text-slate-400">No rooms yet.</p>
          ) : (
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
              {roomList.map((r) => (
                <div key={r.id} className="rounded-md border border-slate-200 px-3 py-2 text-sm">
                  <div className="font-medium text-slate-800">Room {r.room_number}</div>
                  <div className="text-xs text-slate-400">
                    {typeName.get(r.room_type_id) ?? "—"}
                    {r.floor != null ? ` · Floor ${r.floor}` : ""}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </Card>
    </div>
  );
}
