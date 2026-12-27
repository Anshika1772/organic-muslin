"use client";

import React, { useState } from "react";
import Link from "next/link";
import { apiFetch } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [devToken, setDevToken] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await apiFetch<{ message: string; reset_token_dev?: string }>("/auth/password/forgot/", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setMessage(res.message);
      if (res.reset_token_dev) setDevToken(res.reset_token_dev);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="container-editorial py-20">
      <div className="mx-auto max-w-md rounded-sm border border-beige bg-surface p-8">
        <h1 className="font-serif text-3xl text-forest">Reset password</h1>
        <p className="mt-2 text-sm text-muted">
          Enter your email and we&apos;ll send a single-use reset link valid for 30 minutes.
        </p>
        {message ? (
          <div className="mt-6 space-y-3 rounded-sm bg-sage-soft/60 p-4 text-xs text-forest">
            <p>{message}</p>
            {devToken && (
              <Link href={`/reset-password?token=${encodeURIComponent(devToken)}`} className="block underline">
                Dev Sandbox: Open Reset Link
              </Link>
            )}
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="parent@example.com" className="input-editorial" />
            <button type="submit" disabled={loading} className="btn-primary w-full">
              {loading ? "Sending..." : "Send Reset Link"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
