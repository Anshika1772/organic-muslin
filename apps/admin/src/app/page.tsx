"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import { AlertTriangle, ShieldAlert, ArrowUpRight } from "lucide-react";
import { adminFetch } from "@/lib/api";
import { fmtMoney, fmtStatus } from "@/lib/format";

interface DashboardData {
  role: string;
  can_see_money: boolean;
  range: string;
  metrics: {
    total_orders: number;
    orders_today: number;
    pending_orders: number;
    processing_orders: number;
    shipped_orders: number;
    delivered_orders: number;
    cancelled_orders: number;
    low_stock_count: number;
    open_returns: number;
    pending_refunds: number;
    expiring_certs_count: number;
    pending_reviews: number;
  };
  money: {
    currency: string;
    sales_today_minor: number;
    revenue_minor: number;
    refunds_minor: number;
    aov_minor: number;
  } | null;
  charts: {
    over_time: { date: string; orders: number; sales_minor: number }[];
    top_products: { name: string; units: number; revenue_minor: number | null }[];
    by_status: { status: string; count: number }[];
    by_country: { country: string; orders: number }[];
  };
}

const PIE_COLORS = ["#29483E", "#547568", "#8BA499", "#C2B29B", "#EDE4D8", "#9CA3AF"];

export default function AdminDashboardPage() {
  const [range, setRange] = useState("30d");
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    adminFetch<DashboardData>(`/dashboard/?range=${range}`)
      .then(setData)
      .catch(() => null)
      .finally(() => setLoading(false));
  }, [range]);

  if (loading || !data) {
    return <div className="p-8 text-sm text-muted">Loading live dashboard metrics...</div>;
  }

  const m = data.metrics;
  const chartData = data.charts.over_time.map((d) => ({
    ...d,
    sales_major: d.sales_minor / 100,
  }));

  return (
    <div className="min-w-0 space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-xl font-semibold text-ink">Dashboard</h1>
          <p className="text-xs text-muted">
            Live database metrics · Role: <strong className="uppercase">{data.role}</strong>
            {!data.can_see_money && " (Financial KPIs hidden per RBAC matrix)"}
          </p>
        </div>
        <div className="flex max-w-full flex-wrap gap-1 rounded-md border border-borderLight bg-white p-1 sm:gap-1.5">
          {[
            { k: "today", l: "Today" },
            { k: "7d", l: "7 Days" },
            { k: "30d", l: "30 Days" },
            { k: "month", l: "This Month" },
          ].map((opt) => (
            <button
              key={opt.k}
              onClick={() => setRange(opt.k)}
              className={`rounded px-2.5 py-1 text-xs font-medium transition-colors sm:px-3 ${
                range === opt.k ? "bg-primary text-white" : "text-muted hover:text-ink"
              }`}
            >
              {opt.l}
            </button>
          ))}
        </div>
      </div>

      {/* Alert Banners */}
      {(m.low_stock_count > 0 || m.expiring_certs_count > 0) && (
        <div className="grid gap-3 md:grid-cols-2">
          {m.low_stock_count > 0 && (
            <Link href="/inventory?low=1" className="flex items-center justify-between rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900 hover:bg-amber-100/70">
              <span className="flex items-center gap-2 font-medium">
                <AlertTriangle className="h-4 w-4" /> {m.low_stock_count} SKU(s) at or below low-stock threshold
              </span>
              <ArrowUpRight className="h-4 w-4" />
            </Link>
          )}
          {m.expiring_certs_count > 0 && (
            <Link href="/suppliers" className="flex items-center justify-between rounded-md border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-900 hover:bg-rose-100/70">
              <span className="flex items-center gap-2 font-medium">
                <ShieldAlert className="h-4 w-4" /> {m.expiring_certs_count} certificate(s) expiring within 30 days
              </span>
              <ArrowUpRight className="h-4 w-4" />
            </Link>
          )}
        </div>
      )}

      {/* Financial KPIs (ONLY visible to Owner & Finance — PRD 34.2 / UAT-33) */}
      {data.can_see_money && data.money && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { label: "Sales Today", value: fmtMoney(data.money.sales_today_minor, data.money.currency) },
            { label: "Net Revenue (Range)", value: fmtMoney(data.money.revenue_minor, data.money.currency) },
            { label: "Average Order Value", value: fmtMoney(data.money.aov_minor, data.money.currency) },
            { label: "Refunds Completed", value: fmtMoney(data.money.refunds_minor, data.money.currency) },
          ].map((kpi) => (
            <div key={kpi.label} className="adm-card min-w-0 p-4 sm:p-5">
              <p className="text-xs font-medium text-muted">{kpi.label}</p>
              <p className="mt-2 truncate text-2xl font-semibold text-primary">{kpi.value}</p>
            </div>
          ))}
        </div>
      )}

      {/* Operational KPIs */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
        {[
          { label: "Total Orders", value: m.total_orders },
          { label: "Orders Today", value: m.orders_today },
          { label: "Pending", value: m.pending_orders },
          { label: "Processing", value: m.processing_orders },
          { label: "Shipped", value: m.shipped_orders },
          { label: "Delivered", value: m.delivered_orders },
          { label: "Cancelled", value: m.cancelled_orders },
          { label: "Low Stock", value: m.low_stock_count },
          { label: "Open Returns", value: m.open_returns },
          { label: "Pending Refunds", value: m.pending_refunds },
          { label: "Pending Reviews", value: m.pending_reviews },
          { label: "Expiring Certs", value: m.expiring_certs_count },
        ].map((kpi) => (
          <div key={kpi.label} className="adm-card min-w-0 p-3.5 sm:p-4">
            <p className="text-[11px] font-medium text-muted">{kpi.label}</p>
            <p className="mt-1.5 text-xl font-semibold text-ink">{kpi.value}</p>
          </div>
        ))}
      </div>

      {/* Charts */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="adm-card min-w-0 overflow-hidden p-4 sm:p-5 lg:col-span-8">
          <h2 className="mb-4 text-sm font-semibold text-ink">
            {data.can_see_money ? "Sales & Orders Over Time" : "Orders Over Time"}
          </h2>
          <div className="h-64 w-full min-w-0">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E7E3" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Area
                  type="monotone"
                  dataKey={data.can_see_money ? "sales_major" : "orders"}
                  name={data.can_see_money ? "Sales (₹)" : "Orders"}
                  stroke="#29483E"
                  fill="#E8EEE7"
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="adm-card min-w-0 overflow-hidden p-4 sm:p-5 lg:col-span-4">
          <h2 className="mb-4 text-sm font-semibold text-ink">Orders by Status</h2>
          <div className="h-64 w-full min-w-0">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data.charts.by_status}
                  dataKey="count"
                  nameKey="status"
                  cx="50%"
                  cy="50%"
                  innerRadius={50}
                  outerRadius={82}
                  paddingAngle={2}
                >
                  {data.charts.by_status.map((_, idx) => (
                    <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip formatter={(val, name) => [val, fmtStatus(String(name))]} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="adm-card min-w-0 overflow-hidden p-4 sm:p-5 lg:col-span-7">
          <h2 className="mb-4 text-sm font-semibold text-ink">Top Products (Units Sold)</h2>
          <div className="h-64 w-full min-w-0">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.charts.top_products} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E7E3" />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="name" width={120} tick={{ fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="units" fill="#547568" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="adm-card min-w-0 overflow-hidden p-4 sm:p-5 lg:col-span-5">
          <h2 className="mb-4 text-sm font-semibold text-ink">Orders by Country</h2>
          <div className="h-64 w-full min-w-0">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.charts.by_country}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E7E3" />
                <XAxis dataKey="country" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="orders" fill="#29483E" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
