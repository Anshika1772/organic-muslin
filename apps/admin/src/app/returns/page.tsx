"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { ImageOff, Loader2, RefreshCw, X } from "lucide-react";
import { adminFetch, AdminApiError, getAdminToken } from "@/lib/api";
import { badgeClass, fmtMoney, fmtStatus } from "@/lib/format";
import { useAdmin } from "@/components/AdminProvider";

interface RetItem {
  id: string;
  number: string;
  order_number: string;
  customer_email: string;
  status: string;
  reason: string;
  comment: string;
  photos?: string[];
  photo_urls?: string[];
  suggested_refund_minor: number;
  currency: string;
  allowed_transitions: string[];
  created_at: string;
}

function PrivatePhotoThumb({
  url,
  alt,
  onOpen,
}: {
  url: string;
  alt: string;
  onOpen: (src: string, label: string) => void;
}) {
  const [blobSrc, setBlobSrc] = useState<string>("");
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    let objectUrl = "";
    setBlobSrc("");
    setFailed(false);

    const headers: Record<string, string> = {};
    const tok = getAdminToken();
    if (tok) headers["X-Admin-Token"] = tok;

    fetch(url, { credentials: "include", headers, cache: "no-store" })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.blob();
      })
      .then((blob) => {
        if (!active) return;
        objectUrl = URL.createObjectURL(blob);
        setBlobSrc(objectUrl);
      })
      .catch(() => {
        if (active) setFailed(true);
      });

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [url]);

  if (failed) {
    return (
      <div
        title="Unable to load private photo (link may have expired — click Refresh)"
        className="flex h-12 w-12 items-center justify-center rounded border border-borderLight bg-canvas text-muted"
      >
        <ImageOff className="h-4 w-4" />
      </div>
    );
  }

  if (!blobSrc) {
    return (
      <div className="flex h-12 w-12 items-center justify-center rounded border border-borderLight bg-canvas text-muted">
        <Loader2 className="h-3.5 w-3.5 animate-spin" />
      </div>
    );
  }

  return (
    <button
      type="button"
      onClick={() => onOpen(blobSrc, alt)}
      className="h-12 w-12 overflow-hidden rounded border border-borderLight transition hover:border-primary focus:outline-none focus:ring-2 focus:ring-primary"
      title="View private return photo"
    >
      <img src={blobSrc} alt={alt} className="h-full w-full object-cover" />
    </button>
  );
}

export default function AdminReturnsPage() {
  const { toast } = useAdmin();
  const [items, setItems] = useState<RetItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [preview, setPreview] = useState<{ src: string; label: string } | null>(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const load = useCallback(() => {
    setLoading(true);
    setError("");
    adminFetch<{ items: RetItem[] }>("/returns/")
      .then((r) => {
        if (mountedRef.current) setItems(r.items);
      })
      .catch((err) => {
        if (mountedRef.current) {
          setError(err instanceof AdminApiError ? err.message : "Failed to load returns.");
        }
      })
      .finally(() => {
        if (mountedRef.current) setLoading(false);
      });
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const act = async (id: string, status: string, extra: Record<string, unknown> = {}) => {
    try {
      await adminFetch(`/returns/${id}/`, { method: "PATCH", body: JSON.stringify({ status, ...extra }) });
      toast(`Return moved to ${fmtStatus(status)}`);
      load();
    } catch (err) {
      toast(err instanceof AdminApiError ? err.message : "Action failed", "error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-ink">Returns Queue</h1>
          <p className="text-xs text-muted">
            Inspection routes items back to available stock or marks damaged (BR-S05). Photos load via short-lived authenticated links.
          </p>
        </div>
        <button type="button" onClick={load} disabled={loading} className="adm-btn-secondary px-3 py-1.5 text-xs">
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {error && (
        <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">{error}</div>
      )}

      <div className="adm-card overflow-x-auto">
        <table className="w-full text-left">
          <thead className="border-b border-borderLight bg-canvas">
            <tr>
              <th className="adm-th">Return #</th>
              <th className="adm-th">Order</th>
              <th className="adm-th">Reason</th>
              <th className="adm-th">Photos</th>
              <th className="adm-th">Est. Refund</th>
              <th className="adm-th">Status</th>
              <th className="adm-th">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-borderLight text-xs">
            {loading && items.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-muted">
                  <Loader2 className="mr-2 inline h-4 w-4 animate-spin" />
                  Loading returns...
                </td>
              </tr>
            ) : items.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center text-muted">
                  No return requests found.
                </td>
              </tr>
            ) : (
              items.map((r) => (
                <tr key={r.id}>
                  <td className="adm-td font-mono font-medium text-primary">{r.number}</td>
                  <td className="adm-td font-mono">{r.order_number}</td>
                  <td className="adm-td">
                    <p className="font-medium">{fmtStatus(r.reason)}</p>
                    <p className="text-muted">{r.comment}</p>
                  </td>
                  <td className="adm-td">
                    {r.photo_urls && r.photo_urls.length > 0 ? (
                      <div className="flex flex-wrap gap-1.5">
                        {r.photo_urls.map((url, idx) => (
                          <PrivatePhotoThumb
                            key={`${r.id}-${idx}`}
                            url={url}
                            alt={`${r.number} evidence photo ${idx + 1}`}
                            onOpen={(src, label) => setPreview({ src, label })}
                          />
                        ))}
                      </div>
                    ) : (
                      <span className="text-[11px] text-muted">—</span>
                    )}
                  </td>
                  <td className="adm-td">{fmtMoney(r.suggested_refund_minor, r.currency)}</td>
                  <td className="adm-td">
                    <span className={`rounded border px-2 py-0.5 text-[11px] ${badgeClass(r.status)}`}>
                      {fmtStatus(r.status)}
                    </span>
                  </td>
                  <td className="adm-td">
                    <div className="flex flex-wrap gap-1.5">
                      {r.allowed_transitions.map((st) => (
                        <button
                          key={st}
                          onClick={() =>
                            act(
                              r.id,
                              st,
                              st === "rejected"
                                ? { decision_note: "Outside policy condition" }
                                : st === "inspected"
                                ? { condition: "restock", inspection_note: "Passed inspection" }
                                : {}
                            )
                          }
                          className={
                            st === "rejected"
                              ? "adm-btn-secondary px-2 py-1 text-[11px]"
                              : "adm-btn-primary px-2 py-1 text-[11px]"
                          }
                        >
                          {fmtStatus(st)}
                        </button>
                      ))}
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {preview && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
          onClick={() => setPreview(null)}
          role="dialog"
          aria-modal="true"
          aria-label="Return evidence photo preview"
        >
          <div
            className="relative max-h-[90vh] max-w-3xl overflow-hidden rounded-lg bg-white p-3 shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-2 flex items-center justify-between gap-4">
              <p className="text-xs font-medium text-ink">{preview.label}</p>
              <button
                type="button"
                onClick={() => setPreview(null)}
                aria-label="Close preview"
                className="rounded p-1 text-muted hover:bg-canvas hover:text-ink"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <img src={preview.src} alt={preview.label} className="max-h-[78vh] w-auto rounded object-contain" />
          </div>
        </div>
      )}
    </div>
  );
}
