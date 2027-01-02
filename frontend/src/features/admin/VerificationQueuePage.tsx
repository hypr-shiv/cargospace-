import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle, ExternalLink, FileText, XCircle } from "lucide-react";
import { Drawer } from "vaul";
import { apiClient } from "@/shared/api/client";
import type { components } from "@/shared/api/schema";
import { extractApiError } from "@/shared/lib/errors";
import { formatIstDateTime } from "@/shared/lib/units";

type ProviderProfileRead = components["schemas"]["ProviderProfileRead"];
type TrustTier = components["schemas"]["TrustTier"];

export function VerificationQueuePage() {
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState<ProviderProfileRead | null>(null);
  const [tier, setTier] = useState<TrustTier>("TIER_1");
  const [notes, setNotes] = useState("");

  const { data: pending = [], isLoading } = useQuery({
    queryKey: ["admin-pending-providers"],
    queryFn: async () => {
      const { data } = await apiClient.GET("/api/v1/admin/providers/pending");
      return data ?? [];
    },
  });

  const decisionMutation = useMutation({
    mutationFn: async (decision: "APPROVE" | "REJECT") => {
      if (!selected) return;
      const { error } = await apiClient.POST(
        "/api/v1/admin/providers/{provider_id}/decision",
        {
          params: { path: { provider_id: selected.id } },
          body: {
            decision,
            trust_tier: decision === "APPROVE" ? tier : "NONE",
            notes: notes.trim() || null,
          },
        }
      );
      if (error) {
        throw new Error(extractApiError(error, "Failed to submit verification decision"));
      }
    },
    onSuccess: () => {
      setSelected(null);
      setNotes("");
      void queryClient.invalidateQueries({ queryKey: ["admin-pending-providers"] });
    },
  });

  if (isLoading) {
    return <p className="text-sm text-slate-500">Loading pending applications...</p>;
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-lg font-bold text-slate-900">
          Pending Provider Reviews ({pending.length})
        </h1>
      </div>

      {pending.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 text-sm text-slate-500">
          All provider applications have been reviewed.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          {pending.map((item) => (
            <div
              key={item.id}
              className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h2 className="text-sm font-bold text-slate-900">
                    {item.business_name}
                  </h2>
                  <p className="text-xs text-slate-500">
                    {item.city}, {item.state} · {item.business_type}
                  </p>
                </div>
                <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-[11px] font-semibold text-amber-700">
                  {item.documents.length} Docs
                </span>
              </div>

              <div className="mt-2 text-xs text-slate-600">
                <p>PAN: {item.pan_number}</p>
                {item.gstin && <p>GSTIN: {item.gstin}</p>}
                {item.submitted_at && (
                  <p className="text-[11px] text-slate-400">
                    Submitted: {formatIstDateTime(item.submitted_at)}
                  </p>
                )}
              </div>

              <button
                type="button"
                onClick={() => setSelected(item)}
                className="mt-3 min-h-11 w-full rounded-xl bg-slate-900 text-xs font-semibold text-white"
              >
                Inspect Docs &amp; Decide
              </button>
            </div>
          ))}
        </div>
      )}

      {/* Inspection Bottom Sheet */}
      <Drawer.Root
        open={Boolean(selected)}
        onOpenChange={(open) => {
          if (!open) setSelected(null);
        }}
      >
        <Drawer.Portal>
          <Drawer.Overlay className="fixed inset-0 z-40 bg-black/40" />
          <Drawer.Content className="fixed inset-x-0 bottom-0 z-50 mx-auto max-h-[85dvh] max-w-md overflow-y-auto rounded-t-2xl bg-white p-5">
            <div className="mx-auto mb-3 h-1.5 w-12 rounded-full bg-slate-300" />
            {selected && (
              <div className="space-y-3">
                <Drawer.Title className="text-base font-bold text-slate-900">
                  {selected.business_name}
                </Drawer.Title>
                <p className="text-xs text-slate-600">
                  PAN: {selected.pan_number} · {selected.city}, {selected.state}
                </p>

                <div className="space-y-1.5">
                  <p className="text-xs font-semibold text-slate-700">
                    Uploaded Documents
                  </p>
                  {selected.documents.length === 0 ? (
                    <p className="text-xs text-slate-500">No documents attached.</p>
                  ) : (
                    selected.documents.map((doc) => (
                      <div
                        key={doc.id}
                        className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
                      >
                        <span className="flex items-center gap-1.5 font-medium">
                          <FileText className="h-4 w-4 text-slate-500" />
                          {doc.doc_type}
                        </span>
                        {doc.download_url && (
                          <a
                            href={doc.download_url}
                            target="_blank"
                            rel="noreferrer"
                            className="flex items-center gap-1 font-semibold text-blue-600"
                          >
                            <span>Open</span>
                            <ExternalLink className="h-3.5 w-3.5" />
                          </a>
                        )}
                      </div>
                    ))
                  )}
                </div>

                <div className="space-y-2 pt-1">
                  <select
                    value={tier}
                    onChange={(e) => setTier(e.target.value as TrustTier)}
                    className="h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-xs"
                  >
                    <option value="TIER_1">Tier 1 (Document Verified)</option>
                    <option value="TIER_2">Tier 2 (Physically Inspected)</option>
                  </select>
                  <textarea
                    rows={2}
                    placeholder="Verification notes (required if rejecting)"
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 p-2.5 text-xs"
                  />
                </div>

                {decisionMutation.error && (
                  <p className="rounded-xl bg-red-50 p-2.5 text-xs font-medium text-red-700">
                    {decisionMutation.error.message}
                  </p>
                )}

                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    disabled={decisionMutation.isPending}
                    onClick={() => decisionMutation.mutate("REJECT")}
                    className="flex min-h-11 items-center justify-center gap-1.5 rounded-xl bg-red-600 text-xs font-semibold text-white"
                  >
                    <XCircle className="h-4 w-4" />
                    <span>Reject</span>
                  </button>
                  <button
                    type="button"
                    disabled={decisionMutation.isPending}
                    onClick={() => decisionMutation.mutate("APPROVE")}
                    className="flex min-h-11 items-center justify-center gap-1.5 rounded-xl bg-emerald-600 text-xs font-semibold text-white"
                  >
                    <CheckCircle className="h-4 w-4" />
                    <span>Approve</span>
                  </button>
                </div>
              </div>
            )}
          </Drawer.Content>
        </Drawer.Portal>
      </Drawer.Root>
    </div>
  );
}
