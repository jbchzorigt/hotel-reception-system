"use client";

import { useQuery } from "@tanstack/react-query";

import { TENANT_STATUS_STYLE, ownerName, type Owner } from "@/lib/platform";
import { SUBSCRIPTION_STATUS_STYLE, getSubscriptionStatus } from "@/lib/subscriptions";
import { Spinner } from "@/components/ui";
import { cn } from "@/lib/utils";

function fmtDate(iso: string | null): string {
  return iso ? new Date(iso).toLocaleDateString() : "—";
}

export function TenantRow({ owner }: { owner: Owner }) {
  const tenant = owner.tenant_account;
  const sub = useQuery({
    queryKey: ["subscription-status", tenant?.id],
    queryFn: () => getSubscriptionStatus(tenant!.id),
    enabled: !!tenant,
  });

  return (
    <li className="flex flex-wrap items-center justify-between gap-3 px-5 py-3">
      <div className="min-w-0">
        <div className="truncate text-sm font-medium text-slate-800">{ownerName(owner)}</div>
        <div className="truncate text-xs text-slate-400">{owner.email}</div>
      </div>
      <div className="flex shrink-0 items-center gap-2">
        {tenant && (
          <span
            className={cn(
              "rounded px-2 py-1 text-xs font-medium",
              TENANT_STATUS_STYLE[tenant.status],
            )}
          >
            tenant: {tenant.status}
          </span>
        )}
        {sub.isLoading ? (
          <Spinner />
        ) : sub.data?.has_subscription && sub.data.status ? (
          <span
            className={cn(
              "rounded px-2 py-1 text-xs font-medium",
              SUBSCRIPTION_STATUS_STYLE[sub.data.status],
            )}
            title={sub.data.is_active ? `Active until ${fmtDate(sub.data.ends_at)}` : undefined}
          >
            {sub.data.is_active ? `active · until ${fmtDate(sub.data.ends_at)}` : sub.data.status}
          </span>
        ) : (
          <span className="rounded bg-slate-100 px-2 py-1 text-xs font-medium text-slate-500">
            no subscription
          </span>
        )}
      </div>
    </li>
  );
}
