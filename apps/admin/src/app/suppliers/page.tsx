"use client";

import React, { useEffect, useState } from "react";
import { ShieldCheck, AlertTriangle } from "lucide-react";
import { adminFetch, AdminApiError } from "@/lib/api";
import { badgeClass, fmtStatus } from "@/lib/format";
import { useAdmin } from "@/components/AdminProvider";

interface Sup { id: string; name: string; country: string; status: string; moq: number | null; lead_time_days: number | null; cert_count: number; }
interface Cert {
  id: string;
  supplier_name: string;
  type: string;
  number: string;
  scope: string;
  expires_at: string;
  days_until_expiry: number;
  expiring_soon: boolean;
  expired: boolean;
  status: string;
  valid_for_display: boolean;
  is_demo: boolean;
}

export default function AdminSuppliersPage() {
  const { toast } = useAdmin();
  const [suppliers, setSuppliers] = useState<Sup[]>([]);
  const [certs, setCerts] = useState<Cert[]>([]);

  const load = () => {
    adminFetch<{ items: Sup[] }>("/suppliers/").then((r) => setSuppliers(r.items)).catch(() => null);
    adminFetch<{ items: Cert[] }>("/certifications/").then((r) => setCerts(r.items)).catch(() => null);
  };
  useEffect(load, []);

  const updateCert = async (id: string, status: string) => {
    try {
      await adminFetch(`/certifications/${id}/`, { method: "PATCH", body: JSON.stringify({ status }) });
      toast(`Certificate marked ${status}`);
      load();
    } catch (err) {
      toast(err instanceof AdminApiError ? err.message : "Failed", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-ink">Suppliers & Certification Records</h1>
        <p className="text-xs text-muted">Claim Gate: only verified & unexpired records appear on the storefront. Alerts fire 30 days before expiry.</p>
      </div>

      <div className="adm-card overflow-x-auto">
        <div className="border-b border-borderLight px-4 py-3 text-xs font-semibold uppercase tracking-wider text-muted">Suppliers</div>
        <table className="w-full text-left">
          <thead className="border-b border-borderLight bg-canvas">
            <tr><th className="adm-th">Supplier</th><th className="adm-th">Country</th><th className="adm-th">MOQ</th><th className="adm-th">Lead Time</th><th className="adm-th">Certs</th><th className="adm-th">Status</th></tr>
          </thead>
          <tbody className="divide-y divide-borderLight text-xs">
            {suppliers.map((s) => (
              <tr key={s.id}>
                <td className="adm-td font-medium">{s.name}</td>
                <td className="adm-td">{s.country}</td>
                <td className="adm-td">{s.moq ?? "TBD"}</td>
                <td className="adm-td">{s.lead_time_days ? `${s.lead_time_days}d` : "TBD"}</td>
                <td className="adm-td">{s.cert_count}</td>
                <td className="adm-td"><span className={`rounded border px-2 py-0.5 text-[11px] ${badgeClass(s.status)}`}>{fmtStatus(s.status)}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="adm-card overflow-x-auto">
        <div className="border-b border-borderLight px-4 py-3 text-xs font-semibold uppercase tracking-wider text-muted">Certification Records</div>
        <table className="w-full text-left">
          <thead className="border-b border-borderLight bg-canvas">
            <tr><th className="adm-th">Certificate #</th><th className="adm-th">Supplier</th><th className="adm-th">Expiry</th><th className="adm-th">Storefront Visible</th><th className="adm-th">Status</th><th className="adm-th">Action</th></tr>
          </thead>
          <tbody className="divide-y divide-borderLight text-xs">
            {certs.map((c) => (
              <tr key={c.id}>
                <td className="adm-td">
                  <p className="font-mono font-medium text-primary">{c.number}</p>
                  <p className="text-[11px] text-muted">{fmtStatus(c.type)}{c.is_demo ? " · DEMO" : ""}</p>
                </td>
                <td className="adm-td">{c.supplier_name}</td>
                <td className="adm-td">
                  <span className={`inline-flex items-center gap-1 ${c.expired ? "text-rose-700" : c.expiring_soon ? "text-amber-800 font-medium" : "text-ink"}`}>
                    {(c.expired || c.expiring_soon) && <AlertTriangle className="h-3.5 w-3.5" />}
                    {c.expires_at} ({c.expired ? "Expired" : `${c.days_until_expiry}d left`})
                  </span>
                </td>
                <td className="adm-td">
                  {c.valid_for_display ? (
                    <span className="inline-flex items-center gap-1 text-emerald-700 font-medium"><ShieldCheck className="h-3.5 w-3.5" /> Yes</span>
                  ) : (
                    <span className="text-muted">Hidden</span>
                  )}
                </td>
                <td className="adm-td"><span className={`rounded border px-2 py-0.5 text-[11px] ${badgeClass(c.status)}`}>{fmtStatus(c.status)}</span></td>
                <td className="adm-td">
                  <div className="flex gap-1.5">
                    {c.status !== "verified" && !c.expired && (
                      <button onClick={() => updateCert(c.id, "verified")} className="adm-btn-primary px-2 py-1 text-[11px]">Verify</button>
                    )}
                    {c.status === "verified" && (
                      <button onClick={() => updateCert(c.id, "rejected")} className="adm-btn-secondary px-2 py-1 text-[11px]">Revoke</button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
