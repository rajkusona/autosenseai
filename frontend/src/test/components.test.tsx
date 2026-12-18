import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { AiStatusBadge } from "@/components/AiStatus";
import DiagnosisView from "@/components/DiagnosisView";
import { RichText } from "@/components/RichText";
import { SeverityBadge } from "@/components/Severity";
import { VehicleForm } from "@/components/VehicleForm";
import { session } from "./fixtures";

describe("SeverityBadge / AiStatusBadge", () => {
  it("shows text with the severity (never color alone)", () => {
    render(<SeverityBadge severity="critical" />);
    expect(screen.getByTestId("severity-badge")).toHaveTextContent("critical");
  });
  it("clearly identifies mock mode", () => {
    render(<AiStatusBadge ai={{ mode: "mock", model: "mock-llm", status: "mock", message: "m" }} />);
    expect(screen.getByTestId("ai-status")).toHaveTextContent(/MOCK MODE/);
  });
  it("shows offline state", () => {
    render(<AiStatusBadge ai={{ mode: "ollama", model: "qwen2.5:3b", status: "unavailable", message: "down" }} />);
    expect(screen.getByTestId("ai-status")).toHaveTextContent(/offline/i);
  });
});

describe("VehicleForm", () => {
  it("validates required fields", async () => {
    const onSubmit = vi.fn();
    render(<VehicleForm onSubmit={onSubmit} />);
    await userEvent.click(screen.getByRole("button", { name: /add vehicle/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/required/i);
    expect(onSubmit).not.toHaveBeenCalled();
  });
  it("rejects an out-of-range year", async () => {
    const onSubmit = vi.fn();
    render(<VehicleForm onSubmit={onSubmit} />);
    await userEvent.type(screen.getByLabelText("Manufacturer"), "Ford");
    await userEvent.type(screen.getByLabelText("Model"), "Focus");
    await userEvent.clear(screen.getByLabelText("Manufacturing year"));
    await userEvent.type(screen.getByLabelText("Manufacturing year"), "1850");
    await userEvent.type(screen.getByLabelText("Odometer (km)"), "1000");
    await userEvent.click(screen.getByRole("button", { name: /add vehicle/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/year/i);
  });
  it("submits a typed payload; electric clears engine capacity", async () => {
    const onSubmit = vi.fn();
    render(<VehicleForm onSubmit={onSubmit} />);
    await userEvent.type(screen.getByLabelText("Manufacturer"), " Tesla ");
    await userEvent.type(screen.getByLabelText("Model"), "Model 3");
    await userEvent.type(screen.getByLabelText("Odometer (km)"), "41200");
    await userEvent.selectOptions(screen.getByLabelText("Fuel type"), "electric");
    expect(screen.getByLabelText("Engine capacity (cc)")).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: /add vehicle/i }));
    expect(onSubmit).toHaveBeenCalledWith(expect.objectContaining({ manufacturer: "Tesla", model: "Model 3", fuel_type: "electric", engine_capacity_cc: null, odometer_km: 41200 }));
  });
});

describe("DiagnosisView", () => {
  const view = (s = session) => render(<MemoryRouter><DiagnosisView session={s} /></MemoryRouter>);
  it("separates verified information from unverified AI hypotheses", () => {
    view();
    expect(screen.getByText(/Verified reference information/)).toBeInTheDocument();
    expect(screen.getByText("Cylinder 1 Misfire Detected")).toBeInTheDocument();
    expect(screen.getByText("Unverified")).toBeInTheDocument();
    expect(screen.getByText("Bad ignition coil")).toBeInTheDocument();
    expect(screen.getByText(/not findings/i)).toBeInTheDocument();
  });
  it("does not define codes outside the dataset", () => {
    view();
    expect(screen.getByText(/not in the local OBD-II dataset/i)).toBeInTheDocument();
  });
  it("shows safety warnings, uncertainty, disclaimer and PDF link", () => {
    view();
    expect(screen.getByRole("alert")).toHaveTextContent(/catalytic converter/);
    expect(screen.getByText(/NOT a confirmed mechanical diagnosis/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /download pdf/i })).toHaveAttribute("href", "/api/diagnostics/7/report");
  });
  it("handles AI unavailable gracefully", () => {
    const s = structuredClone(session);
    s.result.ai = { mode: "ollama", model: "qwen2.5:3b", status: "unavailable", message: "Local AI is unavailable (connection refused)." };
    s.result.ai_hypotheses = [];
    view(s);
    expect(screen.getByText(/Local AI is unavailable/)).toBeInTheDocument();
    expect(screen.getByText("Cylinder 1 Misfire Detected")).toBeInTheDocument();
  });
});

describe("RichText", () => {
  it("renders bullets/bold and never injects HTML", () => {
    const { container } = render(<RichText text={'**Bold** text\n- one\n- two\n<img src=x onerror=alert(1)>'} />);
    expect(container.querySelectorAll("li")).toHaveLength(2);
    expect(container.querySelector("strong")).toHaveTextContent("Bold");
    expect(container.querySelector("img")).toBeNull();
  });
});
