import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CreditCard,
  FileText,
  MapPin,
  MessageSquare,
  QrCode,
  Receipt,
  Star,
  XCircle,
} from "lucide-react";
import { Drawer } from "vaul";
import { useAuth } from "@/features/auth/AuthContext";
import { apiClient } from "@/shared/api/client";
import type { components } from "@/shared/api/schema";
import { BookingCompliancePanel } from "@/shared/components/BookingCompliancePanel";
import { ChatThread } from "@/shared/components/ChatThread";
import { HoldCountdown } from "@/shared/components/HoldCountdown";
import { extractApiError } from "@/shared/lib/errors";
import { getFirebaseAuth } from "@/shared/lib/firebase";
import { formatIstDateTime, gramsToKg, paiseToInr } from "@/shared/lib/units";

type BookingRead = components["schemas"]["BookingRead"];

const baseUrl = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

const TRACKABLE_STATUSES = new Set([
  "CONFIRMED",
  "LOADED",
  "IN_TRANSIT",
  "DELIVERED",
  "DISPUTED",
]);

export function BookingsPage() {
  const { profile } = useAuth();
  const queryClient = useQueryClient();
  const [ledgerBooking, setLedgerBooking] = useState<BookingRead | null>(null);
  const [trackBooking, setTrackBooking] = useState<BookingRead | null>(null);
  const [chatBooking, setChatBooking] = useState<BookingRead | null>(null);
  const [trustBooking, setTrustBooking] = useState<BookingRead | null>(null);
  const [orderNotice, setOrderNotice] = useState<string | null>(null);

  const [reviewRating, setReviewRating] = useState(5);
  const [reviewComment, setReviewComment] = useState("");
  const [disputeReason, setDisputeReason] = useState("");
  const [disputeDesc, setDisputeDesc] = useState("");
  const [trustNotice, setTrustNotice] = useState<string | null>(null);

  const { data: bookings = [], isLoading } = useQuery({
    queryKey: ["my-bookings"],
    queryFn: async () => {
      const { data } = await apiClient.GET("/api/v1/bookings");
      return data ?? [];
    },
  });

  const { data: ledger = [] } = useQuery({
    queryKey: ["booking-ledger", ledgerBooking?.id],
    enabled: Boolean(ledgerBooking),
    queryFn: async () => {
      if (!ledgerBooking) return [];
      const { data } = await apiClient.GET(
        "/api/v1/payments/bookings/{booking_id}/ledger",
        { params: { path: { booking_id: ledgerBooking.id } } }
      );
      return data ?? [];
    },
  });

  const { data: tracking } = useQuery({
    queryKey: ["shipment-tracking", trackBooking?.id],
    enabled: Boolean(trackBooking),
    queryFn: async () => {
      if (!trackBooking) return null;
      const { data, error } = await apiClient.GET(
        "/api/v1/shipments/{booking_id}/tracking",
        { params: { path: { booking_id: trackBooking.id } } }
      );
      if (error || !data || !Array.isArray(data.milestones)) return null;
      return data;
    },
  });

  const { data: lrMeta } = useQuery({
    queryKey: ["booking-lr", trackBooking?.id],
    enabled: Boolean(trackBooking),
    queryFn: async () => {
      if (!trackBooking) return null;
      const { data } = await apiClient.GET("/api/v1/bookings/{booking_id}/lr", {
        params: { path: { booking_id: trackBooking.id } },
      });
      return data ?? null;
    },
  });

  const payMutation = useMutation({
    mutationFn: async (bookingId: string) => {
      const { data, error } = await apiClient.POST("/api/v1/payments/orders", {
        body: { booking_id: bookingId },
      });
      if (error || !data) {
        throw new Error(extractApiError(error, "Failed to create payment order"));
      }
      return data;
    },
    onSuccess: (order) => {
      setOrderNotice(
        `Order ${order.gateway_order_id} ready (${order.gateway_provider} · ${paiseToInr(order.amount_paise)})`
      );
      void queryClient.invalidateQueries({ queryKey: ["my-bookings"] });
    },
  });

  const sandboxPayMutation = useMutation({
    mutationFn: async (bookingId: string) => {
      const { data, error } = await apiClient.POST("/api/v1/payments/sandbox/confirm", {
        body: { booking_id: bookingId },
      });
      if (error || !data) {
        throw new Error(extractApiError(error, "Failed to confirm sandbox payment"));
      }
      return data;
    },
    onSuccess: (ack) => {
      setOrderNotice(
        `Booking ${ack.booking_status ?? "CONFIRMED"}! Track & Digital LR QR unlocked.`
      );
      void queryClient.invalidateQueries({ queryKey: ["my-bookings"] });
    },
  });

  const cancelMutation = useMutation({
    mutationFn: async (bookingId: string) => {
      const { error } = await apiClient.POST("/api/v1/bookings/{booking_id}/cancel", {
        params: { path: { booking_id: bookingId } },
      });
      if (error) {
        throw new Error(extractApiError(error, "Failed to cancel hold"));
      }
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["my-bookings"] });
    },
  });

  const reviewMutation = useMutation({
    mutationFn: async (bookingId: string) => {
      const { data, error } = await apiClient.POST(
        "/api/v1/bookings/{booking_id}/reviews",
        {
          params: { path: { booking_id: bookingId } },
          body: {
            rating: reviewRating,
            comment: reviewComment.trim() || null,
          },
        }
      );
      if (error || !data) throw new Error("Review submission failed (already reviewed?)");
      return data;
    },
    onSuccess: () => {
      setTrustNotice("Verified review submitted!");
      setReviewComment("");
    },
  });

  const disputeMutation = useMutation({
    mutationFn: async (bookingId: string) => {
      const { data, error } = await apiClient.POST(
        "/api/v1/bookings/{booking_id}/disputes",
        {
          params: { path: { booking_id: bookingId } },
          body: {
            reason: disputeReason.trim(),
            description: disputeDesc.trim(),
          },
        }
      );
      if (error || !data) throw new Error("Could not file dispute");
      return data;
    },
    onSuccess: () => {
      setTrustNotice("Dispute opened and payout placed on hold pending Admin review.");
      setDisputeReason("");
      setDisputeDesc("");
      void queryClient.invalidateQueries({ queryKey: ["my-bookings"] });
    },
  });

  async function downloadLrPdf(bookingId: string, bookingCode: string) {
    const token = await getFirebaseAuth()?.currentUser?.getIdToken();
    const res = await fetch(`${baseUrl}/api/v1/bookings/${bookingId}/lr/pdf`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) return;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `lr-${bookingCode}.pdf`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  if (isLoading) {
    return <p className="text-sm text-slate-500">Loading bookings...</p>;
  }

  const isTrader = profile?.role === "TRADER";

  return (
    <div className="space-y-4">
      <h1 className="text-lg font-bold text-slate-900">
        {isTrader ? "My Cargo Bookings" : "Incoming Cargo Bookings"} ({bookings.length})
      </h1>

      {orderNotice && (
        <div className="rounded-xl border border-blue-200 bg-blue-50 p-3 text-xs font-medium text-blue-900">
          {orderNotice}
        </div>
      )}

      {(payMutation.error || sandboxPayMutation.error || cancelMutation.error) && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-700">
          {(payMutation.error ?? sandboxPayMutation.error ?? cancelMutation.error)?.message}
        </div>
      )}

      {bookings.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-4 text-xs text-slate-500">
          No bookings yet.
        </div>
      ) : (
        <div className="space-y-3">
          {bookings.map((b) => {
            const canPay =
              isTrader &&
              (b.status === "RESERVED" || b.status === "PAYMENT_PENDING");
            const canTrack = TRACKABLE_STATUSES.has(b.status);
            return (
              <div
                key={b.id}
                className="space-y-2.5 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-bold text-slate-900">
                    {b.booking_code}
                  </span>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-800">
                    {b.status}
                  </span>
                </div>

                <div className="flex items-center justify-between text-xs text-slate-600">
                  <span>
                    {gramsToKg(b.chargeable_weight_grams)} kg chargeable (
                    {gramsToKg(b.actual_weight_grams)} kg actual)
                  </span>
                  <span className="text-sm font-bold text-slate-900">
                    {paiseToInr(b.total_amount_paise)}
                  </span>
                </div>

                {canPay && b.hold_expires_at && (
                  <HoldCountdown
                    holdExpiresAt={b.hold_expires_at}
                    onExpire={() =>
                      void queryClient.invalidateQueries({ queryKey: ["my-bookings"] })
                    }
                  />
                )}

                <div className="flex flex-wrap gap-2">
                  {canPay && (
                    <>
                      <button
                        type="button"
                        disabled={payMutation.isPending}
                        onClick={() => payMutation.mutate(b.id)}
                        className="flex min-h-11 flex-1 items-center justify-center gap-1.5 rounded-xl bg-blue-600 text-xs font-semibold text-white"
                      >
                        <CreditCard className="h-4 w-4" />
                        <span>{b.status === "PAYMENT_PENDING" ? "New Order" : "Pay Now"}</span>
                      </button>
                      {b.status === "PAYMENT_PENDING" && (
                        <button
                          type="button"
                          disabled={sandboxPayMutation.isPending}
                          onClick={() => sandboxPayMutation.mutate(b.id)}
                          className="flex min-h-11 flex-1 items-center justify-center gap-1.5 rounded-xl bg-emerald-600 px-3 text-xs font-semibold text-white"
                        >
                          <span>Confirm Sandbox Pay</span>
                        </button>
                      )}
                      <button
                        type="button"
                        disabled={cancelMutation.isPending}
                        onClick={() => cancelMutation.mutate(b.id)}
                        className="flex min-h-11 items-center justify-center gap-1 rounded-xl border border-slate-300 px-3 text-xs font-semibold text-slate-700"
                      >
                        <XCircle className="h-4 w-4" />
                        <span>Cancel</span>
                      </button>
                    </>
                  )}
                  {canTrack && (
                    <>
                      <button
                        type="button"
                        onClick={() => setTrackBooking(b)}
                        className="flex min-h-11 flex-1 items-center justify-center gap-1.5 rounded-xl bg-slate-900 px-3 text-xs font-semibold text-white"
                      >
                        <MapPin className="h-4 w-4" />
                        <span>Track &amp; LR</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setChatBooking(b)}
                        className="flex min-h-11 items-center justify-center gap-1 rounded-xl border border-slate-200 px-3 text-xs font-semibold text-slate-700"
                      >
                        <MessageSquare className="h-4 w-4" />
                        <span>Chat</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setTrustNotice(null);
                          setTrustBooking(b);
                        }}
                        className="flex min-h-11 items-center justify-center gap-1 rounded-xl border border-slate-200 px-3 text-xs font-semibold text-slate-700"
                      >
                        <Star className="h-4 w-4" />
                        <span>Review/Claim</span>
                      </button>
                    </>
                  )}
                  <button
                    type="button"
                    onClick={() => setLedgerBooking(b)}
                    className="flex min-h-11 items-center justify-center gap-1.5 rounded-xl border border-slate-200 px-3 text-xs font-semibold text-slate-700"
                  >
                    <Receipt className="h-4 w-4" />
                    <span>Ledger</span>
                  </button>
                </div>

                <p className="text-[11px] text-slate-400">
                  Created: {formatIstDateTime(b.created_at)}
                </p>
              </div>
            );
          })}
        </div>
      )}

      {/* Ledger Drawer */}
      <Drawer.Root
        open={Boolean(ledgerBooking)}
        onOpenChange={(open) => {
          if (!open) setLedgerBooking(null);
        }}
      >
        <Drawer.Portal>
          <Drawer.Overlay className="fixed inset-0 z-40 bg-black/40" />
          <Drawer.Content className="fixed inset-x-0 bottom-0 z-50 mx-auto max-w-md rounded-t-2xl bg-white p-5">
            <div className="mx-auto mb-3 h-1.5 w-12 rounded-full bg-slate-300" />
            {ledgerBooking && (
              <div className="space-y-2.5">
                <Drawer.Title className="text-base font-bold text-slate-900">
                  Escrow Ledger — {ledgerBooking.booking_code}
                </Drawer.Title>
                {ledger.length === 0 ? (
                  <p className="text-xs text-slate-500">
                    No captured payment ledger entries yet.
                  </p>
                ) : (
                  ledger.map((entry) => (
                    <div
                      key={entry.id}
                      className="flex items-center justify-between rounded-xl bg-slate-50 px-3 py-2 text-xs"
                    >
                      <div>
                        <p className="font-semibold text-slate-900">
                          {entry.entry_type}
                        </p>
                        <p className="text-[11px] text-slate-500">
                          {entry.notes ?? entry.reference_id}
                        </p>
                      </div>
                      <span className="font-bold text-slate-900">
                        {paiseToInr(entry.amount_paise)}
                      </span>
                    </div>
                  ))
                )}
              </div>
            )}
          </Drawer.Content>
        </Drawer.Portal>
      </Drawer.Root>

      {/* Tracking & LR Drawer */}
      <Drawer.Root
        open={Boolean(trackBooking)}
        onOpenChange={(open) => {
          if (!open) setTrackBooking(null);
        }}
      >
        <Drawer.Portal>
          <Drawer.Overlay className="fixed inset-0 z-40 bg-black/40" />
          <Drawer.Content className="fixed inset-x-0 bottom-0 z-50 mx-auto max-h-[85dvh] max-w-md overflow-y-auto rounded-t-2xl bg-white p-5">
            <div className="mx-auto mb-3 h-1.5 w-12 rounded-full bg-slate-300" />
            {trackBooking && (
              <div className="space-y-3">
                <Drawer.Title className="text-base font-bold text-slate-900">
                  Tracking &amp; Digital LR — {trackBooking.booking_code}
                </Drawer.Title>

                {lrMeta && (
                  <div className="space-y-2 rounded-2xl border border-slate-200 bg-slate-50 p-3 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="inline-flex items-center gap-1 font-bold text-slate-900">
                        <QrCode className="h-4 w-4 text-blue-600" />
                        Pickup QR Token
                      </span>
                      <button
                        type="button"
                        onClick={() =>
                          void downloadLrPdf(trackBooking.id, trackBooking.booking_code)
                        }
                        className="inline-flex min-h-9 items-center gap-1 rounded-lg bg-slate-900 px-2.5 text-[11px] font-semibold text-white"
                      >
                        <FileText className="h-3.5 w-3.5" />
                        <span>Download LR PDF</span>
                      </button>
                    </div>
                    <p className="break-all rounded-lg bg-white p-2 font-mono text-[11px] text-slate-700">
                      {lrMeta.qr_payload}
                    </p>
                  </div>
                )}

                {isTrader && <BookingCompliancePanel bookingId={trackBooking.id} />}

                {tracking && (
                  <div className="space-y-2.5 text-xs">
                    <div className="flex items-center justify-between rounded-xl bg-blue-50 px-3 py-2 font-semibold text-blue-900">
                      <span>
                        {tracking.origin_name} &rarr; {tracking.destination_name}
                      </span>
                      <span>{tracking.vehicle_registration}</span>
                    </div>

                    {tracking.pickup_verification && (
                      <div className="rounded-xl border border-slate-200 p-3">
                        <p className="font-bold text-slate-900">
                          Scale Weight Verified:{" "}
                          {gramsToKg(tracking.pickup_verification.actual_weight_grams)} kg (
                          {tracking.pickup_verification.weight_variance_pct >= 0 ? "+" : ""}
                          {tracking.pickup_verification.weight_variance_pct}%)
                        </p>
                        {tracking.pickup_verification.tolerance_exceeded && (
                          <p className="mt-1 text-amber-700">
                            Weight exceeded ±5% variance tolerance.
                          </p>
                        )}
                      </div>
                    )}

                    <div className="space-y-1.5">
                      <p className="font-bold text-slate-700">Shipment Milestones</p>
                      {(tracking.milestones ?? []).length === 0 ? (
                        <p className="text-slate-500">
                          Awaiting driver QR pickup scan.
                        </p>
                      ) : (
                        (tracking.milestones ?? []).map((ms) => (
                          <div
                            key={ms.id}
                            className="rounded-xl border border-slate-200 px-3 py-2"
                          >
                            <div className="flex items-center justify-between font-semibold text-slate-900">
                              <span>{ms.milestone_type}</span>
                              <span className="text-[11px] text-slate-500">
                                {formatIstDateTime(ms.recorded_at)}
                              </span>
                            </div>
                            <p className="text-slate-600">{ms.location_name}</p>
                            {ms.notes && (
                              <p className="text-[11px] text-slate-500">{ms.notes}</p>
                            )}
                          </div>
                        ))
                      )}
                    </div>

                    {tracking.delivery_proof?.verified_at && (
                      <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-emerald-900">
                        <p className="font-bold">
                          Delivered &amp; Signed by {tracking.delivery_proof.recipient_name}
                        </p>
                        <p className="text-[11px]">
                          Verified {formatIstDateTime(tracking.delivery_proof.verified_at)} ·
                          Settlement: {tracking.settlement_status ?? "SCHEDULED"}
                        </p>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}
          </Drawer.Content>
        </Drawer.Portal>
      </Drawer.Root>

      {/* Chat Drawer */}
      <Drawer.Root
        open={Boolean(chatBooking)}
        onOpenChange={(open) => {
          if (!open) setChatBooking(null);
        }}
      >
        <Drawer.Portal>
          <Drawer.Overlay className="fixed inset-0 z-40 bg-black/40" />
          <Drawer.Content className="fixed inset-x-0 bottom-0 z-50 mx-auto max-w-md rounded-t-2xl bg-white p-5">
            <div className="mx-auto mb-3 h-1.5 w-12 rounded-full bg-slate-300" />
            {chatBooking && (
              <>
                <Drawer.Title className="mb-2 text-base font-bold text-slate-900">
                  Chat — {chatBooking.booking_code}
                </Drawer.Title>
                <ChatThread bookingId={chatBooking.id} />
              </>
            )}
          </Drawer.Content>
        </Drawer.Portal>
      </Drawer.Root>

      {/* Review & Dispute Drawer */}
      <Drawer.Root
        open={Boolean(trustBooking)}
        onOpenChange={(open) => {
          if (!open) setTrustBooking(null);
        }}
      >
        <Drawer.Portal>
          <Drawer.Overlay className="fixed inset-0 z-40 bg-black/40" />
          <Drawer.Content className="fixed inset-x-0 bottom-0 z-50 mx-auto max-h-[85dvh] max-w-md overflow-y-auto rounded-t-2xl bg-white p-5">
            <div className="mx-auto mb-3 h-1.5 w-12 rounded-full bg-slate-300" />
            {trustBooking && (
              <div className="space-y-4">
                <Drawer.Title className="text-base font-bold text-slate-900">
                  Review &amp; Claims — {trustBooking.booking_code}
                </Drawer.Title>

                {trustNotice && (
                  <p className="rounded-xl bg-emerald-50 p-3 text-xs font-semibold text-emerald-900">
                    {trustNotice}
                  </p>
                )}

                {isTrader && trustBooking.status === "DELIVERED" && (
                  <div className="space-y-2 rounded-2xl border border-slate-200 p-3">
                    <p className="text-xs font-bold text-slate-900">
                      Rate Carrier Service
                    </p>
                    <div className="flex gap-1.5">
                      {[1, 2, 3, 4, 5].map((n) => (
                        <button
                          key={n}
                          type="button"
                          onClick={() => setReviewRating(n)}
                          className={`min-h-10 min-w-10 rounded-xl border text-xs font-bold ${
                            reviewRating === n
                              ? "border-amber-500 bg-amber-50 text-amber-800"
                              : "border-slate-200 text-slate-600"
                          }`}
                        >
                          {n}★
                        </button>
                      ))}
                    </div>
                    <input
                      type="text"
                      value={reviewComment}
                      onChange={(e) => setReviewComment(e.target.value)}
                      placeholder="Optional delivery feedback"
                      className="min-h-10 w-full rounded-xl border border-slate-300 px-3 text-xs"
                    />
                    <button
                      type="button"
                      disabled={reviewMutation.isPending}
                      onClick={() => reviewMutation.mutate(trustBooking.id)}
                      className="min-h-10 w-full rounded-xl bg-slate-900 text-xs font-semibold text-white"
                    >
                      Submit Review
                    </button>
                  </div>
                )}

                {trustBooking.status !== "DISPUTED" && (
                  <div className="space-y-2 rounded-2xl border border-amber-200 bg-amber-50/40 p-3">
                    <div className="flex items-center gap-1.5 text-xs font-bold text-amber-900">
                      <AlertTriangle className="h-4 w-4" />
                      <span>Raise Cargo Dispute / Claim</span>
                    </div>
                    <input
                      type="text"
                      value={disputeReason}
                      onChange={(e) => setDisputeReason(e.target.value)}
                      placeholder="Reason (e.g. Damaged packaging, Short weight)"
                      className="min-h-10 w-full rounded-xl border border-slate-300 bg-white px-3 text-xs"
                    />
                    <textarea
                      rows={3}
                      value={disputeDesc}
                      onChange={(e) => setDisputeDesc(e.target.value)}
                      placeholder="Describe issue in detail (min 10 characters)"
                      className="w-full rounded-xl border border-slate-300 bg-white p-2.5 text-xs"
                    />
                    <button
                      type="button"
                      disabled={
                        disputeMutation.isPending ||
                        disputeReason.trim().length < 3 ||
                        disputeDesc.trim().length < 10
                      }
                      onClick={() => disputeMutation.mutate(trustBooking.id)}
                      className="min-h-10 w-full rounded-xl bg-amber-600 text-xs font-semibold text-white disabled:opacity-50"
                    >
                      Open Dispute &amp; Hold Escrow
                    </button>
                  </div>
                )}
              </div>
            )}
          </Drawer.Content>
        </Drawer.Portal>
      </Drawer.Root>
    </div>
  );
}
