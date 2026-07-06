"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError } from "@/lib/api";
import {
  OWNER_STATUS_STYLE,
  TENANT_STATUS_STYLE,
  activateOwner,
  listOwners,
  ownerName,
  provisionOwnerAdmin,
  suspendOwner,
  type Owner,
} from "@/lib/platform";
import { Banner, Button, Card, Spinner } from "@/components/ui";
import { cn } from "@/lib/utils";

function OwnerRow({ owner }: { owner: Owner }) {
  const qc = useQueryClient();
  const invalidate = () => qc.invalidateQueries({ queryKey: ["owners"] });
  const [cred, setCred] = useState<{ email: string; password: string } | null>(null);

  const activate = useMutation({ mutationFn: () => activateOwner(owner.id), onSuccess: invalidate });
  const suspend = useMutation({ mutationFn: () => suspendOwner(owner.id), onSuccess: invalidate });
  const provision = useMutation({
    mutationFn: () => provisionOwnerAdmin(owner.id),
    onSuccess: (r) => setCred({ email: r.user.email, password: r.temporary_password }),
  });
  const busy = activate.isPending || suspend.isPending || provision.isPending;

  const provisionErr =
    provision.error instanceof ApiError
      ? provision.error.status === 409
        ? "An admin login already exists for this owner."
        : provision.error.message
      : provision.error
        ? "Couldn't create the login."
        : null;

  return (
    <li className="px-5 py-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span className="truncate text-sm font-medium text-slate-800">{ownerName(owner)}</span>
            <span
              className={cn("rounded px-2 py-0.5 text-xs font-medium", OWNER_STATUS_STYLE[owner.status])}
            >
              {owner.status}
            </span>
            {owner.tenant_account && (
              <span
                className={cn(
                  "rounded px-2 py-0.5 text-[11px] font-medium",
                  TENANT_STATUS_STYLE[owner.tenant_account.status],
                )}
                title="Tenant status"
              >
                tenant: {owner.tenant_account.status}
              </span>
            )}
          </div>
          <div className="truncate text-xs text-slate-400">
            {owner.owner_type} · {owner.email} · {owner.phone}
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          {owner.status !== "active" && (
            <Button variant="secondary" loading={activate.isPending} disabled={busy} onClick={() => activate.mutate()}>
              Activate
            </Button>
          )}
          <Button variant="secondary" loading={provision.isPending} disabled={busy} onClick={() => provision.mutate()}>
            Create login
          </Button>
          {owner.status !== "suspended" && (
            <Button variant="ghost" loading={suspend.isPending} disabled={busy} onClick={() => suspend.mutate()}>
              Suspend
            </Button>
          )}
        </div>
      </div>

      {cred && (
        <div className="mt-3">
          <Banner tone="success">
            Admin login created — share these once, then have them change it:
            <div className="mt-2 rounded bg-white/60 px-3 py-2 font-mono text-xs text-slate-800">
              <div>email: {cred.email}</div>
              <div>password: {cred.password}</div>
            </div>
          </Banner>
        </div>
      )}
      {provisionErr && (
        <div className="mt-3">
          <Banner tone="error">{provisionErr}</Banner>
        </div>
      )}
    </li>
  );
}

export function OwnersList() {
  const q = useQuery({ queryKey: ["owners"], queryFn: () => listOwners() });

  return (
    <Card className="p-0">
      <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
        <h2 className="text-sm font-semibold text-slate-700">
          Owners
          {q.data && (
            <span className="ml-2 text-xs font-normal tabular-nums text-slate-400">{q.data.total}</span>
          )}
        </h2>
        {q.isFetching && <Spinner />}
      </div>

      {q.isError ? (
        <div className="p-5">
          <Banner tone="error">Couldn&apos;t load owners.</Banner>
        </div>
      ) : q.isLoading ? (
        <div className="flex items-center gap-2 px-5 py-10 text-sm text-slate-400">
          <Spinner /> Loading…
        </div>
      ) : (q.data?.items.length ?? 0) === 0 ? (
        <div className="px-5 py-10 text-center text-sm text-slate-400">No owners yet.</div>
      ) : (
        <ul className="divide-y divide-slate-100">
          {q.data!.items.map((o) => (
            <OwnerRow key={o.id} owner={o} />
          ))}
        </ul>
      )}
    </Card>
  );
}
