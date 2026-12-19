import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import App from "@/App";
import { api } from "@/lib/api";
import { clearSession, getSession, setSession } from "@/lib/auth";

beforeEach(() => clearSession());
afterEach(() => { vi.restoreAllMocks(); clearSession(); });

describe("Login", () => {
  it("shows the login page when signed out", () => {
    render(<MemoryRouter><App /></MemoryRouter>);
    expect(screen.getByRole("heading", { name: /sign in/i })).toBeInTheDocument();
    expect(screen.queryByText("Dashboard")).not.toBeInTheDocument();
  });

  it("signs in with email and the temporary code", async () => {
    vi.spyOn(api, "requestOtp").mockResolvedValue({ sent: true, identifier: "a@b.co", kind: "email", temporary_otp: true, message: "Temporary login mode: use code 1234." });
    const verify = vi.spyOn(api, "verifyOtp").mockResolvedValue({ token: "t", identifier: "a@b.co", kind: "email", expires_at: Math.floor(Date.now() / 1000) + 3600 });
    vi.spyOn(api, "dashboard").mockReturnValue(new Promise(() => {}));
    const user = userEvent.setup();
    render(<MemoryRouter><App /></MemoryRouter>);
    await user.type(screen.getByLabelText("Email"), "a@b.co");
    await user.click(screen.getByRole("button", { name: /send code/i }));
    expect(await screen.findByTestId("otp-hint")).toHaveTextContent("1234");
    await user.type(screen.getByLabelText(/one-time code/i), "1234");
    await user.click(screen.getByRole("button", { name: /verify/i }));
    await waitFor(() => expect(getSession()?.token).toBe("t"));
    expect(verify).toHaveBeenCalledWith("a@b.co", "1234");
    expect(await screen.findByRole("button", { name: /log out/i })).toBeInTheDocument();
  });

  it("signs in with a phone number", async () => {
    const req = vi.spyOn(api, "requestOtp").mockResolvedValue({ sent: true, identifier: "+15551234567", kind: "phone", temporary_otp: true, message: "Temporary login mode: no SMS is sent. Use code 1234." });
    const verify = vi.spyOn(api, "verifyOtp").mockResolvedValue({ token: "p", identifier: "+15551234567", kind: "phone", expires_at: Math.floor(Date.now() / 1000) + 3600 });
    vi.spyOn(api, "dashboard").mockReturnValue(new Promise(() => {}));
    const user = userEvent.setup();
    render(<MemoryRouter><App /></MemoryRouter>);
    await user.click(screen.getByRole("tab", { name: /phone/i }));
    await user.type(screen.getByLabelText("Phone number"), "+1 555 123 4567");
    await user.click(screen.getByRole("button", { name: /send code/i }));
    expect(req).toHaveBeenCalledWith("+1 555 123 4567");
    expect(await screen.findByTestId("otp-hint")).toHaveTextContent("1234");
    await user.type(screen.getByLabelText(/one-time code/i), "1234");
    await user.click(screen.getByRole("button", { name: /verify/i }));
    await waitFor(() => expect(getSession()).toMatchObject({ token: "p", kind: "phone", identifier: "+15551234567" }));
    expect(verify).toHaveBeenCalledWith("+1 555 123 4567", "1234");
    expect(await screen.findByText("+15551234567")).toBeInTheDocument();
  });

  it("shows an error for a wrong code and stays signed out", async () => {
    vi.spyOn(api, "requestOtp").mockResolvedValue({ sent: true, identifier: "a@b.co", kind: "email", temporary_otp: true, message: "hint" });
    vi.spyOn(api, "verifyOtp").mockRejectedValue(new Error("Incorrect code"));
    const user = userEvent.setup();
    render(<MemoryRouter><App /></MemoryRouter>);
    await user.type(screen.getByLabelText("Email"), "a@b.co");
    await user.click(screen.getByRole("button", { name: /send code/i }));
    await user.type(await screen.findByLabelText(/one-time code/i), "9999");
    await user.click(screen.getByRole("button", { name: /verify/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect code");
    expect(getSession()).toBeNull();
  });

  it("logs out", async () => {
    setSession({ token: "t", identifier: "a@b.co", kind: "email", expires_at: Math.floor(Date.now() / 1000) + 3600 });
    vi.spyOn(api, "dashboard").mockReturnValue(new Promise(() => {}));
    const user = userEvent.setup();
    render(<MemoryRouter><App /></MemoryRouter>);
    await user.click(await screen.findByRole("button", { name: /log out/i }));
    expect(await screen.findByRole("heading", { name: /sign in/i })).toBeInTheDocument();
  });
});
