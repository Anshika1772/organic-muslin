"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Eye, EyeOff } from "lucide-react";
import { apiFetch, ApiError, setStoredCustomerToken } from "@/lib/api";
import { useStore } from "@/components/StoreProvider";
import type { CustomerProfile } from "@/lib/types";

export default function LoginPage() {
  const router = useRouter();
  const { setCustomer, refreshCart, toast } = useStore();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const res = await apiFetch<{ customer: CustomerProfile; session_token?: string | null }>("/auth/login/", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      if (res.session_token) setStoredCustomerToken(res.session_token);
      setCustomer(res.customer);
      await refreshCart();
      toast(`Welcome back, ${res.customer.full_name.split(" ")[0]}`);
      router.push("/account");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Email or password is incorrect.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="container-editorial py-16 lg:py-24">
      <div className="mx-auto max-w-md rounded-sm border border-beige bg-surface p-8 sm:p-10">
        <p className="section-eyebrow">Customer Account</p>
        <h1 className="mt-2 font-serif text-4xl font-normal text-forest">Sign in</h1>
        {process.env.NEXT_PUBLIC_DEMO_MODE === "true" && (
          <p className="mt-2 text-xs text-muted">
            Demo customer (dev only): <span className="font-mono text-ink">parent@example.com</span> / <span className="font-mono text-ink">ParentPass123!</span>
          </p>
        )}

        {error && (
          <div className="mt-5 rounded-sm border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label className="label-editorial">Email Address</label>
            <input type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} className="input-editorial" />
          </div>
          <div>
            <label className="label-editorial">Password</label>
            <div className="relative">
              <input
                type={showPw ? "text" : "password"}
                required
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="input-editorial pr-10"
              />
              <button type="button" onClick={() => setShowPw((s) => !s)} className="absolute right-3 top-1/2 -translate-y-1/2 text-muted" aria-label="Toggle password visibility">
                {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>
          <div className="text-right">
            <Link href="/forgot-password" className="text-xs text-sage hover:underline">Forgot password?</Link>
          </div>
          <button type="submit" disabled={loading} className="btn-primary w-full py-3">
            {loading ? "Signing in..." : "Sign In"}
          </button>
        </form>

        <p className="mt-6 text-center text-xs text-muted">
          New here?{" "}
          <Link href="/register" className="font-medium text-forest underline underline-offset-4">Create an account</Link>
        </p>
      </div>
    </div>
  );
}
