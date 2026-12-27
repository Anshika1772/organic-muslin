"use client";

import React, { useEffect, useState } from "react";
import { ChevronDown } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface FaqItem {
  id: string;
  title: string;
  body: { category?: string; answer?: string };
}

export default function FaqPage() {
  const [faqs, setFaqs] = useState<FaqItem[]>([]);
  const [openId, setOpenId] = useState<string>("");

  useEffect(() => {
    apiFetch<{ items: FaqItem[] }>("/content/faq/")
      .then((res) => {
        setFaqs(res.items || []);
        if (res.items?.[0]) setOpenId(res.items[0].id);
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
