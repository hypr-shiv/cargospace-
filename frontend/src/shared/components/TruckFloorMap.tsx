import { useId } from "react";

export interface TruckFloorRectItem {
  id: string;
  label: string;
  allocation_type: "OFFLINE_OCCUPANCY" | "HOLD" | "CONFIRMED" | "CANDIDATE";
  x_mm: number;
  y_mm: number;
  length_mm: number;
  width_mm: number;
  used_height_mm: number;
  rotated: boolean;
  is_locked: boolean;
}

export interface PortraitSvgCoords {
  x: number;
  y: number;
  width: number;
  height: number;
}

export function toPortraitSvgRect(rect: Pick<TruckFloorRectItem, "x_mm" | "y_mm" | "length_mm" | "width_mm">): PortraitSvgCoords {
  return {
    x: rect.y_mm,
    y: rect.x_mm,
    width: rect.width_mm,
    height: rect.length_mm,
  };
}

interface TruckFloorMapProps {
  effectiveLengthMm: number;
  effectiveWidthMm: number;
  rects: TruckFloorRectItem[];
  onSelectRect?: (rect: TruckFloorRectItem) => void;
}

function rectColors(type: TruckFloorRectItem["allocation_type"]) {
  switch (type) {
    case "OFFLINE_OCCUPANCY":
      return { fill: "rgba(100, 116, 139, 0.35)", stroke: "#475569", dash: undefined };
    case "HOLD":
      return { fill: "rgba(245, 158, 11, 0.28)", stroke: "#d97706", dash: "60 40" };
    case "CANDIDATE":
      return { fill: "rgba(16, 185, 129, 0.35)", stroke: "#059669", dash: undefined };
    default:
      return { fill: "rgba(37, 99, 235, 0.28)", stroke: "#1d4ed8", dash: undefined };
  }
}

export function TruckFloorMap({
  effectiveLengthMm,
  effectiveWidthMm,
  rects,
  onSelectRect,
}: TruckFloorMapProps) {
  const patternId = useId();
  const safeW = Math.max(100, effectiveWidthMm);
  const safeL = Math.max(100, effectiveLengthMm);

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-3">
      <div className="mb-2 flex items-center justify-between text-[11px] font-semibold uppercase tracking-wide text-slate-500">
        <span>Cab End (Front)</span>
        <span>
          {(safeL / 10).toFixed(0)} × {(safeW / 10).toFixed(0)} cm
        </span>
      </div>

      <div className="mx-auto max-w-[240px]">
        <svg
          viewBox={`0 0 ${safeW} ${safeL}`}
          className="w-full rounded-xl border-2 border-slate-700 bg-slate-50"
          role="img"
          aria-label="Portrait 2D truck floor loading map"
        >
          <defs>
            <pattern
              id={patternId}
              width="120"
              height="120"
              patternTransform="rotate(45 0 0)"
              patternUnits="userSpaceOnUse"
            >
              <line x1="0" y1="0" x2="0" y2="120" stroke="#64748b" strokeWidth="24" strokeOpacity="0.3" />
            </pattern>
          </defs>

          {rects.map((rect) => {
            const coords = toPortraitSvgRect(rect);
            const colors = rectColors(rect.allocation_type);
            return (
              <g
                key={rect.id}
                onClick={() => onSelectRect?.(rect)}
                className={onSelectRect ? "cursor-pointer" : undefined}
              >
                <rect
                  x={coords.x}
                  y={coords.y}
                  width={coords.width}
                  height={coords.height}
                  fill={
                    rect.allocation_type === "OFFLINE_OCCUPANCY"
                      ? `url(#${patternId})`
                      : colors.fill
                  }
                  stroke={colors.stroke}
                  strokeWidth={Math.max(16, Math.round(safeW * 0.012))}
                  strokeDasharray={colors.dash}
                  rx={24}
                />
                {coords.height >= 220 && (
                  <text
                    x={coords.x + coords.width / 2}
                    y={coords.y + coords.height / 2}
                    textAnchor="middle"
                    dominantBaseline="central"
                    fill="#0f172a"
                    fontSize={Math.max(90, Math.round(safeW * 0.065))}
                    fontWeight="700"
                  >
                    {rect.label}
                  </text>
                )}
              </g>
            );
          })}
        </svg>
      </div>

      <div className="mt-2 flex items-center justify-between text-[11px] font-semibold uppercase tracking-wide text-slate-500">
        <span>Tailgate (Rear Door)</span>
        <span className="text-slate-400">Top-down</span>
      </div>
    </div>
  );
}
