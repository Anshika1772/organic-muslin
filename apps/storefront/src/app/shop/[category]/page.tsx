import React, { Suspense } from "react";
import { ShopCatalog } from "@/components/ShopCatalog";

export default async function CategoryPage({ params }: { params: Promise<{ category: string }> }) {
  const { category } = await params;
  return (
    <Suspense fallback={<div className="container-editorial py-20 text-sm text-muted">Loading category...</div>}>
      <ShopCatalog initialCategory={category} />
    </Suspense>
  );
}
