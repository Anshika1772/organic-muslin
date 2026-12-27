"use client";

import React, { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { adminFetch, getAdminToken } from "@/lib/api";

export default function AdminReportsPage() {
  const [reportType, setReportType] = useState("sales");
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);

  useEffect(() => {
    adminFetch<{ rows: Record<string, unknown>[] }>(`/reports/${reportType}/`)
      .then((r) => setRows(r.rows || []))
      .catch(() => setRows([]));
  }, [reportType]);

  const handleCsvDownload = async () => {
    const res = await fetch(`/api/v1/admin/reports/${reportType}/?format=csv`, {
      credentials: "include",
      headers: { "X-Admin-Token": getAdminToken() },
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `omd-${reportType}-report.csv`;
    a.click();
  };

  const cols = rows[0] ? Object.keys(rows[0]) : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-xl font-semibold text-ink">Reports & CSV Exports</h1>
        <div className="flex items-center gap-2">
          <select value={reportType} onChange={(e) => setReportType(e.target.value)} className="adm-input w-44 text-xs">
            <option value="sales">Sales Report</option>
            <option value="inventory">Inventory Valuation</option>
            <option value="returns">Returns Report</option>
            <option value="refunds">Refunds Report</option>
            <option value="countries">Orders by Country</option>
          </select>
          <button onClick={handleCsvDownload} className="adm-btn-primary">
            <Download className="h-3.5 w-3.5" /> Export CSV
          </button>
        </div>
      </div>

      <div className="adm-card overflow-x-auto">
        <table className="w-full text-left">
          <thead className="border-b border-borderLight bg-canvas">
            <tr>{cols.map((c) => <th key={c} className="adm-th">{c.replace(/_/g, " ")}</th>)}</tr>
          </thead>
          <tbody className="divide-y divide-borderLight text-xs">
            {rows.length === 0 ? (
              <tr><td className="adm-td text-center text-muted">No rows available for this report.</td></tr>
            ) : (
              rows.map((row, idx) => (
                <tr key={idx}>
                  {cols.map((c) => <td key={c} className="adm-td font-mono">{String(row[c] ?? "")}</td>)}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
