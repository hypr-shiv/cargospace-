import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Box, Search, Truck } from "lucide-react";
import { apiClient } from "@/shared/api/client";
import type { components } from "@/shared/api/schema";
import { gramsToKg, mmToCm } from "@/shared/lib/units";

export type TruckPreset = components["schemas"]["TruckPresetRead"];
export type CargoPreset = components["schemas"]["CargoPresetRead"];

type ModelLookupProps =
  | {
      kind: "TRUCK";
      placeholder?: string;
      onSelectTruck: (preset: TruckPreset) => void;
    }
  | {
      kind: "CARGO";
      placeholder?: string;
      onSelectCargo: (preset: CargoPreset) => void;
    };

export function ModelLookupField(props: ModelLookupProps) {
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);

  const { data, isFetching } = useQuery({
    queryKey: ["catalog-presets", props.kind, query],
    enabled: open || query.trim().length > 0,
    queryFn: async () => {
      const { data: res } = await apiClient.GET("/api/v1/catalog/presets", {
        params: {
          query: {
            q: query.trim(),
            kind: props.kind,
            limit: 6,
          },
        },
      });
      return res ?? { trucks: [], cargo: [] };
    },
  });

  const items =
    props.kind === "TRUCK" ? (data?.trucks ?? []) : (data?.cargo ?? []);

  return (
    <div className="relative">
      <div className="flex h-11 items-center gap-2 rounded-xl border border-slate-300 bg-white px-3 focus-within:border-blue-600">
        <Search className="h-4 w-4 shrink-0 text-slate-400" />
        <input
          type="text"
          value={query}
          onFocus={() => setOpen(true)}
          onChange={(e) => {
            setQuery(e.target.value);
            setOpen(true);
          }}
          placeholder={
            props.placeholder ??
            (props.kind === "TRUCK"
              ? "Type truck model (e.g. Tata Ace, Bolero, 14ft Eicher)"
              : "Type cargo item (e.g. Euro Pallet, Onion Sack, Crate)")
          }
          className="w-full text-sm focus:outline-none"
        />
        {isFetching && (
          <span className="text-[11px] text-slate-400">...</span>
        )}
      </div>

      {open && items.length > 0 && (
        <div className="mt-1.5 max-h-60 overflow-y-auto rounded-2xl border border-slate-200 bg-white p-1.5 shadow-lg">
          {props.kind === "TRUCK"
            ? (data?.trucks ?? []).map((truck) => (
                <button
                  key={truck.id}
                  type="button"
                  onClick={() => {
                    props.onSelectTruck(truck);
                    setQuery(truck.model_name);
                    setOpen(false);
                  }}
                  className="flex min-h-12 w-full items-center gap-2.5 rounded-xl px-2.5 py-2 text-left hover:bg-blue-50"
                >
                  <Truck className="h-4 w-4 shrink-0 text-blue-600" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-xs font-semibold text-slate-900">
                      {truck.model_name}
                    </p>
                    <p className="text-[11px] text-slate-500">
                      {mmToCm(truck.internal_length_mm)} ×{" "}
                      {mmToCm(truck.internal_width_mm)} ×{" "}
                      {mmToCm(truck.internal_height_mm)} cm ·{" "}
                      {gramsToKg(truck.max_payload_grams)} kg
                    </p>
                  </div>
                </button>
              ))
            : (data?.cargo ?? []).map((cargo) => (
                <button
                  key={cargo.id}
                  type="button"
                  onClick={() => {
                    props.onSelectCargo(cargo);
                    setQuery(cargo.model_name);
                    setOpen(false);
                  }}
                  className="flex min-h-12 w-full items-center gap-2.5 rounded-xl px-2.5 py-2 text-left hover:bg-blue-50"
                >
                  <Box className="h-4 w-4 shrink-0 text-emerald-600" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-xs font-semibold text-slate-900">
                      {cargo.model_name}
                    </p>
                    <p className="text-[11px] text-slate-500">
                      {mmToCm(cargo.length_mm)} × {mmToCm(cargo.width_mm)} ×{" "}
                      {mmToCm(cargo.height_mm)} cm ·{" "}
                      {gramsToKg(cargo.weight_grams)} kg ·{" "}
                      {cargo.is_stackable ? "Stackable" : "Non-stackable"}
                    </p>
                  </div>
                </button>
              ))}
        </div>
      )}
    </div>
  );
}
