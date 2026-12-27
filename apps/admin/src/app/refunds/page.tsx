"use client";

import React, { useEffect, useState } from "react";
import { adminFetch, AdminApiError } from "@/lib/api";
import { badgeClass, fmtMoney, fmtStatus } from "@/lib/format";
import { useAdmin } from "@/components/AdminProvider";

interface RefundItem {
  id: string;
  order_number: string;
  payment_id: string;
  amount_minor: number;
  currency: string;
  reason: string;
  status: string;
  provider_ref: string;
  requested_by: string;
  created_at: string;
}

export default function AdminRefundsPage() {
  const { toast } = useAdmin();
  const [items, setItems] = useState<RefundItem[]>([]);
  const [eligiblePayments, setEligiblePayments] = useState<{ payment_id: string; order_number: string; refundable_balance_minor: number; currency: string }[]>([]);
  const [error, setError] = useState("");
  const [form, setForm] = useState({ payment_id: "", amount_minor: "50000", reason: "Customer return", password: "" });
  const [showForm, setShowForm] = useState(false);

  const load = () => {
    adminFetch<{ items: RefundItem[] }>("/refunds/")
      .then((r) => { setItems(r.items); setError(""); })
      .catch((e) => setError(e instanceof AdminApiError ? e.message : "Access denied."));
    adminFetch<{ items: { number: string; currency: string; payment: { id: string; status: string; refundable_balance_minor: number } | null }[] }>("/orders/")
      .then((r) => {
        const list = (r.items || [])
          .filter((o) => o.payment && o.payment.status === "captured" && o.payment.refundable_balance_minor > 0)
          .map((o) => ({
            payment_id: o.payment!.id,
            order_number: o.number,
            refundable_balance_minor: o.payment!.refundable_balance_minor,
            currency: o.currency,
          }));
        setEligiblePayments(list);
      })
      .catch(() => null);
  };
  useEffect(load, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await adminFetch("/refunds/", {
        method: "POST",
        body: JSON.stringify({ ...form, amount_minor: Number(form.amount_minor) }),
      });
      toast("Refund initiated (sandbox)");
      setShowForm(false);
      setForm({ payment_id: "", amount_minor: "50000", reason: "Customer return", password: "" });
      load();
    } catch (err) {
      toast(err instanceof AdminApiError ? err.message : "Refund failed", "error");
    }
  };

  if (error) {
    return (
      <div className="adm-card p-8 text-center text-sm text-rose-700">
        {error} (Only Owner and Finance roles can access Refunds — PRD 13.1.)
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-ink">Refunds</h1>
          <p className="text-xs text-muted">Requires password re-entry. Sum of refunds cannot exceed captured amount (BR-R09).</p>
        </div>
        <button onClick={() => setShowForm((v) => !v)} className="adm-btn-primary">Execute Refund</button>
      </div>

      {showForm && (
        <form onSubmit={handleCreate} className="adm-card grid gap-3 p-5 sm:grid-cols-2">
          <select
            required
            value={form.payment_id}
            onChange={(e) => {
              const found = eligiblePayments.find((p) => p.payment_id === e.target.value);
              setForm({ ...form, payment_id: e.target.value, amount_minor: found ? String(found.refundable_balance_minor) : form.amount_minor });
            }}
            className="adm-input text-xs"
          >
            <option value="">Select captured order payment...</option>
            {eligiblePayments.map((p) => (
              <option key={p.payment_id} value={p.payment_id}>
                {p.order_number} — Refundable: {fmtMoney(p.refundable_balance_minor, p.currency)}
              </option>
            ))}
          </select>
          <input required type="number" min={1} placeholder="Amount (minor units)" value={form.amount_minor} onChange={(e) => setForm({ ...form, amount_minor: e.target.value })} className="adm-input" />
          <input required placeholder="Reason" value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} className="adm-input" />
          <input required type="password" placeholder="Re-enter your admin password *" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} className="adm-input" />
          <button type="submit" className="adm-btn-primary sm:col-span-2">Confirm & Execute Refund</button>
        </form>
      )}

      <div className="adm-card overflow-x-auto">
        <table className="w-full text-left">
          <thead className="border-b border-borderLight bg-canvas">
            <tr><th className="adm-th">Order #</th><th className="adm-th">Amount</th><th className="adm-th">Reason</th><th className="adm-th">Status</th><th className="adm-th">Requested By</th><th className="adm-th">Ref</th></tr>
          </thead>
          <tbody className="divide-y divide-borderLight text-xs">
            {items.length === 0 ? (
              <tr><td colSpan={6} className="adm-td text-center text-muted">No refunds recorded yet.</td></tr>
            ) : (
              items.map((r) => (
                <tr key={r.id}>
                  <td className="adm-td font-mono">{r.order_number}</td>
                  <td className="adm-td font-medium">{fmtMoney(r.amount_minor, r.currency)}</td>
                  <td className="adm-td">{r.reason}</td>
                  <td className="adm-td"><span className={`rounded border px-2 py-0.5 text-[11px] ${badgeClass(r.status)}`}>{fmtStatus(r.status)}</span></td>
                  <td className="adm-td">{r.requested_by}</td>
                  <td className="adm-td font-mono text-muted">{r.provider_ref || "—"}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
