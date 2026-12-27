"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { Truck, CheckCircle2, FileText } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { formatMoney, formatStatusLabel } from "@/lib/money";
import type { OrderDetail } from "@/lib/types";

export default function TrackOrderDetailPage() {
  const { number } = useParams<{ number: string }>();
  const sp = useSearchParams();
  const email = sp.get("email") || "";
  const [order, setOrder] = useState<OrderDetail | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    apiFetch<OrderDetail>(`/orders/${number}/tracking/${email ? `?email=${encodeURIComponent(email)}` : ""}`)
      .then(setOrder)
      .catch((e) => setError(e instanceof ApiError ? e.message : "Order not found."))
      .finally(() => setLoading(false));
  }, [number, email]);

  if (loading) return <div className="container-editorial py-24 text-center text-sm text-muted">Loading tracking details...</div>;

  if (error || !order) {
    return (
      <div className="container-editorial py-24 text-center">
        <h1 className="font-serif text-3xl text-forest">Order not found</h1>
        <p className="mt-2 text-sm text-muted">Make sure both the order number and email address match.</p>
        <Link href="/track" className="btn-secondary mt-6">Try Another Lookup</Link>
      </div>
    );
  }

  return (
    <div className="container-editorial py-14 lg:py-20">
      <div className="mx-auto max-w-3xl">
        <div className="flex flex-wrap items-end justify-between gap-4 border-b border-beige pb-5">
          <div>
            <p className="section-eyebrow">Order Tracking</p>
            <h1 className="mt-1 font-serif text-4xl text-forest">{order.number}</h1>
          </div>
          <span className="rounded-sm bg-sage-soft px-3.5 py-1.5 text-xs font-medium uppercase tracking-wider text-forest">
            {formatStatusLabel(order.status)}
          </span>
        </div>

        {/* Shipment cards */}
        {order.shipments.length > 0 && (
          <div className="mt-8 space-y-4">
            {order.shipments.map((s) => (
              <div key={s.id} className="rounded-sm border border-beige bg-surface p-6">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-2.5">
                    <Truck className="h-5 w-5 text-sage" />
                    <div>
                      <p className="text-sm font-medium text-forest">{s.carrier} · {s.service}</p>
                      <p className="font-mono text-xs text-muted">Tracking: {s.tracking_no}</p>
                    </div>
                  </div>
                  <span className="text-xs uppercase tracking-wider text-sage">{formatStatusLabel(s.status)}</span>
                </div>
                {s.events.length > 0 && (
                  <ol className="mt-5 space-y-3 border-l border-beige pl-5">
                    {s.events.map((ev, i) => (
                      <li key={i} className="relative text-xs">
                        <span className="absolute -left-[25px] top-1 h-2 w-2 rounded-full bg-sage" />
                        <p className="font-medium text-ink">{ev.status} — {ev.location}</p>
                        <p className="text-muted">{new Date(ev.time).toLocaleString()}</p>
                      </li>
                    ))}
                  </ol>
                )}
              </div>
            ))}
          </div>
        )}

        {/* Order Timeline */}
        <div className="mt-8 rounded-sm border border-beige bg-surface p-6">
          <h2 className="font-serif text-2xl text-forest">Timeline</h2>
          <ol className="mt-4 space-y-3">
            {order.events.map((ev, idx) => (
              <li key={idx} className="flex items-start gap-3 text-sm">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-sage" />
                <div>
                  <p className="font-medium text-ink">{formatStatusLabel(ev.to_status)}</p>
                  {ev.note && <p className="text-xs text-muted">{ev.note}</p>}
                  <p className="text-[11px] text-muted">{new Date(ev.time).toLocaleString()}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>

        {/* Summary & Packing Slip */}
        <div className="mt-8 flex flex-wrap items-center justify-between gap-4 rounded-sm border border-beige bg-ivory p-6">
          <div className="text-sm">
            <p className="text-muted">Order Total</p>
            <p className="font-serif text-2xl text-forest">{formatMoney(order.total_minor, order.currency)}</p>
          </div>
          <a
            href={`/api/v1/orders/${order.number}/packing-slip/?email=${encodeURIComponent(order.email)}`}
            target="_blank"
            rel="noreferrer"
            className="btn-secondary"
          >
            <FileText className="h-4 w-4" /> Download Packing Slip
          </a>
        </div>
      </div>
    </div>
  );
}
