import { useEffect, useRef } from "react";
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";

interface RoutePreviewMapProps {
  routeCoords: number[][];
  originName: string;
  destinationName: string;
  distanceMeters: number;
  durationSeconds: number;
}

export function RoutePreviewMap({
  routeCoords,
  originName,
  destinationName,
  distanceMeters,
  durationSeconds,
}: RoutePreviewMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!containerRef.current || routeCoords.length < 2) return;

    let map: maplibregl.Map | null = null;
    try {
      const start = routeCoords[0] as [number, number];
      const end = routeCoords[routeCoords.length - 1] as [number, number];

      map = new maplibregl.Map({
        container: containerRef.current,
        style: {
          version: 8,
          sources: {
            osm: {
              type: "raster",
              tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
              tileSize: 256,
              attribution: "&copy; OpenStreetMap contributors",
            },
          },
          layers: [{ id: "osm-tiles", type: "raster", source: "osm" }],
        },
        center: start,
        zoom: 5,
      });

      map.on("load", () => {
        if (!map) return;
        map.addSource("route", {
          type: "geojson",
          data: {
            type: "Feature",
            properties: {},
            geometry: {
              type: "LineString",
              coordinates: routeCoords,
            },
          },
        });
        map.addLayer({
          id: "route-line",
          type: "line",
          source: "route",
          paint: {
            "line-color": "#2563eb",
            "line-width": 4,
          },
        });

        new maplibregl.Marker({ color: "#059669" }).setLngLat(start).addTo(map);
        new maplibregl.Marker({ color: "#dc2626" }).setLngLat(end).addTo(map);

        const bounds = new maplibregl.LngLatBounds(start, start);
        for (const pt of routeCoords) {
          bounds.extend(pt as [number, number]);
        }
        map.fitBounds(bounds, { padding: 32, maxZoom: 11 });
      });
    } catch {
      // Fallback safely on devices without WebGL
    }

    return () => {
      map?.remove();
    };
  }, [routeCoords]);

  const km = (distanceMeters / 1000).toFixed(0);
  const hrs = (durationSeconds / 3600).toFixed(1);

  return (
    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
      <div ref={containerRef} className="h-44 w-full bg-slate-100" />
      <div className="flex items-center justify-between px-3 py-2 text-xs">
        <span className="truncate font-semibold text-slate-800">
          {originName} &rarr; {destinationName}
        </span>
        <span className="shrink-0 text-slate-500">
          {km} km · ~{hrs} hrs
        </span>
      </div>
    </div>
  );
}
