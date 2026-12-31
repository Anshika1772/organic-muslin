"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Package,
  FolderTree,
  Boxes,
  ShoppingCart,
  RotateCcw,
  CreditCard,
  Users,
  ShieldCheck,
  Tag,
  MessageSquare,
  FileText,
  BarChart3,
  Bell,
  Settings,
  UserCog,
  ScrollText,
  LogOut,
  Search,
  Menu,
  X,
} from "lucide-react";
import { useAdmin } from "@/components/AdminProvider";
import { adminFetch } from "@/lib/api";

const NAV_ITEMS = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard, perm: null },
  { href: "/products", label: "Products", icon: Package, perm: "products" },
  { href: "/categories", label: "Categories", icon: FolderTree, perm: "products" },
  { href: "/inventory", label: "Inventory", icon: Boxes, perm: "inventory" },
  { href: "/orders", label: "Orders", icon: ShoppingCart, perm: "orders" },
  { href: "/returns", label: "Returns", icon: RotateCcw, perm: "returns" },
  { href: "/refunds", label: "Refunds", icon: CreditCard, perm: "refunds" },
  { href: "/customers", label: "Customers", icon: Users, perm: "customers" },
  { href: "/suppliers", label: "Suppliers & Certs", icon: ShieldCheck, perm: "suppliers" },
  { href: "/coupons", label: "Coupons", icon: Tag, perm: "promotions" },
  { href: "/reviews", label: "Reviews", icon: MessageSquare, perm: "reviews" },
  { href: "/cms", label: "Content (CMS)", icon: FileText, perm: "cms" },
  { href: "/reports", label: "Reports", icon: BarChart3, perm: "reports" },
  { href: "/notifications", label: "Notifications", icon: Bell, perm: "notifications" },
  { href: "/settings", label: "Settings", icon: Settings, perm: "settings" },
  { href: "/users", label: "Users & Roles", icon: UserCog, perm: "users" },
  { href: "/audit-logs", label: "Audit Logs", icon: ScrollText, perm: "audit" },
];

export function AdminShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { admin, loading, logout, hasPerm } = useAdmin();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [searchQ, setSearchQ] = useState("");
  const [searchResults, setSearchResults] = useState<{
    orders: { id: string; number: string; status: string }[];
    products: { id: string; name: string }[];
  } | null>(null);

  if (pathname === "/login") return <>{children}</>;

  if (loading || !admin) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-canvas text-sm text-muted">
        Verifying admin session & MFA...
      </div>
    );
  }

  const handleGlobalSearch = async (val: string) => {
    setSearchQ(val);
    if (val.trim().length < 2) {
      setSearchResults(null);
      return;
    }
    try {
      const res = await adminFetch<{ orders: { id: string; number: string; status: string }[]; products: { id: string; name: string }[] }>(
        `/search/?q=${encodeURIComponent(val)}`
      );
      setSearchResults(res);
    } catch {
      setSearchResults(null);
    }
  };

  const visibleLinks = NAV_ITEMS.filter((it) => !it.perm || hasPerm(it.perm));

  const SidebarContent = (
    <div className="flex h-full flex-col bg-sidebar text-white">
      <div className="flex h-16 items-center justify-between border-b border-white/10 px-5">
        <Link href="/" className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-md bg-accent font-serif text-xs font-semibold italic text-white">
            MS
          </span>
          <div>
            <p className="font-serif text-sm font-medium tracking-tight">Mridu Sut</p>
            <p className="text-[10px] uppercase tracking-wider text-clay">Admin Console</p>
          </div>
        </Link>
        <button className="lg:hidden" onClick={() => setSidebarOpen(false)}>
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-0.5 overflow-y-auto px-3 py-4">
        {visibleLinks.map(({ href, label, icon: Icon }) => {
          const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              onClick={() => setSidebarOpen(false)}
              className={`flex items-center gap-2.5 rounded-md px-3 py-2 text-[13px] font-medium transition-colors ${
                active ? "bg-accent text-white" : "text-white/75 hover:bg-sidebarHover hover:text-white"
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" strokeWidth={1.7} />
              <span className="truncate">{label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-white/10 p-4">
        <div className="mb-3">
          <p className="truncate text-xs font-medium">{admin.full_name}</p>
          <span className="mt-1 inline-block rounded bg-white/15 px-2 py-0.5 text-[10px] uppercase tracking-wider text-white/90">
            Role: {admin.role}
          </span>
        </div>
        <button
          onClick={logout}
          className="flex w-full items-center justify-center gap-2 rounded-md border border-white/20 px-3 py-1.5 text-xs text-white/85 hover:bg-sidebarHover"
        >
          <LogOut className="h-3.5 w-3.5" /> Sign Out
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-canvas">
      {/* Desktop Sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-60 lg:block">{SidebarContent}</aside>

      {/* Mobile Sidebar */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/40" onClick={() => setSidebarOpen(false)} />
          <div className="relative z-10 w-60">{SidebarContent}</div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col lg:pl-60">
        {/* Top Bar */}
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-2 border-b border-borderLight bg-white px-3 sm:gap-4 sm:px-5">
          <div className="flex min-w-0 flex-1 items-center gap-2 sm:gap-3">
            <button className="shrink-0 lg:hidden" onClick={() => setSidebarOpen(true)} aria-label="Open menu">
              <Menu className="h-5 w-5 text-ink" />
            </button>
            <div className="relative min-w-0 flex-1 max-w-xs sm:w-80 sm:flex-none">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
              <input
                type="search"
                value={searchQ}
                onChange={(e) => handleGlobalSearch(e.target.value)}
                placeholder="Search order #, email, SKU..."
                className="adm-input py-1.5 pl-9 text-xs"
              />
              {searchResults && (searchResults.orders.length > 0 || searchResults.products.length > 0) && (
                <div className="absolute left-0 right-0 top-10 z-30 rounded-md border border-borderLight bg-white p-2 shadow-lg">
                  {searchResults.orders.map((o) => (
                    <Link
                      key={o.id}
                      href="/orders"
                      onClick={() => { setSearchQ(""); setSearchResults(null); }}
                      className="flex justify-between rounded px-2.5 py-1.5 text-xs hover:bg-canvas"
                    >
                      <span className="font-mono font-medium">{o.number}</span>
                      <span className="text-muted">{o.status}</span>
                    </Link>
                  ))}
                  {searchResults.products.map((p) => (
                    <Link
                      key={p.id}
                      href="/products"
                      onClick={() => { setSearchQ(""); setSearchResults(null); }}
                      className="block rounded px-2.5 py-1.5 text-xs hover:bg-canvas"
                    >
                      {p.name}
                    </Link>
                  ))}
                </div>
              )}
            </div>
          </div>
          <div className="flex items-center gap-3">
            <span className="hidden rounded-md bg-primary-light px-2.5 py-1 text-[11px] font-medium text-primary sm:inline-block">
              MFA Verified
            </span>
            <Link href="/notifications" className="rounded-md p-2 text-muted hover:bg-canvas hover:text-ink" aria-label="Notifications">
              <Bell className="h-4 w-4" />
            </Link>
          </div>
        </header>

        <main className="min-w-0 flex-1 p-4 sm:p-7">{children}</main>
      </div>
    </div>
  );
}
