// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AdminSettlementsPage } from "./AdminSettlementsPage";
import { apiClient } from "@/shared/api/client";

describe("AdminSettlementsPage", () => {
  it("lists scheduled settlements and processes due T+1 payouts", async () => {
    const getSpy = vi.spyOn(apiClient, "GET").mockResolvedValue({
      data: [
        {
          id: "s-1",
          booking_id: "12345678-aaaa-bbbb-cccc-123456789012",
          provider_id: "p-1",
          gross_amount_paise: 1_000_000,
          platform_fee_paise: 50_000,
          net_payout_paise: 950_000,
          status: "SCHEDULED",
          scheduled_for: "2027-01-01T00:00:00Z",
          released_at: null,
          payout_reference: null,
          created_at: "2026-12-31T00:00:00Z",
        },
      ],
    } as never);

    const postSpy = vi.spyOn(apiClient, "POST").mockResolvedValue({
      data: [{ id: "s-1", status: "RELEASED" }],
    } as never);

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <AdminSettlementsPage />
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByText(/T\+1 Escrow Settlements \(1\)/i)).toBeTruthy();
      expect(screen.getByText("SCHEDULED")).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /Process Due T\+1 Payouts/i }));
    await waitFor(() => {
      expect(screen.getByText("Released 1 T+1 provider payout(s).")).toBeTruthy();
    });

    getSpy.mockRestore();
    postSpy.mockRestore();
  });
});
