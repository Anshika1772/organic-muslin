"use client";

import React, { useEffect, useState } from "react";
import { ChevronDown } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface FaqItem {
  id: string;
  title: string;
  body: { category?: string; answer?: string };
}

const FALLBACK_FAQS: FaqItem[] = [
  {
    id: "fb-cert",
    title: "Do you display GOTS certification on every product?",
    body: {
      category: "Certifications",
      answer: "No. Mridu Sut enforces an automated Claim Gate: certification records appear on a product page only when verified and unexpired in our database.",
    },
  },
  {
    id: "fb-payment",
    title: "Are my card details stored on your servers?",
    body: {
      category: "Payments",
      answer: "Never. All payments are processed through hosted/tokenised payment gateways. Raw card details are never collected or stored on Mridu Sut servers.",
    },
  },
  {
    id: "fb-gift",
    title: "Are prices hidden on gift orders?",
    body: {
      category: "Gifting",
      answer: "Yes. Marking an order as a gift lets you add a plain-text note (up to 250 characters), optional gift wrapping, and automatically hides all prices on the packing slip.",
    },
  },
  {
    id: "fb-track",
    title: "How can I track my order?",
    body: {
      category: "Orders & Shipping",
      answer: "Use the Track Order page in the footer with your order number and email address, or sign in to your Account Dashboard to view full order details.",
    },
  },
  {
    id: "fb-returns",
    title: "How do cancellations, returns, and refunds work?",
    body: {
      category: "Returns",
      answer: "Visit our Cancellation & Refund Policy or submit a request directly from your Account Dashboard for eligible orders. Defect claims support uploading 1–3 photos.",
    },
  },
];

export default function FaqPage() {
  const [faqs, setFaqs] = useState<FaqItem[]>(FALLBACK_FAQS);
  const [openId, setOpenId] = useState<string>(FALLBACK_FAQS[0].id);

  useEffect(() => {
    apiFetch<{ items: FaqItem[] }>("/content/faq/")
      .then((res) => {
        if (res.items && res.items.length > 0) {
          setFaqs(res.items);
          setOpenId(res.items[0].id);
        }
      })
      .catch(() => null);
  }, []);

  return (
    <div className="container-editorial py-14 lg:py-20">
      <div className="mx-auto max-w-3xl">
        <p className="section-eyebrow">Support</p>
        <h1 className="mt-2 font-serif text-4xl font-normal text-forest lg:text-5xl">
          Frequently Asked Questions
        </h1>
        <div className="mt-10 divide-y divide-beige border-y border-beige">
          {faqs.map((faq) => (
            <div key={faq.id}>
              <button
                type="button"
                onClick={() => setOpenId(openId === faq.id ? "" : faq.id)}
                className="flex w-full items-center justify-between gap-4 py-5 text-left"
              >
                <div>
                  {faq.body?.category && (
                    <span className="text-[10px] font-medium uppercase tracking-widest text-sage">
                      {faq.body.category}
                    </span>
                  )}
                  <p className="mt-1 font-serif text-xl text-forest">{faq.title}</p>
                </div>
                <ChevronDown className={`h-4 w-4 shrink-0 text-muted transition-transform ${openId === faq.id ? "rotate-180" : ""}`} />
              </button>
              {openId === faq.id && (
                <p className="pb-5 text-sm leading-relaxed text-ink/80">{faq.body?.answer}</p>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
