"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { useAuth } from "@/context/AuthContext";
import { HOTEL_CREATE_ROLES, ROOM_MANAGE_ROLES, roleIn } from "@/lib/auth";
import { ApiError } from "@/lib/api";
import { createHotel, listHotels } from "@/lib/hotels";
import { Banner, Button, Card, Field, Input, PageHeader, Spinner } from "@/components/ui";
import { cn } from "@/lib/utils";
import { HotelRooms } from "./HotelRooms";

function CreateHotelForm() {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [city, setCity] = useState("");
  const mut = useMutation({
    mutationFn: () => createHotel({ name: name.trim(), city: city.trim() || undefined }),
    onSuccess: () => {
      setName("");
      setCity("");
      qc.invalidateQueries({ queryKey: ["hotels"] });
    },
  });
  const err = mut.error instanceof ApiError ? mut.error.message : mut.error ? "Couldn't create hotel." : null;
  return (
    <Card>
      <h2 className="text-sm font-semibold text-slate-700">New hotel</h2>
      <form
        className="mt-3 space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (name.trim()) mut.mutate();
        }}
      >
        <Field label="Hotel name" htmlFor="hname" required>
          <Input id="hname" value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        <Field label="City" htmlFor="hcity">
          <Input id="hcity" value={city} onChange={(e) => setCity(e.target.value)} />
        </Field>
        {err && <Banner tone="error">{err}</Banner>}
        <Button type="submit" loading={mut.isPending} disabled={!name.trim()}>
          Create hotel
        </Button>
      </form>
    </Card>
  );
}

export default function HotelsPage() {
  const { user } = useAuth();
  const canCreateHotel = roleIn(user?.role, HOTEL_CREATE_ROLES);
  const canManageRooms = roleIn(user?.role, ROOM_MANAGE_ROLES);

  const q = useQuery({ queryKey: ["hotels"], queryFn: listHotels });
  const hotels = q.data?.items ?? [];
  const [selected, setSelected] = useState<string>("");

  useEffect(() => {
    if (!selected && hotels.length) setSelected(hotels[0].id);
  }, [hotels, selected]);

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader
        eyebrow="Administration"
        title="Hotels & rooms"
        description="Set up your hotels, room types, and rooms."
      />

      {q.isError ? (
        <Banner tone="error">Couldn&apos;t load hotels. Try signing in again.</Banner>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-[18rem_1fr]">
          <div className="space-y-4">
            {canCreateHotel && <CreateHotelForm />}
            <Card className="p-0">
              <div className="border-b border-slate-100 px-4 py-3 text-sm font-semibold text-slate-700">
                Hotels {q.data && <span className="text-xs text-slate-400">{hotels.length}</span>}
              </div>
              {q.isLoading ? (
                <div className="flex items-center gap-2 px-4 py-6 text-sm text-slate-400">
                  <Spinner /> Loading…
                </div>
              ) : hotels.length === 0 ? (
                <div className="px-4 py-6 text-sm text-slate-400">
                  No hotels yet. {canCreateHotel ? "Create one to get started." : ""}
                </div>
              ) : (
                <ul>
                  {hotels.map((h) => (
                    <li key={h.id}>
                      <button
                        onClick={() => setSelected(h.id)}
                        className={cn(
                          "w-full px-4 py-2 text-left text-sm transition",
                          h.id === selected ? "bg-indigo-50 font-medium text-indigo-700" : "text-slate-600 hover:bg-slate-50",
                        )}
                      >
                        {h.name}
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>

          <div>
            {selected ? (
              <HotelRooms hotelId={selected} canManage={canManageRooms} />
            ) : (
              <Card className="py-16 text-center text-sm text-slate-400">
                {hotels.length ? "Select a hotel." : "Create a hotel to add rooms."}
              </Card>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
