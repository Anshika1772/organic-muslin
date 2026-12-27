"use client";

import React, { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { ShopCatalog } from "@/components/ShopCatalog";

function SearchInner() {
  const sp = useSearchParams();
  const q = sp.get("q") || "";
  return <ShopCatalog initialQuery={q} heading={q ? `Search results for “${q}”` : "Search Essentials"} />;
}

export default function SearchPage() {
  return (
    <Suspense fallback={<div className="container-editorial py-20 text-sm text-muted">Searching...</div>}>
      <SearchInner />
    </Suspense>
  );
}
