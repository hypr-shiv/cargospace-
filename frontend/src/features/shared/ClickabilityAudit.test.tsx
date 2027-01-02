// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { LoginPage } from "@/features/auth/LoginPage";
import { DisputesQueuePage } from "@/features/admin/DisputesQueuePage";
import { VerificationQueuePage } from "@/features/admin/VerificationQueuePage";
import { DriverDeliverPage } from "@/features/driver/DriverDeliverPage";
import { DriverScanPage } from "@/features/driver/DriverScanPage";
import { JourneysPage } from "@/features/provider/JourneysPage";
import { PublishCapacityPage } from "@/features/provider/PublishCapacityPage";
import { BookingsPage } from "@/features/shared/BookingsPage";
import { apiClient } from "@/shared/api/client";
import { I18nProvider } from "@/shared/lib/i18n";

vi.mock("@/features/auth/AuthContext", () => ({
  useAuth: () => ({
    firebaseUser: { email: "user@cargoshare.in", phoneNumber: "+919876543210" },
    profile: { id: "u-1", role: "TRADER", email: "user@cargoshare.in" },
    syncWithBackend: vi.fn(async (role: string) => ({
      id: "u-1",
      role,
      email: "user@cargoshare.in",
    })),
    signOut: vi.fn(async () => {}),
  }),
}));

vi.mock("@/shared/components/RoutePreviewMap", () => ({
  RoutePreviewMap: () => <div data-testid="route-map" />,
}));

function assertAllButtonsValid(container: HTMLElement) {
  const interactive = Array.from(container.querySelectorAll("button, a[href]"));
  expect(interactive.length).toBeGreaterThan(0);
  for (const el of interactive) {
    if (el.tagName === "BUTTON") {
      const type = el.getAttribute("type");
      expect(["button", "submit", null].includes(type)).toBe(true);
    } else {
      expect(el.getAttribute("href")).toBeTruthy();
    }
  }
}

function wrap(ui: React.ReactNode) {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return (
    <QueryClientProvider client={qc}>
      <I18nProvider>
        <MemoryRouter>{ui}</MemoryRouter>
      </I18nProvider>
    </QueryClientProvider>
  );
}

describe("All-role UI sections and buttons clickability audit", () => {
  it("clicks through LoginPage role cards and language buttons", () => {
    const { container } = render(wrap(<LoginPage />));
    assertAllButtonsValid(container);

    fireEvent.click(screen.getByText("Driver / Loader"));
    fireEvent.click(screen.getByText("Logistics Provider"));
    fireEvent.click(screen.getByText("Admin / Operations"));
    fireEvent.click(screen.getByRole("button", { name: "हिं" }));
    expect(screen.getByText("कार्गोशेयर")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "EN" }));
    cleanup();
  });

  it("opens Track & LR, Chat, Review/Claim, and Ledger drawers cleanly in BookingsPage", async () => {
    const getSpy = vi.spyOn(apiClient, "GET").mockImplementation(async (url) => {
      if (url === "/api/v1/bookings") {
        return {
          data: [
            {
              id: "b-1",
              booking_code: "CS-2701-CHK123",
              trader_id: "u-1",
              provider_id: "p-1",
              listing_id: "l-1",
              cargo_requirement_id: "c-1",
              status: "DELIVERED",
              actual_weight_grams: 100_000,
              chargeable_weight_grams: 100_000,
              total_amount_paise: 100_000,
              hold_expires_at: null,
              created_at: "2027-01-01T00:00:00Z",
              history: [],
            },
          ],
        } as never;
      }
      if (String(url).includes("/tracking")) {
        return {
          data: {
            booking_id: "b-1",
            booking_code: "CS-2701-CHK123",
            status: "DELIVERED",
            origin_name: "Mumbai",
            destination_name: "Nashik",
            vehicle_registration: "MH15AB1234",
            lr_available: true,
            pickup_verification: null,
            milestones: [],
            delivery_proof: null,
            settlement_status: "SCHEDULED",
          },
        } as never;
      }
      if (String(url).includes("/lr")) {
        return {
          data: {
            booking_id: "b-1",
            booking_code: "CS-2701-CHK123",
            qr_payload: "CARGOSHARE:LR:CS-2701-CHK123:b-1",
            lr_object_key: "bookings/b-1/lr.pdf",
            download_url: null,
            pdf_path: "/api/v1/bookings/b-1/lr/pdf",
          },
        } as never;
      }
      return { data: [] } as never;
    });

    for (const [btnRegex, drawerTitleRegex] of [
      [/^Track & LR$/i, /Tracking & Digital LR/i],
      [/^Chat$/i, /Chat — CS-2701-CHK123/i],
      [/^Review\/Claim$/i, /Review & Claims — CS-2701-CHK123/i],
      [/^Ledger$/i, /Escrow Ledger — CS-2701-CHK123/i],
    ] as const) {
      const { container } = render(wrap(<BookingsPage />));
      await waitFor(() => {
        expect(screen.getByText("CS-2701-CHK123")).toBeTruthy();
      });
      assertAllButtonsValid(container);
      fireEvent.click(screen.getByRole("button", { name: btnRegex }));
      await waitFor(() => {
        expect(screen.getByText(drawerTitleRegex)).toBeTruthy();
      });
      cleanup();
    }

    getSpy.mockRestore();
  });

  it("renders Provider Journeys & PublishCapacity sections with valid interactive controls", async () => {
    const getSpy = vi.spyOn(apiClient, "GET").mockResolvedValue({ data: [] } as never);
    const jView = render(wrap(<JourneysPage />));
    const pView = render(wrap(<PublishCapacityPage />));
    await waitFor(() => {
      expect(screen.getByText("Open Fleet")).toBeTruthy();
      expect(screen.getByText(/Publish Journey/i)).toBeTruthy();
    });
    assertAllButtonsValid(jView.container);
    assertAllButtonsValid(pView.container);
    cleanup();
    getSpy.mockRestore();
  });

  it("renders Driver Scan/Deliver and Admin Verification/Dispute queues cleanly", async () => {
    const getSpy = vi.spyOn(apiClient, "GET").mockImplementation(async (url) => {
      if (url === "/api/v1/admin/providers/pending") {
        return {
          data: [
            {
              id: "p-1",
              user_id: "u-2",
              business_name: "MH Highway Carriers",
              business_type: "PROPRIETORSHIP",
              pan_number: "ABCDE1234F",
              gstin: null,
              city: "Nashik",
              state: "Maharashtra",
              verification_status: "PENDING_REVIEW",
              trust_tier: "NONE",
              rejection_reason: null,
              submitted_at: "2027-01-01T00:00:00Z",
              verified_at: null,
              created_at: "2027-01-01T00:00:00Z",
              documents: [],
              history: [],
            },
          ],
        } as never;
      }
      if (url === "/api/v1/admin/disputes") {
        return {
          data: [
            {
              id: "d-1",
              booking_id: "b-1",
              opened_by_user_id: "u-1",
              reason: "Packaging dent",
              description: "Outer crate corner dented on arrival",
              evidence_keys: [],
              status: "OPEN",
              resolution_notes: null,
              refund_amount_paise: null,
              resolved_by_admin_id: null,
              created_at: "2027-01-01T00:00:00Z",
              resolved_at: null,
            },
          ],
        } as never;
      }
      return { data: [] } as never;
    });

    const scanView = render(wrap(<DriverScanPage />));
    const deliverView = render(wrap(<DriverDeliverPage />));
    const adminVerifyView = render(wrap(<VerificationQueuePage />));
    const adminDisputeView = render(wrap(<DisputesQueuePage />));

    await waitFor(() => {
      expect(screen.getByText("MH Highway Carriers")).toBeTruthy();
      expect(screen.getByText("Packaging dent")).toBeTruthy();
    });
    assertAllButtonsValid(scanView.container);
    assertAllButtonsValid(deliverView.container);
    assertAllButtonsValid(adminVerifyView.container);
    assertAllButtonsValid(adminDisputeView.container);

    fireEvent.click(screen.getByRole("button", { name: /Inspect Docs & Decide/i }));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Approve/i })).toBeTruthy();
      expect(screen.getByRole("button", { name: /Reject/i })).toBeTruthy();
    });

    cleanup();
    getSpy.mockRestore();
  });
});
