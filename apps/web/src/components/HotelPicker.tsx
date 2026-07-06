"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { getHotelId, setHotelId as persistHotelId, getToken } from "@/lib/api";
import { listHotels, type Hotel } from "@/lib/hotels";
import { Select, Spinner } from "@/components/ui";

/**
 * Active-hotel selection for reception screens. Loads the user's hotels, keeps the
 * choice in localStorage, and defaults to the first hotel when none is stored.
 */
export function useActiveHotel() {
  const [hotelId, setHotelId] = useState("");
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    setHotelId(getHotelId());
    setHydrated(true);
  }, []);

  const query = useQuery({
    queryKey: ["hotels"],
    queryFn: listHotels,
    enabled: hydrated && !!getToken(),
  });

  const hotels = query.data?.items ?? [];

  // Default to the first hotel once loaded if nothing is selected (or the stored
  // id is no longer accessible to this user).
  useEffect(() => {
    if (!hotels.length) return;
    const valid = hotels.some((h) => h.id === hotelId);
    if (!hotelId || !valid) {
      const next = hotels[0].id;
      persistHotelId(next);
      setHotelId(next);
    }
  }, [hotels, hotelId]);

  function select(id: string) {
    persistHotelId(id);
    setHotelId(id);
  }

  return {
    hotelId,
    hotels,
    isLoading: query.isLoading,
    isError: query.isError,
    error: query.error,
    select,
  };
}

export function HotelPicker({
  hotelId,
  hotels,
  isLoading,
  onSelect,
}: {
  hotelId: string;
  hotels: Hotel[];
  isLoading: boolean;
  onSelect: (id: string) => void;
}) {
  if (isLoading) {
    return (
      <div className="flex items-center gap-2 text-sm text-slate-400">
        <Spinner /> Loading hotels…
      </div>
    );
  }
  if (hotels.length === 0) {
    return <span className="text-sm text-slate-400">No hotels assigned to your account.</span>;
  }
  if (hotels.length === 1) {
    return <span className="text-sm font-medium text-slate-700">{hotels[0].name}</span>;
  }
  return (
    <label className="flex items-center gap-2 text-sm text-slate-500">
      <span className="hidden sm:inline">Hotel</span>
      <Select
        value={hotelId}
        onChange={(e) => onSelect(e.target.value)}
        className="w-auto min-w-[12rem]"
      >
        {hotels.map((h) => (
          <option key={h.id} value={h.id}>
            {h.name}
          </option>
        ))}
      </Select>
    </label>
  );
}
