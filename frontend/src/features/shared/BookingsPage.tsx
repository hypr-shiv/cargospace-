import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CreditCard, Receipt, XCircle } from "lucide-react";
import { Drawer } from "vaul";
import { useAuth } from "@/features/auth/AuthContext";
import { apiClient } from "@/shared/api/client";
import type { components } from "@/shared/api/schema";
import { HoldCountdown } from "@/shared/components/HoldCountdown";
import { formatIstDateTime, gramsToKg, paiseToInr } from "@/shared/lib/units";

type BookingRead = components["schemas"]["BookingRead"];

export function BookingsPage() {
  const { profile } = useAuth();
  const queryClient = useQueryClient();
  const [ledgerBooking, setLedgerBooking] = useState<BookingRead | null>(null);
  const [orderNotice, setOrderNotice] = useState<string | null>(null);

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

  const payMutation = useMutation({
    mutationFn: async (bookingId: string) => {
      const { data, error } = await apiClient.POST("/api/v1/payments/orders", {
        body: { booking_id: bookingId },
      });
      if (error || !data) throw new Error("Failed to create payment order");
      return data;
    },
    onSuccess: (order) => {
      setOrderNotice(
        `Order ${order.gateway_order_id} ready (${order.gateway_provider} · ${paiseToInr(order.amount_paise)})`
      );
      queryClient.invalidateQueries({ queryKey: ["my-bookings"] });
    },
  });

  const cancelMutation = useMutation({
    mutationFn: async (bookingId: string) => {
      const { error } = await apiClient.POST("/api/v1/bookings/{booking_id}/cancel", {
        params: { path: { booking_id: bookingId } },
      });
      if (error) throw new Error("Failed to cancel hold");
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["my-bookings"] });
    },
  });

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
                      queryClient.invalidateQueries({ queryKey: ["my-bookings"] })
                    }
                  />
                )}

                <div className="flex gap-2">
                  {canPay && (
                    <>
                      <button
                        type="button"
                        disabled={payMutation.isPending}
                        onClick={() => payMutation.mutate(b.id)}
                        className="flex min-h-11 flex-1 items-center justify-center gap-1.5 rounded-xl bg-blue-600 text-xs font-semibold text-white"
                      >
                        <CreditCard className="h-4 w-4" />
                        <span>Pay Now</span>
                      </button>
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
    </div>
  );
}
