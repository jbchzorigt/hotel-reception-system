"use client";

import { PageHeader } from "@/components/ui";
import { CreateOwnerForm } from "./CreateOwnerForm";
import { OwnersList } from "./OwnersList";

export default function OwnersPage() {
  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader
        eyebrow="Platform"
        title="Owners"
        description="Register hotel owners and manage their tenant lifecycle."
      />
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <CreateOwnerForm />
        <OwnersList />
      </div>
    </div>
  );
}
