"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { CheckCircle2, FileText, ArrowRight } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { formatMoney, formatStatusLabel } from "@/lib/money";
import type { OrderDetail } from "@/lib/types";

export default function OrderConfirmationPage() {
  const { number } = useParams<{ number: string }>();
  const sp = useSearchParams();
  const email = sp.get("email") || "";
  const [order, setOrder] = useState<OrderDetail | null>(null);

  useEffect(() => {
    apiFetch<OrderDetail>(`/orders/${number}/tracking/${email ? `?email=${encodeURIComponent(email)}` : ""}`)
      .then(setOrder)
      .catch(() => null);
  }, [number, email]);

  return (
    <div className="container-editorial py-16 lg:py-24">
      <div className="mx-auto max-w-2xl rounded-sm border border-beige bg-surface p-8 text-center sm:p-12">
        <CheckCircle2 className="mx-auto h-12 w-12 text-sage" strokeWidth={1.4} />
        <p className="section-eyebrow mt-4">Thank You</p>
        <h1 className="mt-2 font-serif text-4xl font-normal text-forest">Order confirmed</h1>
        <p className="mt-3 text-sm text-muted">
          Order reference <span className="font-mono font-medium text-forest">{number}</span>
          {order && ` · Status: ${formatStatusLabel(order.status)}`}
        </p>

        {order && (
          <div className="mt-8 border-t border-beige pt-6 text-left text-sm">
            <div className="space-y-2.5">
              {order.items.map((item) => (
                <div key={item.id} className="flex justify-between">
                  <span className="text-ink">
                    {item.name} ({item.colour}, {item.size}) × {item.quantity}
                  </span>
                  <span className="font-medium text-forest">
                    {formatMoney(item.line_total_minor, order.currency)}
                  </span>
                </div>
              ))}
            </div>
            <div className="mt-4 flex justify-between border-t border-beige pt-3 text-base font-medium text-forest">
              <span>Total Paid</span>
              <span>{formatMoney(order.total_minor, order.currency)}</span>
            </div>
            {order.is_gift && (
              <p className="mt-3 rounded-sm bg-sage-soft/60 p-3 text-xs text-forest">
                Gift order noted — prices are automatically hidden on the packing slip.
              </p>
            )}
          </div>
        )}

        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <Link href={`/track/${number}${email ? `?email=${encodeURIComponent(email)}` : ""}`} className="btn-primary">
            Track Order <ArrowRight className="h-3.5 w-3.5" />
          </Link>
          <a
            href={`/api/v1/orders/${number}/packing-slip/${email || order?.email ? `?email=${encodeURIComponent(email || order?.email || "")}` : ""}`}
            target="_blank"
            rel="noreferrer"
            className="btn-secondary"
          >
            <FileText className="h-3.5 w-3.5" /> Packing Slip PDF
          </a>
        </div>
      </div>
    </div>
  );
}
