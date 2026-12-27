"use client";

import React, { useEffect, useState } from "react";
import { adminFetch, AdminApiError } from "@/lib/api";

interface AdmUser { id: string; email: string; full_name: string; role: string; mfa_enabled: boolean; status: string; }

export default function AdminUsersPage() {
  const [users, setUsers] = useState<AdmUser[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    adminFetch<{ items: AdmUser[] }>("/users/")
      .then((r) => setUsers(r.items))
      .catch((e) => setError(e instanceof AdminApiError ? e.message : "Owner role required."));
  }, []);

  if (error) return <div className="adm-card p-8 text-center text-sm text-rose-700">{error}</div>;

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold text-ink">Admin Users & Roles (RBAC)</h1>
      <div className="adm-card overflow-x-auto">
        <table className="w-full text-left">
          <thead className="border-b border-borderLight bg-canvas">
            <tr><th className="adm-th">Name</th><th className="adm-th">Email</th><th className="adm-th">Role</th><th className="adm-th">MFA</th><th className="adm-th">Status</th></tr>
          </thead>
          <tbody className="divide-y divide-borderLight text-xs">
            {users.map((u) => (
              <tr key={u.id}>
                <td className="adm-td font-medium">{u.full_name}</td>
                <td className="adm-td font-mono">{u.email}</td>
                <td className="adm-td uppercase font-medium text-primary">{u.role}</td>
                <td className="adm-td text-emerald-700">{u.mfa_enabled ? "Enrolled" : "Pending"}</td>
                <td className="adm-td uppercase">{u.status}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
