import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { Box, MapPin, Minus, Plus, Search, SlidersHorizontal } from "lucide-react";
import { apiClient } from "@/shared/api/client";
import type { components } from "@/shared/api/schema";
import {
  ModelLookupField,
  type CargoPreset,
} from "@/shared/components/ModelLookupField";
import { cmToMm, gramsToKg, kgToGrams, mmToCm } from "@/shared/lib/units";

type CargoCategory = components["schemas"]["CargoCategory"];

const CATEGORIES: { value: CargoCategory; label: string }[] = [
  { value: "AGRI", label: "Agricultural" },
  { value: "FMCG", label: "FMCG / Packaged" },
  { value: "GENERAL", label: "General / Pallets" },
  { value: "TEXTILES", label: "Textiles" },
  { value: "INDUSTRIAL", label: "Industrial" },
  { value: "ELECTRONICS", label: "Electronics" },
  { value: "AUTOMOTIVE", label: "Automotive" },
];

export function CargoCalculatorPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [selected, setSelected] = useState<CargoPreset | null>(null);
  const [category, setCategory] = useState<CargoCategory>("AGRI");
  const [skuLabel, setSkuLabel] = useState("Standard Cargo");
  const [lengthCm, setLengthCm] = useState(60);
  const [widthCm, setWidthCm] = useState(40);
  const [heightCm, setHeightCm] = useState(32);
  const [weightKg, setWeightKg] = useState(22);
  const [quantity, setQuantity] = useState(10);
  const [isStackable, setIsStackable] = useState(true);
  const [canRotate, setCanRotate] = useState(true);
  const [fragile, setFragile] = useState(false);
  const [showManual, setShowManual] = useState(false);

  const [pickupName, setPickupName] = useState("");
  const [dropName, setDropName] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  function handleSelectCargo(preset: CargoPreset) {
    setSelected(preset);
    setSkuLabel(preset.model_name);
    setCategory(preset.category as CargoCategory);
    setLengthCm(mmToCm(preset.length_mm));
    setWidthCm(mmToCm(preset.width_mm));
    setHeightCm(mmToCm(preset.height_mm));
    setWeightKg(gramsToKg(preset.weight_grams));
    setIsStackable(preset.is_stackable);
    setCanRotate(preset.can_rotate);
    setShowManual(false);
  }

  const totalWeightKg = Number((weightKg * quantity).toFixed(1));
  const unitVolumeM3 = (lengthCm * widthCm * heightCm) / 1_000_000;
  const totalVolumeM3 = (unitVolumeM3 * quantity).toFixed(2);
  const singleFootprintM2 = ((lengthCm * widthCm) / 10_000).toFixed(2);

  const saveMutation = useMutation({
    mutationFn: async () => {
      setErrorMsg(null);
      if (!pickupName.trim() || !dropName.trim()) {
        throw new Error("Enter both pickup and drop city/location");
      }
      const { data, error } = await apiClient.POST("/api/v1/cargo-requirements", {
        body: {
          category,
          handling_flags: fragile ? ["FRAGILE"] : [],
          pickup_name: pickupName.trim(),
          drop_name: dropName.trim(),
          preferred_date_from: dateFrom || null,
          packages: [
            {
              sku_label: skuLabel.slice(0, 120),
              length_mm: cmToMm(lengthCm),
              width_mm: cmToMm(widthCm),
              height_mm: cmToMm(heightCm),
              weight_grams: kgToGrams(weightKg),
              quantity,
              is_stackable: isStackable,
              can_rotate: canRotate,
            },
          ],
        },
      });
      if (error || !data) {
        throw new Error("Could not save cargo requirement");
      }
      return data;
    },
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ["trader-cargo-list"] });
      navigate(`/trader?cargoId=${created.id}`);
    },
    onError: (err) => {
      setErrorMsg(err instanceof Error ? err.message : "Save failed");
    },
  });

  return (
    <div className="space-y-4">
      {/* Stepper Header */}
      <div className="flex items-center justify-between rounded-2xl border border-slate-200 bg-white p-3">
        {[1, 2, 3].map((num) => (
          <button
            key={num}
            type="button"
            onClick={() => setStep(num as 1 | 2 | 3)}
            className={`min-h-10 flex-1 rounded-xl text-xs font-semibold transition-colors ${
              step === num
                ? "bg-slate-900 text-white"
                : "text-slate-500 hover:bg-slate-100"
            }`}
          >
            {num === 1 ? "1. Cargo Model" : num === 2 ? "2. Handling" : "3. Route"}
          </button>
        ))}
      </div>

      {step === 1 && (
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex items-center gap-2">
            <Box className="h-5 w-5 text-emerald-600" />
            <h1 className="text-base font-bold text-slate-900">
              Quick Cargo Lookup
            </h1>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Type your cargo or packaging item — dimensions and weight fill
            automatically.
          </p>

          <div className="mt-3">
            <ModelLookupField kind="CARGO" onSelectCargo={handleSelectCargo} />
          </div>

          {selected && (
            <div className="mt-3 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-950">
              <div className="flex items-center justify-between">
                <span className="font-bold">{selected.model_name}</span>
                <span className="rounded-full bg-white px-2 py-0.5 text-[10px] font-semibold text-emerald-700">
                  {selected.category}
                </span>
              </div>
              <p className="mt-1 text-[11px]">
                Auto-filled per unit: {lengthCm} × {widthCm} × {heightCm} cm ·{" "}
                {weightKg} kg · {isStackable ? "Stackable" : "Non-stackable"} ·{" "}
                {canRotate ? "Rotatable 90°" : "Fixed orientation"}
              </p>
            </div>
          )}

          <div className="mt-4 flex items-center justify-between rounded-xl bg-slate-50 p-3">
            <span className="text-xs font-semibold text-slate-800">
              Number of Packages / Units
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                aria-label="Decrease quantity"
                onClick={() => setQuantity((q) => Math.max(1, q - 1))}
                className="flex h-11 w-11 items-center justify-center rounded-xl border border-slate-300 bg-white text-slate-800"
              >
                <Minus className="h-4 w-4" />
              </button>
              <span className="w-10 text-center text-sm font-bold text-slate-900">
                {quantity}
              </span>
              <button
                type="button"
                aria-label="Increase quantity"
                onClick={() => setQuantity((q) => q + 1)}
                className="flex h-11 w-11 items-center justify-center rounded-xl border border-slate-300 bg-white text-slate-800"
              >
                <Plus className="h-4 w-4" />
              </button>
            </div>
          </div>

          <button
            type="button"
            onClick={() => setShowManual((v) => !v)}
            className="mt-3 flex min-h-9 items-center gap-1.5 text-[11px] font-semibold text-blue-600"
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
            <span>
              {showManual
                ? "Hide manual adjustments"
                : "Need custom size? Adjust dimensions manually"}
            </span>
          </button>

          {showManual && (
            <div className="mt-2 grid grid-cols-4 gap-2">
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
                value={weightKg}
                onChange={(e) => setWeightKg(Number(e.target.value))}
                placeholder="kg"
                className="h-11 rounded-xl border border-slate-300 px-2 text-xs"
              />
            </div>
          )}

          <button
            type="button"
            onClick={() => setStep(2)}
            className="mt-4 min-h-11 w-full rounded-xl bg-blue-600 text-sm font-semibold text-white"
          >
            Next: Category &amp; Handling
          </button>
        </div>
      )}

      {step === 2 && (
        <div className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <h2 className="text-base font-bold text-slate-900">
            Category &amp; Physical Rules
          </h2>

          <select
            value={category}
            onChange={(e) => setCategory(e.target.value as CargoCategory)}
            className="h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm"
          >
            {CATEGORIES.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>

          <div className="grid grid-cols-1 gap-2">
            {[
              {
                label: "Stackable vertically",
                checked: isStackable,
                toggle: () => setIsStackable((v) => !v),
              },
              {
                label: "Allow 90° floor rotation",
                checked: canRotate,
                toggle: () => setCanRotate((v) => !v),
              },
              {
                label: "Fragile / special handling",
                checked: fragile,
                toggle: () => setFragile((v) => !v),
              },
            ].map((item) => (
              <button
                key={item.label}
                type="button"
                onClick={item.toggle}
                className={`flex min-h-11 items-center justify-between rounded-xl border px-3 text-xs font-semibold ${
                  item.checked
                    ? "border-blue-600 bg-blue-50 text-blue-900"
                    : "border-slate-200 bg-slate-50 text-slate-600"
                }`}
              >
                <span>{item.label}</span>
                <span>{item.checked ? "Yes" : "No"}</span>
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={() => setStep(3)}
            className="min-h-11 w-full rounded-xl bg-blue-600 text-sm font-semibold text-white"
          >
            Next: Pickup &amp; Drop Route
          </button>
        </div>
      )}

      {step === 3 && (
        <div className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex items-center gap-2">
            <MapPin className="h-5 w-5 text-blue-600" />
            <h2 className="text-base font-bold text-slate-900">
              Pan-India Pickup &amp; Drop
            </h2>
          </div>

          <input
            type="text"
            placeholder="Pickup City / Mandi (e.g. Nashik, Maharashtra)"
            value={pickupName}
            onChange={(e) => setPickupName(e.target.value)}
            className="h-11 w-full rounded-xl border border-slate-300 px-3 text-sm"
          />
          <input
            type="text"
            placeholder="Drop City / Hub (e.g. Bhiwandi, Maharashtra)"
            value={dropName}
            onChange={(e) => setDropName(e.target.value)}
            className="h-11 w-full rounded-xl border border-slate-300 px-3 text-sm"
          />
          <label className="block text-[11px] text-slate-600">
            Preferred Shipping Date (optional)
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              className="mt-0.5 h-11 w-full rounded-xl border border-slate-300 px-3 text-xs"
            />
          </label>

          {errorMsg && (
            <p className="rounded-xl bg-red-50 p-2.5 text-xs text-red-700">
              {errorMsg}
            </p>
          )}

          <button
            type="button"
            disabled={saveMutation.isPending}
            onClick={() => saveMutation.mutate()}
            className="flex min-h-11 w-full items-center justify-center gap-2 rounded-xl bg-slate-900 text-sm font-semibold text-white"
          >
            <Search className="h-4 w-4" />
            <span>
              {saveMutation.isPending ? "Saving..." : "Save Cargo & Find Trucks"}
            </span>
          </button>
        </div>
      )}

      <div className="grid grid-cols-3 gap-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-3 text-center">
          <p className="text-[11px] text-slate-500">Total Weight</p>
          <p className="mt-0.5 text-sm font-bold text-slate-900">
            {totalWeightKg} kg
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-3 text-center">
          <p className="text-[11px] text-slate-500">Total Volume</p>
          <p className="mt-0.5 text-sm font-bold text-slate-900">
            {totalVolumeM3} m³
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-3 text-center">
          <p className="text-[11px] text-slate-500">Unit Floor</p>
          <p className="mt-0.5 text-sm font-bold text-slate-900">
            {singleFootprintM2} m²
          </p>
        </div>
      </div>
    </div>
  );
}
