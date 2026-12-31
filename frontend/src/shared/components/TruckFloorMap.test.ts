import { describe, expect, it } from "vitest";
import { toPortraitSvgRect } from "./TruckFloorMap";

describe("TruckFloorMap portrait projection", () => {
  it("maps truck length (x_mm) to vertical svgY and width (y_mm) to horizontal svgX", () => {
    const svg = toPortraitSvgRect({
      x_mm: 1200,
      y_mm: 200,
      length_mm: 900,
      width_mm: 800,
    });

    expect(svg).toEqual({
      x: 200,
      y: 1200,
      width: 800,
      height: 900,
    });
  });
});
