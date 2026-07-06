"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError } from "@/lib/api";
import type { Hotel } from "@/lib/hotels";
import {
  CREATABLE_ROLE_LABELS,
  createTenantUser,
  type CreatableRole,
} from "@/lib/tenantUsers";
import { Banner, Button, Card, Field, Input, Select } from "@/components/ui";

const ROLE_ORDER: CreatableRole[] = ["reception", "cleaner", "manager", "admin"];

export function CreateStaffForm({ hotels }: { hotels: Hotel[] }) {
  const qc = useQueryClient();
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState<CreatableRole>("reception");
  const [hotelIds, setHotelIds] = useState<string[]>(hotels[0] ? [hotels[0].id] : []);
  const [cred, setCred] = useState<{ email: string; password: string } | null>(null);

  const mut = useMutation({
    mutationFn: () =>
      createTenantUser({
        email: email.trim(),
        full_name: fullName.trim(),
        role,
        hotel_ids: hotelIds,
      }),
    onSuccess: (r) => {
      setCred({ email: r.user.email, password: r.temporary_password });
      setEmail("");
      setFullName("");
      setHotelIds(hotels[0] ? [hotels[0].id] : []);
      qc.invalidateQueries({ queryKey: ["tenant-users"] });
    },
  });

  function toggleHotel(id: string) {
    setHotelIds((cur) => (cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id]));
  }

  // Operational roles work at specific hotels; admin is tenant-wide.
  const needsHotel = role !== "admin";
  const disabled = !email.trim() || !fullName.trim() || (needsHotel && hotelIds.length === 0);
  const err =
    mut.error instanceof ApiError
      ? mut.error.status === 409
        ? "That email is already in use."
        : mut.error.message
      : mut.error
        ? "Couldn't create the account."
        : null;

  return (
    <Card>
      <h2 className="text-sm font-semibold text-slate-700">Add staff account</h2>
      <p className="mb-4 mt-0.5 text-xs text-slate-400">
        Creates a login and shows a temporary password once — share it, then have them change it.
      </p>

      {cred && (
        <div className="mb-4">
          <Banner tone="success">
            Account created:
            <div className="mt-2 rounded bg-white/60 px-3 py-2 font-mono text-xs text-slate-800">
              <div>email: {cred.email}</div>
              <div>password: {cred.password}</div>
            </div>
          </Banner>
        </div>
      )}
      {err && (
        <div className="mb-4">
          <Banner tone="error">{err}</Banner>
        </div>
      )}

      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          setCred(null);
          if (!disabled) mut.mutate();
        }}
      >
        <Field label="Full name" htmlFor="fullname" required>
          <Input id="fullname" value={fullName} onChange={(e) => setFullName(e.target.value)} />
        </Field>
        <Field label="Email" htmlFor="email" required>
          <Input id="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field label="Role" htmlFor="role" required>
          <Select id="role" value={role} onChange={(e) => setRole(e.target.value as CreatableRole)}>
            {ROLE_ORDER.map((r) => (
              <option key={r} value={r}>
                {CREATABLE_ROLE_LABELS[r]}
              </option>
            ))}
          </Select>
        </Field>

        {needsHotel && hotels.length === 0 && (
          <Banner tone="info">
            Create a hotel first on <b>Hotels &amp; rooms</b>, then you can assign reception and
            housekeeping accounts to it.
          </Banner>
        )}
        {needsHotel && hotels.length > 0 && (
          <Field label="Assigned hotels" htmlFor="hotels" required>
            <div className="space-y-1">
              {hotels.map((h) => (
                <label key={h.id} className="flex items-center gap-2 text-sm text-slate-600">
                  <input
                    type="checkbox"
                    className="h-4 w-4 rounded border-slate-300"
                    checked={hotelIds.includes(h.id)}
                    onChange={() => toggleHotel(h.id)}
                  />
                  {h.name}
                </label>
              ))}
            </div>
          </Field>
        )}

        <Button type="submit" loading={mut.isPending} disabled={disabled}>
          Create account
        </Button>
      </form>
    </Card>
  );
}
