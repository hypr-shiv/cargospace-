// @vitest-environment jsdom
import { act, render } from "@testing-library/react";
import { createElement } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { HoldCountdown, formatMmSs } from "./HoldCountdown";

describe("HoldCountdown formatting", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("formats MM:SS and clamps negatives cleanly", () => {
    expect(formatMmSs(600)).toBe("10:00");
    expect(formatMmSs(65)).toBe("01:05");
    expect(formatMmSs(0)).toBe("00:00");
    expect(formatMmSs(-10)).toBe("00:00");
  });

  it("does not fire onExpire repeatedly when already expired or re-rendered", () => {
    vi.useFakeTimers();
    const onExpire = vi.fn();
    const pastIso = new Date(Date.now() - 30_000).toISOString();

    const { rerender } = render(
      createElement(HoldCountdown, { holdExpiresAt: pastIso, onExpire })
    );
    rerender(
      createElement(HoldCountdown, { holdExpiresAt: pastIso, onExpire: () => onExpire() })
    );

    act(() => {
      vi.advanceTimersByTime(5000);
    });

    expect(onExpire).not.toHaveBeenCalled();
  });
});
