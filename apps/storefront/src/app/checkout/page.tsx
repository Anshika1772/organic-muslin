"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Lock, Gift, ShieldCheck, CheckCircle2, AlertTriangle, Truck } from "lucide-react";
import { useStore } from "@/components/StoreProvider";
import { apiFetch, ApiError } from "@/lib/api";
import { formatMoney } from "@/lib/money";

interface QuoteData {
  quote_id: string;
  currency: string;
  subtotal_minor: number;
  discount_minor: number;
  coupon_code: string;
  shipping_options: { id: string; method: string; label: string; price_minor: number; eta_min_days: number; eta_max_days: number }[];
  selected_shipping_method_id: string;
  selected_shipping_minor: number;
  gift_wrap_minor: number;
  tax_minor: number;
  tax_mode: string;
  duty: { mode: string; note: string };
  total_minor: number;
}

export default function CheckoutPage() {
  const router = useRouter();
  const { cart, config, customer, country, refreshCart, toast } = useStore();

  const [email, setEmail] = useState(customer?.email || "");
  const [phone, setPhone] = useState(customer?.phone || "");
  const [marketingConsent, setMarketingConsent] = useState(false);

  const [shipCountry, setShipCountry] = useState(country || "IN");
  const [recipientName, setRecipientName] = useState(customer?.full_name || "");
  const [line1, setLine1] = useState("");
  const [line2, setLine2] = useState("");
  const [city, setCity] = useState("");
  const [region, setRegion] = useState("");
  const [postalCode, setPostalCode] = useState("");

  const [shippingMethodId, setShippingMethodId] = useState("");
  const [couponCode, setCouponCode] = useState(cart?.coupon?.code || "");
  const [isGift, setIsGift] = useState(false);
  const [giftWrap, setGiftWrap] = useState(false);
  const [giftMessage, setGiftMessage] = useState("");

  const [quote, setQuote] = useState<QuoteData | null>(null);
  const [quoteError, setQuoteError] = useState("");
  const [waitlistEmail, setWaitlistEmail] = useState("");
  const [unsupportedCountry, setUnsupportedCountry] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  // Payment modal / Razorpay state
  const [pendingOrder, setPendingOrder] = useState<{
    order_number: string;
    total_minor: number;
    currency: string;
    payment?: { provider: string; provider_ref: string; key_id?: string; mode?: string };
  } | null>(null);
  const [payProcessing, setPayProcessing] = useState(false);
  const [payError, setPayError] = useState("");
  const [idemKey] = useState(() =>
    typeof crypto !== "undefined" && crypto.randomUUID ? crypto.randomUUID() : `idem-${Date.now()}`
  );

  // Browser test-access gate state (used only when store_mode === "test_closed")
  const isTestClosed = config?.store_mode === "test_closed";
  const [testGateChecked, setTestGateChecked] = useState(false);
  const [testUnlocked, setTestUnlocked] = useState(false);
  const [testCsrf, setTestCsrf] = useState("");
  const [testKeyInput, setTestKeyInput] = useState("");
  const [testGateBusy, setTestGateBusy] = useState(false);
  const [testGateError, setTestGateError] = useState("");

  useEffect(() => {
    if (!isTestClosed) {
      setTestGateChecked(true);
      setTestUnlocked(true);
      return;
    }
    setTestGateChecked(false);
    apiFetch<{ store_mode: string; unlocked: boolean; csrf_token: string }>("/checkout/test-access/")
      .then((res) => {
        setTestUnlocked(Boolean(res.unlocked));
        setTestCsrf(res.csrf_token || "");
      })
      .catch(() => {
        setTestUnlocked(false);
      })
      .finally(() => setTestGateChecked(true));
  }, [isTestClosed]);

  const handleUnlockTestCheckout = async (e: React.FormEvent) => {
    e.preventDefault();
    const candidate = testKeyInput.trim();
    setTestKeyInput(""); // Clear from React state immediately
    if (!candidate) return;
    setTestGateBusy(true);
    setTestGateError("");
    try {
      await apiFetch<{ unlocked: boolean }>("/checkout/test-access/", {
        method: "POST",
        headers: testCsrf ? { "X-CSRFToken": testCsrf } : undefined,
        body: JSON.stringify({ access_key: candidate }),
      });
      setTestUnlocked(true);
      toast("Test checkout unlocked for this session");
    } catch (err) {
      setTestUnlocked(false);
      setTestGateError(err instanceof ApiError ? err.message : "Could not unlock test checkout.");
    } finally {
      setTestGateBusy(false);
    }
  };

  const loadRazorpayScript = () =>
    new Promise<boolean>((resolve) => {
      if (typeof window === "undefined") return resolve(false);
      if ((window as unknown as { Razorpay?: unknown }).Razorpay) return resolve(true);
      const existing = document.querySelector('script[src="https://checkout.razorpay.com/v1/checkout.js"]');
      if (existing) {
        existing.addEventListener("load", () => resolve(true));
        existing.addEventListener("error", () => resolve(false));
        return;
      }
      const script = document.createElement("script");
      script.src = "https://checkout.razorpay.com/v1/checkout.js";
      script.async = true;
      script.onload = () => resolve(true);
      script.onerror = () => resolve(false);
      document.body.appendChild(script);
    });

  const openRazorpayCheckout = async (orderResp: {
    order_number: string;
    total_minor: number;
    currency: string;
    payment?: { provider: string; provider_ref: string; key_id?: string; mode?: string };
  }) => {
    const payInfo = orderResp.payment;
    if (!payInfo?.key_id || !payInfo.provider_ref) {
      setPayError("Razorpay checkout details are missing. Please contact support.");
      return;
    }
    setPayProcessing(true);
    setPayError("");
    const loaded = await loadRazorpayScript();
    if (!loaded) {
      setPayProcessing(false);
      setPayError("Could not load Razorpay Checkout. Check your connection and try again.");
      return;
    }
    const RazorpayCtor = (window as unknown as {
      Razorpay: new (opts: Record<string, unknown>) => {
        open: () => void;
        on: (event: string, cb: (resp: { error?: { description?: string } }) => void) => void;
      };
    }).Razorpay;

    const rzp = new RazorpayCtor({
      key: payInfo.key_id,
      amount: orderResp.total_minor,
      currency: orderResp.currency,
      name: config?.brand_name || "Mridu Sut",
      description: `Order ${orderResp.order_number}`,
      order_id: payInfo.provider_ref,
      prefill: { name: recipientName, email, contact: phone },
      theme: { color: "#1F3B32" },
      handler: async (resp: { razorpay_order_id: string; razorpay_payment_id: string; razorpay_signature: string }) => {
        try {
          await apiFetch(`/checkout/orders/${orderResp.order_number}/verify-payment/`, {
            method: "POST",
            body: JSON.stringify({
              razorpay_order_id: resp.razorpay_order_id,
              razorpay_payment_id: resp.razorpay_payment_id,
              razorpay_signature: resp.razorpay_signature,
            }),
          });
          await refreshCart();
          router.push(`/order/confirmation/${orderResp.order_number}?email=${encodeURIComponent(email)}`);
        } catch (err) {
          setPayError(
            err instanceof ApiError
              ? err.message
              : "Payment verification failed. Your order is held briefly while we confirm status."
          );
          setPayProcessing(false);
        }
      },
      modal: {
        ondismiss: () => {
          setPayProcessing(false);
          setPayError("Payment cancelled. Your stock reservation is saved for 15 minutes so you can retry.");
        },
      },
    });
    rzp.on("payment.failed", (resp) => {
      setPayProcessing(false);
      setPayError(
        resp?.error?.description ||
          "Your payment did not go through. Your order reservation is saved so you can try again."
      );
    });
    rzp.open();
  };

  useEffect(() => {
    if (customer) {
      setEmail((e) => e || customer.email);
      setPhone((p) => p || customer.phone);
      setRecipientName((n) => n || customer.full_name);
    }
  }, [customer]);

  // Live server quote on country/shipping/coupon/giftWrap change (PRD 30.6)
  useEffect(() => {
    if (!cart || cart.items.length === 0) return;
    if (isTestClosed && !testUnlocked) return;
    setQuoteError("");
    setUnsupportedCountry(false);
    apiFetch<QuoteData>("/checkout/quote/", {
      method: "POST",
      body: JSON.stringify({
        country: shipCountry,
        shipping_address: { country: shipCountry, postal_code: postalCode, region },
        shipping_method_id: shippingMethodId || undefined,
        coupon: couponCode || undefined,
        gift_wrap: isGift && giftWrap,
        email,
      }),
    })
      .then((q) => {
        setQuote(q);
        if (!shippingMethodId && q.selected_shipping_method_id) {
          setShippingMethodId(q.selected_shipping_method_id);
        }
      })
      .catch((err) => {
        if (err instanceof ApiError && err.code === "COUNTRY_NOT_SUPPORTED") {
          setUnsupportedCountry(true);
          setQuote(null);
        }
        setQuoteError(err instanceof ApiError ? err.message : "Could not calculate quote.");
      });
  }, [cart?.id, cart?.item_count, shipCountry, shippingMethodId, couponCode, isGift, giftWrap, isTestClosed, testUnlocked]);

  const handlePlaceOrder = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setFieldErrors({});
    setPayError("");
    try {
      const orderResp = await apiFetch<{
        order_number: string;
        total_minor: number;
        currency: string;
        payment?: { provider: string; provider_ref: string; key_id?: string; mode?: string };
      }>("/checkout/orders/", {
        method: "POST",
        headers: { "Idempotency-Key": idemKey },
        body: JSON.stringify({
          quote_id: quote?.quote_id,
          email,
          phone,
          shipping_address: {
            recipient_name: recipientName,
            phone,
            line1,
            line2,
            city,
            region,
            postal_code: postalCode,
            country: shipCountry,
          },
          shipping_method_id: shippingMethodId || quote?.selected_shipping_method_id,
          coupon: couponCode || undefined,
          gift: { is_gift: isGift, gift_wrap: isGift && giftWrap, message: giftMessage },
          marketing_consent: marketingConsent,
        }),
      });
      setPendingOrder(orderResp);
      if (orderResp.payment?.provider === "razorpay") {
        await openRazorpayCheckout(orderResp);
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setFieldErrors(err.fields || {});
        toast(err.message, "error");
      } else {
        toast("Could not place order.", "error");
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleSandboxPayment = async (outcome: "succeeded" | "failed") => {
    if (!pendingOrder) return;
    setPayProcessing(true);
    setPayError("");
    try {
      await apiFetch(`/checkout/orders/${pendingOrder.order_number}/sandbox-pay/`, {
        method: "POST",
        body: JSON.stringify({ outcome, method: "sandbox_card" }),
      });
      if (outcome === "succeeded") {
        await refreshCart();
        router.push(`/order/confirmation/${pendingOrder.order_number}?email=${encodeURIComponent(email)}`);
      } else {
        setPayError("Your payment did not go through. Your cart and order reservation are saved, so you can try again.");
      }
    } catch (err) {
      setPayError(err instanceof ApiError ? err.message : "Payment simulation failed.");
    } finally {
      setPayProcessing(false);
    }
  };

  const handleWaitlist = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await apiFetch<{ message: string }>("/waitlist/", {
        method: "POST",
        body: JSON.stringify({ email: waitlistEmail, country_code: shipCountry }),
      });
      toast(res.message);
      setWaitlistEmail("");
    } catch (err) {
      toast(err instanceof ApiError ? err.message : "Waitlist failed.", "error");
    }
  };

  if (!cart || cart.items.length === 0) {
    return (
      <div className="container-editorial py-24 text-center">
        <h1 className="font-serif text-4xl text-forest">Your bag is empty</h1>
        <p className="mt-3 text-sm text-muted">Add an item before heading to checkout.</p>
        <Link href="/shop" className="btn-primary mt-8">Browse Essentials</Link>
      </div>
    );
  }

  if (isTestClosed && !testUnlocked) {
    return (
      <div className="container-editorial py-20">
        <div className="mx-auto max-w-md rounded-lg border border-beige bg-white p-8 shadow-sm">
          <div className="flex items-center gap-2 text-forest">
            <Lock className="h-5 w-5 text-sage" />
            <h1 className="font-serif text-3xl font-normal">Test Mode Checkout</h1>
          </div>
          <p className="mt-3 text-sm text-muted">
            Mridu Sut is currently closed to real orders while payments are in test mode. Authorized testers may unlock checkout for this browser session.
          </p>
          {!testGateChecked ? (
            <p className="mt-6 text-xs text-muted">Checking session...</p>
          ) : (
            <form onSubmit={handleUnlockTestCheckout} className="mt-6 space-y-4">
              <div>
                <label htmlFor="test-access-key" className="block text-xs font-medium text-ink">
                  Test Access Key
                </label>
                <input
                  id="test-access-key"
                  type="password"
                  autoComplete="off"
                  value={testKeyInput}
                  onChange={(e) => setTestKeyInput(e.target.value)}
                  placeholder="Enter tester access key"
                  className="input-base mt-1"
                  required
                />
              </div>
              {testGateError && <p className="text-xs text-rose-700">{testGateError}</p>}
              <button type="submit" disabled={testGateBusy} className="btn-primary w-full justify-center">
                {testGateBusy ? "Verifying..." : "Unlock Test Checkout"}
              </button>
            </form>
          )}
          <div className="mt-6 border-t border-beige pt-4 text-center">
            <Link href="/shop" className="text-xs text-sage underline-offset-4 hover:underline">
              Continue browsing catalog
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const allCountries = config?.countries || [
    { code: "IN", name: "India", active: true, currency: "INR", tax_mode: "inclusive", duty_mode: "ddp", duty_note: "", free_shipping_threshold_minor: 199900, return_window_days: 15 },
    { code: "US", name: "United States", active: true, currency: "USD", tax_mode: "exclusive", duty_mode: "dap", duty_note: "", free_shipping_threshold_minor: 7500, return_window_days: 15 },
    { code: "GB", name: "United Kingdom", active: true, currency: "GBP", tax_mode: "inclusive", duty_mode: "ddp", duty_note: "", free_shipping_threshold_minor: 6000, return_window_days: 15 },
    { code: "DE", name: "Germany", active: false, currency: "EUR", tax_mode: "inclusive", duty_mode: "ddp", duty_note: "", free_shipping_threshold_minor: 8000, return_window_days: 15 },
  ];

  return (
    <div className="container-editorial py-12 lg:py-16">
      <div className="mb-8 flex flex-wrap items-center justify-between gap-4 border-b border-beige pb-5">
        <div>
          <h1 className="font-serif text-4xl font-normal text-forest">Checkout</h1>
          <p className="mt-1 flex items-center gap-1.5 text-xs text-muted">
            <Lock className="h-3.5 w-3.5 text-sage" /> Server-validated pricing · Guest checkout supported ·{" "}
            {config?.payment_mode === "razorpay" ? "Secured by Razorpay" : "Sandbox payment mode"}
          </p>
        </div>
        {!customer && (
          <Link href="/login" className="btn-ghost text-[11px]">
            Already have an account? Sign in
          </Link>
        )}
      </div>

      <div className="grid gap-12 lg:grid-cols-12">
        {/* Left: Form */}
        <form onSubmit={handlePlaceOrder} className="space-y-8 lg:col-span-7">
          {/* 1. Contact */}
          <section className="rounded-sm border border-beige bg-surface p-6">
            <h2 className="font-serif text-2xl text-forest">1. Contact Information</h2>
            <div className="mt-5 grid gap-4 sm:grid-cols-2">
              <div>
                <label className="label-editorial">Email Address *</label>
                <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="input-editorial" placeholder="parent@example.com" />
                {fieldErrors.email && <p className="mt-1 text-xs text-amber-800">{fieldErrors.email}</p>}
              </div>
              <div>
                <label className="label-editorial">Phone Number (for carrier) *</label>
                <input type="tel" required value={phone} onChange={(e) => setPhone(e.target.value)} className="input-editorial" placeholder="+91 98765 43210" />
                {fieldErrors.phone && <p className="mt-1 text-xs text-amber-800">{fieldErrors.phone}</p>}
              </div>
            </div>
            <label className="mt-4 flex items-center gap-2 text-xs text-muted">
              <input type="checkbox" checked={marketingConsent} onChange={(e) => setMarketingConsent(e.target.checked)} className="accent-forest" />
              Send me occasional launch updates and care guides (optional)
            </label>
          </section>

          {/* 2. Shipping Address */}
          <section className="rounded-sm border border-beige bg-surface p-6">
            <h2 className="font-serif text-2xl text-forest">2. Shipping Address</h2>
            <div className="mt-5 grid gap-4 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="label-editorial">Country / Region *</label>
                <select value={shipCountry} onChange={(e) => { setShipCountry(e.target.value); setShippingMethodId(""); }} className="input-editorial">
                  {allCountries.map((c) => (
                    <option key={c.code} value={c.code}>
                      {c.name} ({c.currency}){!c.active ? " — Coming Soon" : ""}
                    </option>
                  ))}
                </select>
              </div>
              <div className="sm:col-span-2">
                <label className="label-editorial">Full Name *</label>
                <input type="text" required value={recipientName} onChange={(e) => setRecipientName(e.target.value)} className="input-editorial" placeholder="Recipient full name" />
              </div>
              <div className="sm:col-span-2">
                <label className="label-editorial">Street Address *</label>
                <input type="text" required value={line1} onChange={(e) => setLine1(e.target.value)} className="input-editorial" placeholder="House no., street name" />
                {fieldErrors.line1 && <p className="mt-1 text-xs text-amber-800">{fieldErrors.line1}</p>}
              </div>
              <div className="sm:col-span-2">
                <label className="label-editorial">Apartment, Suite (optional)</label>
                <input type="text" value={line2} onChange={(e) => setLine2(e.target.value)} className="input-editorial" />
              </div>
              <div>
                <label className="label-editorial">City *</label>
                <input type="text" required value={city} onChange={(e) => setCity(e.target.value)} className="input-editorial" />
              </div>
              <div>
                <label className="label-editorial">State / Region</label>
                <input type="text" value={region} onChange={(e) => setRegion(e.target.value)} className="input-editorial" />
              </div>
              <div>
                <label className="label-editorial">Postal / PIN Code *</label>
                <input type="text" required value={postalCode} onChange={(e) => setPostalCode(e.target.value)} className="input-editorial" placeholder={shipCountry === "IN" ? "226001" : "Postal code"} />
                {fieldErrors.postal_code && <p className="mt-1 text-xs text-amber-800">{fieldErrors.postal_code}</p>}
              </div>
            </div>

            {unsupportedCountry && (
              <div className="mt-5 rounded-sm border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
                <p className="flex items-center gap-2 font-medium">
                  <AlertTriangle className="h-4 w-4" /> We do not ship to this country yet.
                </p>
                <div className="mt-2.5 flex gap-2">
                  <input type="email" value={waitlistEmail} onChange={(e) => setWaitlistEmail(e.target.value)} placeholder="Leave your email for launch alert" className="input-editorial py-1.5" />
                  <button type="button" onClick={handleWaitlist} className="btn-secondary shrink-0 px-3 py-1.5">Join Waitlist</button>
                </div>
              </div>
            )}
          </section>

          {/* 3. Delivery Method & Tax/Duty Disclosure */}
          {quote && !unsupportedCountry && (
            <section className="rounded-sm border border-beige bg-surface p-6">
              <h2 className="flex items-center gap-2 font-serif text-2xl text-forest">
                <Truck className="h-5 w-5 text-sage" strokeWidth={1.5} /> 3. Delivery Method
              </h2>
              <div className="mt-4 space-y-2.5">
                {quote.shipping_options.map((opt) => (
                  <label
                    key={opt.id}
                    className={`flex cursor-pointer items-center justify-between rounded-sm border p-3.5 text-sm transition-colors ${
                      shippingMethodId === opt.id ? "border-forest bg-sage-soft/40" : "border-beige hover:border-sage"
                    }`}
                  >
                    <div className="flex items-center gap-3">
                      <input type="radio" name="ship_method" checked={shippingMethodId === opt.id} onChange={() => setShippingMethodId(opt.id)} className="accent-forest" />
                      <div>
                        <p className="font-medium text-ink">{opt.label}</p>
                        <p className="text-xs text-muted">Est. {opt.eta_min_days}–{opt.eta_max_days} business days</p>
                      </div>
                    </div>
                    <span className="font-medium text-forest">
                      {opt.price_minor === 0 ? "Free" : formatMoney(opt.price_minor, quote.currency)}
                    </span>
                  </label>
                ))}
              </div>

              <div className="mt-4 rounded-sm bg-ivory p-3.5 text-xs text-muted">
                <p className="font-medium uppercase tracking-wider text-forest">
                  Tax & Duty Disclosure ({quote.duty.mode.toUpperCase()})
                </p>
                <p className="mt-1">{quote.duty.note}</p>
              </div>
            </section>
          )}

          {/* 4. Gift Options (FR-CHK-05 / BR-G01) */}
          <section className="rounded-sm border border-beige bg-surface p-6">
            <label className="flex cursor-pointer items-center gap-2.5">
              <input type="checkbox" checked={isGift} onChange={(e) => setIsGift(e.target.checked)} className="accent-forest" />
              <Gift className="h-4 w-4 text-sage" />
              <span className="font-serif text-xl text-forest">Sending as a gift?</span>
            </label>
            {isGift && (
              <div className="mt-4 space-y-3 border-t border-beige pt-4">
                <p className="text-xs text-sage">All prices will automatically be hidden on the packing slip.</p>
                <label className="flex items-center gap-2 text-sm text-ink">
                  <input type="checkbox" checked={giftWrap} onChange={(e) => setGiftWrap(e.target.checked)} className="accent-forest" />
                  Add plastic-free gift wrap & sage linen ribbon (+{formatMoney(config?.gift_wrap_price_minor || 14900, quote?.currency || "INR")})
                </label>
                <div>
                  <label className="label-editorial">Gift Message (max 250 characters)</label>
                  <textarea
                    rows={3}
                    maxLength={250}
                    value={giftMessage}
                    onChange={(e) => setGiftMessage(e.target.value)}
                    placeholder="Welcome, little one!"
                    className="input-editorial"
                  />
                  <p className="mt-1 text-right text-[11px] text-muted">{giftMessage.length}/250</p>
                </div>
              </div>
            )}
          </section>

          <button
            type="submit"
            disabled={submitting || unsupportedCountry || !quote}
            className="btn-primary w-full py-4 text-sm"
          >
            {submitting
              ? "Reserving Stock & Preparing Payment..."
              : config?.payment_mode === "razorpay"
              ? "Proceed to Payment"
              : "Continue to Payment (Sandbox)"}
          </button>
          <p className="text-center text-[11px] leading-relaxed text-muted">
            By placing an order, you acknowledge our{" "}
            <Link href="/terms" className="text-forest underline underline-offset-2">Terms & Conditions</Link>,{" "}
            <Link href="/privacy-policy" className="text-forest underline underline-offset-2">Privacy Policy</Link>,{" "}
            <Link href="/shipping-policy" className="text-forest underline underline-offset-2">Shipping Policy</Link>, and{" "}
            <Link href="/returns-policy" className="text-forest underline underline-offset-2">Cancellation & Refund Policy</Link>.
          </p>
          {quoteError && !unsupportedCountry && <p className="text-xs text-amber-800">{quoteError}</p>}
        </form>

        {/* Right: Sticky Summary */}
        <aside className="lg:col-span-5">
          <div className="sticky top-28 rounded-sm border border-beige bg-surface p-6">
            <h2 className="font-serif text-2xl text-forest">Order Summary</h2>
            <div className="mt-4 max-h-72 divide-y divide-beige/70 overflow-y-auto">
              {cart.items.map((item) => (
                <div key={item.variant_id} className="flex gap-3 py-3">
                  <img src={item.image} alt={item.image_alt} className="h-16 w-14 rounded-sm object-cover" />
                  <div className="flex-1 text-xs">
                    <p className="font-medium text-ink">{item.name}</p>
                    <p className="text-muted">{item.colour} · {item.size} × {item.quantity}</p>
                  </div>
                  <span className="text-xs font-medium text-forest">
                    {formatMoney(item.line_total_minor, quote?.currency || cart.currency)}
                  </span>
                </div>
              ))}
            </div>

            <div className="mt-4 flex gap-2 border-t border-beige pt-4">
              <input
                type="text"
                value={couponCode}
                onChange={(e) => setCouponCode(e.target.value.toUpperCase())}
                placeholder="Coupon code (e.g. WELCOME10)"
                className="input-editorial py-2 text-xs"
              />
            </div>

            <dl className="mt-4 space-y-2 border-t border-beige pt-4 text-sm">
              <div className="flex justify-between">
                <dt className="text-muted">Subtotal</dt>
                <dd>{formatMoney(quote?.subtotal_minor ?? cart.subtotal_minor, quote?.currency ?? cart.currency)}</dd>
              </div>
              {(quote?.discount_minor || 0) > 0 && (
                <div className="flex justify-between text-sage">
                  <dt>Discount ({quote?.coupon_code})</dt>
                  <dd>−{formatMoney(quote!.discount_minor, quote!.currency)}</dd>
                </div>
              )}
              <div className="flex justify-between">
                <dt className="text-muted">Shipping</dt>
                <dd>{quote ? (quote.selected_shipping_minor === 0 ? "Free" : formatMoney(quote.selected_shipping_minor, quote.currency)) : "—"}</dd>
              </div>
              {(quote?.gift_wrap_minor || 0) > 0 && (
                <div className="flex justify-between">
                  <dt className="text-muted">Gift Wrap</dt>
                  <dd>{formatMoney(quote!.gift_wrap_minor, quote!.currency)}</dd>
                </div>
              )}
              <div className="flex justify-between text-xs text-muted">
                <dt>{quote?.tax_mode === "inclusive" ? "Included Tax (est.)" : "Tax"}</dt>
                <dd>{quote ? formatMoney(quote.tax_minor, quote.currency) : "—"}</dd>
              </div>
              <div className="flex justify-between border-t border-beige pt-3 text-base font-medium text-forest">
                <dt>Total</dt>
                <dd>{formatMoney(quote?.total_minor ?? cart.estimated_total_minor, quote?.currency ?? cart.currency)}</dd>
              </div>
            </dl>
          </div>
        </aside>
      </div>

      {/* Hosted Payment Modal (Razorpay or Local Sandbox) */}
      {pendingOrder && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/60 p-4" role="dialog" aria-modal="true">
          <div className="w-full max-w-md rounded-sm bg-ivory p-7 shadow-2xl">
            <div className="flex items-center gap-2 text-sage">
              <ShieldCheck className="h-5 w-5" />
              <span className="text-[11px] font-medium uppercase tracking-widest">
                {pendingOrder.payment?.provider === "razorpay"
                  ? `Razorpay Checkout (${pendingOrder.payment.mode === "live" ? "Live" : "Test Mode"})`
                  : "Sandbox Payment Gateway"}
              </span>
            </div>
            <h2 className="mt-3 font-serif text-3xl text-forest">Complete payment</h2>
            <p className="mt-2 text-xs text-muted">
              Order <span className="font-mono text-ink">{pendingOrder.order_number}</span> created and stock reserved for 15 minutes.{" "}
              {pendingOrder.payment?.provider === "razorpay"
                ? "Payment is confirmed strictly after server-side signature verification."
                : "No live payment provider is configured yet — simulate the hosted gateway webhook below."}
            </p>
            <div className="my-5 rounded-sm border border-beige bg-surface p-4 text-center">
              <p className="text-xs uppercase tracking-wider text-muted">Amount Due</p>
              <p className="mt-1 font-serif text-3xl text-forest">
                {formatMoney(pendingOrder.total_minor, pendingOrder.currency)}
              </p>
            </div>
            {payError && (
              <div className="mb-4 rounded-sm border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                {payError}
              </div>
            )}
            {pendingOrder.payment?.provider === "razorpay" ? (
              <div className="space-y-2.5">
                <button
                  onClick={() => openRazorpayCheckout(pendingOrder)}
                  disabled={payProcessing}
                  className="btn-primary w-full py-3"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  {payProcessing ? "Verifying with Razorpay..." : "Pay Now with Razorpay"}
                </button>
              </div>
            ) : (
              <div className="space-y-2.5">
                <button
                  onClick={() => handleSandboxPayment("succeeded")}
                  disabled={payProcessing}
                  className="btn-primary w-full py-3"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  {payProcessing ? "Confirming webhook..." : "Simulate Successful Payment"}
                </button>
                <button
                  onClick={() => handleSandboxPayment("failed")}
                  disabled={payProcessing}
                  className="btn-secondary w-full py-3"
                >
                  Simulate Failed Payment (Test Retry)
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
