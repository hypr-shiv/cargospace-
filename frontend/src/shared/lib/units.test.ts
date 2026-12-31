import { describe, expect, it } from "vitest";
import {
  cmToMm,
  formatIstDateTime,
  ftToMm,
  gramsToKg,
  kgToGrams,
  mmToCm,
  paiseToInr,
  rupeesToPaise,
  secondsUntilUtc,
} from "./units";

describe("units conversions", () => {
  it("converts kg <-> grams cleanly", () => {
    expect(kgToGrams(300.5)).toBe(300500);
    expect(gramsToKg(300500)).toBe(300.5);
  });

  it("converts cm/ft <-> mm accurately", () => {
    expect(cmToMm(120)).toBe(1200);
    expect(mmToCm(1200)).toBe(120);
    expect(ftToMm(14)).toBe(4267);
  });

  it("converts rupees <-> paise and formats INR", () => {
    expect(rupeesToPaise(1499.5)).toBe(149950);
    expect(paiseToInr(149900)).toContain("1,499");
  });

  it("computes remaining UTC hold seconds without negative overflow", () => {
    const now = Date.parse("2026-12-26T15:00:00Z");
    expect(secondsUntilUtc("2026-12-26T15:10:00Z", now)).toBe(600);
    expect(secondsUntilUtc("2026-12-26T14:59:00Z", now)).toBe(0);
  });

  it("formats UTC timestamp in IST", () => {
    const formatted = formatIstDateTime("2026-12-26T10:00:00Z");
    expect(formatted).toContain("26");
  });

  it("rejects negative values", () => {
    expect(() => kgToGrams(-1)).toThrow(RangeError);
    expect(() => cmToMm(-5)).toThrow(RangeError);
  });
});
