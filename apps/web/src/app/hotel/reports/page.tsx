"use client";

import { HotelPicker, useActiveHotel } from "@/components/HotelPicker";
import { useAuth } from "@/context/AuthContext";
import { REPORT_FINANCIAL_ROLES, REPORT_OPERATIONAL_ROLES, roleIn } from "@/lib/auth";
import { Banner, PageHeader } from "@/components/ui";
import { FinancialReports } from "./FinancialReports";
import { OperationalReports } from "./OperationalReports";

export default function ReportsPage() {
  const { hotelId, hotels, isLoading, isError, select } = useActiveHotel();
  const { user } = useAuth();

  const canFinancial = roleIn(user?.role, REPORT_FINANCIAL_ROLES);
  const canOperational = roleIn(user?.role, REPORT_OPERATIONAL_ROLES);

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader
        eyebrow="Management"
        title="Reports"
        description="Revenue, occupancy, minibar, and housekeeping."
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
      ) : !canFinancial && !canOperational ? (
        <Banner tone="info">You don&apos;t have access to reports.</Banner>
      ) : (
        hotelId && (
          <div className="space-y-8">
            {canFinancial && <FinancialReports hotelId={hotelId} />}
            {canOperational && <OperationalReports hotelId={hotelId} />}
          </div>
        )
      )}
    </div>
  );
}
