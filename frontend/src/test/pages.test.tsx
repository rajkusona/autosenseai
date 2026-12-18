import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { api } from "@/lib/api";
import type { ObdCode } from "@/lib/types";
import * as apiMod from "@/lib/api";
import Assistant from "@/pages/Assistant";
import Dashboard from "@/pages/Dashboard";
import Diagnose from "@/pages/Diagnose";
import ObdExplorer from "@/pages/ObdExplorer";
import { session } from "./fixtures";

const vehicle = { id: 1, manufacturer: "Toyota", model: "Corolla", year: 2018, fuel_type: "petrol", transmission: "cvt", engine_capacity_cc: 1798, odometer_km: 84500, created_at: "2026-01-01T00:00:00Z" } as const;
const wrap = (ui: React.ReactElement) => render(<MemoryRouter>{ui}</MemoryRouter>);
afterEach(() => vi.restoreAllMocks());

describe("Dashboard", () => {
  it("shows stats, recent findings and reminders", async () => {
    vi.spyOn(api, "dashboard").mockResolvedValue({
      vehicles: 3, sessions: 12, high_or_critical: 4, recurring_problems: 2,
      severity_distribution: { low: 3, moderate: 5, high: 3, critical: 1 },
      trend: [{ date: "2026-12-01", sessions: 1, high_or_critical: 0 }],
      recent: [{ id: 7, vehicle_id: 1, vehicle_label: "2018 Toyota Corolla", symptoms: "rough idle", codes: ["P0301"], severity: "high", created_at: "2026-12-01T10:00:00Z" }],
      reminders: [{ task: "Engine oil & filter", status: "overdue", detail: "x", vehicle_label: "2018 Toyota Corolla" }],
      ai: { mode: "ollama", model: "qwen2.5:3b", status: "ok", message: "ready" },
    });
    wrap(<Dashboard />);
    expect(await screen.findByText("Registered vehicles")).toBeInTheDocument();
    expect(screen.getByText("12")).toBeInTheDocument();
    expect(screen.getByText("rough idle")).toBeInTheDocument();
    expect(screen.getByText("Overdue")).toBeInTheDocument();
    expect(screen.getByTestId("ai-status")).toHaveTextContent("qwen2.5:3b");
  });
  it("reports backend errors", async () => {
    vi.spyOn(api, "dashboard").mockRejectedValue(new Error("Cannot reach the AutoSense backend."));
    wrap(<Dashboard />);
    expect(await screen.findByRole("alert")).toHaveTextContent(/Cannot reach/);
  });
});

describe("ObdExplorer", () => {
  it("searches and shows details for the first result", async () => {
    const item: ObdCode = { code: "P0420", title: "Catalyst System Efficiency Below Threshold (Bank 1)", system: "Emissions control", severity: "moderate", symptoms: ["Check engine light"], causes: ["Aged catalytic converter"], inspection: ["Inspect exhaust for leaks"], safety: null };
    const spy = vi.spyOn(api, "searchCodes").mockResolvedValue({ total: 1, items: [item], source: "Local curated OBD-II dataset" });
    wrap(<ObdExplorer />);
    const detail = await screen.findByTestId("code-detail");
    expect(detail).toHaveTextContent("Aged catalytic converter");
    await userEvent.type(screen.getByLabelText("Search codes"), "P0420");
    await waitFor(() => expect(spy).toHaveBeenLastCalledWith("P0420", ""));
  });
  it("says nothing is guessed when no match", async () => {
    vi.spyOn(api, "searchCodes").mockResolvedValue({ total: 0, items: [], source: "s" });
    wrap(<ObdExplorer />);
    expect(await screen.findByText(/never guessed/i)).toBeInTheDocument();
  });
});

describe("Diagnose", () => {
  beforeEach(() => { vi.spyOn(api, "vehicles").mockResolvedValue([vehicle as never]); });
  it("requires symptoms or a code", async () => {
    wrap(<Diagnose />);
    await screen.findByRole("option", { name: /Corolla/ });
    await userEvent.click(screen.getByRole("button", { name: /analyze/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/symptoms or enter at least one/i);
  });
  it("rejects malformed OBD-II codes", async () => {
    wrap(<Diagnose />);
    await screen.findByRole("option", { name: /Corolla/ });
    await userEvent.type(screen.getByLabelText("OBD-II trouble codes"), "ABC12{Enter}");
    expect(screen.getByRole("alert")).toHaveTextContent(/not a valid OBD-II code/i);
  });
  it("submits and renders the result", async () => {
    const analyze = vi.spyOn(api, "analyze").mockResolvedValue(session);
    wrap(<Diagnose />);
    await screen.findByRole("option", { name: /Corolla/ });
    await userEvent.type(screen.getByLabelText("OBD-II trouble codes"), "p0301{Enter}");
    await userEvent.type(screen.getByLabelText("Symptoms"), "rough idle");
    await userEvent.click(screen.getByRole("button", { name: /analyze/i }));
    expect(await screen.findByText("Preliminary severity")).toBeInTheDocument();
    expect(analyze).toHaveBeenCalledWith({ vehicle_id: 1, symptoms: "rough idle", codes: ["P0301"], observations: undefined });
  });
});

describe("Assistant", () => {
  it("streams a reply and shows verified sources", async () => {
    vi.spyOn(api, "vehicles").mockResolvedValue([]);
    vi.spyOn(api, "conversations").mockResolvedValue([]);
    vi.spyOn(apiMod, "streamChat").mockImplementation(async (_b, h) => {
      h.onMeta({ conversation_id: 5, sources: [{ kind: "obd_dataset", id: "P0420", title: "Catalyst" }] });
      h.onToken("The catalytic "); h.onToken("converter may be aging.");
      return { status: "ok", message: "" };
    });
    wrap(<Assistant />);
    await userEvent.type(screen.getByLabelText("Message"), "What is P0420?");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(await screen.findByText(/converter may be aging/)).toBeInTheDocument();
    expect(screen.getByText("What is P0420?")).toBeInTheDocument();
    expect(screen.getByText("P0420")).toBeInTheDocument();
  });
  it("shows an error when the backend is unreachable", async () => {
    vi.spyOn(api, "vehicles").mockResolvedValue([]);
    vi.spyOn(api, "conversations").mockResolvedValue([]);
    vi.spyOn(apiMod, "streamChat").mockRejectedValue(new Error("Cannot reach the AutoSense backend."));
    wrap(<Assistant />);
    await userEvent.type(screen.getByLabelText("Message"), "hello");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/Cannot reach/);
  });
});
