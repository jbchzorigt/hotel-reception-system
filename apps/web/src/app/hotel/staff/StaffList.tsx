"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ROLE_LABELS } from "@/lib/auth";
import { deactivateTenantUser, listTenantUsers, type TenantUser } from "@/lib/tenantUsers";
import { Banner, Button, Card, Spinner } from "@/components/ui";
import { cn } from "@/lib/utils";

function StaffRow({ user, canManage }: { user: TenantUser; canManage: boolean }) {
  const qc = useQueryClient();
  const deactivate = useMutation({
    mutationFn: () => deactivateTenantUser(user.id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["tenant-users"] }),
  });

  return (
    <li className="flex flex-wrap items-center justify-between gap-3 px-5 py-3">
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <span className="truncate text-sm font-medium text-slate-800">{user.full_name}</span>
          <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
            {ROLE_LABELS[user.role]}
          </span>
          {!user.is_active && (
            <span className="rounded bg-rose-100 px-2 py-0.5 text-xs font-medium text-rose-700">
              inactive
            </span>
          )}
        </div>
        <div className="truncate text-xs text-slate-400">
          {user.email}
          {user.hotel_access.length > 0 && ` · ${user.hotel_access.length} hotel(s)`}
        </div>
      </div>
      {canManage && user.is_active && (
        <Button
          variant="ghost"
          loading={deactivate.isPending}
          onClick={() => deactivate.mutate()}
        >
          Deactivate
        </Button>
      )}
    </li>
  );
}

export function StaffList({ canManage }: { canManage: boolean }) {
  const q = useQuery({ queryKey: ["tenant-users"], queryFn: () => listTenantUsers() });
  const users = (q.data?.items ?? []).filter((u) => u.role !== "tenant_super_admin");

  return (
    <Card className="p-0">
      <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
        <h2 className="text-sm font-semibold text-slate-700">
          Staff
          {q.data && (
            <span className="ml-2 text-xs font-normal tabular-nums text-slate-400">
              {users.length}
            </span>
          )}
        </h2>
        {q.isFetching && <Spinner />}
      </div>

      {q.isError ? (
        <div className="p-5">
          <Banner tone="error">Couldn&apos;t load staff.</Banner>
        </div>
      ) : q.isLoading ? (
        <div className="flex items-center gap-2 px-5 py-10 text-sm text-slate-400">
          <Spinner /> Loading…
        </div>
      ) : users.length === 0 ? (
        <div className="px-5 py-10 text-center text-sm text-slate-400">No staff accounts yet.</div>
      ) : (
        <ul className={cn("divide-y divide-slate-100")}>
          {users.map((u) => (
            <StaffRow key={u.id} user={u} canManage={canManage} />
          ))}
        </ul>
      )}
    </Card>
  );
}
