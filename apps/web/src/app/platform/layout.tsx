"use client";
import { RouteGuard } from "@/components/RouteGuard";
import { PlatformLayout } from "@/components/layouts/PlatformLayout";
import { useAuth } from "@/context/AuthContext";
import { PLATFORM_ROLES } from "@/lib/auth";

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <RouteGuard allow={PLATFORM_ROLES}>
      <Inner>{children}</Inner>
    </RouteGuard>
  );
}
function Inner({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  return <PlatformLayout role={user!.role}>{children}</PlatformLayout>;
}
