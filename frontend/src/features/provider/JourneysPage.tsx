import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Box, Plus, Route, UserCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { Drawer } from "vaul";
import { useAuth } from "@/features/auth/AuthContext";
import { apiClient } from "@/shared/api/client";
import type { TruckFloorRectItem } from "@/shared/components/TruckFloorMap";
import { TruckSpace3D } from "@/shared/components/TruckSpace3D";
import { formatIstDateTime, gramsToKg, paiseToInr } from "@/shared/lib/units";

export function JourneysPage() {
  const { profile } = useAuth();
  const queryClient = useQueryClient();
  const [inspectListingId, setInspectListingId] = useState<string | null>(null);
  const [selectedRect, setSelectedRect] = useState<TruckFloorRectItem | null>(null);
  const [driverInputs, setDriverInputs] = useState<Record<string, string>>({});
  const [assignNotice, setAssignNotice] = useState<string | null>(null);

  const assignMutation = useMutation({
    mutationFn: async ({
      journeyId,
      identifier,
    }: {
      journeyId: string;
      identifier: string;
    }) => {
      const { data, error } = await apiClient.POST(
        "/api/v1/journeys/{journey_id}/assign-driver",
        {
          params: { path: { journey_id: journeyId } },
          body: { driver_identifier: identifier },
        }
      );
      if (error || !data) {
        throw new Error("Driver user not found. Ask driver to sign in first.");
      }
      return data;
    },
    onSuccess: (journey) => {
      setAssignNotice(
        `Driver assigned to ${journey.origin_name} -> ${journey.destination_name}`
      );
      void queryClient.invalidateQueries({ queryKey: ["provider-journeys"] });
    },
  });

  const { data: journeys = [] } = useQuery({
    queryKey: ["provider-journeys"],
    queryFn: async () => {
      const { data } = await apiClient.GET("/api/v1/journeys");
      return data ?? [];
    },
  });

  const { data: listings = [] } = useQuery({
    queryKey: ["provider-listings"],
    queryFn: async () => {
      const { data } = await apiClient.GET("/api/v1/capacity-listings/mine");
      return data ?? [];
    },
  });

  const { data: layout } = useQuery({
    queryKey: ["capacity-layout", inspectListingId],
    enabled: Boolean(inspectListingId),
    queryFn: async () => {
      if (!inspectListingId) return null;
      const { data } = await apiClient.GET(
        "/api/v1/capacity-listings/{listing_id}/layout",
        { params: { path: { listing_id: inspectListingId } } }
      );
      return data ?? null;
    },
  });

  return (
    <div className="space-y-4">
      <h1 className="text-lg font-bold text-slate-900">
        My Pan-India Journeys ({journeys.length})
      </h1>

      {assignNotice && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs font-semibold text-emerald-900">
          {assignNotice}
        </div>
      )}
      {assignMutation.error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-semibold text-red-700">
          {assignMutation.error.message}
        </div>
      )}

      {journeys.length === 0 ? (
        <div className="space-y-2 rounded-2xl border border-slate-200 bg-white p-4 text-xs text-slate-500">
          <p>
            No journeys published yet. Use the Publish tab to create a highway
            route and publish unused space.
          </p>
          <Link
            to="/provider/publish"
            className="inline-flex min-h-10 items-center gap-1 rounded-xl bg-blue-600 px-3 font-semibold text-white"
          >
            <Plus className="h-4 w-4" />
            <span>Publish Journey &amp; Space</span>
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {journeys.map((j) => {
            const listing = listings.find((l) => l.journey_id === j.id);
            return (
              <div
                key={j.id}
                className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Route className="h-4 w-4 shrink-0 text-blue-600" />
                    <h2 className="text-sm font-bold text-slate-900">
                      {j.origin_name} &rarr; {j.destination_name}
                    </h2>
                  </div>
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700">
                    {j.status}
                  </span>
                </div>

                <p className="mt-1 text-xs text-slate-500">
                  Departs: {formatIstDateTime(j.departure_at)} ·{" "}
                  {(j.distance_meters / 1000).toFixed(0)} km
                </p>

                {listing && (
                  <div className="mt-3 flex items-center justify-between rounded-xl bg-slate-50 p-2.5 text-xs">
                    <div>
                      <p className="font-semibold text-slate-800">
                        {gramsToKg(listing.remaining_weight_grams)} kg free
                      </p>
                      <p className="text-[11px] text-slate-500">
                        {paiseToInr(listing.price_per_kg_paise)} / kg
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setInspectListingId(listing.id)}
                      className="flex min-h-10 items-center gap-1 rounded-lg bg-slate-900 px-3 text-xs font-semibold text-white"
                    >
                      <Box className="h-3.5 w-3.5" />
                      <span>3D Floor</span>
                    </button>
                  </div>
                )}

                <div className="mt-2.5 flex items-center gap-1.5">
                  <input
                    type="text"
                    value={driverInputs[j.id] ?? ""}
                    onChange={(e) =>
                      setDriverInputs((prev) => ({ ...prev, [j.id]: e.target.value }))
                    }
                    placeholder={
                      j.driver_user_id
                        ? "Driver assigned (enter email/phone to reassign)"
                        : "Driver email or +91 phone"
                    }
                    className="min-h-10 flex-1 rounded-xl border border-slate-300 px-2.5 text-xs"
                  />
                  <button
                    type="button"
                    disabled={assignMutation.isPending}
                    onClick={() => {
                      const fallbackSelf = profile?.email ?? profile?.phone ?? "";
                      const ident = (driverInputs[j.id] ?? "").trim() || fallbackSelf;
                      if (ident) {
                        assignMutation.mutate({ journeyId: j.id, identifier: ident });
                      }
                    }}
                    className="flex min-h-10 items-center gap-1 rounded-xl border border-slate-300 bg-white px-2.5 text-xs font-semibold text-slate-800 hover:bg-slate-50"
                  >
                    <UserCheck className="h-3.5 w-3.5 text-blue-600" />
                    <span>
                      {(driverInputs[j.id] ?? "").trim()
                        ? "Assign"
                        : j.driver_user_id
                          ? "Reassign Me"
                          : "Assign Me"}
                    </span>
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      <Drawer.Root
        open={Boolean(inspectListingId)}
        onOpenChange={(open) => {
          if (!open) {
            setInspectListingId(null);
            setSelectedRect(null);
          }
        }}
      >
        <Drawer.Portal>
          <Drawer.Overlay className="fixed inset-0 z-40 bg-black/40" />
          <Drawer.Content className="fixed inset-x-0 bottom-0 z-50 mx-auto max-h-[85dvh] max-w-md overflow-y-auto rounded-t-2xl bg-white p-5">
            <div className="mx-auto mb-3 h-1.5 w-12 rounded-full bg-slate-300" />
            <Drawer.Title className="mb-3 text-base font-bold text-slate-900">
              3D Truck Floor Loading Plan
            </Drawer.Title>
            {layout && (
              <TruckSpace3D
                effectiveLengthMm={layout.effective_length_mm}
                effectiveWidthMm={layout.effective_width_mm}
                effectiveHeightMm={layout.usable_height_mm}
                rects={layout.rects}
                selectedRectId={selectedRect?.id}
                onSelectRect={(r) => setSelectedRect(r)}
              />
            )}
            {selectedRect && (
              <div className="mt-3 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                <p className="font-bold text-slate-900">{selectedRect.label}</p>
                <p className="text-slate-600">
                  Type: {selectedRect.allocation_type} · Size:{" "}
                  {(selectedRect.length_mm / 10).toFixed(0)} ×{" "}
                  {(selectedRect.width_mm / 10).toFixed(0)} cm
                </p>
              </div>
            )}
          </Drawer.Content>
        </Drawer.Portal>
      </Drawer.Root>
    </div>
  );
}
