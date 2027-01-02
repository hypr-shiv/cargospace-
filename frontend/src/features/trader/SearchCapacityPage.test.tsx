// @vitest-environment jsdom
import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { SearchCapacityPage } from "./SearchCapacityPage";

vi.mock("@/shared/api/client", () => ({
  apiClient: {
    GET: vi.fn(async () => ({
      data: [
        {
          id: "cargo-1",
          trader_id: "t-1",
          category: "AGRI",
          handling_flags: [],
          pickup_name: "Nashik",
          pickup_lat: 19.9975,
          pickup_lng: 73.7898,
          drop_name: "Bhiwandi",
          drop_lat: 19.2813,
          drop_lng: 73.0483,
          preferred_date_from: null,
          preferred_date_to: null,
          total_weight_grams: 500000,
          total_volume_cm3: 1200000,
          min_footprint_mm2: 1870000,
          created_at: "2026-12-27T06:00:00Z",
          packages: [],
        },
      ],
    })),
    POST: vi.fn(async () => ({
      data: {
        cargo_requirement_id: "cargo-1",
        stage1_candidates: 1,
        matches: [
          {
            listing_id: "list-1",
            journey_id: "j-1",
            provider_id: "p-1",
            provider_name: "Malwa Roadlines",
            trust_tier: "TIER_1",
            origin_name: "Indore",
            destination_name: "Mumbai",
            departure_at: "2027-01-10T08:00:00Z",
            estimated_arrival_at: "2027-01-10T22:00:00Z",
            cut_off_at: "2027-01-10T06:00:00Z",
            distance_meters: 580000,
            duration_seconds: 50400,
            remaining_weight_grams: 3500000,
            actual_weight_grams: 500000,
            volumetric_weight_grams: 240000,
            chargeable_weight_grams: 500000,
            price_per_kg_paise: 600,
            estimated_price_paise: 300000,
            used_repack: false,
            layout_preview: {
              effective_length_mm: 4220,
              effective_width_mm: 1970,
              rects: [
                {
                  id: "off-1",
                  label: "Offline Cargo (Cab)",
                  allocation_type: "OFFLINE_OCCUPANCY",
                  x_mm: 0,
                  y_mm: 0,
                  length_mm: 1220,
                  width_mm: 1970,
                  used_height_mm: 2000,
                  rotated: false,
                  is_locked: true,
                },
                {
                  id: "cand-0",
                  label: "Onion Sack ×7",
                  allocation_type: "CANDIDATE",
                  x_mm: 1220,
                  y_mm: 0,
                  length_mm: 850,
                  width_mm: 550,
                  used_height_mm: 1820,
                  rotated: false,
                  is_locked: false,
                },
              ],
            },
          },
        ],
      },
    })),
  },
}));

describe("SearchCapacityPage 3D floor mapping", () => {
  it("renders matching corridor card and opens 3D truck floor mapping preview", async () => {
    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <MemoryRouter>
        <QueryClientProvider client={qc}>
          <SearchCapacityPage />
        </QueryClientProvider>
      </MemoryRouter>
    );

    const previewBtn = await waitFor(() => screen.getByText("Preview 3D Fit"));
    expect(screen.getByText(/Malwa Roadlines/i)).toBeTruthy();

    fireEvent.click(previewBtn);

    const svg3d = await waitFor(() =>
      screen.getByRole("img", { name: /Interactive 3D truck cargo space visualization/i })
    );
    expect(svg3d).toBeTruthy();
    expect(screen.getByText("Onion Sack ×7")).toBeTruthy();
  });

  it("completes Reserve & Pay -> Hold -> Payment Order -> Sandbox Confirm flow", async () => {
    const { apiClient } = await import("@/shared/api/client");
    const postSpy = vi.mocked(apiClient.POST);

    postSpy.mockImplementation(async (url: string) => {
      if (url === "/api/v1/matching/search") {
        return {
          data: {
            cargo_requirement_id: "cargo-1",
            stage1_candidates: 1,
            matches: [
              {
                listing_id: "list-1",
                journey_id: "j-1",
                provider_id: "p-1",
                provider_name: "Malwa Roadlines",
                trust_tier: "TIER_1",
                origin_name: "Indore",
                destination_name: "Mumbai",
                departure_at: "2027-01-10T08:00:00Z",
                estimated_arrival_at: "2027-01-10T22:00:00Z",
                cut_off_at: "2027-01-10T06:00:00Z",
                distance_meters: 580000,
                duration_seconds: 50400,
                remaining_weight_grams: 3500000,
                actual_weight_grams: 500000,
                volumetric_weight_grams: 240000,
                chargeable_weight_grams: 500000,
                price_per_kg_paise: 600,
                estimated_price_paise: 300000,
                used_repack: false,
                layout_preview: {
                  effective_length_mm: 4220,
                  effective_width_mm: 1970,
                  rects: [],
                },
              },
            ],
          },
        } as never;
      }
      if (url === "/api/v1/bookings/holds") {
        return {
          data: {
            id: "b-101",
            booking_code: "CS-2701-BOOK1",
            trader_id: "t-1",
            provider_id: "p-1",
            listing_id: "list-1",
            cargo_requirement_id: "cargo-1",
            status: "RESERVED",
            actual_weight_grams: 500000,
            chargeable_weight_grams: 500000,
            total_amount_paise: 300000,
            hold_expires_at: "2027-01-10T06:10:00Z",
            created_at: "2027-01-02T04:00:00Z",
            history: [],
          },
        } as never;
      }
      if (url === "/api/v1/payments/orders") {
        return {
          data: {
            id: "po-1",
            booking_id: "b-101",
            provider: "razorpay",
            gateway_order_id: "order_test_1",
            amount_paise: 300000,
            currency: "INR",
            status: "CREATED",
            key_id: "rzp_test",
          },
        } as never;
      }
      if (url === "/api/v1/payments/sandbox/confirm") {
        return {
          data: {
            booking_id: "b-101",
            booking_status: "CONFIRMED",
          },
        } as never;
      }
      return { data: {} } as never;
    });

    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <MemoryRouter>
        <QueryClientProvider client={qc}>
          <SearchCapacityPage />
        </QueryClientProvider>
      </MemoryRouter>
    );

    const reserveBtn = await waitFor(() => screen.getByText("Reserve & Pay"));
    fireEvent.click(reserveBtn);

    const checkout3dBtn = await waitFor(() =>
      screen.getByText("Your 3D Cargo Placement Inside Truck")
    );
    expect(checkout3dBtn).toBeTruthy();
    expect(
      screen.getByRole("img", { name: /Interactive 3D truck cargo space visualization/i })
    ).toBeTruthy();

    const payBtn = await waitFor(() => screen.getByText(/Pay .* \(UPI \/ Card\)/i));
    fireEvent.click(payBtn);

    const sandboxBtn = await waitFor(() =>
      screen.getByText("Simulate Sandbox Payment Success (Dev)")
    );
    fireEvent.click(sandboxBtn);

    const confirmedBtn = await waitFor(() =>
      screen.getByText("Booking Confirmed! Open My Bookings & LR QR")
    );
    expect(confirmedBtn).toBeTruthy();
  });
});
