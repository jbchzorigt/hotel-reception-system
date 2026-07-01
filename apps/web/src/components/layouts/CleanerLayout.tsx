"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { LogOut, ClipboardList } from "lucide-react";

import { useAuth } from "@/context/AuthContext";

// Minimal, mobile-friendly shell for housekeeping. No sidebar; large touch
// targets; single-purpose bottom navigation.
export function CleanerLayout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  async function signOut() {
    await logout();
    router.replace("/login");
  }

  return (
    <div className="mx-auto flex min-h-screen max-w-md flex-col bg-slate-50 text-slate-900">
      <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3">
        <div>
          <div className="text-sm font-semibold text-slate-900">Housekeeping</div>
          <div className="text-xs text-slate-400">{user?.full_name}</div>
        </div>
        <button onClick={signOut} aria-label="Sign out" className="rounded p-2 text-slate-500 hover:bg-slate-100">
          <LogOut size={18} />
        </button>
      </header>

      <main className="flex-1 px-4 py-5 pb-24">{children}</main>

      <nav className="fixed bottom-0 left-1/2 w-full max-w-md -translate-x-1/2 border-t border-slate-200 bg-white">
        <Link
          href="/cleaner/tasks"
          className={`flex flex-col items-center gap-1 py-3 text-sm font-medium ${
            pathname.startsWith("/cleaner/tasks") ? "text-emerald-700" : "text-slate-500"
          }`}
        >
          <ClipboardList size={22} />
          My tasks
        </Link>
      </nav>
    </div>
  );
}
