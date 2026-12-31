// @vitest-environment jsdom
import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { CargoCalculatorPage } from "./CargoCalculatorPage";

vi.mock("@/shared/api/client", () => ({
  apiClient: {
    GET: vi.fn(async () => ({
      data: {
        trucks: [],
        cargo: [
          {
            id: "cargo-50kg-sack",
            kind: "CARGO",
            model_name: "50 kg Agri Jute / PP Sack (Onion/Grain)",
            aliases: ["onion sack", "sack"],
            category: "AGRI",
            length_mm: 850,
            width_mm: 550,
            height_mm: 260,
            weight_grams: 50000,
            is_stackable: true,
            can_rotate: true,
          },
        ],
      },
    })),
    POST: vi.fn(),
  },
}));

describe("CargoCalculatorPage model lookup auto-fill", () => {
  it("auto-fills cargo dimensions and totals when selecting a model", async () => {
    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <MemoryRouter>
        <QueryClientProvider client={qc}>
          <CargoCalculatorPage />
        </QueryClientProvider>
      </MemoryRouter>
    );

    const input = screen.getByPlaceholderText(/Type cargo item/i);
    fireEvent.focus(input);
    fireEvent.change(input, { target: { value: "onion sack" } });

    const optionBtn = await waitFor(() =>
      screen.getByText("50 kg Agri Jute / PP Sack (Onion/Grain)")
    );
    fireEvent.click(optionBtn);

    expect(
      screen.getByText(/Auto-filled per unit: 85 × 55 × 26 cm · 50 kg/i)
    ).toBeTruthy();
    expect(screen.getByText("500 kg")).toBeTruthy();
  });
});
