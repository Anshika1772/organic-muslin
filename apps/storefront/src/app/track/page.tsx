"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { PackageSearch } from "lucide-react";

export default function TrackLookupPage() {
  const router = useRouter();
  const [orderNumber, setOrderNumber] = useState("");
  const [email, setEmail] = useState("");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!orderNumber.trim()) return;
    router.push(`/track/${encodeURIComponent(orderNumber.trim().toUpperCase())}?email=${encodeURIComponent(email.trim())}`);
  };

  return (
    <div className="container-editorial py-20">
      <div className="mx-auto max-w-md rounded-sm border border-beige bg-surface p-8">
        <PackageSearch className="h-8 w-8 text-sage" strokeWidth={1.4} />
        <h1 className="mt-4 font-serif text-3xl text-forest">Track your order</h1>
        <p className="mt-2 text-sm text-muted">
          Enter your order number and the email used at checkout to protect your privacy.
        </p>
        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label className="label-editorial">Order Number</label>
            <input required value={orderNumber} onChange={(e) => setOrderNumber(e.target.value)} placeholder="OMD-2612-000002" className="input-editorial font-mono" />
          </div>
          <div>
            <label className="label-editorial">Checkout Email</label>
            <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="parent@example.com" className="input-editorial" />
          </div>
          <button type="submit" className="btn-primary w-full">
            View Tracking Status
          </button>
        </form>
      </div>
    </div>
  );
}
