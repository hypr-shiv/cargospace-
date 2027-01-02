import { useEffect, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  ClipboardList,
  MessageSquare,
  Navigation,
  Truck,
  WifiOff,
} from "lucide-react";
import { Drawer } from "vaul";
import { useDriverJourneys, useDriverManifest } from "./useDriverManifests";
import { apiClient } from "@/shared/api/client";
import type { components } from "@/shared/api/schema";
import { ChatThread } from "@/shared/components/ChatThread";
import type { TruckFloorRectItem } from "@/shared/components/TruckFloorMap";
import { TruckSpace3D } from "@/shared/components/TruckSpace3D";
import { formatIstDateTime, gramsToKg } from "@/shared/lib/units";

type MilestoneType = components["schemas"]["MilestoneType"];

const TRANSIT_MILESTONES: { type: MilestoneType; label: string }[] = [
  { type: "DISPATCHED", label: "Dispatched" },
  { type: "IN_TRANSIT", label: "In Transit" },
  { type: "ARRIVED_HUB", label: "Arrived Hub" },
  { type: "OUT_FOR_DELIVERY", label: "Out for Delivery" },
];

export function DriverManifestPage() {
  const queryClient = useQueryClient();
  const { data: journeysData, isLoading } = useDriverJourneys();
  const journeys = journeysData?.journeys ?? [];
  const [selectedJourneyId, setSelectedJourneyId] = useState<string | null>(null);
  const [locationInput, setLocationInput] = useState("");
  const [milestoneNotice, setMilestoneNotice] = useState<string | null>(null);
  const [chatBookingId, setChatBookingId] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedJourneyId && journeys.length > 0) {
      setSelectedJourneyId(journeys[0].journey_id);
    }
  }, [journeys, selectedJourneyId]);

  const { data: manifestResult } = useDriverManifest(selectedJourneyId);
  const manifest = manifestResult?.manifest;

  const milestoneMutation = useMutation({
    mutationFn: async ({
      bookingId,
      type,
      locationName,
    }: {
      bookingId: string;
      type: MilestoneType;
      locationName: string;
    }) => {
      const { data, error } = await apiClient.POST(
        "/api/v1/shipments/{booking_id}/milestones",
        {
          params: { path: { booking_id: bookingId } },
          body: { milestone_type: type, location_name: locationName },
        }
      );
      if (error || !data) throw new Error("Failed to record milestone");
      return data;
    },
    onSuccess: (ms) => {
      setMilestoneNotice(`Milestone ${ms.milestone_type} logged at ${ms.location_name}`);
      void queryClient.invalidateQueries({ queryKey: ["driver-manifest"] });
      void queryClient.invalidateQueries({ queryKey: ["driver-journeys"] });
    },
  });

  if (isLoading) {
    return <p className="text-sm text-slate-500">Loading assigned journeys...</p>;
  }

  const floorRects: TruckFloorRectItem[] = (manifest?.bookings ?? []).flatMap((b) =>
    b.floor_slots.map((slot, idx) => ({
      id: `${b.booking_id}-${idx}`,
      label: `${b.booking_code} · ${slot.label}`,
      allocation_type: "CONFIRMED",
      x_mm: slot.x_mm,
      y_mm: slot.y_mm,
      length_mm: slot.length_mm,
      width_mm: slot.width_mm,
      used_height_mm: manifest?.usable_height_mm ?? 0,
      rotated: slot.rotated,
      is_locked: slot.is_locked,
    }))
  );

  return (
    <div className="space-y-4">
      <div className="rounded-2xl bg-slate-950 p-4 text-white shadow-sm">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <ClipboardList className="h-5 w-5 text-amber-400" />
            <h1 className="text-base font-bold">Driver Field Manifest</h1>
          </div>
          {(journeysData?.offlineFallback || manifestResult?.offlineFallback) && (
            <span className="inline-flex items-center gap-1 rounded-full bg-amber-400 px-2 py-0.5 text-[10px] font-bold text-slate-950">
              <WifiOff className="h-3 w-3" />
              Offline Cache
            </span>
          )}
        </div>
        <p className="mt-1 text-xs text-slate-300">
          {journeys.length} assigned journey(s) · Zero financial clutter ·
          IndexedDB offline cache active
        </p>
      </div>

      {journeys.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-4 text-xs text-slate-600">
          No journeys assigned yet. Ask your Logistics Provider to assign your
          email or phone number from the Provider Journeys tab.
        </div>
      ) : (
        <>
          <div className="flex gap-2 overflow-x-auto pb-1">
            {journeys.map((j) => {
              const active = j.journey_id === selectedJourneyId;
              return (
                <button
                  key={j.journey_id}
                  type="button"
                  onClick={() => setSelectedJourneyId(j.journey_id)}
                  className={`min-h-11 shrink-0 rounded-xl border px-3 text-left text-xs font-semibold ${
                    active
                      ? "border-slate-950 bg-slate-950 text-white"
                      : "border-slate-200 bg-white text-slate-800"
                  }`}
                >
                  <div>
                    {j.origin_name} &rarr; {j.destination_name}
                  </div>
                  <div className="text-[10px] opacity-75">
                    {j.vehicle_registration} · {j.active_booking_count} load(s)
                  </div>
                </button>
              );
            })}
          </div>

          {milestoneNotice && (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs font-semibold text-emerald-900">
              {milestoneNotice}
            </div>
          )}

          {manifest && (
            <div className="space-y-4">
              <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Truck className="h-4 w-4 text-slate-800" />
                    <span className="text-sm font-bold text-slate-900">
                      {manifest.vehicle_registration} ({manifest.vehicle_type})
                    </span>
                  </div>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700">
                    {manifest.status}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  Departs {formatIstDateTime(manifest.departure_at)} · Cached:{" "}
                  {manifestResult?.cachedAt
                    ? formatIstDateTime(manifestResult.cachedAt)
                    : "Just now"}
                </p>

                {floorRects.length > 0 && (
                  <div className="mt-3">
                    <TruckSpace3D
                      compact
                      effectiveLengthMm={manifest.usable_length_mm}
                      effectiveWidthMm={manifest.usable_width_mm}
                      effectiveHeightMm={manifest.usable_height_mm}
                      rects={floorRects}
                    />
                  </div>
                )}
              </div>

              <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  Current Checkpoint / City (for Transit Milestone Updates)
                </label>
                <input
                  type="text"
                  value={locationInput}
                  onChange={(e) => setLocationInput(e.target.value)}
                  placeholder={`e.g. ${manifest.origin_name} Highway Plaza`}
                  className="min-h-11 w-full rounded-xl border border-slate-300 px-3 text-sm"
                />
              </div>

              <div className="space-y-3">
                {manifest.bookings.length === 0 ? (
                  <div className="rounded-2xl border border-slate-200 bg-white p-4 text-xs text-slate-500">
                    No confirmed cargo bookings on this journey yet.
                  </div>
                ) : (
                  manifest.bookings.map((b) => {
                    const canTransit =
                      b.status === "LOADED" || b.status === "IN_TRANSIT";
                    return (
                      <div
                        key={b.booking_id}
                        className="space-y-2.5 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-mono text-sm font-bold text-slate-900">
                            {b.booking_code}
                          </span>
                          <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-[11px] font-bold text-blue-700">
                            {b.status}
                          </span>
                        </div>

                        <p className="text-xs font-semibold text-slate-800">
                          {b.pickup_name} &rarr; {b.drop_name}
                        </p>
                        <p className="text-xs text-slate-600">
                          {b.cargo_category} · Booked{" "}
                          <strong>{gramsToKg(b.actual_weight_grams)} kg</strong>
                        </p>

                        <div className="flex flex-wrap gap-1.5">
                          {b.packages.map((p, i) => (
                            <span
                              key={i}
                              className="rounded-lg bg-slate-100 px-2 py-1 text-[11px] text-slate-700"
                            >
                              {p.quantity}× {p.sku_label} (
                              {(p.length_mm / 10).toFixed(0)}×
                              {(p.width_mm / 10).toFixed(0)}×
                              {(p.height_mm / 10).toFixed(0)} cm)
                            </span>
                          ))}
                        </div>

                        <div className="flex flex-wrap items-center gap-2 text-[11px]">
                          <span
                            className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-semibold ${
                              b.pickup_verified
                                ? "bg-emerald-50 text-emerald-700"
                                : "bg-amber-50 text-amber-800"
                            }`}
                          >
                            <CheckCircle2 className="h-3 w-3" />
                            {b.pickup_verified ? "Pickup Loaded" : "Awaiting Scan QR"}
                          </span>
                          <span
                            className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-semibold ${
                              b.pod_verified
                                ? "bg-emerald-50 text-emerald-700"
                                : "bg-slate-100 text-slate-600"
                            }`}
                          >
                            {b.pod_verified ? "POD Verified" : "POD Pending"}
                          </span>
                        </div>

                        {canTransit && (
                          <div className="grid grid-cols-2 gap-1.5 pt-1">
                            {TRANSIT_MILESTONES.map((ms) => (
                              <button
                                key={ms.type}
                                type="button"
                                disabled={milestoneMutation.isPending}
                                onClick={() =>
                                  milestoneMutation.mutate({
                                    bookingId: b.booking_id,
                                    type: ms.type,
                                    locationName:
                                      locationInput.trim() || manifest.origin_name,
                                  })
                                }
                                className="flex min-h-11 items-center justify-center gap-1 rounded-xl bg-slate-900 px-2 text-xs font-semibold text-white hover:bg-slate-800"
                              >
                                <Navigation className="h-3.5 w-3.5 text-amber-400" />
                                <span>{ms.label}</span>
                              </button>
                            ))}
                          </div>
                        )}

                        <button
                          type="button"
                          onClick={() => setChatBookingId(b.booking_id)}
                          className="flex min-h-11 w-full items-center justify-center gap-1.5 rounded-xl border border-slate-300 text-xs font-semibold text-slate-800"
                        >
                          <MessageSquare className="h-4 w-4" />
                          <span>Open Booking Chat</span>
                        </button>
                      </div>
                    );
                  })
                )}
              </div>
            </div>
          )}
        </>
      )}

      <Drawer.Root
        open={Boolean(chatBookingId)}
        onOpenChange={(open) => {
          if (!open) setChatBookingId(null);
        }}
      >
        <Drawer.Portal>
          <Drawer.Overlay className="fixed inset-0 z-40 bg-black/40" />
          <Drawer.Content className="fixed inset-x-0 bottom-0 z-50 mx-auto max-w-md rounded-t-2xl bg-white p-5">
            <div className="mx-auto mb-3 h-1.5 w-12 rounded-full bg-slate-300" />
            <Drawer.Title className="mb-2 text-base font-bold text-slate-900">
              Trip Communication
            </Drawer.Title>
            {chatBookingId && <ChatThread bookingId={chatBookingId} />}
          </Drawer.Content>
        </Drawer.Portal>
      </Drawer.Root>
    </div>
  );
}
