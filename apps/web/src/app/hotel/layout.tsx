"use client";
import { RouteGuard } from "@/components/RouteGuard";
import { RcsystemLayout } from "@/components/layouts/RcsystemLayout";
import { useAuth } from "@/context/AuthContext";
import { HOTEL_ROLES } from "@/lib/auth";

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <RouteGuard allow={HOTEL_ROLES}>
      <Inner>{children}</Inner>
    </RouteGuard>
  );
}
function Inner({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  return <RcsystemLayout role={user!.role}>{children}</RcsystemLayout>;
}
