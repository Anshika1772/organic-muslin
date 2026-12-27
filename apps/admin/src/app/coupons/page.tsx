"use client";

import React, { useEffect, useState } from "react";
import { adminFetch, AdminApiError } from "@/lib/api";
import { badgeClass, fmtStatus } from "@/lib/format";
import { useAdmin } from "@/components/AdminProvider";

interface CouponItem { id: string; code: string; name: string; type: string; value: number; times_used: number; max_uses: number | null; ends_at: string; status: string; }

export default function AdminCouponsPage() {
  const { toast } = useAdmin();
  const [items, setItems] = useState<CouponItem[]>([]);
  const [form, setForm] = useState({ code: "", name: "", type: "percent", value: "10" });

  const load = () => { adminFetch<{ items: CouponItem[] }>("/coupons/").then((r) => setItems(r.items)).catch(() => null); };
  useEffect(load, []);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await adminFetch("/coupons/", { method: "POST", body: JSON.stringify({ ...form, value: Number(form.value) }) });
      setForm({ code: "", name: "", type: "percent", value: "10" });
      toast("Coupon created");
      load();
    } catch (err) {
      toast(err instanceof AdminApiError ? err.message : "Failed", "error");
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold text-ink">Promotions & Coupons</h1>
      <form onSubmit={handleAdd} className="adm-card grid gap-3 p-4 sm:grid-cols-5">
        <input required placeholder="CODE" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })} className="adm-input font-mono text-xs" />
        <input placeholder="Display Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="adm-input text-xs" />
        <select value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })} className="adm-input text-xs">
          <option value="percent">Percent (%)</option>
          <option value="fixed">Fixed (minor)</option>
          <option value="free_shipping">Free Shipping</option>
        </select>
        <input type="number" value={form.value} onChange={(e) => setForm({ ...form, value: e.target.value })} className="adm-input text-xs" />
        <button type="submit" className="adm-btn-primary">Create Coupon</button>
      </form>
      <div className="adm-card overflow-x-auto">
        <table className="w-full text-left">
          <thead className="border-b border-borderLight bg-canvas">
            <tr><th className="adm-th">Code</th><th className="adm-th">Type</th><th className="adm-th">Value</th><th className="adm-th">Uses</th><th className="adm-th">Expires</th><th className="adm-th">Status</th><th className="adm-th">Action</th></tr>
          </thead>
          <tbody className="divide-y divide-borderLight text-xs">
            {items.map((c) => (
              <tr key={c.id}>
                <td className="adm-td font-mono font-medium text-primary">{c.code}</td>
                <td className="adm-td">{fmtStatus(c.type)}</td>
                <td className="adm-td">{c.type === "percent" ? `${c.value}%` : c.value}</td>
                <td className="adm-td">{c.times_used}/{c.max_uses ?? "∞"}</td>
                <td className="adm-td text-muted">{new Date(c.ends_at).toLocaleDateString()}</td>
                <td className="adm-td"><span className={`rounded border px-2 py-0.5 text-[11px] ${badgeClass(c.status)}`}>{fmtStatus(c.status)}</span></td>
                <td className="adm-td">
                  <button
                    onClick={async () => {
                      await adminFetch(`/coupons/${c.id}/`, { method: "PATCH", body: JSON.stringify({ status: c.status === "active" ? "inactive" : "active" }) });
                      load();
                    }}
                    className="adm-btn-secondary px-2 py-1 text-[11px]"
                  >
                    Toggle
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
