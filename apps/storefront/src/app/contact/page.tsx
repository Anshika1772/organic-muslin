"use client";

import React, { useState } from "react";
import { CheckCircle2 } from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api";
import { useStore } from "@/components/StoreProvider";

export default function ContactPage() {
  const { toast } = useStore();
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
      <div className="mx-auto max-w-2xl">
        <p className="section-eyebrow">Get in Touch</p>
        <h1 className="mt-2 font-serif text-4xl font-normal text-forest lg:text-5xl">Contact Us</h1>
        <p className="mt-3 text-sm text-muted">
          Questions about sizing, fabric care, gifting, or an existing order? We reply within 2 business days.
        </p>

        {sent ? (
          <div className="mt-8 rounded-sm border border-sage/30 bg-sage-soft/50 p-8 text-center">
            <CheckCircle2 className="mx-auto h-10 w-10 text-sage" />
            <h2 className="mt-3 font-serif text-2xl text-forest">Thank you for writing</h2>
            <p className="mt-2 text-sm text-muted">Your message has been logged for our support team.</p>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="mt-8 space-y-4 rounded-sm border border-beige bg-surface p-7">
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
                  <option value="returns">Returns & Refunds</option>
                  <option value="gifting">Gifting</option>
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
              <textarea required minLength={10} rows={4} value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })} className="input-editorial" />
            </div>
            <button type="submit" disabled={loading} className="btn-primary w-full py-3">
              {loading ? "Sending..." : "Send Message"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
