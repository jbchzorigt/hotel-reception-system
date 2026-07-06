"use client";

import { HotelPicker, useActiveHotel } from "@/components/HotelPicker";
import { useAuth } from "@/context/AuthContext";
import { STAFF_MANAGE_ROLES, STAFF_VIEW_ROLES, roleIn } from "@/lib/auth";
import { Banner, PageHeader } from "@/components/ui";
import { CreateStaffForm } from "./CreateStaffForm";
import { StaffList } from "./StaffList";

export default function StaffPage() {
  const { hotels, hotelId, isLoading, isError, select } = useActiveHotel();
  const { user } = useAuth();

  const canView = roleIn(user?.role, STAFF_VIEW_ROLES);
  const canManage = roleIn(user?.role, STAFF_MANAGE_ROLES);

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader
        eyebrow="Administration"
        title="Staff"
        description="Create and manage reception, housekeeping, and manager accounts."
        actions={
          canManage &&
          !isError && (
            <HotelPicker hotelId={hotelId} hotels={hotels} isLoading={isLoading} onSelect={select} />
          )
        }
      />

      {!canView ? (
        <Banner tone="info">You don&apos;t have access to staff management.</Banner>
      ) : isError ? (
        <Banner tone="error">Couldn&apos;t load your hotels. Try signing in again.</Banner>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {canManage && <CreateStaffForm hotels={hotels} />}
          <StaffList canManage={canManage} />
        </div>
      )}
    </div>
  );
}
