"use client";

import React, { useState } from "react";
import Link from "next/link";
import { CheckCircle2 } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";

export default function RegisterPage() {
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [marketingConsent, setMarketingConsent] = useState(false);
  const [error, setError] = useState("");
  const [doneToken, setDoneToken] = useState<string | null>(null);
  const [submitted, setSubmitted] = useState(false);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const res = await apiFetch<{ verification_token_dev?: string | null }>("/auth/register/", {
        method: "POST",
        body: JSON.stringify({ full_name: fullName, email, password, marketing_consent: marketingConsent }),
      });
      setDoneToken(res.verification_token_dev || null);
      setSubmitted(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create account.");
    } finally {
      setLoading(false);
    }
  };

  if (submitted) {
    return (
      <div className="container-editorial py-20">
        <div className="mx-auto max-w-md rounded-sm border border-beige bg-surface p-8 text-center">
          <CheckCircle2 className="mx-auto h-10 w-10 text-sage" strokeWidth={1.4} />
          <h1 className="mt-4 font-serif text-3xl text-forest">Check your email</h1>
          <p className="mt-2 text-sm text-muted">
            We&apos;ve sent a single-use verification link to <strong>{email}</strong> (expires in 24 hours).
          </p>
          {doneToken && (
            <div className="mt-5 rounded-sm border border-sage/30 bg-sage-soft/60 p-3 text-left text-xs">
              <p className="font-medium text-forest">Development Sandbox Verification Link:</p>
              <Link href={`/verify-email?token=${encodeURIComponent(doneToken)}`} className="mt-1 block break-all text-sage underline">
                Click here to verify email now
              </Link>
            </div>
          )}
          <Link href="/login" className="btn-secondary mt-6 w-full">Go to Sign In</Link>
        </div>
      </div>
    );
  }

  return (
    <div className="container-editorial py-16 lg:py-24">
      <div className="mx-auto max-w-md rounded-sm border border-beige bg-surface p-8 sm:p-10">
        <p className="section-eyebrow">Join Us</p>
        <h1 className="mt-2 font-serif text-4xl font-normal text-forest">Create account</h1>
        {error && <div className="mt-4 rounded-sm border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">{error}</div>}
        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label className="label-editorial">Full Name</label>
            <input required value={fullName} onChange={(e) => setFullName(e.target.value)} className="input-editorial" />
          </div>
          <div>
            <label className="label-editorial">Email Address</label>
            <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="input-editorial" />
          </div>
          <div>
            <label className="label-editorial">Password (min 10 characters)</label>
            <input type="password" required minLength={10} value={password} onChange={(e) => setPassword(e.target.value)} className="input-editorial" />
          </div>
          <label className="flex items-start gap-2 text-xs text-muted">
            <input type="checkbox" checked={marketingConsent} onChange={(e) => setMarketingConsent(e.target.checked)} className="mt-0.5 accent-forest" />
            <span>Keep me updated on seasonal launches and care guides (optional).</span>
          </label>
          <button type="submit" disabled={loading} className="btn-primary w-full py-3">
            {loading ? "Creating account..." : "Create Account"}
          </button>
        </form>
        <p className="mt-6 text-center text-xs text-muted">
          Already have an account? <Link href="/login" className="font-medium text-forest underline underline-offset-4">Sign in</Link>
        </p>
      </div>
    </div>
  );
}
