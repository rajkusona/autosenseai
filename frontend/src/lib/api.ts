import { clearSession, getSession } from "./auth";
import type { ChatMessage, ChatSource, Conversation, Dashboard, DiagnosticSession, ObdCode, SessionBrief, Vehicle, VehicleHealth, VehicleInput } from "./types";

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

function describe(body: any, status: number): string {
  const d = body?.detail;
  if (Array.isArray(d)) return d.map((e) => `${e.field}: ${e.message}`).join("; ");
  if (typeof d === "string") return d;
  return `Request failed (${status})`;
}

const authHeaders = (): Record<string, string> => { const s = getSession(); return s ? { Authorization: `Bearer ${s.token}` } : {}; };

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, { ...init, headers: { "Content-Type": "application/json", ...authHeaders() } });
  } catch {
    throw new ApiError(0, "Cannot reach the AutoSense backend. Is it running on port 8000?");
  }
  if (res.status === 401 && getSession()) clearSession(); // expired or invalid token: back to the login page
  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, describe(body, res.status));
  return body as T;
}
const send = (method: string, data?: unknown): RequestInit => ({ method, body: data === undefined ? undefined : JSON.stringify(data) });

export const api = {
  requestOtp: (identifier: string) => request<{ sent: boolean; identifier: string; kind: "email" | "phone"; message: string; temporary_otp: boolean }>("/api/auth/request-otp", send("POST", { identifier })),
  verifyOtp: (identifier: string, otp: string) => request<{ token: string; identifier: string; kind: "email" | "phone"; expires_at: number }>("/api/auth/verify-otp", send("POST", { identifier, otp })),
  /** Download the PDF with the auth header (a plain link cannot send it). */
  downloadReport: async (id: number) => {
    let res: Response;
    try { res = await fetch(`/api/diagnostics/${id}/report`, { headers: authHeaders() }); }
    catch { throw new ApiError(0, "Cannot reach the AutoSense backend. Is it running on port 8000?"); }
    if (res.status === 401 && getSession()) clearSession();
    if (!res.ok) throw new ApiError(res.status, describe(await res.json().catch(() => null), res.status));
    const url = URL.createObjectURL(await res.blob());
    const a = Object.assign(document.createElement("a"), { href: url, download: `autosense-report-${id}.pdf` });
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  },
  dashboard: () => request<Dashboard>("/api/dashboard"),
  vehicles: () => request<Vehicle[]>("/api/vehicles"),
  vehicle: (id: number) => request<Vehicle>(`/api/vehicles/${id}`),
  createVehicle: (v: VehicleInput) => request<Vehicle>("/api/vehicles", send("POST", v)),
  updateVehicle: (id: number, v: VehicleInput) => request<Vehicle>(`/api/vehicles/${id}`, send("PUT", v)),
  deleteVehicle: (id: number) => request<void>(`/api/vehicles/${id}`, send("DELETE")),
  health: (id: number) => request<VehicleHealth>(`/api/vehicles/${id}/health`),
  addService: (id: number, s: { task: string; service_date: string; odometer_km: number }) => request(`/api/vehicles/${id}/services`, send("POST", s)),
  searchCodes: (q: string, severity = "") =>
    request<{ total: number; items: ObdCode[]; source: string }>(`/api/obd/codes?${new URLSearchParams({ q, ...(severity ? { severity } : {}), limit: "200" })}`),
  analyze: (body: { vehicle_id: number; symptoms: string; codes: string[]; observations?: string }) =>
    request<DiagnosticSession>("/api/diagnostics/analyze", send("POST", body)),
  history: (params: Record<string, string> = {}) => request<SessionBrief[]>(`/api/diagnostics?${new URLSearchParams(params)}`),
  session: (id: number) => request<DiagnosticSession>(`/api/diagnostics/${id}`),
  deleteSession: (id: number) => request<void>(`/api/diagnostics/${id}`, send("DELETE")),
  conversations: () => request<Conversation[]>("/api/conversations"),
  conversation: (id: number) => request<{ id: number; messages: ChatMessage[] }>(`/api/conversations/${id}`),
  deleteConversation: (id: number) => request<void>(`/api/conversations/${id}`, send("DELETE")),
};

export interface StreamHandlers {
  onMeta: (m: { conversation_id: number; sources: ChatSource[] }) => void;
  onToken: (t: string) => void;
}

/** POST /api/chat/stream and parse the server-sent events. */
export async function streamChat(body: { message: string; conversation_id?: number | null; vehicle_id?: number | null }, h: StreamHandlers) {
  let res: Response;
  try {
    res = await fetch("/api/chat/stream", { method: "POST", headers: { "Content-Type": "application/json", ...authHeaders() }, body: JSON.stringify(body) });
  } catch {
    throw new ApiError(0, "Cannot reach the AutoSense backend. Is it running on port 8000?");
  }
  if (res.status === 401 && getSession()) clearSession();
  if (!res.ok || !res.body) throw new ApiError(res.status, describe(await res.json().catch(() => null), res.status));
  const reader = res.body.getReader();
  const dec = new TextDecoder();
  let buf = "";
  let done: { status: string; message: string } = { status: "ok", message: "" };
  for (;;) {
    const { value, done: end } = await reader.read();
    if (end) break;
    buf += dec.decode(value, { stream: true });
    let i: number;
    while ((i = buf.indexOf("\n\n")) >= 0) {
      const raw = buf.slice(0, i);
      buf = buf.slice(i + 2);
      const ev = /^event: (.+)$/m.exec(raw)?.[1];
      const data = /^data: (.+)$/m.exec(raw)?.[1];
      if (!ev || !data) continue;
      const j = JSON.parse(data);
      if (ev === "meta") h.onMeta(j);
      else if (ev === "token") h.onToken(j.t);
      else if (ev === "done") done = j;
    }
  }
  return done;
}
