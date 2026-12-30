"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { apiFetch } from "@/lib/api";

export interface PolicySection {
  title: string;
  text: string;
}

interface CmsPagePayload {
  slug: string;
  title: string;
  body: { heading?: string; sections?: PolicySection[] };
  is_tbd: boolean;
  updated_at: string;
}

export function EditorialCmsPage({
  slug,
  fallbackTitle,
  fallbackHeading,
  fallbackSections = [],
  heroImage,
}: {
  slug: string;
  fallbackTitle: string;
  fallbackHeading?: string;
  fallbackSections?: PolicySection[];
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

  const cmsSections = page?.body?.sections?.filter((s) => s?.title && s?.text) || [];
  const hasCmsContent = cmsSections.length > 0 && !page?.is_tbd;
  const displaySections = hasCmsContent ? cmsSections : fallbackSections;
  const displayHeading =
    hasCmsContent && page?.body?.heading
      ? page.body.heading
      : fallbackHeading || page?.title || fallbackTitle;

  return (
    <div className="container-editorial py-14 lg:py-20">
      <div className="mx-auto max-w-3xl">
        <p className="section-eyebrow">{fallbackTitle}</p>
        <h1 className="mt-2 font-serif text-4xl font-normal text-forest lg:text-5xl">
          {displayHeading}
        </h1>

        {heroImage && (
          <div className="mt-8 aspect-[16/9] overflow-hidden rounded-2xl border border-beige bg-beige/40">
            <img src={heroImage} alt={fallbackTitle} className="h-full w-full object-cover" />
          </div>
        )}

        {loading && displaySections.length === 0 ? (
          <div className="mt-10 space-y-4">
            <div className="h-6 w-1/2 animate-pulse rounded bg-beige/60" />
            <div className="h-20 w-full animate-pulse rounded bg-beige/60" />
          </div>
        ) : (
          <div className="mt-10 space-y-9 border-t border-beige pt-8">
            {displaySections.map((sec) => (
              <section key={sec.title}>
                <h2 className="font-serif text-2xl font-normal text-forest">{sec.title}</h2>
                <p className="mt-3 whitespace-pre-line text-[15px] leading-relaxed text-ink/80">
                  {sec.text}
                </p>
              </section>
            ))}
          </div>
        )}

        <div className="mt-12 flex flex-wrap items-center justify-between gap-4 border-t border-beige pt-6 text-xs text-muted">
          <span>
            {hasCmsContent && page?.updated_at
              ? `Last updated: ${new Date(page.updated_at).toLocaleDateString()}`
              : "Mridu Sut — Little Moments, Wrapped in Love."}
          </span>
          <div className="flex flex-wrap items-center gap-5">
            <Link href="/contact" className="text-forest hover:underline">
              Contact Support
            </Link>
            <Link href="/shop" className="btn-ghost">
              Explore Collection →
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
