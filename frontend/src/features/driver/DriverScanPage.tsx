import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, QrCode, Scale } from "lucide-react";
import { Link } from "react-router-dom";
import { useDriverJourneys, useDriverManifest } from "./useDriverManifests";
import { apiClient } from "@/shared/api/client";
import { DriverPhotoCapture } from "@/shared/components/DriverPhotoCapture";
import { QrScannerSheet } from "@/shared/components/QrScannerSheet";
import { gramsToKg, kgToGrams } from "@/shared/lib/units";

export function DriverScanPage() {
  const queryClient = useQueryClient();
  const { data: journeysData } = useDriverJourneys();
  const firstJourneyId = journeysData?.journeys[0]?.journey_id ?? null;
  const [selectedJourneyId, setSelectedJourneyId] = useState<string | null>(null);
  const activeJourneyId = selectedJourneyId ?? firstJourneyId;
  const { data: manifestData } = useDriverManifest(activeJourneyId);

  const pendingPickup = (manifestData?.manifest?.bookings ?? []).filter(
    (b) => b.status === "CONFIRMED" && !b.pickup_verified
  );

  const [selectedBookingId, setSelectedBookingId] = useState<string>("");
  const currentBooking =
    pendingPickup.find((b) => b.booking_id === selectedBookingId) ??
    pendingPickup[0];

  const [scannerOpen, setScannerOpen] = useState(false);
  const [qrCode, setQrCode] = useState("");
  const [actualWeightKg, setActualWeightKg] = useState("");
  const [photoKeys, setPhotoKeys] = useState<string[]>([]);
  const [notes, setNotes] = useState("");
  const [resultMsg, setResultMsg] = useState<string | null>(null);

  const bookedKg = currentBooking ? gramsToKg(currentBooking.actual_weight_grams) : 0;
  const enteredKg = Number(actualWeightKg);
  const variancePct =
    bookedKg > 0 && enteredKg > 0
      ? Math.round(((enteredKg - bookedKg) / bookedKg) * 1000) / 10
      : 0;
  const overTolerance = Math.abs(variancePct) > 5;

  const verifyMutation = useMutation({
    mutationFn: async () => {
      if (!currentBooking) throw new Error("Select a booking to verify");
      const { data, error } = await apiClient.POST(
        "/api/v1/driver/bookings/{booking_id}/pickup-verify",
        {
          params: { path: { booking_id: currentBooking.booking_id } },
          body: {
            qr_code: qrCode.trim() || currentBooking.booking_code,
            actual_weight_grams: kgToGrams(Number(actualWeightKg)),
            photo_keys: photoKeys,
            notes: notes.trim() || null,
          },
        }
      );
      if (error || !data) throw new Error("QR mismatch or pickup verification failed");
      return data;
    },
    onSuccess: (res) => {
      setResultMsg(
        `Pickup verified -> LOADED (variance ${res.weight_variance_pct >= 0 ? "+" : ""}${res.weight_variance_pct}%).`
      );
      setQrCode("");
      setActualWeightKg("");
      setPhotoKeys([]);
      setNotes("");
      void queryClient.invalidateQueries({ queryKey: ["driver-manifest"] });
      void queryClient.invalidateQueries({ queryKey: ["driver-journeys"] });
    },
  });

  return (
    <div className="space-y-4">
      <div className="rounded-2xl bg-slate-950 p-4 text-white">
        <div className="flex items-center gap-2">
          <QrCode className="h-5 w-5 text-amber-400" />
          <h1 className="text-base font-bold">QR Pickup & Scale Check</h1>
        </div>
        <p className="mt-1 text-xs text-slate-300">
          Scan LR QR, enter loading bay weight (±5% check), and attach photos.
        </p>
      </div>

      {(journeysData?.journeys.length ?? 0) > 1 && (
        <select
          value={activeJourneyId ?? ""}
          onChange={(e) => setSelectedJourneyId(e.target.value)}
          className="min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm font-medium"
        >
          {journeysData?.journeys.map((j) => (
            <option key={j.journey_id} value={j.journey_id}>
              {j.origin_name} &rarr; {j.destination_name} ({j.vehicle_registration})
            </option>
          ))}
        </select>
      )}

      {resultMsg && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs font-semibold text-emerald-900">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{resultMsg}</span>
        </div>
      )}

      {pendingPickup.length === 0 ? (
        <div className="space-y-2 rounded-2xl border border-slate-200 bg-white p-4 text-xs text-slate-600">
          <p>No confirmed bookings awaiting pickup scan on this journey.</p>
          <Link
            to="/driver"
            className="inline-flex min-h-10 items-center rounded-xl bg-slate-900 px-3 font-semibold text-amber-400"
          >
            Open Manifest
          </Link>
        </div>
      ) : (
        <div className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              Booking Stop
            </label>
            <select
              value={currentBooking?.booking_id ?? ""}
              onChange={(e) => setSelectedBookingId(e.target.value)}
              className="min-h-11 w-full rounded-xl border border-slate-300 px-3 text-sm font-semibold"
            >
              {pendingPickup.map((b) => (
                <option key={b.booking_id} value={b.booking_id}>
                  {b.booking_code} · {b.pickup_name} ({gramsToKg(b.actual_weight_grams)} kg)
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-2">
            <label className="block text-xs font-semibold text-slate-700">
              Scanned LR QR Token / Booking Code
            </label>
            <div className="flex gap-2">
              <input
                type="text"
                value={qrCode}
                onChange={(e) => setQrCode(e.target.value)}
                placeholder={currentBooking?.booking_code ?? "CS-YYMM-XXXXXX"}
                className="min-h-11 flex-1 rounded-xl border border-slate-300 px-3 font-mono text-sm"
              />
              <button
                type="button"
                onClick={() => setScannerOpen(true)}
                className="flex min-h-11 items-center gap-1.5 rounded-xl bg-slate-950 px-4 text-xs font-bold text-amber-400"
              >
                <QrCode className="h-4 w-4" />
                <span>Scan</span>
              </button>
            </div>
          </div>

          <div>
            <label className="mb-1 flex items-center justify-between text-xs font-semibold text-slate-700">
              <span className="inline-flex items-center gap-1">
                <Scale className="h-3.5 w-3.5" /> Actual Scale Weight (kg)
              </span>
              <span className="text-slate-500">Booked: {bookedKg} kg</span>
            </label>
            <input
              type="number"
              step="0.1"
              min="0.1"
              value={actualWeightKg}
              onChange={(e) => setActualWeightKg(e.target.value)}
              placeholder={`${bookedKg}`}
              className="min-h-12 w-full rounded-xl border border-slate-300 px-3 text-base font-bold"
            />
            {enteredKg > 0 && (
              <div
                className={`mt-2 flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-semibold ${
                  overTolerance
                    ? "bg-amber-50 text-amber-900"
                    : "bg-emerald-50 text-emerald-800"
                }`}
              >
                {overTolerance && <AlertTriangle className="h-4 w-4 shrink-0" />}
                <span>
                  Variance: {variancePct >= 0 ? "+" : ""}
                  {variancePct}%{" "}
                  {overTolerance
                    ? "(Exceeds ±5% tolerance — flagged in LR audit)"
                    : "(Within ±5% tolerance)"}
                </span>
              </div>
            )}
          </div>

          {currentBooking && (
            <DriverPhotoCapture
              bookingId={currentBooking.booking_id}
              mediaType="PICKUP_PHOTO"
              label="Pre-loading Condition Photo (Optional offline)"
              onUploaded={(key) => setPhotoKeys((prev) => [...prev, key])}
            />
          )}

          <input
            type="text"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Loading remarks (e.g. strapped near cab bulkhead)"
            className="min-h-11 w-full rounded-xl border border-slate-300 px-3 text-sm"
          />

          {verifyMutation.error && (
            <p className="rounded-xl bg-red-50 p-3 text-xs font-semibold text-red-700">
              {verifyMutation.error.message}
            </p>
          )}

          <button
            type="button"
            disabled={
              verifyMutation.isPending || !actualWeightKg || Number(actualWeightKg) <= 0
            }
            onClick={() => verifyMutation.mutate()}
            className="min-h-12 w-full rounded-xl bg-slate-950 px-4 text-sm font-bold text-amber-400 hover:bg-slate-900 disabled:opacity-50"
          >
            {verifyMutation.isPending ? "Verifying Loading..." : "Confirm Loaded (QR + Weight)"}
          </button>
        </div>
      )}

      <QrScannerSheet
        open={scannerOpen}
        onOpenChange={setScannerOpen}
        onScan={(value) => {
          setQrCode(value);
          const matched = pendingPickup.find(
            (b) => value === b.booking_code || value.includes(b.booking_code)
          );
          if (matched) setSelectedBookingId(matched.booking_id);
        }}
        quickSuggestions={pendingPickup.map((b) => ({
          bookingCode: b.booking_code,
          label: b.pickup_name,
        }))}
      />
    </div>
  );
}
