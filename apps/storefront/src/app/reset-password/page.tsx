"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { apiFetch, ApiError } from "@/lib/api";

function ResetInner() {
  const sp = useSearchParams();
  const token = sp.get("token") || "";
  const [password, setPassword] = useState("");
  const [done, setDone] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await apiFetch("/auth/password/reset/", {
        method: "POST",
        body: JSON.stringify({ token, password }),
      });
      setDone(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Reset failed.");
    }
  };

  return (
    <div className="container-editorial py-20">
      <div className="mx-auto max-w-md rounded-sm border border-beige bg-surface p-8">
        <h1 className="font-serif text-3xl text-forest">Choose a new password</h1>
        {done ? (
          <div className="mt-5 space-y-4 text-sm text-forest">
            <p>Your password has been updated and all prior sessions were signed out.</p>
            <Link href="/login" className="btn-primary w-full">Sign In</Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            {error && <p className="text-xs text-amber-800">{error}</p>}
            <input type="password" required minLength={10} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="New password (min 10 characters)" className="input-editorial" />
            <button type="submit" className="btn-primary w-full">Update Password</button>
          </form>
        )}
      </div>
    </div>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<div className="container-editorial py-20 text-center text-sm text-muted">Loading...</div>}>
      <ResetInner />
    </Suspense>
  );
}
