"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError } from "@/lib/api";
import { checkMinibar, getRoomMinibar } from "@/lib/minibar";
import { Banner, Button, Spinner } from "@/components/ui";

/**
 * Housekeeping's minibar check. The cleaner sees what the room SHOULD contain
 * and reports how many of each product are missing (consumed). Reports go to
 * reception, who confirms them onto the guest's bill before final settlement.
 */
export function MinibarCheckSection({ roomId }: { roomId: string }) {
  const qc = useQueryClient();
  const [missing, setMissing] = useState<Record<string, number>>({});
  const [done, setDone] = useState<null | "full" | "reported">(null);

  const contents = useQuery({
    queryKey: ["room-minibar", roomId],
    queryFn: () => getRoomMinibar(roomId),
    enabled: !!roomId,
  });

  const mut = useMutation({
    mutationFn: (result: "full" | "missing_items") =>
      checkMinibar(roomId, {
        result,
        missing_items:
          result === "missing_items"
            ? Object.entries(missing)
                .filter(([, q]) => q > 0)
                .map(([item_id, quantity]) => ({ item_id, quantity }))
            : [],
      }),
    onSuccess: (_res, result) => {
      setDone(result === "full" ? "full" : "reported");
      qc.invalidateQueries({ queryKey: ["room-board"] });
      qc.invalidateQueries({ queryKey: ["room-minibar", roomId] });
    },
  });

  const err =
    mut.error instanceof ApiError ? mut.error.message : mut.error ? "Couldn't send the check." : null;

  const items = contents.data?.items ?? [];
  const missingCount = Object.values(missing).reduce((a, b) => a + b, 0);

  function setQty(itemId: string, max: number, raw: string) {
    const n = Math.max(0, Math.min(max, Number(raw) || 0));
    setMissing((m) => ({ ...m, [itemId]: n }));
  }

  if (done) {
    return (
      <div className="rounded-md border border-slate-200 bg-slate-50 p-4">
        <Banner tone={done === "full" ? "success" : "info"}>
          {done === "full"
            ? "Minibar marked full."
            : "Missing items reported — reception will add them to the guest's bill."}
        </Banner>
      </div>
    );
  }

  return (
    <div className="rounded-md border border-slate-200 bg-slate-50 p-4">
      <div className="mb-2 text-sm font-medium text-slate-700">Minibar check</div>

      {contents.isLoading ? (
        <div className="flex items-center gap-2 py-3 text-sm text-slate-400">
          <Spinner /> Loading contents…
        </div>
      ) : items.length === 0 ? (
        <p className="mb-3 text-xs text-slate-400">
          This room has no minibar products configured — just confirm it&apos;s in order.
        </p>
      ) : (
        <ul className="mb-3 divide-y divide-slate-200 rounded bg-white">
          {items.map((i) => (
            <li key={i.item_id} className="flex items-center justify-between gap-2 px-3 py-2 text-sm">
              <span className="text-slate-700">
                {i.name} <span className="text-xs text-slate-400">(should be {i.quantity})</span>
              </span>
              <label className="flex items-center gap-2 text-xs text-slate-500">
                missing
                <input
                  inputMode="numeric"
                  value={missing[i.item_id] ?? 0}
                  onChange={(e) => setQty(i.item_id, i.quantity, e.target.value)}
                  className="w-14 rounded border border-slate-300 px-2 py-1 text-center text-sm"
                />
              </label>
            </li>
          ))}
        </ul>
      )}

      {err && (
        <div className="mb-3">
          <Banner tone="error">{err}</Banner>
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        <Button
          variant="secondary"
          loading={mut.isPending && mut.variables === "full"}
          disabled={mut.isPending || missingCount > 0}
          onClick={() => mut.mutate("full")}
        >
          All full
        </Button>
        {items.length > 0 && (
          <Button
            loading={mut.isPending && mut.variables === "missing_items"}
            disabled={mut.isPending || missingCount === 0}
            onClick={() => mut.mutate("missing_items")}
          >
            Report {missingCount > 0 ? `${missingCount} missing` : "missing"}
          </Button>
        )}
      </div>
    </div>
  );
}
