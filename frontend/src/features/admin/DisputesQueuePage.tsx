import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, RotateCcw, XCircle } from "lucide-react";
import { apiClient } from "@/shared/api/client";
import { formatIstDateTime, paiseToInr, rupeesToPaise } from "@/shared/lib/units";

export function DisputesQueuePage() {
  const queryClient = useQueryClient();
  const [notesById, setNotesById] = useState<Record<string, string>>({});
  const [refundInrById, setRefundInrById] = useState<Record<string, string>>({});

  const { data: disputes = [], isLoading } = useQuery({
    queryKey: ["admin-disputes"],
    queryFn: async () => {
      const { data } = await apiClient.GET("/api/v1/admin/disputes");
      return data ?? [];
    },
  });

  const resolveMutation = useMutation({
    mutationFn: async ({
      disputeId,
      resolution,
    }: {
      disputeId: string;
      resolution: "REFUND_TRADER" | "RELEASE_PROVIDER" | "REJECT";
    }) => {
      const rawRefund = Number(refundInrById[disputeId] ?? "");
      const refundPaise =
        resolution === "REFUND_TRADER" && rawRefund > 0
          ? rupeesToPaise(rawRefund)
          : null;
      const { data, error } = await apiClient.POST(
        "/api/v1/admin/disputes/{dispute_id}/resolve",
        {
          params: { path: { dispute_id: disputeId } },
          body: {
            resolution,
            refund_amount_paise: refundPaise,
            resolution_notes:
              (notesById[disputeId] ?? "").trim() ||
              `Resolved via Admin queue (${resolution})`,
          },
        }
      );
      if (error || !data) throw new Error("Failed to resolve dispute");
      return data;
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["admin-disputes"] });
    },
  });

  if (isLoading) {
    return <p className="text-sm text-slate-500">Loading dispute queue...</p>;
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        <AlertTriangle className="h-5 w-5 text-amber-600" />
        <h1 className="text-lg font-bold text-slate-900">
          Disputes & Escrow Resolution ({disputes.length})
        </h1>
      </div>

      {disputes.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-4 text-xs text-slate-500">
          No customer or carrier disputes filed yet.
        </div>
      ) : (
        <div className="space-y-3">
          {disputes.map((d) => {
            const isOpen = d.status === "OPEN" || d.status === "UNDER_REVIEW";
            return (
              <div
                key={d.id}
                className="space-y-2.5 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-bold text-slate-900">
                    {d.reason}
                  </span>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-800">
                    {d.status}
                  </span>
                </div>

                <p className="text-xs text-slate-600">{d.description}</p>
                <p className="text-[11px] text-slate-400">
                  Booking: {d.booking_id} · Opened {formatIstDateTime(d.created_at)}
                </p>

                {d.resolution_notes && (
                  <p className="rounded-xl bg-slate-50 p-2.5 text-xs text-slate-700">
                    Resolution: {d.resolution_notes}
                    {d.refund_amount_paise
                      ? ` (${paiseToInr(d.refund_amount_paise)} refunded)`
                      : ""}
                  </p>
                )}

                {isOpen && (
                  <div className="space-y-2 border-t border-slate-100 pt-2">
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                      <input
                        type="text"
                        value={notesById[d.id] ?? ""}
                        onChange={(e) =>
                          setNotesById((prev) => ({ ...prev, [d.id]: e.target.value }))
                        }
                        placeholder="Resolution notes for audit trail"
                        className="min-h-10 rounded-xl border border-slate-300 px-3 text-xs"
                      />
                      <input
                        type="number"
                        min="1"
                        value={refundInrById[d.id] ?? ""}
                        onChange={(e) =>
                          setRefundInrById((prev) => ({
                            ...prev,
                            [d.id]: e.target.value,
                          }))
                        }
                        placeholder="Refund INR (blank = full amount)"
                        className="min-h-10 rounded-xl border border-slate-300 px-3 text-xs"
                      />
                    </div>
                    <div className="grid grid-cols-3 gap-1.5">
                      <button
                        type="button"
                        disabled={resolveMutation.isPending}
                        onClick={() =>
                          resolveMutation.mutate({
                            disputeId: d.id,
                            resolution: "REFUND_TRADER",
                          })
                        }
                        className="flex min-h-10 items-center justify-center gap-1 rounded-xl bg-amber-600 px-2 text-xs font-semibold text-white"
                      >
                        <RotateCcw className="h-3.5 w-3.5" />
                        <span>Refund</span>
                      </button>
                      <button
                        type="button"
                        disabled={resolveMutation.isPending}
                        onClick={() =>
                          resolveMutation.mutate({
                            disputeId: d.id,
                            resolution: "RELEASE_PROVIDER",
                          })
                        }
                        className="flex min-h-10 items-center justify-center gap-1 rounded-xl bg-emerald-600 px-2 text-xs font-semibold text-white"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        <span>Release</span>
                      </button>
                      <button
                        type="button"
                        disabled={resolveMutation.isPending}
                        onClick={() =>
                          resolveMutation.mutate({
                            disputeId: d.id,
                            resolution: "REJECT",
                          })
                        }
                        className="flex min-h-10 items-center justify-center gap-1 rounded-xl border border-slate-300 px-2 text-xs font-semibold text-slate-700"
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        <span>Reject</span>
                      </button>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
