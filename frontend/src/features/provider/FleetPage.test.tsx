// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { FleetPage } from "./FleetPage";
import { apiClient } from "@/shared/api/client";

describe("FleetPage KYC validation and submission", () => {
  it("shows PAN format validation message and submits valid KYC", async () => {
    const getSpy = vi.spyOn(apiClient, "GET").mockResolvedValue({
      data: null,
      response: new Response(null, { status: 404 }),
    } as never);
    const postSpy = vi.spyOn(apiClient, "POST").mockResolvedValue({
      data: {
        id: "p-1",
        user_id: "u-1",
        business_name: "Shivam Transport",
        business_type: "PROPRIETORSHIP",
        pan_number: "ABCDE1234F",
        gstin: null,
        city: "Mumbai",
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
    } as never);

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <FleetPage />
      </QueryClientProvider>
    );

    await waitFor(() => {
      expect(screen.getByText("Provider Verification")).toBeTruthy();
    });

    fireEvent.change(screen.getByPlaceholderText("Business / Transport Name"), {
      target: { value: "Shivam Transport" },
    });
    fireEvent.change(screen.getByPlaceholderText(/PAN \(e\.g\./i), {
      target: { value: "BADPAN" },
    });
    fireEvent.change(screen.getByPlaceholderText(/City \(e\.g\./i), {
      target: { value: "Mumbai" },
    });
    fireEvent.change(screen.getByPlaceholderText(/State \(e\.g\./i), {
      target: { value: "Maharashtra" },
    });

    fireEvent.click(screen.getByRole("button", { name: "Submit for Review" }));
    await waitFor(() => {
      expect(screen.getByText(/PAN must be 10 characters/i)).toBeTruthy();
    });
    expect(postSpy).not.toHaveBeenCalled();

    fireEvent.change(screen.getByPlaceholderText(/PAN \(e\.g\./i), {
      target: { value: "abcde1234f" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Submit for Review" }));
    await waitFor(() => {
      expect(screen.getByText(/KYC submitted!/i)).toBeTruthy();
    });
    expect(postSpy).toHaveBeenCalledTimes(1);

    getSpy.mockRestore();
    postSpy.mockRestore();
  });
});
