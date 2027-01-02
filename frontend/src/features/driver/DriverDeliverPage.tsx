import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, KeyRound, Send } from "lucide-react";
import { Link } from "react-router-dom";
import { useDriverJourneys, useDriverManifest } from "./useDriverManifests";
import { apiClient } from "@/shared/api/client";
import { DriverPhotoCapture } from "@/shared/components/DriverPhotoCapture";

export function DriverDeliverPage() {
  const queryClient = useQueryClient();
  const { data: journeysData } = useDriverJourneys();
  const firstJourneyId = journeysData?.journeys[0]?.journey_id ?? null;
  const [selectedJourneyId, setSelectedJourneyId] = useState<string | null>(null);
  const activeJourneyId = selectedJourneyId ?? firstJourneyId;
  const { data: manifestData } = useDriverManifest(activeJourneyId);

  const readyToDeliver = (manifestData?.manifest?.bookings ?? []).filter(
    (b) => (b.status === "LOADED" || b.status === "IN_TRANSIT") && !b.pod_verified
  );

  const [selectedBookingId, setSelectedBookingId] = useState<string>("");
  const currentBooking =
    readyToDeliver.find((b) => b.booking_id === selectedBookingId) ??
    readyToDeliver[0];

  const [recipientName, setRecipientName] = useState("");
  const [recipientPhone, setRecipientPhone] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [podPhotoKeys, setPodPhotoKeys] = useState<string[]>([]);
  const [otpBanner, setOtpBanner] = useState<string | null>(null);
  const [deliveredBanner, setDeliveredBanner] = useState<string | null>(null);

  const sendOtpMutation = useMutation({
    mutationFn: async () => {
      if (!currentBooking) throw new Error("No loaded shipment selected");
      const { data, error } = await apiClient.POST(
        "/api/v1/shipments/{booking_id}/pod/send-otp",
        {
          params: { path: { booking_id: currentBooking.booking_id } },
          body: {
            recipient_name: recipientName.trim() || null,
            recipient_phone: recipientPhone.trim() || null,
          },
        }
      );
      if (error || !data) throw new Error("Failed to send POD OTP");
      return data;
    },
    onSuccess: (res) => {
      setOtpBanner(
        `POD OTP sent to ${res.masked_contact}${
          res.dev_otp_preview ? ` · Dev OTP: ${res.dev_otp_preview}` : ""
        }`
      );
    },
  });

  const verifyPodMutation = useMutation({
    mutationFn: async () => {
      if (!currentBooking) throw new Error("No shipment selected");
      const { data, error } = await apiClient.POST(
        "/api/v1/shipments/{booking_id}/pod/verify",
        {
          params: { path: { booking_id: currentBooking.booking_id } },
          body: {
            otp_code: otpCode.trim(),
            recipient_name: recipientName.trim() || null,
            pod_photo_keys: podPhotoKeys,
          },
        }
      );
      if (error || !data) throw new Error("Invalid or expired delivery OTP");
      return data;
    },
    onSuccess: (proof) => {
      setDeliveredBanner(
        `Delivery verified for ${proof.recipient_name}. Booking marked DELIVERED.`
      );
      setOtpCode("");
      setOtpBanner(null);
      setPodPhotoKeys([]);
      void queryClient.invalidateQueries({ queryKey: ["driver-manifest"] });
      void queryClient.invalidateQueries({ queryKey: ["driver-journeys"] });
    },
  });

  return (
    <div className="space-y-4">
      <div className="rounded-2xl bg-slate-950 p-4 text-white">
        <div className="flex items-center gap-2">
          <KeyRound className="h-5 w-5 text-amber-400" />
          <h1 className="text-base font-bold">OTP Proof of Delivery (POD)</h1>
        </div>
        <p className="mt-1 text-xs text-slate-300">
          Trigger recipient delivery OTP, capture POD photo, and complete handover.
        </p>
      </div>

      {deliveredBanner && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs font-semibold text-emerald-900">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{deliveredBanner}</span>
        </div>
      )}

      {(journeysData?.journeys.length ?? 0) > 1 && (
        <select
          value={activeJourneyId ?? ""}
          onChange={(e) => setSelectedJourneyId(e.target.value)}
          className="min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm font-medium"
        >
          {journeysData?.journeys.map((j) => (
            <option key={j.journey_id} value={j.journey_id}>
              {j.origin_name} &rarr; {j.destination_name}
            </option>
          ))}
        </select>
      )}

      {readyToDeliver.length === 0 ? (
        <div className="space-y-2 rounded-2xl border border-slate-200 bg-white p-4 text-xs text-slate-600">
          <p>No loaded or in-transit shipments awaiting delivery OTP.</p>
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
              Select Consignment
            </label>
            <select
              value={currentBooking?.booking_id ?? ""}
              onChange={(e) => setSelectedBookingId(e.target.value)}
              className="min-h-11 w-full rounded-xl border border-slate-300 px-3 text-sm font-semibold"
            >
              {readyToDeliver.map((b) => (
                <option key={b.booking_id} value={b.booking_id}>
                  {b.booking_code} · Drop: {b.drop_name} ({b.status})
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            <input
              type="text"
              value={recipientName}
              onChange={(e) => setRecipientName(e.target.value)}
              placeholder="Recipient Name (optional)"
              className="min-h-11 rounded-xl border border-slate-300 px-3 text-sm"
            />
            <input
              type="tel"
              value={recipientPhone}
              onChange={(e) => setRecipientPhone(e.target.value)}
              placeholder="Recipient Phone (optional)"
              className="min-h-11 rounded-xl border border-slate-300 px-3 text-sm"
            />
          </div>

          <button
            type="button"
            disabled={sendOtpMutation.isPending}
            onClick={() => sendOtpMutation.mutate()}
            className="flex min-h-11 w-full items-center justify-center gap-2 rounded-xl border border-slate-900 bg-white text-xs font-bold text-slate-900 hover:bg-slate-50"
          >
            <Send className="h-4 w-4" />
            <span>
              {sendOtpMutation.isPending ? "Sending POD OTP..." : "Send Recipient POD OTP"}
            </span>
          </button>

          {otpBanner && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs font-semibold text-amber-950">
              {otpBanner}
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              6-Digit Delivery OTP
            </label>
            <input
              type="text"
              inputMode="numeric"
              maxLength={6}
              value={otpCode}
              onChange={(e) => setOtpCode(e.target.value)}
              placeholder="Enter 6-digit OTP"
              className="min-h-12 w-full rounded-xl border border-slate-300 px-3 text-center text-lg font-bold tracking-widest"
            />
          </div>

          {currentBooking && (
            <DriverPhotoCapture
              bookingId={currentBooking.booking_id}
              mediaType="POD_PHOTO"
              label="Delivery POD Photo (Optional)"
              onUploaded={(key) => setPodPhotoKeys((prev) => [...prev, key])}
            />
          )}

          {verifyPodMutation.error && (
            <p className="rounded-xl bg-red-50 p-3 text-xs font-semibold text-red-700">
              {verifyPodMutation.error.message}
            </p>
          )}

          <button
            type="button"
            disabled={verifyPodMutation.isPending || otpCode.trim().length < 4}
            onClick={() => verifyPodMutation.mutate()}
            className="min-h-12 w-full rounded-xl bg-emerald-600 px-4 text-sm font-bold text-white hover:bg-emerald-700 disabled:opacity-50"
          >
            {verifyPodMutation.isPending
              ? "Confirming POD..."
              : "Verify OTP & Complete Delivery"}
          </button>
        </div>
      )}
    </div>
  );
}
