// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { DriverManifestPage } from "./DriverManifestPage";
import { apiClient } from "@/shared/api/client";
import { saveOfflineEntry } from "@/shared/lib/storage";

vi.mock("@/features/auth/AuthContext", () => ({
  useAuth: () => ({
    profile: { id: "drv-1", role: "DRIVER", full_name: "Test Driver" },
  }),
}));

describe("DriverManifestPage offline IndexedDB/storage fallback", () => {
  it("falls back to cached manifest when network fetch rejects", async () => {
    await saveOfflineEntry("driver-journeys", [
      {
        journey_id: "j-1",
        origin_name: "Nashik",
        destination_name: "Mumbai",
        departure_at: "2026-12-31T06:00:00Z",
        estimated_arrival_at: "2026-12-31T12:00:00Z",
        status: "SCHEDULED",
        vehicle_registration: "MH15AB1234",
        vehicle_type: "EICHER_14FT",
        active_booking_count: 1,
      },
    ]);
    await saveOfflineEntry("driver-manifest:j-1", {
      journey_id: "j-1",
      origin_name: "Nashik",
      destination_name: "Mumbai",
      departure_at: "2026-12-31T06:00:00Z",
      estimated_arrival_at: "2026-12-31T12:00:00Z",
      status: "SCHEDULED",
      vehicle_registration: "MH15AB1234",
      vehicle_type: "EICHER_14FT",
      usable_length_mm: 4230,
      usable_width_mm: 1870,
      usable_height_mm: 1850,
      bookings: [
        {
          booking_id: "b-1",
          booking_code: "CS-2612-OFF123",
          status: "CONFIRMED",
          pickup_name: "Nashik Mandi",
          drop_name: "Bhiwandi Hub",
          cargo_category: "AGRI",
          actual_weight_grams: 500_000,
          chargeable_weight_grams: 500_000,
          pickup_verified: false,
          pod_verified: false,
          packages: [
            {
              sku_label: "OnionCrates",
              quantity: 5,
              length_mm: 600,
              width_mm: 400,
              height_mm: 400,
              weight_grams: 100_000,
              is_stackable: true,
            },
          ],
          floor_slots: [
            {
              label: "OnionCrates ×2",
              x_mm: 0,
              y_mm: 0,
              length_mm: 600,
              width_mm: 400,
              rotated: false,
              is_locked: false,
            },
          ],
        },
      ],
    });

    const getSpy = vi
      .spyOn(apiClient, "GET")
      .mockRejectedValue(new Error("Offline"));

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <DriverManifestPage />
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("CS-2612-OFF123")).toBeTruthy();
      expect(screen.getByText("Offline Cache")).toBeTruthy();
    });
    expect(screen.getByText("MH15AB1234 (EICHER_14FT)")).toBeTruthy();

    getSpy.mockRestore();
  });
});
