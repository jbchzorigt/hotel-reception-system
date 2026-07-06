"use client";

import { useMutation } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { PublicLayout } from "@/components/layouts/PublicLayout";
import { ApiError } from "@/lib/api";
import { confirmPasswordReset, requestPasswordReset } from "@/lib/onboarding";
import { Banner, Button, Card, Field, Input } from "@/components/ui";

export default function ForgotPasswordPage() {
  const router = useRouter();
  const [step, setStep] = useState<"email" | "code">("email");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [password2, setPassword2] = useState("");

  const requestMut = useMutation({
    mutationFn: () => requestPasswordReset(email.trim()),
    onSuccess: () => setStep("code"),
  });

  const confirmMut = useMutation({
    mutationFn: () => confirmPasswordReset(email.trim(), code.trim(), password),
    onSuccess: () => router.replace("/login"),
  });

  const confirmErr =
    confirmMut.error instanceof ApiError
      ? confirmMut.error.message
      : confirmMut.error
        ? "Something went wrong. Please try again."
        : null;

  const mismatch = password2.length > 0 && password !== password2;
  const confirmDisabled =
    code.trim().length !== 6 || password.length < 8 || password !== password2;

  return (
    <PublicLayout>
      <div className="mx-auto max-w-sm">
        <h1 className="text-2xl font-semibold text-slate-900">Reset password</h1>
        <p className="mb-6 mt-1 text-sm text-slate-500">
          We&apos;ll email you a 6-digit verification code.
        </p>

        {step === "email" ? (
          <Card>
            <form
              className="space-y-4"
              onSubmit={(e) => {
                e.preventDefault();
                if (email.trim()) requestMut.mutate();
              }}
            >
              <Field label="Email" htmlFor="email" required>
                <Input
                  id="email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </Field>
              {requestMut.isError && (
                <Banner tone="error">Couldn&apos;t send the code. Try again.</Banner>
              )}
              <Button type="submit" loading={requestMut.isPending} disabled={!email.trim()} className="w-full">
                Send verification code
              </Button>
            </form>
          </Card>
        ) : (
          <Card>
            <Banner tone="info">
              If <b>{email}</b> exists, a 6-digit code was sent to it. Enter it below with your new
              password.
            </Banner>
            <form
              className="mt-4 space-y-4"
              onSubmit={(e) => {
                e.preventDefault();
                if (!confirmDisabled) confirmMut.mutate();
              }}
            >
              <Field label="Verification code" htmlFor="code" required>
                <Input
                  id="code"
                  inputMode="numeric"
                  maxLength={6}
                  placeholder="000000"
                  className="text-center font-mono text-lg tracking-[0.4em]"
                  value={code}
                  onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
                />
              </Field>
              <Field label="New password" htmlFor="pw" required hint="At least 8 characters.">
                <Input id="pw" type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
              </Field>
              <Field
                label="Confirm new password"
                htmlFor="pw2"
                required
                error={mismatch ? "Passwords don't match." : undefined}
              >
                <Input id="pw2" type="password" value={password2} onChange={(e) => setPassword2(e.target.value)} />
              </Field>
              {confirmErr && <Banner tone="error">{confirmErr}</Banner>}
              <Button type="submit" loading={confirmMut.isPending} disabled={confirmDisabled} className="w-full">
                Update password
              </Button>
              <button
                type="button"
                onClick={() => requestMut.mutate()}
                className="w-full text-center text-xs text-slate-400 hover:text-slate-600"
              >
                Resend code
              </button>
            </form>
          </Card>
        )}

        <p className="mt-4 text-center text-sm text-slate-500">
          <Link href="/login" className="font-medium text-indigo-600 hover:underline">
            Back to sign in
          </Link>
        </p>
      </div>
    </PublicLayout>
  );
}
