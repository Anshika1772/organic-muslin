"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { CheckCircle2, AlertCircle } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";

function VerifyInner() {
  const sp = useSearchParams();
  const token = sp.get("token") || "";
  const [status, setStatus] = useState<"loading" | "ok" | "error">("loading");
  const [msg, setMsg] = useState("");

  useEffect(() => {
    if (!token) {
      setStatus("error");
      setMsg("Missing verification token.");
      return;
    }
    apiFetch<{ email: string }>("/auth/verify-email/", {
      method: "POST",
      body: JSON.stringify({ token }),
    })
      .then((res) => {
        setStatus("ok");
        setMsg(`Your email ${res.email} has been verified.`);
      })
      .catch((err) => {
        setStatus("error");
        setMsg(err instanceof ApiError ? err.message : "Verification link is invalid or expired.");
      });
  }, [token]);

  return (
    <div className="container-editorial py-24">
      <div className="mx-auto max-w-md rounded-sm border border-beige bg-surface p-8 text-center">
        {status === "loading" && <p className="text-sm text-muted">Verifying your email...</p>}
        {status === "ok" && (
          <>
            <CheckCircle2 className="mx-auto h-10 w-10 text-sage" />
            <h1 className="mt-4 font-serif text-3xl text-forest">Email verified</h1>
            <p className="mt-2 text-sm text-muted">{msg}</p>
            <Link href="/login" className="btn-primary mt-6 w-full">Sign In</Link>
          </>
        )}
        {status === "error" && (
          <>
            <AlertCircle className="mx-auto h-10 w-10 text-amber-800" />
            <h1 className="mt-4 font-serif text-3xl text-forest">Verification failed</h1>
            <p className="mt-2 text-sm text-muted">{msg}</p>
            <Link href="/register" className="btn-secondary mt-6 w-full">Back to Register</Link>
          </>
        )}
      </div>
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense fallback={<div className="container-editorial py-24 text-center text-sm text-muted">Loading...</div>}>
      <VerifyInner />
    </Suspense>
  );
}
