"use client";
import { RouteGuard } from "@/components/RouteGuard";
import { PoliceLayout } from "@/components/layouts/PoliceLayout";
import { useAuth } from "@/context/AuthContext";
import { POLICE_ROLES } from "@/lib/auth";

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <RouteGuard allow={POLICE_ROLES}>
      <Inner>{children}</Inner>
    </RouteGuard>
  );
}
function Inner({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  return <PoliceLayout role={user!.role}>{children}</PoliceLayout>;
}
