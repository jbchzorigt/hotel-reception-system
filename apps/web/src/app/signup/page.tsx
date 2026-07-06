"use client";

import { useMutation } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { PublicLayout } from "@/components/layouts/PublicLayout";
import { ApiError } from "@/lib/api";
import { formatMoney } from "@/lib/money";
import {
  PLAN_MONTHS,
  confirmSignupPayment,
  signup,
  type ConfirmSignupResponse,
  type PlanMonths,
  type SignupResponse,
} from "@/lib/onboarding";
import { Banner, Button, Card, Field, Input, Select } from "@/components/ui";

type Step = "form" | "pay" | "done";

export default function SignupPage() {
  const [step, setStep] = useState<Step>("form");
  const [type, setType] = useState<"organization" | "individual">("organization");
  const [orgName, setOrgName] = useState("");
  const [fullName, setFullName] = useState("");
  const [regNo, setRegNo] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [months, setMonths] = useState<PlanMonths>(3);
  const [invoice, setInvoice] = useState<SignupResponse | null>(null);
  const [result, setResult] = useState<ConfirmSignupResponse | null>(null);

  const signupMut = useMutation({
    mutationFn: () =>
      signup({
        owner_type: type,
        organization_name: type === "organization" ? orgName.trim() : undefined,
        individual_full_name: type === "individual" ? fullName.trim() : undefined,
        registration_number: regNo.trim() || undefined,
        phone: phone.trim(),
        email: email.trim(),
        plan_months: months,
      }),
    onSuccess: (res) => {
      setInvoice(res);
      setStep("pay");
    },
  });

  const payMut = useMutation({
    mutationFn: () => confirmSignupPayment(invoice!.invoice_id),
    onSuccess: (res) => {
      setResult(res);
      setStep("done");
    },
  });

  const err = (e: unknown) =>
    e instanceof ApiError
      ? e.status === 409
        ? "This email is already registered."
        : e.message
      : e
        ? "Something went wrong. Please try again."
        : null;

  const nameOk = type === "organization" ? orgName.trim() : fullName.trim();
  const formDisabled = !nameOk || !phone.trim() || !email.trim();

  return (
    <PublicLayout>
      <div className="mx-auto max-w-md">
        <h1 className="text-2xl font-semibold text-slate-900">Create your account</h1>
        <p className="mb-6 mt-1 text-sm text-slate-500">
          Register your hotel business, pay the subscription, and get your login by email.
        </p>

        {/* Step 1: registration form */}
        {step === "form" && (
          <Card>
            <form
              className="space-y-4"
              onSubmit={(e) => {
                e.preventDefault();
                if (!formDisabled) signupMut.mutate();
              }}
            >
              <Field label="Register as" htmlFor="type" required>
                <Select
                  id="type"
                  value={type}
                  onChange={(e) => setType(e.target.value as typeof type)}
                >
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
                <Field label="Email" htmlFor="email" required hint="Your login details will be sent here.">
                  <Input id="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
                </Field>
              </div>

              <Field label="Subscription plan" htmlFor="plan" required>
                <Select
                  id="plan"
                  value={months}
                  onChange={(e) => setMonths(Number(e.target.value) as PlanMonths)}
                >
                  {PLAN_MONTHS.map((m) => (
                    <option key={m} value={m}>
                      {m} months
                    </option>
                  ))}
                </Select>
              </Field>

              {err(signupMut.error) && <Banner tone="error">{err(signupMut.error)}</Banner>}

              <Button type="submit" loading={signupMut.isPending} disabled={formDisabled} className="w-full">
                Continue to payment
              </Button>
            </form>
          </Card>
        )}

        {/* Step 2: pay the subscription invoice */}
        {step === "pay" && invoice && (
          <Card>
            <h2 className="text-sm font-semibold text-slate-700">Pay your subscription</h2>
            <div className="mt-4 rounded-md border border-slate-100 bg-slate-50 p-4 text-center">
              <div className="text-xs uppercase tracking-wide text-slate-400">{invoice.plan_name}</div>
              <div className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">
                {formatMoney(invoice.amount, invoice.currency)}
              </div>
              {invoice.qr_text && (
                <div className="mt-3 break-all rounded bg-white px-3 py-2 font-mono text-[11px] text-slate-500">
                  QPay QR: {invoice.qr_text}
                </div>
              )}
            </div>
            <p className="mt-3 text-xs text-slate-400">
              Scan the QR with your banking app. Once paid, press the button below.
            </p>
            {err(payMut.error) && (
              <div className="mt-3">
                <Banner tone="error">{err(payMut.error)}</Banner>
              </div>
            )}
            <Button className="mt-4 w-full" loading={payMut.isPending} onClick={() => payMut.mutate()}>
              I&apos;ve paid — verify payment
            </Button>
          </Card>
        )}

        {/* Step 3: done — credentials emailed */}
        {step === "done" && result && (
          <Card>
            <Banner tone="success">{result.detail}</Banner>
            <p className="mt-3 text-sm text-slate-600">
              Check <b>{result.login_email}</b> for your sign-in link and temporary password. After
              signing in, change your password via <b>Forgot password</b> — a verification code will
              be emailed to you.
            </p>
            {result.dev_credentials && (
              <div className="mt-4 rounded border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
                <div className="font-semibold">Development mode — emailed credentials:</div>
                <div className="mt-1 font-mono">
                  {result.dev_credentials.email} / {result.dev_credentials.password}
                </div>
              </div>
            )}
            <Link
              href="/login"
              className="mt-5 block w-full rounded-md bg-slate-900 px-4 py-2 text-center text-sm font-medium text-white hover:bg-slate-700"
            >
              Go to sign in
            </Link>
          </Card>
        )}

        <p className="mt-4 text-center text-sm text-slate-500">
          Already have an account?{" "}
          <Link href="/login" className="font-medium text-indigo-600 hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </PublicLayout>
  );
}
