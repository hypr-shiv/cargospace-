import { useEffect, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  Box,
  ChevronDown,
  ChevronUp,
  CreditCard,
  Filter,
  Plus,
  Search,
  ShieldCheck,
  Truck,
} from "lucide-react";
import { Drawer } from "vaul";
import { apiClient } from "@/shared/api/client";
import type { components } from "@/shared/api/schema";
import { BookingCompliancePanel } from "@/shared/components/BookingCompliancePanel";
import { HoldCountdown } from "@/shared/components/HoldCountdown";
import type { TruckFloorRectItem } from "@/shared/components/TruckFloorMap";
import { TruckSpace3D } from "@/shared/components/TruckSpace3D";
import {
  formatIstDateTime,
  gramsToKg,
  paiseToInr,
} from "@/shared/lib/units";

type MatchingCandidate = components["schemas"]["MatchingCandidateRead"];
type BookingRead = components["schemas"]["BookingRead"];
type PaymentOrderRead = components["schemas"]["PaymentOrderRead"];

export function SearchCapacityPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialCargoId = searchParams.get("cargoId") ?? "";

  const [selectedCargoId, setSelectedCargoId] = useState(initialCargoId);
  const [sortBy, setSortBy] = useState<"PRICE" | "DEPARTURE" | "DURATION">("PRICE");
  const [radiusKm, setRadiusKm] = useState(35);
  const [filterOpen, setFilterOpen] = useState(false);
  const [previewMatch, setPreviewMatch] = useState<MatchingCandidate | null>(null);
  const [selectedRect, setSelectedRect] = useState<TruckFloorRectItem | null>(null);
  const [activeHold, setActiveHold] = useState<BookingRead | null>(null);
  const [checkoutMatch, setCheckoutMatch] = useState<MatchingCandidate | null>(null);
  const [showCheckout3D, setShowCheckout3D] = useState(true);
  const [paymentOrder, setPaymentOrder] = useState<PaymentOrderRead | null>(null);
  const [checkoutError, setCheckoutError] = useState<string | null>(null);

  const { data: cargoList = [] } = useQuery({
    queryKey: ["trader-cargo-list"],
    queryFn: async () => {
      const { data } = await apiClient.GET("/api/v1/cargo-requirements");
      return data ?? [];
    },
  });

  const activeCargoId = selectedCargoId || cargoList[0]?.id || "";

  const searchMutation = useMutation({
    mutationFn: async (cargoId: string) => {
      const { data, error } = await apiClient.POST("/api/v1/matching/search", {
        body: {
          cargo_requirement_id: cargoId,
          pickup_radius_km: radiusKm,
          drop_radius_km: radiusKm,
          sort_by: sortBy,
        },
      });
      if (error || !data) throw new Error("Failed to search matching capacity");
      return data;
    },
  });

  useEffect(() => {
    if (activeCargoId) {
      searchMutation.mutate(activeCargoId);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeCargoId, sortBy, radiusKm]);

  const matches = searchMutation.data?.matches ?? [];

  const holdMutation = useMutation({
    mutationFn: async (match: MatchingCandidate) => {
      setCheckoutError(null);
      setPaymentOrder(null);
      setCheckoutMatch(match);
      setShowCheckout3D(true);
      const idempKey =
        typeof crypto !== "undefined" && "randomUUID" in crypto
          ? crypto.randomUUID()
          : `hold-${Date.now()}-${Math.random()}`;
      const { data, error } = await apiClient.POST("/api/v1/bookings/holds", {
        headers: { "Idempotency-Key": idempKey },
        body: {
          listing_id: match.listing_id,
          cargo_requirement_id: activeCargoId,
        },
      });
      if (error || !data) {
        throw new Error("Could not acquire hold — space may have just filled");
      }
      return data;
    },
    onSuccess: (booking) => {
      setPreviewMatch(null);
      setActiveHold(booking);
    },
    onError: (err) => {
      setCheckoutError(err instanceof Error ? err.message : "Hold failed");
    },
  });

  const orderMutation = useMutation({
    mutationFn: async (bookingId: string) => {
      const { data, error } = await apiClient.POST("/api/v1/payments/orders", {
        body: { booking_id: bookingId },
      });
      if (error || !data) throw new Error("Failed to initialize payment order");
      return data;
    },
    onSuccess: (order) => {
      setPaymentOrder(order);
    },
    onError: (err) => {
      setCheckoutError(err instanceof Error ? err.message : "Order creation failed");
    },
  });

  const navigateToBookings = () => {
    navigate("/trader/bookings");
  };

  const sandboxConfirmMutation = useMutation({
    mutationFn: async (bookingId: string) => {
      const { data, error } = await apiClient.POST("/api/v1/payments/sandbox/confirm", {
        body: { booking_id: bookingId },
      });
      if (error || !data) throw new Error("Sandbox payment confirmation failed");
      return data;
    },
    onSuccess: (ack) => {
      setActiveHold((prev) =>
        prev
          ? {
              ...prev,
              status: (ack.booking_status as BookingRead["status"]) ?? "CONFIRMED",
            }
          : null
      );
      if (activeCargoId) searchMutation.mutate(activeCargoId);
    },
    onError: (err) => {
      setCheckoutError(err instanceof Error ? err.message : "Sandbox confirm failed");
    },
  });

  return (
    <div className="space-y-4">
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Search className="h-5 w-5 text-blue-600" />
            <h1 className="text-base font-bold text-slate-900">
              Corridor Capacity Search
            </h1>
          </div>
          <button
            type="button"
            onClick={() => setFilterOpen(true)}
            className="flex min-h-10 items-center gap-1 rounded-xl border border-slate-200 px-3 text-xs font-semibold text-slate-700"
          >
            <Filter className="h-3.5 w-3.5" />
            <span>Filters</span>
          </button>
        </div>

        {cargoList.length === 0 ? (
          <div className="mt-3 rounded-xl bg-slate-50 p-3 text-xs text-slate-600">
            <p>Create a cargo requirement first to match physically suitable trucks.</p>
            <Link
              to="/trader/cargo"
              className="mt-2 inline-flex min-h-10 items-center gap-1 rounded-xl bg-blue-600 px-3 font-semibold text-white"
            >
              <Plus className="h-4 w-4" />
              <span>Add Cargo</span>
            </Link>
          </div>
        ) : (
          <div className="mt-3 space-y-2">
            <select
              value={activeCargoId}
              onChange={(e) => setSelectedCargoId(e.target.value)}
              className="h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-xs font-medium"
            >
              {cargoList.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.pickup_name} &rarr; {c.drop_name} (
                  {gramsToKg(c.total_weight_grams)} kg · {c.category})
                </option>
              ))}
            </select>

            <button
              type="button"
              onClick={() => activeCargoId && searchMutation.mutate(activeCargoId)}
              disabled={searchMutation.isPending}
              className="min-h-11 w-full rounded-xl bg-slate-900 text-xs font-semibold text-white"
            >
              {searchMutation.isPending
                ? "Running 2D Floor Packing..."
                : `Refresh Matches (${matches.length} physically feasible)`}
            </button>
          </div>
        )}
      </div>

      {/* Stacked Mobile Result Cards */}
      {checkoutError && !activeHold && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-700">
          {checkoutError}
        </div>
      )}

      {searchMutation.error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-700">
          {searchMutation.error.message}
        </div>
      )}

      {activeCargoId &&
        !searchMutation.isPending &&
        !searchMutation.error &&
        matches.length === 0 && (
          <div className="space-y-2 rounded-2xl border border-slate-200 bg-white p-4 text-xs text-slate-600 shadow-sm">
            <p className="text-sm font-bold text-slate-900">
              No matching trucks published yet
            </p>
            <p>
              The <strong>Reserve &amp; Pay</strong> booking button appears on
              verified provider truck listings within <strong>{radiusKm} km</strong>{" "}
              whose departure is in the future, fits your preferred date, and has
              enough remaining payload weight and 2D floor space for your cargo.
            </p>
            <p className="text-[11px] text-slate-500">
              Tip: Check that your cargo weight is &le; the truck&apos;s free
              payload (after offline weight) and the truck departs on or after
              your cargo&apos;s preferred date.
            </p>
          </div>
        )}

      <div className="space-y-3">
        {matches.map((m) => (
          <div
            key={m.listing_id}
            className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
          >
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-1.5">
                  <Truck className="h-4 w-4 text-blue-600" />
                  <h2 className="text-sm font-bold text-slate-900">
                    {m.origin_name} &rarr; {m.destination_name}
                  </h2>
                </div>
                <p className="mt-0.5 flex items-center gap-1 text-xs text-slate-600">
                  <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" />
                  <span>
                    {m.provider_name} ({m.trust_tier})
                  </span>
                </p>
              </div>
              <div className="text-right">
                <p className="text-base font-extrabold text-slate-900">
                  {paiseToInr(m.estimated_price_paise)}
                </p>
                <p className="text-[10px] text-slate-500">
                  {gramsToKg(m.chargeable_weight_grams)} kg chargeable
                </p>
              </div>
            </div>

            <div className="mt-2 grid grid-cols-2 gap-2 rounded-xl bg-slate-50 p-2.5 text-[11px] text-slate-600">
              <span>Departs: {formatIstDateTime(m.departure_at)}</span>
              <span>
                Free payload: {gramsToKg(m.remaining_weight_grams)} kg
              </span>
            </div>

            <div className="mt-3 flex gap-2">
              <button
                type="button"
                onClick={() => {
                  setPreviewMatch(m);
                  setSelectedRect(null);
                }}
                className="flex min-h-11 flex-1 items-center justify-center gap-1.5 rounded-xl border border-emerald-300 bg-emerald-50 text-xs font-semibold text-emerald-800 hover:bg-emerald-100"
              >
                <Box className="h-4 w-4 text-emerald-700" />
                <span>Preview 3D Fit</span>
              </button>
              <button
                type="button"
                disabled={holdMutation.isPending}
                onClick={() => holdMutation.mutate(m)}
                className="flex min-h-11 flex-1 items-center justify-center gap-1.5 rounded-xl bg-blue-600 px-3 text-xs font-semibold text-white"
              >
                <CreditCard className="h-4 w-4" />
                <span>Reserve &amp; Pay</span>
              </button>
            </div>
          </div>
        ))}
      </div>

      {/* Filter Bottom Sheet */}
      <Drawer.Root open={filterOpen} onOpenChange={setFilterOpen}>
        <Drawer.Portal>
          <Drawer.Overlay className="fixed inset-0 z-40 bg-black/40" />
          <Drawer.Content className="fixed inset-x-0 bottom-0 z-50 mx-auto max-w-md rounded-t-2xl bg-white p-5">
            <div className="mx-auto mb-3 h-1.5 w-12 rounded-full bg-slate-300" />
            <Drawer.Title className="text-base font-bold text-slate-900">
              Search Filters
            </Drawer.Title>

            <div className="mt-3 space-y-3">
              <div>
                <label className="text-xs font-semibold text-slate-700">
                  Sort By
                </label>
                <select
                  value={sortBy}
                  onChange={(e) =>
                    setSortBy(e.target.value as "PRICE" | "DEPARTURE" | "DURATION")
                  }
                  className="mt-1 h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-xs"
                >
                  <option value="PRICE">Lowest Price</option>
                  <option value="DEPARTURE">Earliest Departure</option>
                  <option value="DURATION">Fastest Transit</option>
                </select>
              </div>

              <div>
                <div className="flex justify-between text-xs font-semibold text-slate-700">
                  <span>Corridor Pickup/Drop Radius</span>
                  <span>{radiusKm} km</span>
                </div>
                <input
                  type="range"
                  min={5}
                  max={100}
                  step={5}
                  value={radiusKm}
                  onChange={(e) => setRadiusKm(Number(e.target.value))}
                  className="mt-1 w-full accent-blue-600"
                />
              </div>

              <button
                type="button"
                onClick={() => setFilterOpen(false)}
                className="min-h-11 w-full rounded-xl bg-blue-600 text-xs font-semibold text-white"
              >
                Apply Filters
              </button>
            </div>
          </Drawer.Content>
        </Drawer.Portal>
      </Drawer.Root>

      {/* 2D Fit Preview Bottom Sheet */}
      <Drawer.Root
        open={Boolean(previewMatch)}
        onOpenChange={(open) => {
          if (!open) {
            setPreviewMatch(null);
            setSelectedRect(null);
          }
        }}
      >
        <Drawer.Portal>
          <Drawer.Overlay className="fixed inset-0 z-40 bg-black/40" />
          <Drawer.Content className="fixed inset-x-0 bottom-0 z-50 mx-auto max-h-[88dvh] max-w-md overflow-y-auto rounded-t-2xl bg-white p-5">
            <div className="mx-auto mb-3 h-1.5 w-12 rounded-full bg-slate-300" />
            {previewMatch && (
              <div className="space-y-3">
                <Drawer.Title className="text-base font-bold text-slate-900">
                  3D Truck Space Preview — {previewMatch.provider_name}
                </Drawer.Title>
                <div className="flex flex-wrap gap-2 text-[11px]">
                  <span className="rounded-full bg-emerald-50 px-2 py-0.5 font-semibold text-emerald-700">
                    Green = Your Cargo
                  </span>
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 font-semibold text-slate-700">
                    Gray = Locked Offline
                  </span>
                  <span className="rounded-full bg-blue-50 px-2 py-0.5 font-semibold text-blue-700">
                    Blue = Confirmed
                  </span>
                </div>

                <TruckSpace3D
                  effectiveLengthMm={previewMatch.layout_preview.effective_length_mm}
                  effectiveWidthMm={previewMatch.layout_preview.effective_width_mm}
                  effectiveHeightMm={previewMatch.layout_preview.effective_height_mm}
                  rects={previewMatch.layout_preview.rects}
                  selectedRectId={selectedRect?.id}
                  onSelectRect={(r) => setSelectedRect(r)}
                />

                {selectedRect && (
                  <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                    <p className="font-bold text-slate-900">{selectedRect.label}</p>
                    <p className="text-slate-600">
                      Position: ({(selectedRect.x_mm / 10).toFixed(0)},{" "}
                      {(selectedRect.y_mm / 10).toFixed(0)}) cm · 3D Size:{" "}
                      {(selectedRect.length_mm / 10).toFixed(0)} ×{" "}
                      {(selectedRect.width_mm / 10).toFixed(0)} ×{" "}
                      {(selectedRect.used_height_mm / 10).toFixed(0)} cm
                      {selectedRect.rotated ? " · Rotated 90°" : ""}
                    </p>
                  </div>
                )}

                <button
                  type="button"
                  disabled={holdMutation.isPending}
                  onClick={() => holdMutation.mutate(previewMatch)}
                  className="flex min-h-11 w-full items-center justify-center gap-2 rounded-xl bg-blue-600 text-sm font-semibold text-white"
                >
                  <CreditCard className="h-4 w-4" />
                  <span>
                    Reserve Space ({paiseToInr(previewMatch.estimated_price_paise)})
                  </span>
                </button>
              </div>
            )}
          </Drawer.Content>
        </Drawer.Portal>
      </Drawer.Root>

      {/* Checkout Bottom Sheet */}
      <Drawer.Root
        open={Boolean(activeHold)}
        onOpenChange={(open) => {
          if (!open) {
            setActiveHold(null);
            setCheckoutMatch(null);
            setPaymentOrder(null);
          }
        }}
      >
        <Drawer.Portal>
          <Drawer.Overlay className="fixed inset-0 z-40 bg-black/40" />
          <Drawer.Content className="fixed inset-x-0 bottom-0 z-50 mx-auto max-h-[90dvh] max-w-md overflow-y-auto rounded-t-2xl bg-white p-5">
            <div className="mx-auto mb-3 h-1.5 w-12 rounded-full bg-slate-300" />
            {activeHold && (
              <div className="space-y-3">
                <Drawer.Title className="text-base font-bold text-slate-900">
                  Checkout — {activeHold.booking_code}
                </Drawer.Title>

                {activeHold.hold_expires_at && (
                  <HoldCountdown holdExpiresAt={activeHold.hold_expires_at} />
                )}

                {checkoutMatch && (
                  <div className="space-y-2">
                    <button
                      type="button"
                      onClick={() => setShowCheckout3D((v) => !v)}
                      className="flex w-full items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold text-slate-800"
                    >
                      <span className="flex items-center gap-1.5">
                        <Box className="h-4 w-4 text-emerald-600" />
                        <span>Your 3D Cargo Placement Inside Truck</span>
                      </span>
                      {showCheckout3D ? (
                        <ChevronUp className="h-4 w-4 text-slate-500" />
                      ) : (
                        <ChevronDown className="h-4 w-4 text-slate-500" />
                      )}
                    </button>
                    {showCheckout3D && (
                      <TruckSpace3D
                        compact
                        effectiveLengthMm={
                          checkoutMatch.layout_preview.effective_length_mm
                        }
                        effectiveWidthMm={
                          checkoutMatch.layout_preview.effective_width_mm
                        }
                        effectiveHeightMm={
                          checkoutMatch.layout_preview.effective_height_mm
                        }
                        rects={checkoutMatch.layout_preview.rects}
                      />
                    )}
                  </div>
                )}

                <div className="rounded-xl bg-slate-50 p-3 text-xs">
                  <div className="flex justify-between">
                    <span className="text-slate-600">Chargeable Weight</span>
                    <span className="font-semibold">
                      {gramsToKg(activeHold.chargeable_weight_grams)} kg
                    </span>
                  </div>
                  <div className="mt-1 flex justify-between text-sm font-bold text-slate-900">
                    <span>Total Payable (Escrow)</span>
                    <span>{paiseToInr(activeHold.total_amount_paise)}</span>
                  </div>
                </div>

                <BookingCompliancePanel bookingId={activeHold.id} />

                {checkoutError && (
                  <p className="rounded-xl bg-red-50 p-2.5 text-xs text-red-700">
                    {checkoutError}
                  </p>
                )}

                {paymentOrder ? (
                  <div className="space-y-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
                    <p className="font-bold">
                      Gateway Order Created ({paymentOrder.gateway_provider})
                    </p>
                    <p className="font-mono text-[11px]">
                      Order ID: {paymentOrder.gateway_order_id}
                    </p>
                    {activeHold.status === "CONFIRMED" ? (
                      <button
                        type="button"
                        onClick={navigateToBookings}
                        className="min-h-10 w-full rounded-xl bg-emerald-700 text-xs font-semibold text-white"
                      >
                        Booking Confirmed! Open My Bookings &amp; LR QR
                      </button>
                    ) : (
                      <button
                        type="button"
                        disabled={sandboxConfirmMutation.isPending}
                        onClick={() => sandboxConfirmMutation.mutate(activeHold.id)}
                        className="min-h-10 w-full rounded-xl bg-slate-900 text-xs font-semibold text-amber-300"
                      >
                        {sandboxConfirmMutation.isPending
                          ? "Confirming Sandbox Payment..."
                          : "Simulate Sandbox Payment Success (Dev)"}
                      </button>
                    )}
                  </div>
                ) : (
                  <button
                    type="button"
                    disabled={orderMutation.isPending}
                    onClick={() => orderMutation.mutate(activeHold.id)}
                    className="flex min-h-11 w-full items-center justify-center gap-2 rounded-xl bg-slate-900 text-sm font-semibold text-white"
                  >
                    <CreditCard className="h-4 w-4" />
                    <span>
                      {orderMutation.isPending
                        ? "Creating Order..."
                        : `Pay ${paiseToInr(activeHold.total_amount_paise)} (UPI / Card)`}
                    </span>
                  </button>
                )}
              </div>
            )}
          </Drawer.Content>
        </Drawer.Portal>
      </Drawer.Root>
    </div>
  );
}
