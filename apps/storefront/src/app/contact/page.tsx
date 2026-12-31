"use client";

import React, { useState } from "react";
import Link from "next/link";
import { CheckCircle2, Mail, MapPin, Package, Phone, Clock } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { useStore } from "@/components/StoreProvider";

export default function ContactPage() {
  const { config, toast } = useStore();
  const brandName = config?.brand_name || "Mridu Sut";
  const tagline = config?.tagline || "Little Moments, Wrapped in Love.";

  const [form, setForm] = useState({ name: "", email: "", category: "product", order_number: "", message: "" });
  const [sent, setSent] = useState(false);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await apiFetch("/contact/", { method: "POST", body: JSON.stringify(form) });
      setSent(true);
      toast("Message received!");
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Could not send message.", "error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="container-editorial py-14 lg:py-20">
      <div className="mx-auto max-w-5xl">
        <p className="section-eyebrow">Customer Support</p>
        <h1 className="mt-2 font-serif text-4xl font-normal text-forest lg:text-5xl">Contact {brandName}</h1>
        <p className="mt-2 font-serif text-lg italic text-sage">{tagline}</p>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-muted">
          Questions about organic muslin products, sizing, fabric care, gifting, orders, cancellations,
          or returns? Reach our support team through the form below.
        </p>

        <div className="mt-10 grid gap-8 lg:grid-cols-12">
          {/* Brand & Support Details Card (no invented contact info) */}
          <aside className="space-y-4 lg:col-span-5">
            <div className="rounded-2xl border border-beige bg-surface p-6 text-sm">
              <h2 className="font-serif text-2xl text-forest">{brandName}</h2>
              <p className="mt-1 text-xs text-muted">{tagline}</p>

              <dl className="mt-6 space-y-4 text-xs">
                <div className="flex items-start gap-3">
                  <Mail className="mt-0.5 h-4 w-4 shrink-0 text-sage" />
                  <div>
                    <dt className="font-medium uppercase tracking-wider text-forest">Support Email</dt>
                    <dd className="mt-0.5 text-muted">Submit a message via the support form; published email address will be confirmed by the store owner.</dd>
                  </div>
                </div>
                <div className="flex items-start gap-3">
                  <Phone className="mt-0.5 h-4 w-4 shrink-0 text-sage" />
                  <div>
                    <dt className="font-medium uppercase tracking-wider text-forest">Support Phone / WhatsApp</dt>
                    <dd className="mt-0.5 text-muted">To be published upon owner confirmation.</dd>
                  </div>
                </div>
                <div className="flex items-start gap-3">
                  <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-sage" />
                  <div>
                    <dt className="font-medium uppercase tracking-wider text-forest">Registered / Operating Address</dt>
                    <dd className="mt-0.5 text-muted">To be published upon owner confirmation.</dd>
                  </div>
                </div>
                <div className="flex items-start gap-3">
                  <Clock className="mt-0.5 h-4 w-4 shrink-0 text-sage" />
                  <div>
                    <dt className="font-medium uppercase tracking-wider text-forest">Support Hours & Escalation</dt>
                    <dd className="mt-0.5 text-muted">Support hours and grievance contact details will be published upon owner confirmation.</dd>
                  </div>
                </div>
              </dl>

              <div className="mt-6 space-y-2 border-t border-beige pt-5 text-xs">
                <p className="font-medium uppercase tracking-wider text-forest">Helpful Links</p>
                <div className="flex flex-wrap gap-x-4 gap-y-1.5">
                  <Link href="/track" className="inline-flex items-center gap-1 text-sage hover:underline">
                    <Package className="h-3.5 w-3.5" /> Track Order
                  </Link>
                  <Link href="/shipping-policy" className="text-sage hover:underline">Shipping Policy</Link>
                  <Link href="/returns-policy" className="text-sage hover:underline">Returns & Refunds</Link>
                  <Link href="/faq" className="text-sage hover:underline">FAQs</Link>
                </div>
              </div>
            </div>
          </aside>

          {/* Working Contact Form */}
          <div className="lg:col-span-7">
            {sent ? (
              <div className="rounded-2xl border border-sage/30 bg-sage-soft/50 p-10 text-center">
                <CheckCircle2 className="mx-auto h-10 w-10 text-sage" />
                <h2 className="mt-3 font-serif text-2xl text-forest">Thank you for writing</h2>
                <p className="mt-2 text-sm text-muted">Your message has been saved for the {brandName} support team.</p>
                <button
                  type="button"
                  onClick={() => {
                    setSent(false);
                    setForm({ name: "", email: "", category: "product", order_number: "", message: "" });
                  }}
                  className="btn-secondary mt-6"
                >
                  Send Another Message
                </button>
              </div>
            ) : (
              <form onSubmit={handleSubmit} className="space-y-4 rounded-2xl border border-beige bg-surface p-7">
                <h2 className="font-serif text-2xl text-forest">Send a Message</h2>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label className="label-editorial">Your Name *</label>
                    <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="input-editorial" />
                  </div>
                  <div>
                    <label className="label-editorial">Email Address *</label>
                    <input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="input-editorial" />
                  </div>
                </div>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label className="label-editorial">Topic</label>
                    <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} className="input-editorial">
                      <option value="product">Product & Materials</option>
                      <option value="sizing">Sizing & Fit</option>
                      <option value="order">Order Inquiry</option>
                      <option value="returns">Cancellation, Returns & Refunds</option>
                      <option value="gifting">Gifting</option>
                      <option value="privacy">Privacy & Data Request</option>
                      <option value="other">Other</option>
                    </select>
                  </div>
                  <div>
                    <label className="label-editorial">Order Number (optional)</label>
                    <input value={form.order_number} onChange={(e) => setForm({ ...form, order_number: e.target.value })} placeholder="OMD-2612-000001" className="input-editorial font-mono" />
                  </div>
                </div>
                <div>
                  <label className="label-editorial">Message *</label>
                  <textarea required minLength={10} rows={5} value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })} className="input-editorial" />
                </div>
                <button type="submit" disabled={loading} className="btn-primary w-full py-3.5">
                  {loading ? "Sending..." : "Send Message"}
                </button>
              </form>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
