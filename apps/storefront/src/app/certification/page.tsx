"use client";

import React, { useEffect, useState } from "react";
import { ShieldCheck, ExternalLink, AlertCircle } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface CertItem {
  id: string;
  type: string;
  number: string;
  scope: string;
  supplier_name: string;
  issued_at: string;
  expires_at: string;
  check_url: string;
  is_demo: boolean;
}

export default function CertificationPage() {
  const [certs, setCerts] = useState<CertItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<{ items: CertItem[] }>("/certifications/")
      .then((res) => setCerts(res.items || []))
      .catch(() => setCerts([]))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="container-editorial py-14 lg:py-20">
      <div className="mx-auto max-w-3xl">
        <p className="section-eyebrow">Transparency & Claim Gate</p>
        <h1 className="mt-2 font-serif text-4xl font-normal text-forest lg:text-5xl">
          Certification Information
        </h1>
        <p className="mt-4 text-[15px] leading-relaxed text-ink/80">
          GOTS (Global Organic Textile Standard) is a third-party certification covering organic fibre
          status and processing. Unlike marketing buzzwords, our platform enforces a strict system
          gate: <strong>only verified, unexpired records</strong> appear below and on linked product pages.
        </p>

        <div className="mt-10 space-y-4">
          <h2 className="font-serif text-2xl text-forest">Currently Verified & Active Records</h2>
          {loading ? (
            <p className="text-sm text-muted">Checking verified database records...</p>
          ) : certs.length === 0 ? (
            <div className="flex items-start gap-3 rounded-sm border border-beige bg-surface p-6 text-sm text-muted">
              <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-sage" />
              <div>
                No verified, active certificates are published yet. Pending or expired certificates
                are automatically hidden until verified by Operations.
              </div>
            </div>
          ) : (
            certs.map((c) => (
              <div key={c.id} className="rounded-sm border border-sage/25 bg-surface p-6">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex items-center gap-2 text-forest">
                    <ShieldCheck className="h-5 w-5 text-sage" />
                    <span className="font-mono text-sm font-medium">{c.number}</span>
                  </div>
                  {c.is_demo && (
                    <span className="rounded-sm bg-amber-100 px-2.5 py-0.5 text-[10px] font-medium uppercase tracking-wider text-amber-900">
                      Demo Sample Record
                    </span>
                  )}
                </div>
                <p className="mt-3 text-sm text-ink/80">{c.scope}</p>
                <div className="mt-4 grid gap-2 border-t border-beige pt-3 text-xs text-muted sm:grid-cols-3">
                  <span>Supplier: <strong className="text-ink">{c.supplier_name}</strong></span>
                  <span>Issued: <strong className="text-ink">{c.issued_at}</strong></span>
                  <span>Expires: <strong className="text-ink">{c.expires_at}</strong></span>
                </div>
                <a
                  href={c.check_url}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-4 inline-flex items-center gap-1 text-xs font-medium text-forest underline underline-offset-4"
                >
                  Verify in GOTS public database <ExternalLink className="h-3.5 w-3.5" />
                </a>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
