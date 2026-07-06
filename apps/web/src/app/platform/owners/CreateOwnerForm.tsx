"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { ApiError } from "@/lib/api";
import { createOwner, ownerName, type OwnerType } from "@/lib/platform";
import { Banner, Button, Card, Field, Input, Select } from "@/components/ui";

export function CreateOwnerForm() {
  const qc = useQueryClient();
  const [type, setType] = useState<OwnerType>("organization");
  const [orgName, setOrgName] = useState("");
  const [fullName, setFullName] = useState("");
  const [regNo, setRegNo] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [ok, setOk] = useState<string | null>(null);

  const mut = useMutation({
    mutationFn: () =>
      createOwner({
        owner_type: type,
        organization_name: type === "organization" ? orgName.trim() : undefined,
        individual_full_name: type === "individual" ? fullName.trim() : undefined,
        registration_number: regNo.trim() || undefined,
        phone: phone.trim(),
        email: email.trim(),
      }),
    onSuccess: (o) => {
      setOk(`${ownerName(o)} created (pending). Activate it to enable the tenant.`);
      setOrgName("");
      setFullName("");
      setRegNo("");
      setPhone("");
      setEmail("");
      qc.invalidateQueries({ queryKey: ["owners"] });
    },
  });

  const nameOk = type === "organization" ? orgName.trim() : fullName.trim();
  const disabled = !nameOk || !phone.trim() || !email.trim();
  const err =
    mut.error instanceof ApiError ? mut.error.message : mut.error ? "Couldn't create owner." : null;

  return (
    <Card>
      <h2 className="text-sm font-semibold text-slate-700">New owner</h2>
      <p className="mb-4 mt-0.5 text-xs text-slate-400">
        Creating an owner provisions its tenant account (pending until activated).
      </p>

      {ok && (
        <div className="mb-4">
          <Banner tone="success">{ok}</Banner>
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
          setOk(null);
          if (!disabled) mut.mutate();
        }}
      >
        <Field label="Owner type" htmlFor="type" required>
          <Select id="type" value={type} onChange={(e) => setType(e.target.value as OwnerType)}>
            <option value="organization">Organization</option>
            <option value="individual">Individual</option>
          </Select>
        </Field>

        {type === "organization" ? (
          <Field label="Organization name" htmlFor="org" required>
            <Input id="org" value={orgName} onChange={(e) => setOrgName(e.target.value)} />
          </Field>
        ) : (
          <Field label="Full name" htmlFor="fullname" required>
            <Input id="fullname" value={fullName} onChange={(e) => setFullName(e.target.value)} />
          </Field>
        )}

        <Field label="Registration number" htmlFor="regno">
          <Input id="regno" value={regNo} onChange={(e) => setRegNo(e.target.value)} />
        </Field>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Field label="Phone" htmlFor="phone" required>
            <Input id="phone" inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)} />
          </Field>
          <Field label="Email" htmlFor="email" required>
            <Input id="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
          </Field>
        </div>

        <Button type="submit" loading={mut.isPending} disabled={disabled}>
          Create owner
        </Button>
      </form>
    </Card>
  );
}
