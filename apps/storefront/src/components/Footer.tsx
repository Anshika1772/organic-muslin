"use client";

import React, { useState } from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { useStore } from "@/components/StoreProvider";
import { apiFetch, ApiError } from "@/lib/api";

export function Footer() {
  const { config, toast } = useStore();
  const [email, setEmail] = useState("");
  const [consent, setConsent] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const brandName = config?.brand_name || "Mridu Sut";
  const tagline = config?.tagline || "Little Moments, Wrapped in Love.";

  const handleSubscribe = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!consent) {
      toast("Please tick the consent box to subscribe.", "error");
      return;
    }
    setSubmitting(true);
    try {
      const res = await apiFetch<{ message: string }>("/newsletter/", {
        method: "POST",
        body: JSON.stringify({ email, consent: true, source: "footer" }),
      });
      toast(res.message);
      setEmail("");
      setConsent(false);
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Subscription failed.", "error");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <footer className="relative overflow-hidden border-t border-beige bg-forest text-ivory">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-24 right-1/4 h-72 w-72 rounded-full bg-sage/25 blur-3xl"
      />
      <div className="container-editorial relative py-16">
        <div className="grid gap-12 lg:grid-cols-12">
          {/* Brand + Newsletter */}
          <div className="lg:col-span-5">
            <p className="font-serif text-4xl font-normal italic tracking-tight">{brandName}</p>
            <p className="mt-1.5 font-mono text-[10px] uppercase tracking-[0.2em] text-clay">
              {tagline}
            </p>
            <p className="mt-3 max-w-sm text-sm leading-relaxed text-ivory/75">
              Calm, honest organic muslin baby essentials designed around softness, breathability,
              and verifiable material transparency.
            </p>
            <form onSubmit={handleSubscribe} className="mt-7 max-w-sm">
              <p className="text-[11px] font-medium uppercase tracking-[0.18em] text-ivory/70">
                Receive launch notes & care guides
              </p>
              <div className="mt-2.5 flex gap-2">
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Your email address"
                  aria-label="Newsletter email address"
                  className="flex-1 rounded-full border border-ivory/25 bg-ivory/10 px-4 py-2.5 text-sm text-ivory placeholder:text-ivory/50 focus:border-ivory focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex items-center justify-center rounded-full bg-ivory px-5 py-2.5 text-xs font-medium uppercase tracking-wider text-forest transition-all duration-200 hover:-translate-y-0.5 hover:bg-sage-soft disabled:opacity-50"
                  aria-label="Subscribe to newsletter"
                >
                  <ArrowRight className="h-4 w-4" />
                </button>
              </div>
              <label className="mt-2.5 flex items-start gap-2 text-[11px] leading-snug text-ivory/70">
                <input
                  type="checkbox"
                  checked={consent}
                  onChange={(e) => setConsent(e.target.checked)}
                  className="mt-0.5 accent-sage"
                />
                <span>I agree to receive occasional product updates and care guides. Unsubscribe anytime.</span>
              </label>
            </form>
          </div>

          {/* Link Columns */}
          <div className="grid grid-cols-2 gap-8 sm:grid-cols-3 lg:col-span-7">
            <div>
              <h3 className="text-[11px] font-medium uppercase tracking-[0.18em] text-ivory/60">Shop</h3>
              <ul className="mt-4 space-y-2.5 text-sm text-ivory/85">
                <li><Link href="/shop" className="hover:text-ivory hover:underline">Shop All</Link></li>
                <li><Link href="/shop/swaddles" className="hover:text-ivory hover:underline">Swaddles</Link></li>
                <li><Link href="/shop/baby-apparel" className="hover:text-ivory hover:underline">Baby Apparel</Link></li>
                <li><Link href="/shop/accessories" className="hover:text-ivory hover:underline">Accessories</Link></li>
                <li><Link href="/shop/gift-sets" className="hover:text-ivory hover:underline">Gift Sets</Link></li>
              </ul>
            </div>

            <div>
              <h3 className="text-[11px] font-medium uppercase tracking-[0.18em] text-ivory/60">Our Brand</h3>
              <ul className="mt-4 space-y-2.5 text-sm text-ivory/85">
                <li><Link href="/about" className="hover:text-ivory hover:underline">About Us</Link></li>
                <li><Link href="/materials" className="hover:text-ivory hover:underline">Our Materials</Link></li>
                <li><Link href="/certification" className="hover:text-ivory hover:underline">Certifications</Link></li>
                <li><Link href="/care-guide" className="hover:text-ivory hover:underline">Care Guide</Link></li>
                <li><Link href="/faq" className="hover:text-ivory hover:underline">FAQs</Link></li>
              </ul>
            </div>

            <div>
              <h3 className="text-[11px] font-medium uppercase tracking-[0.18em] text-ivory/60">Support</h3>
              <ul className="mt-4 space-y-2.5 text-sm text-ivory/85">
                <li><Link href="/track" className="hover:text-ivory hover:underline">Track Order</Link></li>
                <li><Link href="/contact" className="hover:text-ivory hover:underline">Contact Us</Link></li>
                <li><Link href="/shipping-policy" className="hover:text-ivory hover:underline">Shipping Policy</Link></li>
                <li><Link href="/returns-policy" className="hover:text-ivory hover:underline">Returns & Refunds</Link></li>
                <li><Link href="/privacy-policy" className="hover:text-ivory hover:underline">Privacy Policy</Link></li>
                <li><Link href="/terms" className="hover:text-ivory hover:underline">Terms & Conditions</Link></li>
                <li><Link href="/cookies" className="hover:text-ivory hover:underline">Cookie Notice</Link></li>
              </ul>
            </div>
          </div>
        </div>

        <div className="mt-14 flex flex-col items-start justify-between gap-4 border-t border-ivory/15 pt-6 text-xs text-ivory/60 sm:flex-row sm:items-center">
          <p>
            © {new Date().getFullYear()} {brandName} — {tagline}
          </p>
          <p>Secure hosted checkout · Card details are never stored on our servers.</p>
        </div>
      </div>
    </footer>
  );
}
