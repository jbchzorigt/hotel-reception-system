"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { ApiError } from "@/lib/api";
import { GUEST_SOURCE_LABELS, checkIn, lookupCitizen, registerGuest, type GuestSource } from "@/lib/guests";
import { listRooms } from "@/lib/rooms";
import { Banner, Button, Card, Field, Input, Select } from "@/components/ui";

const schema = z.object({
  registry_number: z.string().trim().min(1, "Registry number is required").max(128),
  first_name: z.string().trim().max(128).optional(),
  last_name: z.string().trim().max(128).optional(),
  phone: z.string().trim().max(64).optional(),
  room_id: z.string().uuid("Select a room"),
  source: z.enum(["walk_in", "booking"]),
  check_in_now: z.boolean(),
});

type FormValues = z.infer<typeof schema>;

export function RegisterForm({ hotelId }: { hotelId: string }) {
  const qc = useQueryClient();
  const [ok, setOk] = useState<string | null>(null);

  const rooms = useQuery({
    queryKey: ["rooms", hotelId],
    queryFn: () => listRooms(hotelId),
    enabled: !!hotelId,
  });

  const {
    register,
    handleSubmit,
    reset,
    setValue,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { source: "walk_in", check_in_now: true },
  });

  // ХУР lookup: resolve the registry number to the citizen's name on blur.
  const [hur, setHur] = useState<
    { state: "idle" } | { state: "loading" } | { state: "found"; name: string } | { state: "notfound" } | { state: "error" }
  >({ state: "idle" });

  async function lookupFromHur(raw: string) {
    const registry = raw.trim();
    if (!registry) return;
    setHur({ state: "loading" });
    try {
      const res = await lookupCitizen(registry);
      if (res.found) {
        setValue("last_name", res.last_name ?? "");
        setValue("first_name", res.first_name ?? "");
        setHur({ state: "found", name: `${res.last_name ?? ""} ${res.first_name ?? ""}`.trim() });
      } else {
        setHur({ state: "notfound" });
      }
    } catch {
      setHur({ state: "error" });
    }
  }

  const mutation = useMutation({
    mutationFn: async (values: FormValues) => {
      const reg = await registerGuest(hotelId, {
        registry_number: values.registry_number,
        room_id: values.room_id,
        source: values.source as GuestSource,
        first_name: values.first_name || undefined,
        last_name: values.last_name || undefined,
        phone: values.phone || undefined,
      });
      if (values.check_in_now) await checkIn(reg.id);
      return { reg, checkedIn: values.check_in_now };
    },
    onSuccess: ({ reg, checkedIn }) => {
      setOk(
        `${reg.guest.registry_masked} registered${checkedIn ? " and checked in" : ""}.`,
      );
      reset({ source: "walk_in", check_in_now: true });
      setHur({ state: "idle" });
      qc.invalidateQueries({ queryKey: ["stays", hotelId] });
      qc.invalidateQueries({ queryKey: ["room-board", hotelId] });
    },
  });

  const err = mutation.error;
  const errorMsg =
    err instanceof ApiError
      ? err.status === 403
        ? "You don't have permission to register guests at this hotel."
        : err.message
      : err
        ? "Something went wrong. Please try again."
        : null;

  // Available rooms: active and not currently occupied (occupied stays selectable
  // but flagged, in case of a correction).
  const roomOptions = (rooms.data?.items ?? [])
    .filter((r) => r.operational_status === "active")
    .sort((a, b) => a.room_number.localeCompare(b.room_number, undefined, { numeric: true }));

  return (
    <Card>
      <h2 className="text-sm font-semibold text-slate-700">Register a guest</h2>
      <p className="mb-4 mt-0.5 text-xs text-slate-400">
        The registry number is encrypted at rest — only the last digits are ever shown back.
      </p>

      {ok && (
        <div className="mb-4">
          <Banner tone="success">{ok}</Banner>
        </div>
      )}
      {errorMsg && (
        <div className="mb-4">
          <Banner tone="error">{errorMsg}</Banner>
        </div>
      )}

      <form
        onSubmit={handleSubmit((v) => {
          setOk(null);
          mutation.mutate(v);
        })}
        className="space-y-4"
      >
        <Field
          label="Registry number"
          htmlFor="registry_number"
          required
          error={errors.registry_number?.message}
          hint={
            hur.state === "loading"
              ? "Looking up in ХУР…"
              : hur.state === "found"
                ? `ХУР: ${hur.name} — names filled in automatically.`
                : hur.state === "notfound"
                  ? "Not found in ХУР — enter the name manually."
                  : hur.state === "error"
                    ? "ХУР lookup unavailable — enter the name manually."
                    : undefined
          }
        >
          <Input
            id="registry_number"
            autoComplete="off"
            placeholder="АА00112233"
            {...register("registry_number", { onBlur: (e) => lookupFromHur(e.target.value) })}
          />
        </Field>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Field label="First name" htmlFor="first_name" error={errors.first_name?.message}>
            <Input id="first_name" {...register("first_name")} />
          </Field>
          <Field label="Last name" htmlFor="last_name" error={errors.last_name?.message}>
            <Input id="last_name" {...register("last_name")} />
          </Field>
        </div>

        <Field label="Phone" htmlFor="phone" error={errors.phone?.message}>
          <Input id="phone" inputMode="tel" placeholder="+976…" {...register("phone")} />
        </Field>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Field
            label="Room"
            htmlFor="room_id"
            required
            error={errors.room_id?.message}
            hint={rooms.isError ? "Couldn't load rooms." : undefined}
          >
            <Select id="room_id" defaultValue="" {...register("room_id")}>
              <option value="" disabled>
                {rooms.isLoading ? "Loading rooms…" : "Select a room"}
              </option>
              {roomOptions.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.room_number}
                  {r.floor != null ? ` · Floor ${r.floor}` : ""}
                  {r.occupancy_status === "occupied" ? " · occupied" : ""}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Source" htmlFor="source" required>
            <Select id="source" {...register("source")}>
              {(Object.keys(GUEST_SOURCE_LABELS) as GuestSource[]).map((s) => (
                <option key={s} value={s}>
                  {GUEST_SOURCE_LABELS[s]}
                </option>
              ))}
            </Select>
          </Field>
        </div>

        <label className="flex items-center gap-2 text-sm text-slate-600">
          <input type="checkbox" className="h-4 w-4 rounded border-slate-300" {...register("check_in_now")} />
          Check in immediately after registering
        </label>

        <div className="pt-1">
          <Button type="submit" loading={mutation.isPending}>
            Register guest
          </Button>
        </div>
      </form>
    </Card>
  );
}
