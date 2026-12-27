"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Info } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface CmsPagePayload {
  slug: string;
  title: string;
  body: { heading?: string; sections?: { title: string; text: string }[] };
  is_tbd: boolean;
  updated_at: string;
}

export function EditorialCmsPage({
  slug,
  fallbackTitle,
  heroImage,
}: {
  slug: string;
  fallbackTitle: string;
  heroImage?: string;
}) {
  const [page, setPage] = useState<CmsPagePayload | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<CmsPagePayload>(`/content/page/?slug=${slug}`)
      .then(setPage)
      .catch(() => null)
      .finally(() => setLoading(false));
  }, [slug]);

  return (
    <div className="container-editorial py-14 lg:py-20">
      <div className="mx-auto max-w-3xl">
        <p className="section-eyebrow">{fallbackTitle}</p>
        <h1 className="mt-2 font-serif text-4xl font-normal text-forest lg:text-5xl">
          {page?.body?.heading || page?.title || fallbackTitle}
        </h1>

        {page?.is_tbd && (
          <div className="mt-6 flex items-start gap-2.5 rounded-sm border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
            <Info className="mt-0.5 h-4 w-4 shrink-0" />
            <span>
              <strong>Pending Business / Legal Approval (TBD):</strong> This page contains draft placeholder copy
              managed in the CMS and must be reviewed before commercial launch.
            </span>
          </div>
        )}

        {heroImage && (
          <div className="mt-8 aspect-[16/9] overflow-hidden rounded-sm bg-beige/40">
            <img src={heroImage} alt={fallbackTitle} className="h-full w-full object-cover" />
          </div>
        )}

        {loading ? (
          <div className="mt-10 space-y-4">
            <div className="h-6 w-1/2 animate-pulse rounded bg-beige/60" />
            <div className="h-20 w-full animate-pulse rounded bg-beige/60" />
          </div>
        ) : (
          <div className="mt-10 space-y-10 border-t border-beige pt-8">
            {(page?.body?.sections || []).map((sec) => (
              <section key={sec.title}>
                <h2 className="font-serif text-2xl font-normal text-forest">{sec.title}</h2>
                <p className="mt-3 text-[15px] leading-relaxed text-ink/80">{sec.text}</p>
              </section>
            ))}
          </div>
        )}

        <div className="mt-12 flex flex-wrap items-center justify-between gap-4 border-t border-beige pt-6 text-xs text-muted">
          <span>
            {page?.updated_at ? `Last updated: ${new Date(page.updated_at).toLocaleDateString()}` : ""}
          </span>
          <Link href="/shop" className="btn-ghost">
            Explore Collection →
          </Link>
        </div>
      </div>
    </div>
  );
}
