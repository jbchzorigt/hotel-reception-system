"use client";

import { useOwners } from "@/components/OwnerSelect";
import { Banner, Card, PageHeader, Spinner } from "@/components/ui";
import { TenantRow } from "./TenantRow";

export default function TenantsPage() {
  const { owners, isLoading, isError } = useOwners();

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader
        eyebrow="Platform"
        title="Tenants"
        description="Tenant accounts and their subscription status."
      />

      {isError ? (
        <Banner tone="error">Couldn&apos;t load tenants. Try signing in again.</Banner>
      ) : (
        <Card className="p-0">
          <div className="border-b border-slate-100 px-5 py-3">
            <h2 className="text-sm font-semibold text-slate-700">
              Tenant accounts
              {!isLoading && (
                <span className="ml-2 text-xs font-normal tabular-nums text-slate-400">
                  {owners.length}
                </span>
              )}
            </h2>
          </div>
          {isLoading ? (
            <div className="flex items-center gap-2 px-5 py-10 text-sm text-slate-400">
              <Spinner /> Loading…
            </div>
          ) : owners.length === 0 ? (
            <div className="px-5 py-10 text-center text-sm text-slate-400">
              No tenants yet. Create an owner on the Owners page.
            </div>
          ) : (
            <ul className="divide-y divide-slate-100">
              {owners.map((o) => (
                <TenantRow key={o.id} owner={o} />
              ))}
            </ul>
          )}
        </Card>
      )}
    </div>
  );
}
