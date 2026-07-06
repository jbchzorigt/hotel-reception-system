"use client";

import { HotelPicker, useActiveHotel } from "@/components/HotelPicker";
import { Banner, PageHeader } from "@/components/ui";
import { ShiftsPanel } from "./ShiftsPanel";

export default function ShiftsPage() {
  const { hotelId, hotels, isLoading, isError, select } = useActiveHotel();

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader
        eyebrow="Reception"
        title="Shifts"
        description="Open your shift, track tenders, and reconcile cash at close."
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
        hotelId && <ShiftsPanel hotelId={hotelId} />
      )}
    </div>
  );
}
