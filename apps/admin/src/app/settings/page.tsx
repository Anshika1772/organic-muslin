"use client";

import React, { useEffect, useState } from "react";
import { adminFetch, AdminApiError } from "@/lib/api";
import { fmtMoney } from "@/lib/format";
import { useAdmin } from "@/components/AdminProvider";

interface CountryRow {
  id: string;
  code: string;
  name: string;
  currency: string;
  active: boolean;
  tax_mode: string;
  tax_rate_bps: number;
  duty_mode: string;
  free_shipping_threshold_minor: number;
  return_window_days: number;
}

export default function AdminSettingsPage() {
  const { toast } = useAdmin();
  const [countries, setCountries] = useState<CountryRow[]>([]);
  const [settings, setSettings] = useState<{ key: string; value: unknown; description: string }[]>([]);

  const load = () => {
    adminFetch<{ countries: CountryRow[]; settings: { key: string; value: unknown; description: string }[] }>("/settings/")
      .then((r) => { setCountries(r.countries); setSettings(r.settings); })
      .catch(() => null);
  };
  useEffect(load, []);

  const toggleCountry = async (c: CountryRow) => {
    try {
      await adminFetch("/settings/", { method: "PATCH", body: JSON.stringify({ country_id: c.id, active: !c.active }) });
      toast(`${c.name} ${!c.active ? "activated" : "deactivated"}`);
      load();
    } catch (err) {
      toast(err instanceof AdminApiError ? err.message : "Permission denied", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-ink">Global Settings & Countries</h1>
        <p className="text-xs text-muted">Activate or deactivate markets without code changes (FR-SHP-01 / UAT-49).</p>
      </div>

      <div className="adm-card overflow-x-auto">
        <div className="border-b border-borderLight px-4 py-3 text-xs font-semibold uppercase tracking-wider text-muted">Markets</div>
        <table className="w-full text-left">
          <thead className="border-b border-borderLight bg-canvas">
            <tr><th className="adm-th">Country</th><th className="adm-th">Currency</th><th className="adm-th">Tax Mode</th><th className="adm-th">Duty</th><th className="adm-th">Free Ship</th><th className="adm-th">Return</th><th className="adm-th">Active</th></tr>
          </thead>
          <tbody className="divide-y divide-borderLight text-xs">
            {countries.map((c) => (
              <tr key={c.id}>
                <td className="adm-td font-medium">{c.name} ({c.code})</td>
                <td className="adm-td font-mono">{c.currency}</td>
                <td className="adm-td uppercase">{c.tax_mode} ({(c.tax_rate_bps / 100).toFixed(1)}%)</td>
                <td className="adm-td uppercase">{c.duty_mode}</td>
                <td className="adm-td">{fmtMoney(c.free_shipping_threshold_minor, c.currency)}</td>
                <td className="adm-td">{c.return_window_days}d</td>
                <td className="adm-td">
                  <button
                    onClick={() => toggleCountry(c)}
                    className={c.active ? "adm-btn-primary px-2.5 py-1 text-[11px]" : "adm-btn-secondary px-2.5 py-1 text-[11px]"}
                  >
                    {c.active ? "Active" : "Enable"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="adm-card overflow-x-auto">
        <div className="border-b border-borderLight px-4 py-3 text-xs font-semibold uppercase tracking-wider text-muted">Configurable Business Rules (PROPOSED)</div>
        <table className="w-full text-left">
          <tbody className="divide-y divide-borderLight text-xs">
            {settings.map((s) => (
              <tr key={s.key}>
                <td className="adm-td font-mono font-medium text-primary">{s.key}</td>
                <td className="adm-td font-mono">{JSON.stringify(s.value)}</td>
                <td className="adm-td text-muted">{s.description}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
