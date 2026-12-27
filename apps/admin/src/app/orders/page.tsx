"use client";

import React, { useEffect, useState } from "react";
import { Truck, FileText, X } from "lucide-react";
import { adminFetch, AdminApiError, getAdminToken } from "@/lib/api";
import { badgeClass, fmtMoney, fmtStatus } from "@/lib/format";
import { useAdmin } from "@/components/AdminProvider";

interface AdminOrder {
  id: string;
  number: string;
  status: string;
  allowed_transitions: string[];
  customer_name: string;
  email: string;
  phone: string;
  country: string;
  currency: string;
  total_minor: number;
  is_gift: boolean;
  gift_message: string;
  item_count: number;
  items: { id: string; name: string; sku: string; size: string; colour: string; quantity: number; unit_price_minor: number }[];
  shipments: { carrier: string; tracking_no: string; status: string }[];
  notes: { id: string; author: string; body: string; created_at: string }[];
  placed_at: string;
}

export default function AdminOrdersPage() {
  const { toast } = useAdmin();
  const [orders, setOrders] = useState<AdminOrder[]>([]);
  const [selected, setSelected] = useState<AdminOrder | null>(null);
  const [note, setNote] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const load = () => {
    adminFetch<{ items: AdminOrder[] }>(`/orders/${statusFilter ? `?status=${statusFilter}` : ""}`)
      .then((res) => setOrders(res.items));
  };

  useEffect(load, [statusFilter]);

  const handleStatusChange = async (orderId: string, nextStatus: string) => {
    try {
      await adminFetch(`/orders/${orderId}/status/`, {
        method: "PATCH",
        body: JSON.stringify({ status: nextStatus, note: `Moved to ${nextStatus}` }),
      });
      toast(`Order moved to ${fmtStatus(nextStatus)}`);
      setSelected(null);
      load();
    } catch (err) {
      toast(err instanceof AdminApiError ? err.message : "Invalid transition", "error");
    }
  };

  const handleCreateShipment = async (orderId: string) => {
    try {
      const res = await adminFetch<{ tracking_no: string }>(`/orders/${orderId}/shipment/`, {
        method: "POST",
        body: JSON.stringify({ carrier: "Sandbox Express" }),
      });
      toast(`Shipment created: ${res.tracking_no}`);
      setSelected(null);
      load();
    } catch (err) {
      toast(err instanceof AdminApiError ? err.message : "Shipment failed", "error");
    }
  };

  const handleAddNote = async () => {
    if (!selected || !note.trim()) return;
    const updated = await adminFetch<AdminOrder>(`/orders/${selected.id}/`, {
      method: "PATCH",
      body: JSON.stringify({ note }),
    });
    setSelected(updated);
    setNote("");
    toast("Internal note saved");
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-ink">Orders</h1>
          <p className="text-xs text-muted">Lifecycle state machine enforced on backend (BR-O02).</p>
        </div>
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="adm-input w-48 text-xs">
          <option value="">All Statuses</option>
          {["pending_payment", "paid", "processing", "packed", "shipped", "delivered", "cancelled", "return_requested"].map((s) => (
            <option key={s} value={s}>{fmtStatus(s)}</option>
          ))}
        </select>
      </div>

      <div className="adm-card overflow-x-auto">
        <table className="w-full text-left">
          <thead className="border-b border-borderLight bg-canvas">
            <tr>
              <th className="adm-th">Order #</th>
              <th className="adm-th">Date</th>
              <th className="adm-th">Customer</th>
              <th className="adm-th">Country</th>
              <th className="adm-th">Items</th>
              <th className="adm-th">Total</th>
              <th className="adm-th">Status</th>
              <th className="adm-th">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-borderLight">
            {orders.map((o) => (
              <tr key={o.id} className="hover:bg-canvas/50">
                <td className="adm-td font-mono text-xs font-medium text-primary">{o.number}</td>
                <td className="adm-td text-xs text-muted">{new Date(o.placed_at).toLocaleDateString()}</td>
                <td className="adm-td text-xs">
                  <p className="font-medium text-ink">{o.customer_name}</p>
                  <p className="text-muted">{o.email}</p>
                </td>
                <td className="adm-td text-xs">{o.country}</td>
                <td className="adm-td text-xs">{o.item_count} {o.is_gift ? "🎁" : ""}</td>
                <td className="adm-td text-xs font-medium">{fmtMoney(o.total_minor, o.currency)}</td>
                <td className="adm-td">
                  <span className={`rounded border px-2 py-0.5 text-[11px] font-medium ${badgeClass(o.status)}`}>
                    {fmtStatus(o.status)}
                  </span>
                </td>
                <td className="adm-td">
                  <button onClick={() => setSelected(o)} className="adm-btn-secondary px-2.5 py-1 text-[11px]">
                    Manage
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Order Drawer */}
      {selected && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/40">
          <div className="flex h-full w-full max-w-lg flex-col bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-borderLight px-6 py-4">
              <div>
                <h2 className="font-mono text-base font-semibold">{selected.number}</h2>
                <span className={`mt-1 inline-block rounded border px-2 py-0.5 text-[10px] font-medium ${badgeClass(selected.status)}`}>
                  {fmtStatus(selected.status)}
                </span>
              </div>
              <button onClick={() => setSelected(null)}><X className="h-5 w-5" /></button>
            </div>
            <div className="flex-1 space-y-5 overflow-y-auto p-6 text-xs">
              <div>
                <p className="font-semibold uppercase tracking-wider text-muted">Allowed Lifecycle Transitions (BR-O02)</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {selected.allowed_transitions.length === 0 ? (
                    <span className="text-muted">Terminal state — no further transitions.</span>
                  ) : (
                    selected.allowed_transitions.map((st) => (
                      <button
                        key={st}
                        onClick={() => handleStatusChange(selected.id, st)}
                        className="adm-btn-primary text-[11px]"
                      >
                        Mark {fmtStatus(st)}
                      </button>
                    ))
                  )}
                  {(selected.status === "packed" || selected.status === "processing" || selected.status === "paid") && (
                    <button onClick={() => handleCreateShipment(selected.id)} className="adm-btn-secondary text-[11px]">
                      <Truck className="h-3.5 w-3.5" /> Create Shipment & Label
                    </button>
                  )}
                </div>
              </div>

              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={async () => {
                    const res = await fetch(`/api/v1/admin/orders/${selected.id}/pdf/`, {
                      credentials: "include",
                      headers: { "X-Admin-Token": getAdminToken() },
                    });
                    if (!res.ok) { toast("Could not load invoice PDF", "error"); return; }
                    const blob = await res.blob();
                    window.open(URL.createObjectURL(blob), "_blank");
                  }}
                  className="adm-btn-secondary text-[11px]"
                >
                  <FileText className="h-3.5 w-3.5" /> Invoice PDF
                </button>
                <button
                  type="button"
                  onClick={async () => {
                    const res = await fetch(`/api/v1/admin/orders/${selected.id}/pdf/?type=packing-slip`, {
                      credentials: "include",
                      headers: { "X-Admin-Token": getAdminToken() },
                    });
                    if (!res.ok) { toast("Could not load packing slip PDF", "error"); return; }
                    const blob = await res.blob();
                    window.open(URL.createObjectURL(blob), "_blank");
                  }}
                  className="adm-btn-secondary text-[11px]"
                >
                  <FileText className="h-3.5 w-3.5" /> Packing Slip {selected.is_gift ? "(Prices Hidden)" : ""}
                </button>
              </div>

              {selected.is_gift && (
                <div className="rounded-md bg-primary-light p-3 text-primary">
                  <p className="font-semibold">Gift Order</p>
                  <p className="mt-1 italic">{selected.gift_message || "No message"}</p>
                </div>
              )}

              <div>
                <p className="mb-2 font-semibold uppercase tracking-wider text-muted">Items</p>
                <div className="divide-y divide-borderLight rounded-md border border-borderLight">
                  {selected.items.map((it) => (
                    <div key={it.id} className="flex justify-between p-3">
                      <div>
                        <p className="font-medium text-ink">{it.name}</p>
                        <p className="text-muted">{it.sku} · {it.colour} / {it.size} × {it.quantity}</p>
                      </div>
                      <span className="font-medium">{fmtMoney(it.unit_price_minor * it.quantity, selected.currency)}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <p className="mb-2 font-semibold uppercase tracking-wider text-muted">Internal Notes</p>
                <div className="flex gap-2">
                  <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Add internal note..." className="adm-input py-1.5 text-xs" />
                  <button onClick={handleAddNote} className="adm-btn-secondary shrink-0">Save</button>
                </div>
                <div className="mt-3 space-y-2">
                  {selected.notes.map((n) => (
                    <div key={n.id} className="rounded bg-canvas p-2.5">
                      <p className="text-ink">{n.body}</p>
                      <p className="mt-1 text-[10px] text-muted">{n.author} · {new Date(n.created_at).toLocaleString()}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
