import crypto from "crypto";
import { NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";
export const maxDuration = 30;

async function proxy(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  const rawBase = process.env.BACKEND_INTERNAL_URL;
  if (!rawBase && process.env.NODE_ENV === "production") {
    return NextResponse.json(
      { error: { code: "CONFIG_ERROR", message: "Backend URL is not configured.", fields: {} } },
      { status: 500 }
    );
  }
  const backendBase = (rawBase || "http://127.0.0.1:8000").replace(/\/$/, "");
  const joined = path.join("/");
  const search = request.nextUrl.search || "";
  // Django routes expect a trailing slash
  const targetUrl = `${backendBase}/api/v1/${joined}${joined.endsWith("/") ? "" : "/"}${search}`;

  const headers = new Headers();
  const forwardHeaders = [
    "cookie",
    "content-type",
    "accept",
    "x-cart-key",
    "x-country",
    "x-customer-token",
    "x-test-checkout-key",
    "idempotency-key",
    "x-csrftoken",
    "x-webhook-signature",
    "x-webhook-timestamp",
    "origin",
    "referer",
    "user-agent",
  ];
  for (const name of forwardHeaders) {
    const val = request.headers.get(name);
    if (val) headers.set(name, val);
  }

  // Extract authentic client IP set by Vercel's edge (never trust spoofed leftmost X-Forwarded-For)
  const vercelIp = (request.headers.get("x-vercel-forwarded-for") || "").split(",")[0].trim();
  const realIp = (request.headers.get("x-real-ip") || "").trim();
  const xffParts = (request.headers.get("x-forwarded-for") || "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
  const clientIp = vercelIp || realIp || (xffParts.length ? xffParts[xffParts.length - 1] : "");
  if (clientIp) {
    headers.set("x-forwarded-for", clientIp);
    const proxySecret = process.env.PROXY_SHARED_SECRET || "";
    if (proxySecret) {
      const sig = crypto.createHmac("sha256", proxySecret).update(clientIp).digest("hex");
      headers.set("x-proxy-client-ip", clientIp);
      headers.set("x-proxy-ip-sig", sig);
    }
  }

  const method = request.method;
  const body = method === "GET" || method === "HEAD" ? undefined : await request.arrayBuffer();

  try {
    const upstream = await fetch(targetUrl, {
      method,
      headers,
      body,
      redirect: "manual",
      cache: "no-store",
    });

    const respHeaders = new Headers();
    const copyHeaders = ["content-type", "content-disposition", "x-request-id", "retry-after"];
    for (const h of copyHeaders) {
      const val = upstream.headers.get(h);
      if (val) respHeaders.set(h, val);
    }
    const setCookies = upstream.headers.getSetCookie?.() || [];
    for (const c of setCookies) {
      respHeaders.append("set-cookie", c);
    }

    const buf = await upstream.arrayBuffer();
    return new NextResponse(buf, {
      status: upstream.status,
      headers: respHeaders,
    });
  } catch {
    return NextResponse.json(
      { error: { code: "BAD_GATEWAY", message: "Backend service temporarily unavailable.", fields: {} } },
      { status: 502 }
    );
  }
}

export const GET = proxy;
export const POST = proxy;
export const PATCH = proxy;
export const PUT = proxy;
export const DELETE = proxy;
export const OPTIONS = proxy;
