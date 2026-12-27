import Link from "next/link";

export default function NotFound() {
  return (
    <div className="container-editorial py-28 text-center">
      <p className="section-eyebrow">404</p>
      <h1 className="mt-3 font-serif text-5xl font-normal text-forest">We could not find that page</h1>
      <p className="mt-4 text-sm text-muted">Try browsing our collection or returning home.</p>
      <div className="mt-8 flex justify-center gap-4">
        <Link href="/" className="btn-primary">Go Home</Link>
        <Link href="/shop" className="btn-secondary">Shop Essentials</Link>
      </div>
    </div>
  );
}
