"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";

import { listOwners, ownerName, type Owner } from "@/lib/platform";
import { Select, Spinner } from "@/components/ui";

/**
 * Owner picker for platform screens. Tenants are derived from owners (each owner
 * has exactly one tenant account), so this doubles as a tenant selector.
 */
export function useOwners() {
  const q = useQuery({ queryKey: ["owners"], queryFn: () => listOwners() });
  return { owners: q.data?.items ?? [], isLoading: q.isLoading, isError: q.isError };
}

export function OwnerSelect({
  owners,
  isLoading,
  value,
  onChange,
  label = "Owner",
}: {
  owners: Owner[];
  isLoading: boolean;
  value: string;
  onChange: (owner: Owner) => void;
  label?: string;
}) {
  // Default to the first owner once loaded.
  useEffect(() => {
    if (!value && owners.length) onChange(owners[0]);
  }, [owners, value, onChange]);

  if (isLoading) {
    return (
      <div className="flex items-center gap-2 text-sm text-slate-400">
        <Spinner /> Loading owners…
      </div>
    );
  }
  if (owners.length === 0) {
    return <span className="text-sm text-slate-400">No owners yet.</span>;
  }

  return (
    <label className="flex items-center gap-2 text-sm text-slate-500">
      <span className="hidden sm:inline">{label}</span>
      <Select
        value={value}
        onChange={(e) => {
          const o = owners.find((x) => x.id === e.target.value);
          if (o) onChange(o);
        }}
        className="w-auto min-w-[14rem]"
      >
        {owners.map((o) => (
          <option key={o.id} value={o.id}>
            {ownerName(o)}
          </option>
        ))}
      </Select>
    </label>
  );
}
