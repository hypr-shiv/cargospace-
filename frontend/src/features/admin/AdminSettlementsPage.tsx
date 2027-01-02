import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Banknote, CheckCircle2 } from "lucide-react";
import { apiClient } from "@/shared/api/client";
import { formatIstDateTime, paiseToInr } from "@/shared/lib/units";

export function AdminSettlementsPage() {
  const queryClient = useQueryClient();
  const [batchNotice, setBatchNotice] = useState<string | null>(null);

  const { data: settlements = [], isLoading } = useQuery({
    queryKey: ["admin-settlements"],
    queryFn: async () => {
      const { data } = await apiClient.GET("/api/v1/admin/settlements");
      return data ?? [];
    },
  });

  const processDueMutation = useMutation({
    mutationFn: async () => {
      const { data, error } = await apiClient.POST("/api/v1/admin/settlements/process-due");
      if (error || !data) throw new Error("Failed to process due payouts");
      return data;
    },
    onSuccess: (released) => {
      setBatchNotice(
        released.length > 0
          ? `Released ${released.length} T+1 provider payout(s).`
          : "No scheduled T+1 settlements are due right now."
      );
      void queryClient.invalidateQueries({ queryKey: ["admin-settlements"] });
    },
  });

  if (isLoading) {
    return <p className="text-sm text-slate-500">Loading T+1 settlements...</p>;
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Banknote className="h-5 w-5 text-emerald-600" />
          <h1 className="text-lg font-bold text-slate-900">
            T+1 Escrow Settlements ({settlements.length})
          </h1>
        </div>
        <button
          type="button"
          disabled={processDueMutation.isPending}
          onClick={() => processDueMutation.mutate()}
          className="flex min-h-10 items-center gap-1.5 rounded-xl bg-slate-900 px-3 text-xs font-semibold text-white hover:bg-slate-800"
        >
          <CheckCircle2 className="h-4 w-4 text-emerald-400" />
          <span>
            {processDueMutation.isPending
              ? "Processing..."
              : "Process Due T+1 Payouts"}
          </span>
        </button>
      </div>

      {batchNotice && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs font-semibold text-emerald-900">
          {batchNotice}
        </div>
      )}

      {settlements.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-4 text-xs text-slate-500">
          No post-delivery T+1 settlement records generated yet. They are
          created automatically when a Driver completes OTP POD delivery.
        </div>
      ) : (
        <div className="space-y-3">
          {settlements.map((s) => (
            <div
              key={s.id}
              className="space-y-1.5 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
            >
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs font-semibold text-slate-700">
                  Booking {s.booking_id.slice(0, 8)}...
                </span>
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-bold text-slate-800">
                  {s.status}
                </span>
              </div>
              <div className="flex items-center justify-between text-xs text-slate-600">
                <span>
                  Gross {paiseToInr(s.gross_amount_paise)} · Fee{" "}
                  {paiseToInr(s.platform_fee_paise)}
                </span>
                <span className="text-sm font-bold text-slate-900">
                  Net {paiseToInr(s.net_payout_paise)}
                </span>
              </div>
              <p className="text-[11px] text-slate-500">
                Scheduled: {formatIstDateTime(s.scheduled_for)}
                {s.payout_reference ? ` · Ref: ${s.payout_reference}` : ""}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
