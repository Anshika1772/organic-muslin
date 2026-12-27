import React, { Suspense } from "react";
import { ShopCatalog } from "@/components/ShopCatalog";

export default function ShopPage() {
  return (
    <Suspense fallback={<div className="container-editorial py-20 text-sm text-muted">Loading essentials...</div>}>
      <ShopCatalog />
    </Suspense>
  );
}
