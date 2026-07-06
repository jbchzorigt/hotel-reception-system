"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import { LogOut, Menu, X } from "lucide-react";

import { useAuth } from "@/context/AuthContext";
import { ROLE_LABELS, visibleNav, type NavItem, type Role } from "@/lib/auth";

export interface ShellProps {
  brand: string;
  tag?: string;
  accent: string; // tailwind text color class for active/brand, e.g. "text-emerald-600"
  activeBg: string; // active item bg, e.g. "bg-emerald-50 text-emerald-700"
  nav: NavItem[];
  role: Role;
  children: React.ReactNode;
  restricted?: boolean; // show an "isolated system" band (police)
  // Notification counts per nav href; > 0 renders a red badge on that item.
  badges?: Record<string, number | undefined>;
}

export function Shell({ brand, tag, accent, activeBg, nav, role, children, restricted, badges }: ShellProps) {
  const { user, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const items = visibleNav(nav, role);

  async function signOut() {
    await logout();
    router.replace("/login");
  }

  const NavLinks = () => (
    <nav className="flex flex-col gap-1">
      {items.map((item) => {
        const active = pathname === item.href || pathname.startsWith(item.href + "/");
        const count = badges?.[item.href] ?? 0;
        return (
          <Link
            key={item.href}
            href={item.href}
            onClick={() => setOpen(false)}
            className={`flex items-center justify-between rounded-md px-3 py-2 text-sm transition ${
              active ? activeBg : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            {item.label}
            {count > 0 && (
              <span className="ml-2 inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-rose-600 px-1.5 text-[11px] font-semibold tabular-nums text-white">
                {count > 99 ? "99+" : count}
              </span>
            )}
          </Link>
        );
      })}
    </nav>
  );

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* mobile top bar */}
      <div className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 lg:hidden">
        <div className={`font-semibold ${accent}`}>{brand}</div>
        <button aria-label="Menu" onClick={() => setOpen((v) => !v)} className="rounded p-1 hover:bg-slate-100">
          {open ? <X size={20} /> : <Menu size={20} />}
        </button>
      </div>
      {open && (
        <div className="border-b border-slate-200 bg-white px-4 py-3 lg:hidden">
          <NavLinks />
        </div>
      )}

      <div className="mx-auto flex max-w-7xl">
        {/* desktop sidebar */}
        <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-slate-200 bg-white px-4 py-6 lg:flex">
          <div className="mb-1 px-3">
            <div className={`text-lg font-semibold ${accent}`}>{brand}</div>
            {tag && <div className="text-xs text-slate-400">{tag}</div>}
          </div>
          {restricted && (
            <div className="mx-3 mb-4 mt-2 rounded border border-indigo-200 bg-indigo-50 px-2 py-1 text-[11px] font-medium text-indigo-700">
              Isolated system · not visible to hotel users
            </div>
          )}
          <div className="mt-4 flex-1 overflow-y-auto">
            <NavLinks />
          </div>
          <div className="mt-4 border-t border-slate-100 pt-4">
            <div className="px-3 text-sm font-medium text-slate-700">{user?.full_name}</div>
            <div className="px-3 text-xs text-slate-400">{ROLE_LABELS[role]}</div>
            <button
              onClick={signOut}
              className="mt-2 flex w-full items-center gap-2 rounded-md px-3 py-2 text-sm text-slate-600 hover:bg-slate-100"
            >
              <LogOut size={16} /> Sign out
            </button>
          </div>
        </aside>

        <main className="min-w-0 flex-1 px-6 py-8">{children}</main>
      </div>
    </div>
  );
}
