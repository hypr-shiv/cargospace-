import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Route, Sliders } from "lucide-react";
import { Link } from "react-router-dom";
import { apiClient } from "@/shared/api/client";
import { RoutePreviewMap } from "@/shared/components/RoutePreviewMap";
import type { TruckFloorRectItem } from "@/shared/components/TruckFloorMap";
import { TruckSpace3D } from "@/shared/components/TruckSpace3D";
import { extractApiError } from "@/shared/lib/errors";
import { ftToMm, kgToGrams, rupeesToPaise } from "@/shared/lib/units";

function toLocalDateTimeInput(offsetHours: number): string {
  const dt = new Date(Date.now() + offsetHours * 60 * 60 * 1000);
  dt.setSeconds(0, 0);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
}

export function PublishCapacityPage() {
  const queryClient = useQueryClient();

  const { data: assets = [] } = useQuery({
    queryKey: ["provider-assets"],
    queryFn: async () => {
      const { data } = await apiClient.GET("/api/v1/assets");
      return data ?? [];
    },
  });

  const [assetId, setAssetId] = useState("");
  const [originName, setOriginName] = useState("");
  const [destinationName, setDestinationName] = useState("");
  const [departureLocal, setDepartureLocal] = useState(() => toLocalDateTimeInput(2));
  const [arrivalLocal, setArrivalLocal] = useState(() => toLocalDateTimeInput(10));

  const [createdJourney, setCreatedJourney] = useState<{
    id: string;
    route_coords: number[][];
    origin_name: string;
    destination_name: string;
    distance_meters: number;
    duration_seconds: number;
    departure_at: string;
  } | null>(null);

  // Capacity & Offline Slider state (0 ft - 32 ft)
  const [offlineFeet, setOfflineFeet] = useState(0);
  const [offlineWeightKg, setOfflineWeightKg] = useState(0);
  const [pricePerKgInr, setPricePerKgInr] = useState(6);
  const [publishedId, setPublishedId] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const selectedAsset = useMemo(
    () => assets.find((a) => a.id === (assetId || assets[0]?.id)),
    [assets, assetId]
  );

  const maxFeet = selectedAsset
    ? Math.max(1, Math.floor((selectedAsset.internal_length_mm - selectedAsset.clearance_mm) / 304.8))
    : 32;

  const effLengthMm = selectedAsset
    ? selectedAsset.internal_length_mm - selectedAsset.clearance_mm
    : 4220;
  const effWidthMm = selectedAsset
    ? selectedAsset.internal_width_mm - selectedAsset.clearance_mm
    : 1970;
  const offlineLengthMm = Math.min(effLengthMm, ftToMm(offlineFeet));

  const previewRects: TruckFloorRectItem[] =
    offlineLengthMm > 0
      ? [
          {
            id: "offline-preview",
            label: `Offline (${offlineFeet} ft)`,
            allocation_type: "OFFLINE_OCCUPANCY",
            x_mm: 0,
            y_mm: 0,
            length_mm: offlineLengthMm,
            width_mm: effWidthMm,
            used_height_mm: selectedAsset?.internal_height_mm ?? 2000,
            rotated: false,
            is_locked: true,
          },
        ]
      : [];

  const createJourneyMutation = useMutation({
    mutationFn: async () => {
      setErrorMsg(null);
      if (!selectedAsset) throw new Error("Register an approved truck first");
      if (!originName || !destinationName || !departureLocal || !arrivalLocal) {
        throw new Error("Enter origin, destination, departure, and ETA");
      }
      const depDate = new Date(departureLocal);
      const arrDate = new Date(arrivalLocal);
      if (Number.isNaN(depDate.getTime()) || depDate <= new Date()) {
        throw new Error(
          "Departure time must be in the future so traders can search and book this capacity"
        );
      }
      if (Number.isNaN(arrDate.getTime()) || arrDate <= depDate) {
        throw new Error("Estimated arrival must be after departure time");
      }
      const { data, error } = await apiClient.POST("/api/v1/journeys", {
        body: {
          asset_id: selectedAsset.id,
          origin_name: originName,
          destination_name: destinationName,
          departure_at: new Date(departureLocal).toISOString(),
          estimated_arrival_at: new Date(arrivalLocal).toISOString(),
        },
      });
      if (error || !data) {
        throw new Error(extractApiError(error, "Failed to geocode/create Pan-India journey"));
      }
      return data;
    },
    onSuccess: (data) => {
      setCreatedJourney(data);
      queryClient.invalidateQueries({ queryKey: ["provider-journeys"] });
    },
    onError: (err) => {
      setErrorMsg(err instanceof Error ? err.message : "Journey creation failed");
    },
  });

  const publishListingMutation = useMutation({
    mutationFn: async () => {
      setErrorMsg(null);
      if (!createdJourney) throw new Error("Create journey route first");
      const { data, error } = await apiClient.POST("/api/v1/capacity-listings", {
        body: {
          journey_id: createdJourney.id,
          price_per_kg_paise: rupeesToPaise(pricePerKgInr),
          cut_off_at: createdJourney.departure_at,
          offline_occupied_length_mm: offlineLengthMm,
          offline_occupied_weight_grams: kgToGrams(offlineWeightKg),
        },
      });
      if (error || !data) {
        throw new Error(extractApiError(error, "Failed to publish capacity listing"));
      }
      return data;
    },
    onSuccess: (data) => {
      setPublishedId(data.id);
      queryClient.invalidateQueries({ queryKey: ["provider-listings"] });
    },
    onError: (err) => {
      setErrorMsg(err instanceof Error ? err.message : "Publish failed");
    },
  });

  return (
    <div className="space-y-4">
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center gap-2">
          <Route className="h-5 w-5 text-blue-600" />
          <h1 className="text-base font-bold text-slate-900">
            1. Pan-India Journey Route
          </h1>
        </div>

        <div className="mt-3 space-y-2.5">
          <select
            value={selectedAsset?.id ?? ""}
            onChange={(e) => setAssetId(e.target.value)}
            className="h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-xs"
          >
            {assets.length === 0 ? (
              <option value="">No approved trucks available</option>
            ) : (
              assets.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.registration_number} ({a.vehicle_type})
                </option>
              ))
            )}
          </select>

          {assets.length === 0 && (
            <div className="flex items-center justify-between gap-2 rounded-xl border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-900">
              <span>Approve KYC and add a truck in Fleet before publishing.</span>
              <Link
                to="/provider/fleet"
                className="shrink-0 rounded-lg bg-slate-900 px-2.5 py-1.5 text-[11px] font-semibold text-white"
              >
                Open Fleet
              </Link>
            </div>
          )}

          <input
            type="text"
            placeholder="Origin (e.g. Indore, Madhya Pradesh)"
            value={originName}
            onChange={(e) => setOriginName(e.target.value)}
            className="h-11 w-full rounded-xl border border-slate-300 px-3 text-sm"
          />
          <input
            type="text"
            placeholder="Destination (e.g. Bhiwandi, Maharashtra)"
            value={destinationName}
            onChange={(e) => setDestinationName(e.target.value)}
            className="h-11 w-full rounded-xl border border-slate-300 px-3 text-sm"
          />

          <div className="grid grid-cols-2 gap-2">
            <label className="text-[11px] text-slate-600">
              Departure (IST)
              <input
                type="datetime-local"
                value={departureLocal}
                onChange={(e) => setDepartureLocal(e.target.value)}
                className="mt-0.5 h-10 w-full rounded-lg border border-slate-300 px-2 text-xs"
              />
            </label>
            <label className="text-[11px] text-slate-600">
              Estimated Arrival
              <input
                type="datetime-local"
                value={arrivalLocal}
                onChange={(e) => setArrivalLocal(e.target.value)}
                className="mt-0.5 h-10 w-full rounded-lg border border-slate-300 px-2 text-xs"
              />
            </label>
          </div>

          <button
            type="button"
            disabled={createJourneyMutation.isPending || assets.length === 0}
            onClick={() => createJourneyMutation.mutate()}
            className="min-h-11 w-full rounded-xl bg-slate-900 text-xs font-semibold text-white disabled:opacity-50"
          >
            {createJourneyMutation.isPending
              ? "Calculating Route..."
              : "Preview Highway Route"}
          </button>
        </div>
      </div>

      {createdJourney && (
        <>
          <RoutePreviewMap
            routeCoords={createdJourney.route_coords}
            originName={createdJourney.origin_name}
            destinationName={createdJourney.destination_name}
            distanceMeters={createdJourney.distance_meters}
            durationSeconds={createdJourney.duration_seconds}
          />

          <div className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex items-center gap-2">
              <Sliders className="h-5 w-5 text-blue-600" />
              <h2 className="text-base font-bold text-slate-900">
                2. Offline Space Slider &amp; Pricing
              </h2>
            </div>

            <div>
              <div className="flex justify-between text-xs font-medium text-slate-700">
                <span>Occupied from cab (offline)</span>
                <span>
                  {offlineFeet} ft / {maxFeet} ft
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={Math.min(32, maxFeet)}
                step={1}
                value={offlineFeet}
                onChange={(e) => setOfflineFeet(Number(e.target.value))}
                className="mt-1 w-full accent-blue-600"
              />
            </div>

            <div className="grid grid-cols-2 gap-2">
              <label className="text-[11px] text-slate-600">
                Offline Weight (kg)
                <input
                  type="number"
                  min={0}
                  max={
                    selectedAsset
                      ? Math.round(selectedAsset.max_payload_grams / 1000)
                      : undefined
                  }
                  value={offlineWeightKg}
                  onChange={(e) => setOfflineWeightKg(Number(e.target.value))}
                  className="mt-0.5 h-10 w-full rounded-lg border border-slate-300 px-2 text-xs"
                />
                {selectedAsset && (
                  <span className="mt-0.5 block text-[10px] font-medium text-blue-700">
                    Free payload left:{" "}
                    {Math.max(
                      0,
                      Math.round(selectedAsset.max_payload_grams / 1000) -
                        offlineWeightKg
                    )}{" "}
                    / {Math.round(selectedAsset.max_payload_grams / 1000)} kg
                  </span>
                )}
              </label>
              <label className="text-[11px] text-slate-600">
                Rate (INR / kg)
                <input
                  type="number"
                  min={1}
                  step={0.5}
                  value={pricePerKgInr}
                  onChange={(e) => setPricePerKgInr(Number(e.target.value))}
                  className="mt-0.5 h-10 w-full rounded-lg border border-slate-300 px-2 text-xs"
                />
              </label>
            </div>

            <TruckSpace3D
              effectiveLengthMm={effLengthMm}
              effectiveWidthMm={effWidthMm}
              effectiveHeightMm={selectedAsset?.internal_height_mm ?? 2000}
              rects={previewRects}
            />

            <button
              type="button"
              disabled={publishListingMutation.isPending}
              onClick={() => publishListingMutation.mutate()}
              className="min-h-11 w-full rounded-xl bg-blue-600 text-sm font-semibold text-white"
            >
              {publishListingMutation.isPending
                ? "Publishing..."
                : "Publish Available Capacity"}
            </button>
          </div>
        </>
      )}

      {publishedId && (
        <div className="flex items-center gap-2 rounded-2xl border border-emerald-200 bg-emerald-50 p-3 text-xs font-semibold text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>Capacity published! Listing ID: {publishedId}</span>
        </div>
      )}

      {errorMsg && (
        <p className="rounded-xl bg-red-50 p-3 text-xs font-medium text-red-700">
          {errorMsg}
        </p>
      )}
    </div>
  );
}
