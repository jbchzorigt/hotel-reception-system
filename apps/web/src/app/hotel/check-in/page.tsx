"use client";

import { useRouter } from "next/navigation";

import { HotelPicker, useActiveHotel } from "@/components/HotelPicker";
import { ApiError, clearToken } from "@/lib/api";
import { Banner, Button, PageHeader } from "@/components/ui";
import { RegisterForm } from "./RegisterForm";
import { InHouseList } from "./InHouseList";

export default function CheckInPage() {
  const { hotelId, hotels, isLoading, isError, error, select } = useActiveHotel();
  const router = useRouter();

  // A 401 here means the stored token is invalid/expired (e.g. left over from an
  // earlier session). Clear it and send the user back to sign in.
  const unauthorized = error instanceof ApiError && error.status === 401;

  function resetSession() {
    clearToken();
    if (typeof window !== "undefined") window.localStorage.removeItem("hp_hotel_id");
    router.replace("/login");
  }

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader
        eyebrow="Reception"
        title="Check-in"
        description="Register a guest and check them into a room."
        actions={
          !isError && (
            <HotelPicker hotelId={hotelId} hotels={hotels} isLoading={isLoading} onSelect={select} />
          )
        }
      />

      {isError ? (
        <Banner tone="error">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>
              {unauthorized
                ? "Your session has expired or is invalid. Please sign in again."
                : "Couldn't load your hotels. Check that the API is running and try again."}
            </span>
            {unauthorized && (
              <Button variant="secondary" onClick={resetSession}>
                Sign in again
              </Button>
            )}
          </div>
        </Banner>
      ) : !isLoading && hotels.length === 0 ? (
        <Banner tone="info">Your account isn&apos;t assigned to any hotel yet.</Banner>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {hotelId && <RegisterForm hotelId={hotelId} />}
          {hotelId && <InHouseList hotelId={hotelId} />}
        </div>
      )}
    </div>
  );
}
