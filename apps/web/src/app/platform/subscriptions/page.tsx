"use client";

import { useState } from "react";

import { OwnerSelect, useOwners } from "@/components/OwnerSelect";
import { Banner, Card, PageHeader } from "@/components/ui";
import { ownerName, type Owner } from "@/lib/platform";
import { SubscriptionManager } from "./SubscriptionManager";

export default function SubscriptionsPage() {
  const { owners, isLoading, isError } = useOwners();
  const [owner, setOwner] = useState<Owner | null>(null);

  const tenantId = owner?.tenant_account?.id ?? null;

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader
        eyebrow="Platform"
        title="Subscriptions"
        description="Create and activate a tenant's subscription (mock QPay)."
        actions={
          !isError && (
            <OwnerSelect
              owners={owners}
              isLoading={isLoading}
              value={owner?.id ?? ""}
              onChange={setOwner}
            />
          )
        }
      />

      {isError ? (
        <Banner tone="error">Couldn&apos;t load owners. Try signing in again.</Banner>
      ) : !isLoading && owners.length === 0 ? (
        <Banner tone="info">Create an owner first on the Owners page.</Banner>
      ) : owner && !tenantId ? (
        <Banner tone="info">{ownerName(owner)} has no tenant account.</Banner>
      ) : (
        tenantId && <SubscriptionManager tenantId={tenantId} />
      )}
    </div>
  );
}
