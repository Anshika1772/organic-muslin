import type { Metadata } from "next";
import "./globals.css";
import { StoreProvider } from "@/components/StoreProvider";
import { Header } from "@/components/Header";
import { Footer } from "@/components/Footer";
import { MiniCartDrawer } from "@/components/MiniCartDrawer";

export const metadata: Metadata = {
  title: {
    default: "Mridu Sut — Little Moments, Wrapped in Love.",
    template: "%s | Mridu Sut",
  },
  description:
    "Mridu Sut — Little Moments, Wrapped in Love. Breathable organic muslin swaddles, gentle newborn apparel, accessories, and plastic-free gift sets designed with complete material transparency.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,SOFT,wght@0,9..144,50..100,400..600;1,9..144,50..100,400..500&family=JetBrains+Mono:wght@400;500&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="flex min-h-screen flex-col font-sans text-ink antialiased overflow-x-clip">
        <StoreProvider>
          <Header />
          <main className="flex-1 overflow-x-clip">{children}</main>
          <Footer />
          <MiniCartDrawer />
        </StoreProvider>
      </body>
    </html>
  );
}
