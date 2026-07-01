import Link from "next/link";
import { PublicLayout } from "@/components/layouts/PublicLayout";

export default function HomePage() {
  return (
    <PublicLayout>
      <div className="max-w-2xl">
        <p className="text-xs font-medium uppercase tracking-widest text-slate-400">
          Reception · Booking · Subscription · Police matching
        </p>
        <h1 className="mt-2 text-4xl font-semibold tracking-tight text-slate-900">
          Hotel Platform
        </h1>
        <p className="mt-4 text-slate-600">
          One secure system for hotel operations — front desk, housekeeping,
          minibar, shifts, and reporting — with strict separation between hotel,
          platform, and police access.
        </p>
        <Link
          href="/login"
          className="mt-8 inline-block rounded-md bg-slate-900 px-5 py-2.5 text-sm font-medium text-white hover:bg-slate-700"
        >
          Sign in
        </Link>
      </div>
    </PublicLayout>
  );
}
