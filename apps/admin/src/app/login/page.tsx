"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { Lock, ShieldCheck } from "lucide-react";
import { adminFetch, AdminApiError, setAdminToken } from "@/lib/api";
import { useAdmin, type AdminUserInfo } from "@/components/AdminProvider";

export default function AdminLoginPage() {
  const router = useRouter();
  const { setAdmin, toast } = useAdmin();

  const isDemoMode = process.env.NEXT_PUBLIC_DEMO_MODE === "true";
  const [step, setStep] = useState<1 | 2>(1);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [mfaToken, setMfaToken] = useState("");
  const [qrUrl, setQrUrl] = useState("");
  const [code, setCode] = useState("");
  const [devTotp, setDevTotp] = useState<{
    manual_secret: string;
    qr_code_data_url: string;
    current_code: string;
    seconds_remaining: number;
    algorithm: string;
    digits: number;
    period: number;
    server_utc: string;
  } | null>(null);
  const [devLoading, setDevLoading] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleStep1 = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const res = await adminFetch<{ mfa_required: boolean; mfa_token: string; qr_code_data_url?: string }>(
        "/auth/login/",
        { method: "POST", body: JSON.stringify({ email, password }) }
      );
      setMfaToken(res.mfa_token);
      setDevTotp(null);
      setCode("");
      if (res.qr_code_data_url) setQrUrl(res.qr_code_data_url);
      setStep(2);
    } catch (err) {
      setError(err instanceof AdminApiError ? err.message : "Email or password is incorrect.");
    } finally {
      setLoading(false);
    }
  };

  const handleStep2 = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const res = await adminFetch<{ admin: AdminUserInfo; session_token?: string | null }>(
        "/auth/mfa/",
        { method: "POST", body: JSON.stringify({ mfa_token: mfaToken, code }) }
      );
      if (res.session_token) setAdminToken(res.session_token);
      setAdmin(res.admin);
      toast(`Signed in as ${res.admin.role}`);
      router.replace("/");
    } catch (err) {
      setError(err instanceof AdminApiError ? err.message : "Code is incorrect or expired.");
    } finally {
      setLoading(false);
    }
  };

  const handleFetchDevTotp = async (fillInput = false) => {
    setDevLoading(true);
    setError("");
    try {
      const res = await adminFetch<{
        manual_secret: string;
        qr_code_data_url: string;
        current_code: string;
        seconds_remaining: number;
        algorithm: string;
        digits: number;
        period: number;
        server_utc: string;
      }>("/auth/dev-totp/", {
        method: "POST",
        body: JSON.stringify({ mfa_token: mfaToken }),
      });
      setDevTotp(res);
      if (fillInput) setCode(res.current_code);
    } catch (err) {
      setError(err instanceof AdminApiError ? err.message : "Dev TOTP helper unavailable.");
    } finally {
      setDevLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-canvas px-4 py-12">
      <div className="w-full max-w-md rounded-lg border border-borderLight bg-white p-8 shadow-sm">
        <div className="mb-6 flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-md bg-sidebar text-white">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <h1 className="font-serif text-xl font-medium text-ink">Mridu Sut Admin</h1>
            <p className="text-xs text-muted">Little Moments, Wrapped in Love. · Mandatory MFA</p>
          </div>
        </div>

        {error && (
          <div className="mb-4 rounded-md border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
            {error}
          </div>
        )}

        {step === 1 ? (
          <form onSubmit={handleStep1} className="space-y-4">
            <div>
              <label className="adm-label">Work Email</label>
              <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="adm-input" />
            </div>
            <div>
              <label className="adm-label">Password</label>
              <input type="password" required value={password} onChange={(e) => setPassword(e.target.value)} className="adm-input" />
            </div>
            <button type="submit" disabled={loading} className="adm-btn-primary w-full py-2.5">
              <Lock className="h-3.5 w-3.5" /> {loading ? "Verifying..." : "Continue to MFA"}
            </button>

            {isDemoMode && (
              <div className="mt-5 rounded-md border border-borderLight bg-canvas p-3 text-[11px] text-muted">
                <p className="font-semibold text-ink">Demo RBAC Accounts (DEV ONLY — Disabled in Production)</p>
                <ul className="mt-1.5 space-y-1 font-mono">
                  <li>owner@omd.local / OwnerPass123!</li>
                  <li>ops@omd.local / OpsPass1234!</li>
                  <li>support@omd.local / SupportPass123!</li>
                  <li>finance@omd.local / FinancePass123!</li>
                </ul>
                <p className="mt-2">Dev TOTP Secret: <span className="font-mono text-primary">JBSWY3DPEHPK3PXP</span></p>
              </div>
            )}
          </form>
        ) : (
          <form onSubmit={handleStep2} className="space-y-4">
            <p className="text-xs text-muted">
              Enter the 6-digit authenticator code (or a single-use recovery code) for <strong>{email}</strong>.
            </p>
            {qrUrl && (
              <div className="flex justify-center rounded-md border border-borderLight bg-white p-3">
                <img src={qrUrl} alt="MFA QR code" className="h-36 w-36" />
              </div>
            )}
            <div>
              <label className="adm-label">6-Digit Authenticator Code</label>
              <input
                type="text"
                required
                autoFocus
                placeholder="123456"
                value={code}
                onChange={(e) => setCode(e.target.value)}
                className="adm-input text-center font-mono text-lg tracking-widest"
              />
            </div>
            <button type="submit" disabled={loading} className="adm-btn-primary w-full py-2.5">
              {loading ? "Checking code..." : "Verify & Sign In"}
            </button>
            {isDemoMode && (
              <div className="rounded-md border border-amber-200 bg-amber-50/70 p-3 text-[11px] text-amber-950">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold">Dev-Only TOTP Helper</span>
                  <button
                    type="button"
                    disabled={devLoading}
                    onClick={() => handleFetchDevTotp(true)}
                    className="rounded border border-amber-300 bg-white px-2 py-1 font-medium text-amber-900 hover:bg-amber-100"
                  >
                    {devLoading ? "Loading..." : devTotp ? "Refresh & Fill Code" : "Show QR & Fill Code"}
                  </button>
                </div>
                <p className="mt-1 text-amber-900/80">
                  Disabled in production (returns 404). Still verifies through the real TOTP endpoint.
                </p>
                {devTotp && (
                  <div className="mt-2.5 space-y-2 border-t border-amber-200 pt-2.5">
                    <div className="flex justify-center rounded border border-amber-200 bg-white p-2">
                      <img src={devTotp.qr_code_data_url} alt="Dev MFA enrollment QR code" className="h-32 w-32" />
                    </div>
                    <div className="grid grid-cols-2 gap-1 font-mono text-[10px]">
                      <span className="text-amber-900/70">Current Code:</span>
                      <span className="font-semibold text-ink">{devTotp.current_code} ({devTotp.seconds_remaining}s left)</span>
                      <span className="text-amber-900/70">Secret:</span>
                      <span className="break-all text-ink">{devTotp.manual_secret}</span>
                      <span className="text-amber-900/70">Params:</span>
                      <span className="text-ink">{devTotp.algorithm} · {devTotp.digits}d · {devTotp.period}s</span>
                      <span className="text-amber-900/70">Server UTC:</span>
                      <span className="break-all text-ink">{devTotp.server_utc.slice(0, 19)}Z</span>
                    </div>
                    <p className="text-[10px] text-amber-900/80">
                      If a phone authenticator fails, check that its date/time matches Server UTC above.
                    </p>
                  </div>
                )}
              </div>
            )}
            <button type="button" onClick={() => { setStep(1); setDevTotp(null); }} className="adm-btn-secondary w-full">
              Back to Email Login
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
