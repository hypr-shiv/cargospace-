import { describe, expect, it } from "vitest";
import { formatMmSs } from "./HoldCountdown";

describe("HoldCountdown formatting", () => {
  it("formats MM:SS and clamps negatives cleanly", () => {
    expect(formatMmSs(600)).toBe("10:00");
    expect(formatMmSs(65)).toBe("01:05");
    expect(formatMmSs(0)).toBe("00:00");
    expect(formatMmSs(-10)).toBe("00:00");
  });
});
