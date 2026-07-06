"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { useAuth } from "@/context/AuthContext";
import { roleHome, type Role } from "@/lib/auth";

/**
 * Client-side route guard. Redirects anonymous users to /login and users whose
 * role isn't in `allow` to their own home. This is convenience only — every API
 * endpoint independently enforces role/realm/permission on the backend, so a
 * user who bypasses the UI still cannot read or change anything they shouldn't.
 */
export function RouteGuard({ allow, children }: { allow: Role[]; children: React.ReactNode }) {
  const { user, status } = useAuth();
  const router = useRouter();

  const permitted = status === "authed" && user !== null && allow.includes(user.role);

  useEffect(() => {
    if (status === "anon") {
      router.replace("/login");
    } else if (status === "authed" && user && !allow.includes(user.role)) {
      router.replace(roleHome(user.role));
    }
  }, [status, user, allow, router]);

  if (!permitted) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-slate-400">
        Loading…
      </div>
    );
  }
  return <>{children}</>;
}
