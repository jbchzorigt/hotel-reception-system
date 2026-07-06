"use client";

import { HotelPicker, useActiveHotel } from "@/components/HotelPicker";
import { useAuth } from "@/context/AuthContext";
import { MINIBAR_CONSUME_ROLES, MINIBAR_MANAGE_ROLES, roleIn } from "@/lib/auth";
import { Banner, PageHeader } from "@/components/ui";
import { ChargeGuest } from "./ChargeGuest";
import { ItemsPanel } from "./ItemsPanel";
import { RoomMinibarPanel } from "./RoomMinibarPanel";

export default function MinibarPage() {
  const { hotelId, hotels, isLoading, isError, select } = useActiveHotel();
  const { user } = useAuth();

  const canConsume = roleIn(user?.role, MINIBAR_CONSUME_ROLES);
  const canManage = roleIn(user?.role, MINIBAR_MANAGE_ROLES);

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader
        eyebrow="Reception"
        title="Minibar"
        description="Charge consumptions and manage the item list."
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
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {hotelId && <ItemsPanel hotelId={hotelId} canManage={canManage} />}
          {hotelId && canManage && <RoomMinibarPanel hotelId={hotelId} />}
          {hotelId && canConsume && <ChargeGuest hotelId={hotelId} />}
        </div>
      )}
    </div>
  );
}
