import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { FileCheck2, Shield } from "lucide-react";
import { apiClient } from "@/shared/api/client";
import type { components } from "@/shared/api/schema";
import { paiseToInr, rupeesToPaise } from "@/shared/lib/units";

type EwayBillValidateResponse = components["schemas"]["EwayBillValidateResponse"];
type InsuranceQuoteResponse = components["schemas"]["InsuranceQuoteResponse"];

interface BookingCompliancePanelProps {
  bookingId: string;
}

export function BookingCompliancePanel({ bookingId }: BookingCompliancePanelProps) {
  const [declaredInr, setDeclaredInr] = useState("65000");
  const [ewayNo, setEwayNo] = useState("");
  const [ewayResult, setEwayResult] = useState<EwayBillValidateResponse | null>(null);
  const [quoteResult, setQuoteResult] = useState<InsuranceQuoteResponse | null>(null);

  const declaredValueRupees = Number(declaredInr) || 0;
  const over50k = declaredValueRupees > 50_000;

  const ewayMutation = useMutation({
    mutationFn: async () => {
      const { data, error } = await apiClient.POST(
        "/api/v1/bookings/{booking_id}/eway-bill/validate",
        {
          params: { path: { booking_id: bookingId } },
          body: {
            declared_value_paise: rupeesToPaise(Math.max(1, declaredValueRupees)),
            eway_bill_number: ewayNo.trim() || null,
          },
        }
      );
      if (error || !data) throw new Error("Could not validate E-Way Bill");
      return data;
    },
    onSuccess: (res) => setEwayResult(res),
  });

  const insuranceMutation = useMutation({
    mutationFn: async () => {
      const { data, error } = await apiClient.POST(
        "/api/v1/bookings/{booking_id}/insurance-quote",
        {
          params: { path: { booking_id: bookingId } },
          body: {
            declared_value_paise: rupeesToPaise(Math.max(1, declaredValueRupees)),
          },
        }
      );
      if (error || !data) throw new Error("Could not fetch insurance quote");
      return data;
    },
    onSuccess: (res) => setQuoteResult(res),
  });

  return (
    <div className="space-y-2.5 rounded-2xl border border-slate-200 bg-slate-50 p-3 text-xs">
      <div className="flex items-center justify-between">
        <span className="font-bold text-slate-900">
          E-Way Bill &amp; Transit Insurance
        </span>
        {over50k && (
          <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-900">
            &gt; ₹50,000 GST Rule
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        <div>
          <label className="mb-1 block text-[11px] font-medium text-slate-600">
            Declared Cargo Value (₹)
          </label>
          <input
            type="number"
            min="1"
            value={declaredInr}
            onChange={(e) => setDeclaredInr(e.target.value)}
            className="min-h-10 w-full rounded-xl border border-slate-300 bg-white px-2.5 text-xs"
          />
        </div>
        <div>
          <label className="mb-1 block text-[11px] font-medium text-slate-600">
            12-Digit E-Way Bill No.
          </label>
          <input
            type="text"
            maxLength={12}
            value={ewayNo}
            onChange={(e) => setEwayNo(e.target.value)}
            placeholder={over50k ? "Required (>₹50k)" : "Optional (<=₹50k)"}
            className="min-h-10 w-full rounded-xl border border-slate-300 bg-white px-2.5 font-mono text-xs"
          />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <button
          type="button"
          disabled={ewayMutation.isPending || declaredValueRupees <= 0}
          onClick={() => ewayMutation.mutate()}
          className="flex min-h-10 items-center justify-center gap-1 rounded-xl border border-slate-300 bg-white px-2 text-[11px] font-semibold text-slate-800"
        >
          <FileCheck2 className="h-3.5 w-3.5 text-blue-600" />
          <span>Validate E-Way</span>
        </button>
        <button
          type="button"
          disabled={insuranceMutation.isPending || declaredValueRupees <= 0}
          onClick={() => insuranceMutation.mutate()}
          className="flex min-h-10 items-center justify-center gap-1 rounded-xl border border-slate-300 bg-white px-2 text-[11px] font-semibold text-slate-800"
        >
          <Shield className="h-3.5 w-3.5 text-emerald-600" />
          <span>Insurance Quote</span>
        </button>
      </div>

      {ewayResult && (
        <p
          className={`rounded-xl px-2.5 py-1.5 text-[11px] font-medium ${
            ewayResult.valid
              ? "bg-emerald-50 text-emerald-900"
              : "bg-red-50 text-red-700"
          }`}
        >
          {ewayResult.message}
        </p>
      )}

      {quoteResult && (
        <div className="rounded-xl bg-emerald-50 px-2.5 py-1.5 text-[11px] text-emerald-950">
          <span className="font-bold">
            Premium: {paiseToInr(quoteResult.premium_paise)}
          </span>{" "}
          for {paiseToInr(quoteResult.coverage_paise)} cover ({quoteResult.provider_name}
          {quoteResult.policy_reference ? ` · ${quoteResult.policy_reference}` : ""})
        </div>
      )}
    </div>
  );
}
