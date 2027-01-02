// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { TruckSpace3D, sortCargoBoxesBackToFront } from "./TruckSpace3D";
import type { TruckFloorRectItem } from "./TruckFloorMap";

const SAMPLE_RECTS: TruckFloorRectItem[] = [
  {
    id: "off-1",
    label: "Offline Cab",
    allocation_type: "OFFLINE_OCCUPANCY",
    x_mm: 0,
    y_mm: 0,
    length_mm: 1000,
    width_mm: 1600,
    used_height_mm: 1400,
    rotated: false,
    is_locked: true,
  },
  {
    id: "cand-1",
    label: "Onion Sack ×6",
    allocation_type: "CANDIDATE",
    x_mm: 1000,
    y_mm: 0,
    length_mm: 850,
    width_mm: 1100,
    used_height_mm: 1200,
    rotated: false,
    is_locked: false,
  },
];

describe("TruckSpace3D", () => {
  it("sorts non-overlapping boxes back-to-front along camera direction", () => {
    const boxes = SAMPLE_RECTS.map((item) => ({
      item,
      x0: item.x_mm,
      x1: item.x_mm + item.length_mm,
      y0: item.y_mm,
      y1: item.y_mm + item.width_mm,
      z0: 0,
      z1: item.used_height_mm,
    }));

    // Looking from Rear (+X) toward Cab (-X): cab box (x=0..1000) must draw BEFORE candidate (x=1000..1850)
    const fromRear = sortCargoBoxesBackToFront(boxes, { x: 1, y: 0, z: 0.3 });
    expect(fromRear.map((b) => b.item.id)).toEqual(["off-1", "cand-1"]);

    // Looking from Cab (-X) toward Rear (+X): candidate must draw BEFORE cab box
    const fromCab = sortCargoBoxesBackToFront(boxes, { x: -1, y: 0, z: 0.3 });
    expect(fromCab.map((b) => b.item.id)).toEqual(["cand-1", "off-1"]);
  });

  it("renders interactive 3D viewport, camera presets, and box selection", () => {
    const onSelect = vi.fn();
    render(
      <TruckSpace3D
        effectiveLengthMm={2660}
        effectiveWidthMm={1590}
        effectiveHeightMm={1500}
        rects={SAMPLE_RECTS}
        onSelectRect={onSelect}
      />
    );

    const svg = screen.getByRole("img", {
      name: /Interactive 3D truck cargo space visualization/i,
    });
    expect(svg).toBeTruthy();
    expect(screen.getByText("266 × 159 × 150 cm")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Rear Door" }));
    fireEvent.click(screen.getByRole("button", { name: "Side View" }));
    fireEvent.click(screen.getByRole("button", { name: "Top 3D" }));
    fireEvent.click(screen.getByRole("button", { name: "Zoom in 3D truck" }));
    fireEvent.click(screen.getByRole("button", { name: "Reset 3D camera" }));

    // Clicking a 3D cargo polygon triggers selection callback
    const polygons = svg.querySelectorAll("g.cursor-pointer");
    expect(polygons.length).toBe(2);
    fireEvent.click(polygons[0]);
    expect(onSelect).toHaveBeenCalledTimes(1);
  });
});
