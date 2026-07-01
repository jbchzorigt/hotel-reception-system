"use client";
import { RouteGuard } from "@/components/RouteGuard";
import { CleanerLayout } from "@/components/layouts/CleanerLayout";
import { CLEANER_ROLES } from "@/lib/auth";

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <RouteGuard allow={CLEANER_ROLES}>
      <CleanerLayout>{children}</CleanerLayout>
    </RouteGuard>
  );
}
