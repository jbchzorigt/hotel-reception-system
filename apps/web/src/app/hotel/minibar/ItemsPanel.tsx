"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError } from "@/lib/api";
import { createItem, listItems } from "@/lib/minibar";
import { formatMoney } from "@/lib/money";
import { Banner, Button, Card, Field, Input, Spinner } from "@/components/ui";
import { cn } from "@/lib/utils";

function AddItemForm({ hotelId }: { hotelId: string }) {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [price, setPrice] = useState("");
  const [stock, setStock] = useState("0");

  const mut = useMutation({
    mutationFn: () =>
      createItem(hotelId, { name: name.trim(), price, stock_quantity: Number(stock) || 0 }),
    onSuccess: () => {
      setName("");
      setPrice("");
      setStock("0");
      qc.invalidateQueries({ queryKey: ["minibar-items", hotelId] });
    },
  });

  const err =
    mut.error instanceof ApiError ? mut.error.message : mut.error ? "Couldn't add the item." : null;

  return (
    <form
      className="space-y-4 border-t border-slate-100 p-5"
      onSubmit={(e) => {
        e.preventDefault();
        if (name.trim() && price) mut.mutate();
      }}
    >
      <h3 className="text-sm font-semibold text-slate-700">Add item</h3>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="sm:col-span-1">
          <Field label="Name" htmlFor="name" required>
            <Input id="name" value={name} onChange={(e) => setName(e.target.value)} />
          </Field>
        </div>
        <Field label="Price" htmlFor="price" required>
          <Input id="price" inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} />
        </Field>
        <Field label="Stock" htmlFor="stock">
          <Input id="stock" inputMode="numeric" value={stock} onChange={(e) => setStock(e.target.value)} />
        </Field>
      </div>
      {err && <Banner tone="error">{err}</Banner>}
      <Button type="submit" loading={mut.isPending} disabled={!name.trim() || !price}>
        Add item
      </Button>
    </form>
  );
}

export function ItemsPanel({ hotelId, canManage }: { hotelId: string; canManage: boolean }) {
  const items = useQuery({
    queryKey: ["minibar-items", hotelId],
    queryFn: () => listItems(hotelId),
    enabled: !!hotelId,
  });

  const list = (items.data?.items ?? []).slice().sort((a, b) => a.name.localeCompare(b.name));

  return (
    <Card className="p-0">
      <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
        <h2 className="text-sm font-semibold text-slate-700">
          Minibar items
          {items.data && (
            <span className="ml-2 text-xs font-normal tabular-nums text-slate-400">
              {items.data.total}
            </span>
          )}
        </h2>
        {items.isFetching && <Spinner />}
      </div>

      {items.isError ? (
        <div className="p-5">
          <Banner tone="error">Couldn&apos;t load minibar items.</Banner>
        </div>
      ) : items.isLoading ? (
        <div className="flex items-center gap-2 px-5 py-10 text-sm text-slate-400">
          <Spinner /> Loading…
        </div>
      ) : list.length === 0 ? (
        <div className="px-5 py-10 text-center text-sm text-slate-400">No items configured.</div>
      ) : (
        <ul className="divide-y divide-slate-100">
          {list.map((i) => (
            <li key={i.id} className="flex items-center justify-between gap-4 px-5 py-3">
              <div className="min-w-0">
                <div className="truncate text-sm font-medium text-slate-800">{i.name}</div>
                {i.description && (
                  <div className="truncate text-xs text-slate-400">{i.description}</div>
                )}
              </div>
              <div className="flex shrink-0 items-center gap-3">
                <span className="text-xs tabular-nums text-slate-400">Stock {i.stock_quantity}</span>
                <span className="text-sm font-semibold tabular-nums text-slate-800">
                  {formatMoney(i.price)}
                </span>
                <span
                  className={cn(
                    "rounded px-2 py-1 text-xs font-medium",
                    i.status === "active"
                      ? "bg-emerald-100 text-emerald-700"
                      : "bg-slate-100 text-slate-500",
                  )}
                >
                  {i.status}
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}

      {canManage && <AddItemForm hotelId={hotelId} />}
    </Card>
  );
}
