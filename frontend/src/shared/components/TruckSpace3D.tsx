import { useMemo, useRef, useState } from "react";
import { Box, RotateCcw, ZoomIn, ZoomOut } from "lucide-react";
import type { TruckFloorRectItem } from "./TruckFloorMap";

export interface TruckSpace3DProps {
  effectiveLengthMm: number;
  effectiveWidthMm: number;
  effectiveHeightMm?: number;
  rects: TruckFloorRectItem[];
  selectedRectId?: string | null;
  onSelectRect?: (rect: TruckFloorRectItem) => void;
  compact?: boolean;
}

interface Vec3 {
  x: number;
  y: number;
  z: number;
}

interface ProjectedPoint {
  x: number;
  y: number;
  depth: number;
}

type CameraPreset = "ISO" | "REAR" | "SIDE" | "TOP";

const PRESETS: Record<CameraPreset, { label: string; yaw: number; pitch: number }> = {
  ISO: { label: "3D Iso", yaw: -42, pitch: 26 },
  REAR: { label: "Rear Door", yaw: 90, pitch: 18 },
  SIDE: { label: "Side View", yaw: 0, pitch: 14 },
  TOP: { label: "Top 3D", yaw: -90, pitch: 76 },
};

function degToRad(deg: number): number {
  return (deg * Math.PI) / 180;
}

function getCameraDirection(yawDeg: number, pitchDeg: number): Vec3 {
  const yaw = degToRad(yawDeg);
  const pitch = degToRad(pitchDeg);
  return {
    x: Math.sin(yaw) * Math.cos(pitch),
    y: Math.cos(yaw) * Math.cos(pitch),
    z: Math.sin(pitch),
  };
}

function projectPoint(
  pt: Vec3,
  center: Vec3,
  maxDim: number,
  yawDeg: number,
  pitchDeg: number,
  scale: number,
  originX: number,
  originY: number
): ProjectedPoint {
  const px = (pt.x - center.x) / maxDim;
  const py = (pt.y - center.y) / maxDim;
  const pz = (pt.z - center.z) / maxDim;

  const yaw = degToRad(yawDeg);
  const pitch = degToRad(pitchDeg);
  const cosY = Math.cos(yaw);
  const sinY = Math.sin(yaw);
  const cosP = Math.cos(pitch);
  const sinP = Math.sin(pitch);

  const rx = px * cosY - py * sinY;
  const ry = px * sinY + py * cosY;

  const depth = ry * cosP + pz * sinP;
  const up = pz * cosP - ry * sinP;

  const camDist = 3.8;
  const perspective = camDist / (camDist - depth);

  return {
    x: originX + rx * scale * perspective,
    y: originY - up * scale * perspective,
    depth,
  };
}

interface BoxBounds {
  item: TruckFloorRectItem;
  x0: number;
  x1: number;
  y0: number;
  y1: number;
  z0: number;
  z1: number;
}

/** Topological Painter's sort for non-overlapping axis-aligned cargo boxes. */
export function sortCargoBoxesBackToFront(
  boxes: BoxBounds[],
  camDir: Vec3
): BoxBounds[] {
  const n = boxes.length;
  if (n <= 1) return boxes;

  const behind = (a: BoxBounds, b: BoxBounds): boolean => {
    const eps = 1; // 1 mm tolerance
    if (camDir.x > 0.05 && a.x1 <= b.x0 + eps) return true;
    if (camDir.x < -0.05 && b.x1 <= a.x0 + eps) return true;
    if (camDir.y > 0.05 && a.y1 <= b.y0 + eps) return true;
    if (camDir.y < -0.05 && b.y1 <= a.y0 + eps) return true;
    if (camDir.z > 0.05 && a.z1 <= b.z0 + eps) return true;
    if (camDir.z < -0.05 && b.z1 <= a.z0 + eps) return true;
    return false;
  };

  const adj: number[][] = Array.from({ length: n }, () => []);
  const indeg = new Array<number>(n).fill(0);

  for (let i = 0; i < n; i++) {
    for (let j = i + 1; j < n; j++) {
      const a = boxes[i];
      const b = boxes[j];
      const ab = behind(a, b);
      const ba = behind(b, a);
      if (ab && !ba) {
        adj[i].push(j);
        indeg[j] += 1;
      } else if (ba && !ab) {
        adj[j].push(i);
        indeg[i] += 1;
      }
    }
  }

  const depthScore = (b: BoxBounds) =>
    ((b.x0 + b.x1) / 2) * camDir.x +
    ((b.y0 + b.y1) / 2) * camDir.y +
    ((b.z0 + b.z1) / 2) * camDir.z;

  const ready: number[] = [];
  for (let i = 0; i < n; i++) {
    if (indeg[i] === 0) ready.push(i);
  }

  const ordered: BoxBounds[] = [];
  while (ready.length > 0) {
    ready.sort((i, j) => depthScore(boxes[i]) - depthScore(boxes[j]));
    const curr = ready.shift()!;
    ordered.push(boxes[curr]);
    for (const nxt of adj[curr]) {
      indeg[nxt] -= 1;
      if (indeg[nxt] === 0) ready.push(nxt);
    }
  }

  if (ordered.length < n) {
    const remaining = boxes
      .filter((b) => !ordered.includes(b))
      .sort((a, b) => depthScore(a) - depthScore(b));
    ordered.push(...remaining);
  }

  return ordered;
}

function boxPalette(type: TruckFloorRectItem["allocation_type"]) {
  switch (type) {
    case "CANDIDATE":
      return {
        top: "#34d399",
        front: "#10b981",
        side: "#059669",
        stroke: "#065f46",
        badge: "Your Cargo",
      };
    case "OFFLINE_OCCUPANCY":
      return {
        top: "#cbd5e1",
        front: "#94a3b8",
        side: "#64748b",
        stroke: "#334155",
        badge: "Offline / Cab",
      };
    case "HOLD":
      return {
        top: "#fcd34d",
        front: "#f59e0b",
        side: "#d97706",
        stroke: "#92400e",
        badge: "Temp Hold",
      };
    default:
      return {
        top: "#60a5fa",
        front: "#3b82f6",
        side: "#2563eb",
        stroke: "#1e40af",
        badge: "Confirmed",
      };
  }
}

function toPolygonPoints(pts: ProjectedPoint[]): string {
  return pts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
}

export function TruckSpace3D({
  effectiveLengthMm,
  effectiveWidthMm,
  effectiveHeightMm = 2000,
  rects,
  selectedRectId,
  onSelectRect,
  compact = false,
}: TruckSpace3DProps) {
  const L = Math.max(200, effectiveLengthMm);
  const W = Math.max(200, effectiveWidthMm);
  const H = Math.max(200, effectiveHeightMm);

  const [yaw, setYaw] = useState(PRESETS.ISO.yaw);
  const [pitch, setPitch] = useState(PRESETS.ISO.pitch);
  const [zoom, setZoom] = useState(1);
  const [activePreset, setActivePreset] = useState<CameraPreset | null>("ISO");
  const dragRef = useRef<{ x: number; y: number; yaw: number; pitch: number } | null>(
    null
  );

  const vbWidth = 380;
  const vbHeight = compact ? 210 : 260;
  const originX = vbWidth / 2;
  const originY = vbHeight / 2 + (compact ? 8 : 10);
  const scale = (compact ? 175 : 215) * zoom;

  const center = useMemo<Vec3>(
    () => ({ x: L / 2, y: W / 2, z: H / 2 }),
    [L, W, H]
  );
  const maxDim = Math.max(L, W, H, 1000);
  const camDir = useMemo(() => getCameraDirection(yaw, pitch), [yaw, pitch]);

  const proj = (x: number, y: number, z: number) =>
    projectPoint({ x, y, z }, center, maxDim, yaw, pitch, scale, originX, originY);

  // Utilization summary
  const utilization = useMemo(() => {
    const floorTotal = L * W;
    const volTotal = L * W * H;
    let floorUsed = 0;
    let volUsed = 0;
    let candidateFloor = 0;
    let candidateVol = 0;

    for (const r of rects) {
      const h = Math.min(H, Math.max(50, r.used_height_mm));
      const f = r.length_mm * r.width_mm;
      const v = f * h;
      floorUsed += f;
      volUsed += v;
      if (r.allocation_type === "CANDIDATE") {
        candidateFloor += f;
        candidateVol += v;
      }
    }

    return {
      floorPct: Math.min(100, Math.round((floorUsed / floorTotal) * 100)),
      volPct: Math.min(100, Math.round((volUsed / volTotal) * 100)),
      yourFloorPct: Math.min(100, Math.round((candidateFloor / floorTotal) * 100)),
      yourVolPct: Math.min(100, Math.round((candidateVol / volTotal) * 100)),
    };
  }, [L, W, H, rects]);

  // Precompute truck deck, far walls, and front wireframe
  const truckCorners = {
    b00: proj(0, 0, 0),
    b10: proj(L, 0, 0),
    b11: proj(L, W, 0),
    b01: proj(0, W, 0),
    t00: proj(0, 0, H),
    t10: proj(L, 0, 0 + H),
    t11: proj(L, W, H),
    t01: proj(0, W, H),
  };

  // Floor grid lines every 500 mm along length & width
  const gridLines: Array<{ p1: ProjectedPoint; p2: ProjectedPoint }> = [];
  for (let gx = 500; gx < L; gx += 500) {
    gridLines.push({ p1: proj(gx, 0, 0), p2: proj(gx, W, 0) });
  }
  for (let gy = 500; gy < W; gy += 500) {
    gridLines.push({ p1: proj(0, gy, 0), p2: proj(L, gy, 0) });
  }

  // Far container walls (only faces facing camera from behind)
  const containerWalls = [
    {
      normal: { x: 1, y: 0, z: 0 }, // x=0 Cab bulkhead
      pts: [truckCorners.b00, truckCorners.b01, truckCorners.t01, truckCorners.t00],
      fill: "rgba(15, 23, 42, 0.09)",
      label: "CAB",
      center: proj(0, W / 2, H * 0.72),
    },
    {
      normal: { x: 0, y: 1, z: 0 }, // y=0 left wall
      pts: [truckCorners.b00, truckCorners.b10, truckCorners.t10, truckCorners.t00],
      fill: "rgba(148, 163, 184, 0.14)",
    },
    {
      normal: { x: 0, y: -1, z: 0 }, // y=W right wall
      pts: [truckCorners.b01, truckCorners.b11, truckCorners.t11, truckCorners.t01],
      fill: "rgba(148, 163, 184, 0.14)",
    },
  ];

  // Cab front nose silhouette outside x=0 (from -420 mm to 0 mm)
  const cabH = Math.round(H * 0.78);
  const cabL = -420;
  const cabDeck = [
    proj(cabL, W * 0.08, 0),
    proj(0, W * 0.08, 0),
    proj(0, W * 0.92, 0),
    proj(cabL, W * 0.92, 0),
  ];
  const cabRoof = [
    proj(cabL + 120, W * 0.08, cabH),
    proj(0, W * 0.08, cabH),
    proj(0, W * 0.92, cabH),
    proj(cabL + 120, W * 0.92, cabH),
  ];

  const sortedBoxes = useMemo(() => {
    const bounds: BoxBounds[] = rects.map((item) => ({
      item,
      x0: item.x_mm,
      x1: item.x_mm + item.length_mm,
      y0: item.y_mm,
      y1: item.y_mm + item.width_mm,
      z0: 0,
      z1: Math.min(H, Math.max(80, item.used_height_mm)),
    }));
    return sortCargoBoxesBackToFront(bounds, camDir);
  }, [rects, H, camDir]);

  const applyPreset = (preset: CameraPreset) => {
    setYaw(PRESETS[preset].yaw);
    setPitch(PRESETS[preset].pitch);
    setActivePreset(preset);
  };

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-3">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-1.5">
        <div className="flex items-center gap-1.5">
          <Box className="h-4 w-4 text-blue-600" />
          <span className="text-xs font-bold text-slate-900">
            3D Truck Space Mapping
          </span>
        </div>
        <span className="text-[11px] font-medium text-slate-500">
          {(L / 10).toFixed(0)} × {(W / 10).toFixed(0)} × {(H / 10).toFixed(0)} cm
        </span>
      </div>

      {/* Camera & Zoom Controls */}
      <div className="mb-2 flex flex-wrap items-center justify-between gap-1.5">
        <div className="flex flex-wrap gap-1">
          {(Object.keys(PRESETS) as CameraPreset[]).map((key) => (
            <button
              key={key}
              type="button"
              onClick={() => applyPreset(key)}
              className={`rounded-lg px-2 py-1 text-[11px] font-semibold transition-colors ${
                activePreset === key
                  ? "bg-slate-900 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {PRESETS[key].label}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-1">
          <button
            type="button"
            aria-label="Zoom out 3D truck"
            onClick={() => setZoom((z) => Math.max(0.7, Number((z - 0.15).toFixed(2))))}
            className="flex h-7 w-7 items-center justify-center rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50"
          >
            <ZoomOut className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            aria-label="Zoom in 3D truck"
            onClick={() => setZoom((z) => Math.min(1.6, Number((z + 0.15).toFixed(2))))}
            className="flex h-7 w-7 items-center justify-center rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50"
          >
            <ZoomIn className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            aria-label="Reset 3D camera"
            onClick={() => {
              applyPreset("ISO");
              setZoom(1);
            }}
            className="flex h-7 w-7 items-center justify-center rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Interactive 3D Viewport */}
      <div className="relative overflow-hidden rounded-xl border border-slate-200 bg-gradient-to-b from-slate-50 to-slate-100">
        <svg
          viewBox={`0 0 ${vbWidth} ${vbHeight}`}
          className="w-full touch-none select-none cursor-grab active:cursor-grabbing"
          role="img"
          aria-label="Interactive 3D truck cargo space visualization"
          onPointerDown={(e) => {
            dragRef.current = { x: e.clientX, y: e.clientY, yaw, pitch };
          }}
          onPointerMove={(e) => {
            if (!dragRef.current) return;
            const dx = e.clientX - dragRef.current.x;
            const dy = e.clientY - dragRef.current.y;
            setActivePreset(null);
            setYaw(dragRef.current.yaw + dx * 0.45);
            setPitch(Math.max(8, Math.min(82, dragRef.current.pitch + dy * 0.35)));
          }}
          onPointerUp={() => {
            dragRef.current = null;
          }}
          onPointerLeave={() => {
            dragRef.current = null;
          }}
        >
          {/* Subtle Cab Hood (Front Marker) */}
          <g opacity={0.45}>
            <polygon
              points={toPolygonPoints(cabDeck)}
              fill="#cbd5e1"
              stroke="#64748b"
              strokeWidth={1}
            />
            <polygon
              points={toPolygonPoints(cabRoof)}
              fill="#e2e8f0"
              stroke="#64748b"
              strokeWidth={1}
            />
            <line
              x1={cabDeck[0].x}
              y1={cabDeck[0].y}
              x2={cabRoof[0].x}
              y2={cabRoof[0].y}
              stroke="#64748b"
              strokeWidth={1}
            />
            <line
              x1={cabDeck[3].x}
              y1={cabDeck[3].y}
              x2={cabRoof[3].x}
              y2={cabRoof[3].y}
              stroke="#64748b"
              strokeWidth={1}
            />
          </g>

          {/* Truck Floor Bed */}
          <polygon
            points={toPolygonPoints([
              truckCorners.b00,
              truckCorners.b10,
              truckCorners.b11,
              truckCorners.b01,
            ])}
            fill="#e2e8f0"
            stroke="#475569"
            strokeWidth={1.5}
          />

          {/* 50 cm Floor Grid */}
          {gridLines.map((gl, idx) => (
            <line
              key={idx}
              x1={gl.p1.x}
              y1={gl.p1.y}
              x2={gl.p2.x}
              y2={gl.p2.y}
              stroke="#cbd5e1"
              strokeWidth={0.9}
              strokeDasharray="3 3"
            />
          ))}

          {/* Back Interior Container Walls */}
          {containerWalls.map((wall, idx) => {
            const facing =
              wall.normal.x * camDir.x +
              wall.normal.y * camDir.y +
              wall.normal.z * camDir.z;
            if (facing <= 0) return null;
            return (
              <g key={idx}>
                <polygon
                  points={toPolygonPoints(wall.pts)}
                  fill={wall.fill}
                  stroke="#94a3b8"
                  strokeWidth={1}
                />
                {wall.label && wall.center && (
                  <text
                    x={wall.center.x}
                    y={wall.center.y}
                    textAnchor="middle"
                    fill="#334155"
                    fontSize={9}
                    fontWeight="700"
                    opacity={0.75}
                  >
                    {wall.label}
                  </text>
                )}
              </g>
            );
          })}

          {/* 3D Cargo Prisms Sorted Back-to-Front */}
          {sortedBoxes.map(({ item, x0, x1, y0, y1, z0, z1 }) => {
            const palette = boxPalette(item.allocation_type);
            const selected = selectedRectId === item.id;
            const strokeColor = selected ? "#0f172a" : palette.stroke;
            const strokeW = selected ? 2.2 : 1.1;

            const p000 = proj(x0, y0, z0);
            const p100 = proj(x1, y0, z0);
            const p110 = proj(x1, y1, z0);
            const p010 = proj(x0, y1, z0);
            const p001 = proj(x0, y0, z1);
            const p101 = proj(x1, y0, z1);
            const p111 = proj(x1, y1, z1);
            const p011 = proj(x0, y1, z1);

            const faces: Array<{
              pts: ProjectedPoint[];
              fill: string;
              visible: boolean;
            }> = [
              // Side walls along X / Y
              {
                pts: [p000, p010, p011, p001], // -X (cab side)
                fill: palette.side,
                visible: camDir.x < 0,
              },
              {
                pts: [p100, p110, p111, p101], // +X (rear side)
                fill: palette.front,
                visible: camDir.x >= 0,
              },
              {
                pts: [p000, p100, p101, p001], // -Y (left side)
                fill: palette.side,
                visible: camDir.y < 0,
              },
              {
                pts: [p010, p110, p111, p011], // +Y (right side)
                fill: palette.front,
                visible: camDir.y >= 0,
              },
              // Top face
              {
                pts: [p001, p101, p111, p011],
                fill: palette.top,
                visible: camDir.z >= 0,
              },
            ];

            const topCenter = proj((x0 + x1) / 2, (y0 + y1) / 2, z1);

            return (
              <g
                key={item.id}
                onClick={() => onSelectRect?.(item)}
                className={onSelectRect ? "cursor-pointer" : undefined}
              >
                {faces.map(
                  (face, fIdx) =>
                    face.visible && (
                      <polygon
                        key={fIdx}
                        points={toPolygonPoints(face.pts)}
                        fill={face.fill}
                        fillOpacity={selected ? 0.96 : 0.88}
                        stroke={strokeColor}
                        strokeWidth={strokeW}
                        strokeLinejoin="round"
                      />
                    )
                )}
                <text
                  x={topCenter.x}
                  y={topCenter.y + 3}
                  textAnchor="middle"
                  fill="#0f172a"
                  fontSize={8.5}
                  fontWeight="700"
                  pointerEvents="none"
                >
                  {item.label}
                </text>
              </g>
            );
          })}

          {/* Translucent Container Frame & Rear Tailgate Outline */}
          <g fill="none" stroke="#334155" strokeWidth={1.2} strokeOpacity={0.55}>
            <polygon
              points={toPolygonPoints([
                truckCorners.t00,
                truckCorners.t10,
                truckCorners.t11,
                truckCorners.t01,
              ])}
              strokeDasharray="4 3"
            />
            <line
              x1={truckCorners.b00.x}
              y1={truckCorners.b00.y}
              x2={truckCorners.t00.x}
              y2={truckCorners.t00.y}
            />
            <line
              x1={truckCorners.b10.x}
              y1={truckCorners.b10.y}
              x2={truckCorners.t10.x}
              y2={truckCorners.t10.y}
            />
            <line
              x1={truckCorners.b11.x}
              y1={truckCorners.b11.y}
              x2={truckCorners.t11.x}
              y2={truckCorners.t11.y}
            />
            <line
              x1={truckCorners.b01.x}
              y1={truckCorners.b01.y}
              x2={truckCorners.t01.x}
              y2={truckCorners.t01.y}
            />
          </g>

          {/* Rear Door Label */}
          {(() => {
            const rear = proj(L, W / 2, 0);
            return (
              <text
                x={rear.x}
                y={Math.min(vbHeight - 6, rear.y + 14)}
                textAnchor="middle"
                fill="#475569"
                fontSize={8.5}
                fontWeight="700"
              >
                REAR DOOR (LOADING)
              </text>
            );
          })()}
        </svg>

        <span className="pointer-events-none absolute right-2 top-1.5 rounded bg-white/80 px-1.5 py-0.5 text-[10px] font-medium text-slate-500">
          Drag to rotate 3D
        </span>
      </div>

      {/* Space Utilization Stats */}
      <div className="mt-2 grid grid-cols-3 gap-1.5 text-center text-[11px]">
        <div className="rounded-lg bg-emerald-50 px-2 py-1 text-emerald-800">
          <div className="font-bold">{utilization.yourFloorPct}%</div>
          <div className="text-[10px]">Your Floor</div>
        </div>
        <div className="rounded-lg bg-blue-50 px-2 py-1 text-blue-800">
          <div className="font-bold">{utilization.yourVolPct}%</div>
          <div className="text-[10px]">Your 3D Vol</div>
        </div>
        <div className="rounded-lg bg-slate-100 px-2 py-1 text-slate-700">
          <div className="font-bold">{utilization.floorPct}%</div>
          <div className="text-[10px]">Total Used</div>
        </div>
      </div>
    </div>
  );
}
