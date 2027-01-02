import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileText, Plus, ShieldCheck, SlidersHorizontal, Truck } from "lucide-react";
import { Drawer } from "vaul";
import { apiClient } from "@/shared/api/client";
import type { components } from "@/shared/api/schema";
import {
  ModelLookupField,
  type TruckPreset,
} from "@/shared/components/ModelLookupField";
import { PhotoCapture } from "@/shared/components/PhotoCapture";
import { cmToMm, gramsToKg, kgToGrams, mmToCm } from "@/shared/lib/units";
import { extractApiError } from "@/shared/lib/errors";

type BusinessType = components["schemas"]["BusinessType"];
type VehicleType = components["schemas"]["VehicleType"];
type PermitType = components["schemas"]["PermitType"];

const PAN_REGEX = /^[A-Z]{5}[0-9]{4}[A-Z]$/;
const GSTIN_REGEX = /^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$/;

export function FleetPage() {
  const queryClient = useQueryClient();

  const { data: profile, isLoading: loadingProfile } = useQuery({
    queryKey: ["provider-me"],
    queryFn: async () => {
      const { data, response } = await apiClient.GET("/api/v1/providers/me");
      if (response.status === 404) return null;
      return data ?? null;
    },
  });

  const { data: assets = [] } = useQuery({
    queryKey: ["provider-assets"],
    enabled: profile?.verification_status === "APPROVED",
    queryFn: async () => {
      const { data } = await apiClient.GET("/api/v1/assets");
      return data ?? [];
    },
  });

  // KYC form state
  const [businessName, setBusinessName] = useState("");
  const [businessType, setBusinessType] = useState<BusinessType>("PROPRIETORSHIP");
  const [panNumber, setPanNumber] = useState("");
  const [gstin, setGstin] = useState("");
  const [city, setCity] = useState("");
  const [stateName, setStateName] = useState("");
  const [kycSuccess, setKycSuccess] = useState<string | null>(null);

  // Add Truck drawer state
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [selectedModelName, setSelectedModelName] = useState<string | null>(null);
  const [showManualDims, setShowManualDims] = useState(false);
  const [regNumber, setRegNumber] = useState("");
  const [vehicleType, setVehicleType] = useState<VehicleType>("EICHER_14FT");
  const [lengthCm, setLengthCm] = useState(426.7);
  const [widthCm, setWidthCm] = useState(200);
  const [heightCm, setHeightCm] = useState(200);
  const [doorWidthCm, setDoorWidthCm] = useState(195);
  const [doorHeightCm, setDoorHeightCm] = useState(195);
  const [clearanceMm, setClearanceMm] = useState(30);
  const [payloadKg, setPayloadKg] = useState(4500);
  const [permitType, setPermitType] = useState<PermitType>("NATIONAL");
  const [rcExpiry, setRcExpiry] = useState("2028-12-31");
  const [permitExpiry, setPermitExpiry] = useState("2028-06-30");
  const [fitnessExpiry, setFitnessExpiry] = useState("2027-12-31");
  const [insuranceExpiry, setInsuranceExpiry] = useState("2027-10-31");

  const applyMutation = useMutation({
    mutationFn: async (submitForReview: boolean) => {
      setKycSuccess(null);
      const cleanName = (businessName || profile?.business_name || "").trim();
      const cleanPan = (panNumber || profile?.pan_number || "").replace(/\s+/g, "").toUpperCase();
      const rawGstin = gstin || profile?.gstin || "";
      const cleanGstin = rawGstin.replace(/\s+/g, "").toUpperCase();
      const cleanCity = (city || profile?.city || "").trim();
      const cleanState = (stateName || profile?.state || "").trim();

      if (cleanName.length < 2) {
        throw new Error("Enter Business / Transport Name (at least 2 characters).");
      }
      if (!PAN_REGEX.test(cleanPan)) {
        throw new Error(
          "PAN must be 10 characters: 5 letters, 4 digits, 1 letter (e.g. ABCDE1234F)."
        );
      }
      if (cleanGstin && !GSTIN_REGEX.test(cleanGstin)) {
        throw new Error(
          "GSTIN must be 15 valid characters (e.g. 27ABCDE1234F1Z5), or leave blank."
        );
      }
      if (cleanCity.length < 2 || cleanState.length < 2) {
        throw new Error("Enter both City and State (e.g. Indore, Maharashtra).");
      }

      const { data, error } = await apiClient.POST("/api/v1/providers/apply", {
        body: {
          business_name: cleanName,
          business_type: businessType,
          pan_number: cleanPan,
          gstin: cleanGstin || null,
          city: cleanCity,
          state: cleanState,
          submit_for_review: submitForReview,
        },
      });
      if (error || !data) {
        throw new Error(extractApiError(error, "Failed to submit KYC application"));
      }
      return data;
    },
    onSuccess: (updated) => {
      setKycSuccess(
        updated.verification_status === "PENDING_REVIEW"
          ? "KYC submitted! Upload PAN/Bank docs below or approve from Admin."
          : "KYC draft saved."
      );
      void queryClient.invalidateQueries({ queryKey: ["provider-me"] });
    },
  });

  const createAssetMutation = useMutation({
    mutationFn: async () => {
      const cleanReg = regNumber.replace(/\s+/g, "").toUpperCase();
      if (cleanReg.length < 6) {
        throw new Error("Enter valid vehicle registration (e.g. MH12AB1234).");
      }
      const { data, error } = await apiClient.POST("/api/v1/assets", {
        body: {
          registration_number: cleanReg,
          vehicle_type: vehicleType,
          internal_length_mm: cmToMm(lengthCm),
          internal_width_mm: cmToMm(widthCm),
          internal_height_mm: cmToMm(heightCm),
          door_width_mm: cmToMm(doorWidthCm),
          door_height_mm: cmToMm(doorHeightCm),
          clearance_mm: clearanceMm,
          max_payload_grams: kgToGrams(payloadKg),
          rc_expiry_date: rcExpiry,
          permit_type: permitType,
          permit_expiry_date: permitExpiry,
          fitness_expiry_date: fitnessExpiry,
          insurance_expiry_date: insuranceExpiry,
        },
      });
      if (error || !data) {
        throw new Error(extractApiError(error, "Failed to register truck"));
      }
      return data;
    },
    onSuccess: () => {
      setDrawerOpen(false);
      setRegNumber("");
      void queryClient.invalidateQueries({ queryKey: ["provider-assets"] });
    },
  });

  function handleSelectTruckPreset(preset: TruckPreset) {
    setSelectedModelName(preset.model_name);
    setVehicleType(preset.vehicle_type);
    setLengthCm(mmToCm(preset.internal_length_mm));
    setWidthCm(mmToCm(preset.internal_width_mm));
    setHeightCm(mmToCm(preset.internal_height_mm));
    setDoorWidthCm(mmToCm(preset.door_width_mm));
    setDoorHeightCm(mmToCm(preset.door_height_mm));
    setClearanceMm(preset.clearance_mm);
    setPayloadKg(gramsToKg(preset.max_payload_grams));
    setShowManualDims(false);
  }

  if (loadingProfile) {
    return <p className="text-sm text-slate-500">Loading provider profile...</p>;
  }

  const isApproved = profile?.verification_status === "APPROVED";

  return (
    <div className="space-y-4">
      {/* Status Banner */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-blue-600" />
            <h2 className="text-base font-bold text-slate-900">Provider Verification</h2>
          </div>
          <span
            className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
              isApproved
                ? "bg-emerald-50 text-emerald-700"
                : profile?.verification_status === "REJECTED"
                  ? "bg-red-50 text-red-700"
                  : "bg-amber-50 text-amber-700"
            }`}
          >
            {profile?.verification_status ?? "NOT_SUBMITTED"}
          </span>
        </div>

        {profile?.rejection_reason && (
          <p className="mt-2 rounded-xl bg-red-50 p-2.5 text-xs text-red-700">
            Rejected: {profile.rejection_reason}
          </p>
        )}

        {profile?.verification_status === "PENDING_REVIEW" && (
          <p className="mt-2 rounded-xl border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-900">
            Documents received ({profile.documents.length} uploaded). Waiting for{" "}
            <strong>Admin approval</strong> before adding trucks and publishing
            capacity.
          </p>
        )}

        {!isApproved && (
          <div className="mt-3 space-y-2.5">
            <input
              type="text"
              placeholder={profile?.business_name || "Business / Transport Name"}
              value={businessName}
              onChange={(e) => setBusinessName(e.target.value)}
              className="h-11 w-full rounded-xl border border-slate-300 px-3 text-sm"
            />
            <div className="grid grid-cols-2 gap-2">
              <select
                value={businessType}
                onChange={(e) => setBusinessType(e.target.value as BusinessType)}
                className="h-11 rounded-xl border border-slate-300 bg-white px-2 text-xs"
              >
                <option value="PROPRIETORSHIP">Proprietorship</option>
                <option value="PARTNERSHIP">Partnership</option>
                <option value="PVT_LTD">Pvt Ltd</option>
                <option value="LLP">LLP</option>
                <option value="INDIVIDUAL">Individual Owner</option>
              </select>
              <input
                type="text"
                maxLength={10}
                placeholder={profile?.pan_number || "PAN (e.g. ABCDE1234F)"}
                value={panNumber}
                onChange={(e) =>
                  setPanNumber(e.target.value.replace(/\s+/g, "").toUpperCase())
                }
                className="h-11 rounded-xl border border-slate-300 px-3 text-xs uppercase"
              />
            </div>
            <input
              type="text"
              maxLength={15}
              placeholder={profile?.gstin || "GSTIN (optional, e.g. 27ABCDE1234F1Z5)"}
              value={gstin}
              onChange={(e) =>
                setGstin(e.target.value.replace(/\s+/g, "").toUpperCase())
              }
              className="h-11 w-full rounded-xl border border-slate-300 px-3 text-xs uppercase"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                type="text"
                placeholder={profile?.city || "City (e.g. Indore)"}
                value={city}
                onChange={(e) => setCity(e.target.value)}
                className="h-11 rounded-xl border border-slate-300 px-3 text-xs"
              />
              <input
                type="text"
                placeholder={profile?.state || "State (e.g. MP)"}
                value={stateName}
                onChange={(e) => setStateName(e.target.value)}
                className="h-11 rounded-xl border border-slate-300 px-3 text-xs"
              />
            </div>

            {applyMutation.error && (
              <p className="rounded-xl bg-red-50 p-2.5 text-xs font-medium text-red-700">
                {applyMutation.error.message}
              </p>
            )}

            {kycSuccess && (
              <p className="rounded-xl bg-emerald-50 p-2.5 text-xs font-medium text-emerald-900">
                {kycSuccess}
              </p>
            )}

            <div className="grid grid-cols-2 gap-2 pt-1">
              <button
                type="button"
                onClick={() => applyMutation.mutate(false)}
                disabled={applyMutation.isPending}
                className="min-h-11 rounded-xl border border-slate-300 text-xs font-semibold text-slate-700"
              >
                Save Draft
              </button>
              <button
                type="button"
                onClick={() => applyMutation.mutate(true)}
                disabled={applyMutation.isPending}
                className="min-h-11 rounded-xl bg-blue-600 text-xs font-semibold text-white"
              >
                Submit for Review
              </button>
            </div>
          </div>
        )}

        {profile && !isApproved && (
          <div className="mt-4 space-y-2 border-t border-slate-100 pt-3">
            <p className="text-xs font-semibold text-slate-700">
              Upload Compliance Documents
            </p>
            <PhotoCapture
              docType="PAN"
              label="Business / Owner PAN Card"
              onUploaded={() =>
                queryClient.invalidateQueries({ queryKey: ["provider-me"] })
              }
            />
            <PhotoCapture
              docType="BANK_PROOF"
              label="Cancelled Cheque / Bank Proof"
              onUploaded={() =>
                queryClient.invalidateQueries({ queryKey: ["provider-me"] })
              }
            />
          </div>
        )}

        {profile && profile.documents.length > 0 && (
          <div className="mt-3 space-y-1.5 border-t border-slate-100 pt-3">
            <p className="text-[11px] font-semibold uppercase text-slate-500">
              Submitted Documents ({profile.documents.length})
            </p>
            {profile.documents.map((doc) => (
              <div
                key={doc.id}
                className="flex items-center justify-between rounded-lg bg-slate-50 px-2.5 py-2 text-xs"
              >
                <span className="flex items-center gap-1.5 font-medium text-slate-800">
                  <FileText className="h-3.5 w-3.5 text-slate-500" />
                  {doc.doc_type} ({doc.status})
                </span>
                {doc.download_url && (
                  <a
                    href={doc.download_url}
                    target="_blank"
                    rel="noreferrer"
                    className="font-semibold text-blue-600"
                  >
                    View
                  </a>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Fleet Section */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Truck className="h-5 w-5 text-slate-800" />
            <h2 className="text-base font-bold text-slate-900">My Fleet</h2>
          </div>
          {isApproved && (
            <button
              type="button"
              onClick={() => setDrawerOpen(true)}
              className="flex min-h-11 items-center gap-1 rounded-xl bg-slate-900 px-3 text-xs font-semibold text-white"
            >
              <Plus className="h-4 w-4" />
              <span>Add Truck</span>
            </button>
          )}
        </div>

        {!isApproved ? (
          <p className="mt-2 text-xs text-slate-500">
            Fleet registration unlocks once Tier 1 verification is approved.
          </p>
        ) : assets.length === 0 ? (
          <p className="mt-2 text-xs text-slate-500">
            No vehicles registered yet. Add your first truck with internal box
            dimensions.
          </p>
        ) : (
          <div className="mt-3 space-y-2.5">
            {assets.map((asset) => (
              <div
                key={asset.id}
                className="rounded-xl border border-slate-200 bg-slate-50 p-3"
              >
                <div className="flex items-center justify-between">
                  <span className="text-sm font-bold text-slate-900">
                    {asset.registration_number}
                  </span>
                  <span className="rounded-md bg-white px-2 py-0.5 text-[11px] font-semibold text-slate-700">
                    {asset.vehicle_type}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-600">
                  Box: {mmToCm(asset.internal_length_mm)} ×{" "}
                  {mmToCm(asset.internal_width_mm)} ×{" "}
                  {mmToCm(asset.internal_height_mm)} cm · Payload:{" "}
                  {gramsToKg(asset.max_payload_grams)} kg
                </p>
                <p className="mt-0.5 text-[11px] text-slate-500">
                  {asset.permit_type} Permit · RC exp {asset.rc_expiry_date}
                </p>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Add Truck Bottom Sheet */}
      <Drawer.Root open={drawerOpen} onOpenChange={setDrawerOpen}>
        <Drawer.Portal>
          <Drawer.Overlay className="fixed inset-0 z-40 bg-black/40" />
          <Drawer.Content className="fixed inset-x-0 bottom-0 z-50 mx-auto max-h-[85dvh] max-w-md overflow-y-auto rounded-t-2xl bg-white p-5">
            <div className="mx-auto mb-3 h-1.5 w-12 rounded-full bg-slate-300" />
            <Drawer.Title className="text-base font-bold text-slate-900">
              Register Truck & Dimensions
            </Drawer.Title>

            <div className="mt-3 space-y-2.5">
              <div>
                <p className="mb-1 text-[11px] font-semibold text-slate-600">
                  Search Truck Model (auto-fills dimensions)
                </p>
                <ModelLookupField
                  kind="TRUCK"
                  onSelectTruck={handleSelectTruckPreset}
                />
              </div>

              {selectedModelName && (
                <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-2.5 text-xs text-emerald-900">
                  <p className="font-semibold">{selectedModelName}</p>
                  <p className="text-[11px]">
                    Auto-filled: {lengthCm} × {widthCm} × {heightCm} cm ·{" "}
                    {payloadKg} kg payload
                  </p>
                </div>
              )}

              <div className="grid grid-cols-2 gap-2">
                <input
                  type="text"
                  placeholder="Reg. No (MH15AB1234)"
                  value={regNumber}
                  onChange={(e) => setRegNumber(e.target.value.toUpperCase())}
                  className="h-11 rounded-xl border border-slate-300 px-3 text-xs uppercase"
                />
                <select
                  value={permitType}
                  onChange={(e) => setPermitType(e.target.value as PermitType)}
                  className="h-11 rounded-xl border border-slate-300 bg-white px-2 text-xs"
                >
                  <option value="NATIONAL">National Permit</option>
                  <option value="STATE">State Permit</option>
                </select>
              </div>

              <button
                type="button"
                onClick={() => setShowManualDims((v) => !v)}
                className="flex min-h-9 items-center gap-1.5 text-[11px] font-semibold text-blue-600"
              >
                <SlidersHorizontal className="h-3.5 w-3.5" />
                <span>
                  {showManualDims
                    ? "Hide manual dimension adjustments"
                    : "Custom truck body? Adjust dimensions manually"}
                </span>
              </button>

              {showManualDims && (
                <div className="grid grid-cols-4 gap-2">
                  <input
                    type="number"
                    value={lengthCm}
                    onChange={(e) => setLengthCm(Number(e.target.value))}
                    placeholder="L cm"
                    className="h-11 rounded-xl border border-slate-300 px-2 text-xs"
                  />
                  <input
                    type="number"
                    value={widthCm}
                    onChange={(e) => setWidthCm(Number(e.target.value))}
                    placeholder="W cm"
                    className="h-11 rounded-xl border border-slate-300 px-2 text-xs"
                  />
                  <input
                    type="number"
                    value={heightCm}
                    onChange={(e) => setHeightCm(Number(e.target.value))}
                    placeholder="H cm"
                    className="h-11 rounded-xl border border-slate-300 px-2 text-xs"
                  />
                  <input
                    type="number"
                    value={payloadKg}
                    onChange={(e) => setPayloadKg(Number(e.target.value))}
                    placeholder="kg"
                    className="h-11 rounded-xl border border-slate-300 px-2 text-xs"
                  />
                </div>
              )}

              <div className="grid grid-cols-2 gap-2">
                <label className="text-[11px] text-slate-600">
                  RC Expiry
                  <input
                    type="date"
                    value={rcExpiry}
                    onChange={(e) => setRcExpiry(e.target.value)}
                    className="mt-0.5 h-10 w-full rounded-lg border border-slate-300 px-2 text-xs"
                  />
                </label>
                <label className="text-[11px] text-slate-600">
                  Insurance Expiry
                  <input
                    type="date"
                    value={insuranceExpiry}
                    onChange={(e) => setInsuranceExpiry(e.target.value)}
                    className="mt-0.5 h-10 w-full rounded-lg border border-slate-300 px-2 text-xs"
                  />
                </label>
                <label className="text-[11px] text-slate-600">
                  Permit Expiry
                  <input
                    type="date"
                    value={permitExpiry}
                    onChange={(e) => setPermitExpiry(e.target.value)}
                    className="mt-0.5 h-10 w-full rounded-lg border border-slate-300 px-2 text-xs"
                  />
                </label>
                <label className="text-[11px] text-slate-600">
                  Fitness Expiry
                  <input
                    type="date"
                    value={fitnessExpiry}
                    onChange={(e) => setFitnessExpiry(e.target.value)}
                    className="mt-0.5 h-10 w-full rounded-lg border border-slate-300 px-2 text-xs"
                  />
                </label>
              </div>

              {createAssetMutation.error && (
                <p className="rounded-xl bg-red-50 p-2.5 text-xs font-medium text-red-700">
                  {createAssetMutation.error.message}
                </p>
              )}

              <button
                type="button"
                onClick={() => createAssetMutation.mutate()}
                disabled={createAssetMutation.isPending}
                className="mt-2 min-h-11 w-full rounded-xl bg-blue-600 text-sm font-semibold text-white"
              >
                {createAssetMutation.isPending ? "Saving..." : "Save Vehicle"}
              </button>
            </div>
          </Drawer.Content>
        </Drawer.Portal>
      </Drawer.Root>
    </div>
  );
}
