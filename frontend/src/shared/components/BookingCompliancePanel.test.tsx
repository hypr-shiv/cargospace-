// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { BookingCompliancePanel } from "./BookingCompliancePanel";
import { apiClient } from "@/shared/api/client";

describe("BookingCompliancePanel", () => {
  it("validates E-Way Bill (>₹50k rule) and fetches transit insurance quote", async () => {
    const postSpy = vi.spyOn(apiClient, "POST").mockImplementation(async (url) => {
      if (String(url).includes("eway-bill")) {
        return {
          data: {
            booking_id: "b-1",
            required: true,
            valid: true,
            eway_bill_number: "181000120456",
            message: "12-digit E-Way Bill validated for Mumbai -> Nashik.",
          },
        } as never;
      }
      return {
        data: {
          booking_id: "b-1",
          provider_name: "declared_only",
          declared_value_paise: 6_500_000,
          premium_paise: 16_250,
          coverage_paise: 6_500_000,
          policy_reference: "DECL-CS-1",
        },
      } as never;
    });

    const qc = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <BookingCompliancePanel bookingId="b-1" />
      </QueryClientProvider>
    );

    expect(screen.getByText("> ₹50,000 GST Rule")).toBeTruthy();

    fireEvent.change(screen.getByPlaceholderText(/Required/i), {
      target: { value: "181000120456" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Validate E-Way/i }));
    await waitFor(() => {
      expect(
        screen.getByText("12-digit E-Way Bill validated for Mumbai -> Nashik.")
      ).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /Insurance Quote/i }));
    await waitFor(() => {
      expect(screen.getByText(/Premium: ₹162\.5/i)).toBeTruthy();
    });

    postSpy.mockRestore();
  });
});
