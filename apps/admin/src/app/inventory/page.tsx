"use client";

import React, { useEffect, useState } from "react";
import { AlertTriangle, X } from "lucide-react";
import { adminFetch, AdminApiError } from "@/lib/api";
import { fmtMoney, fmtStatus } from "@/lib/format";
import { useAdmin } from "@/components/AdminProvider";

interface InvItem {
  id: string;
  variant_id: string;
  sku: string;
  product_name: string;
  variant_label: string;
  batch_code: string;
  on_hand: number;
  reserved: number;
  damaged: number;
  available: number;
  threshold: number;
  is_low: boolean;
  valuation_minor: number;
}

interface Mov {
  id: string;
  sku: string;
  delta: number;
  reason: string;
  note: string;
  actor: string;
  created_at: string;
}

export default function AdminInventoryPage() {
  const { toast } = useAdmin();
  const [items, setItems] = useState<InvItem[]>([]);
  const [movements, setMovements] = useState<Mov[]>([]);
  const [valuation, setValuation] = useState(0);
  const [lowOnly, setLowOnly] = useState(false);
  const [adjusting, setAdjusting] = useState<InvItem | null>(null);
  const [delta, setDelta] = useState("10");
  const [reason, setReason] = useState("receive");
  const [note, setNote] = useState("");
  const [markDamaged, setMarkDamaged] = useState(false);

  const load = () => {
    adminFetch<{ items: InvItem[]; recent_movements: Mov[]; total_valuation_minor: number }>(
      `/inventory/${lowOnly ? "?low_stock=1" : ""}`
    ).then((res) => {
      setItems(res.items);
      setMovements(res.recent_movements);
      setValuation(res.total_valuation_minor);
    });
  };

  useEffect(load, [lowOnly]);

  const handleAdjust = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!adjusting) return;
    try {
      await adminFetch("/inventory/adjust/", {
        method: "POST",
        body: JSON.stringify({
          variant_id: adjusting.variant_id,
          delta: Number(delta),
          reason,
          note,
          mark_damaged: markDamaged,
        }),
      });
      toast(`Stock updated for ${adjusting.sku}`);
      setAdjusting(null);
      setNote("");
      load();
    } catch (err) {
      toast(err instanceof AdminApiError ? err.message : "Adjustment rejected", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-ink">Inventory & Append-Only Ledger</h1>
          <p className="text-xs text-muted">
            Available = On Hand − Reserved − Damaged · Total Valuation: <strong>{fmtMoney(valuation)}</strong>
          </p>
        </div>
        <label className="flex items-center gap-2 text-xs font-medium text-ink">
          <input type="checkbox" checked={lowOnly} onChange={(e) => setLowOnly(e.target.checked)} className="accent-primary" />
          Low stock only
        </label>
      </div>

      <div className="adm-card overflow-x-auto">
        <table className="w-full text-left">
          <thead className="border-b border-borderLight bg-canvas">
            <tr>
              <th className="adm-th">SKU</th>
              <th className="adm-th">Product</th>
              <th className="adm-th">Batch</th>
              <th className="adm-th">On Hand</th>
              <th className="adm-th">Reserved</th>
              <th className="adm-th">Damaged</th>
              <th className="adm-th">Available</th>
              <th className="adm-th">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-borderLight">
            {items.map((it) => (
              <tr key={it.id} className="hover:bg-canvas/50">
                <td className="adm-td font-mono text-xs">{it.sku}</td>
                <td className="adm-td text-xs">
                  <p className="font-medium text-ink">{it.product_name}</p>
                  <p className="text-muted">{it.variant_label}</p>
                </td>
                <td className="adm-td font-mono text-xs text-muted">{it.batch_code || "—"}</td>
                <td className="adm-td text-xs">{it.on_hand}</td>
                <td className="adm-td text-xs text-amber-800">{it.reserved}</td>
                <td className="adm-td text-xs text-rose-700">{it.damaged}</td>
                <td className="adm-td">
                  <span className={`inline-flex items-center gap-1 text-xs font-semibold ${it.is_low ? "text-amber-800" : "text-emerald-800"}`}>
                    {it.is_low && <AlertTriangle className="h-3.5 w-3.5" />}
                    {it.available}
                  </span>
                </td>
                <td className="adm-td">
                  <button
                    onClick={() => { setAdjusting(it); setDelta("10"); setReason("receive"); setMarkDamaged(false); }}
                    className="adm-btn-secondary px-2.5 py-1 text-[11px]"
                  >
                    Adjust
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Append-only Movement Ledger */}
      <div className="adm-card overflow-x-auto">
        <div className="border-b border-borderLight px-4 py-3 text-xs font-semibold uppercase tracking-wider text-muted">
          Recent Movement Ledger (Append-Only)
        </div>
        <table className="w-full text-left">
          <thead className="border-b border-borderLight bg-canvas">
            <tr><th className="adm-th">Time</th><th className="adm-th">SKU</th><th className="adm-th">Delta</th><th className="adm-th">Reason</th><th className="adm-th">Actor</th><th className="adm-th">Note</th></tr>
          </thead>
          <tbody className="divide-y divide-borderLight text-xs">
            {movements.map((m) => (
              <tr key={m.id}>
                <td className="adm-td text-muted">{new Date(m.created_at).toLocaleString()}</td>
                <td className="adm-td font-mono">{m.sku}</td>
                <td className={`adm-td font-semibold ${m.delta >= 0 ? "text-emerald-700" : "text-rose-700"}`}>
                  {m.delta >= 0 ? `+${m.delta}` : m.delta}
                </td>
                <td className="adm-td">{fmtStatus(m.reason)}</td>
                <td className="adm-td">{m.actor}</td>
                <td className="adm-td text-muted">{m.note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {adjusting && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <form onSubmit={handleAdjust} className="w-full max-w-md space-y-4 rounded-lg bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between border-b border-borderLight pb-3">
              <h2 className="text-base font-semibold">Adjust Stock — {adjusting.sku}</h2>
              <button type="button" onClick={() => setAdjusting(null)}><X className="h-4 w-4" /></button>
            </div>
            <p className="text-xs text-muted">Current available: {adjusting.available} (On hand {adjusting.on_hand})</p>
            <div>
              <label className="adm-label">Quantity Delta (negative blocked if below 0)</label>
              <input type="number" required value={delta} onChange={(e) => setDelta(e.target.value)} className="adm-input" />
            </div>
            <div>
              <label className="adm-label">Reason (required per BR-S08)</label>
              <select value={reason} onChange={(e) => setReason(e.target.value)} className="adm-input">
                <option value="receive">Receive Stock</option>
                <option value="correction">Count Correction</option>
                <option value="damage">Damage</option>
                <option value="loss">Loss</option>
                <option value="other">Other</option>
              </select>
            </div>
            <label className="flex items-center gap-2 text-xs">
              <input type="checkbox" checked={markDamaged} onChange={(e) => setMarkDamaged(e.target.checked)} className="accent-primary" />
              Move units to Damaged column instead of reducing On Hand
            </label>
            <div>
              <label className="adm-label">Note</label>
              <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. Monthly cycle count" className="adm-input" />
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setAdjusting(null)} className="adm-btn-secondary">Cancel</button>
              <button type="submit" className="adm-btn-primary">Save Ledger Entry</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
