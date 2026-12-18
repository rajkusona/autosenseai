export type Severity = "low" | "moderate" | "high" | "critical";
export type FuelType = "petrol" | "diesel" | "hybrid" | "electric" | "lpg" | "cng";
export type Transmission = "manual" | "automatic" | "cvt" | "dct";

export interface VehicleInput {
  manufacturer: string; model: string; year: number; fuel_type: FuelType; transmission: Transmission;
  engine_capacity_cc: number | null; odometer_km: number; nickname?: string | null;
}
export interface Vehicle extends VehicleInput { id: number; created_at: string }

export interface ObdCode {
  code: string; title: string; system: string; severity: Severity;
  symptoms: string[]; causes: string[]; inspection: string[]; safety?: string | null;
}
export interface AiStatus { mode: "ollama" | "mock"; model: string; status: "ok" | "unavailable" | "invalid_output" | "mock"; message: string }

export interface VerifiedCode extends Partial<ObdCode> { code: string; status: "verified" | "not_in_dataset"; note?: string | null }
export interface KnowledgeMatch { id: string; title: string; summary: string; severity: Severity; causes: string[]; inspection: string[]; safety?: string | null; score: number }
export interface PossibleCause { cause: string; source: "obd_dataset" | "knowledge_base"; evidence: string }
export interface AiHypothesis { cause: string; reasoning: string; confidence: "low" | "medium" | "high" }
export interface DiagnosticResult {
  severity: Severity; severity_reasons: string[]; verified_findings: VerifiedCode[]; knowledge_matches: KnowledgeMatch[];
  possible_causes: PossibleCause[]; ai_hypotheses: AiHypothesis[]; ai_summary: string | null; follow_up_questions: string[];
  inspection_steps: string[]; safety_warnings: string[]; uncertainty: string; disclaimer: string; ai: AiStatus;
}
export interface DiagnosticSession {
  id: number; vehicle_id: number; vehicle_label: string; symptoms: string; observations: string | null; codes: string[];
  severity: Severity; odometer_km: number; created_at: string; result: DiagnosticResult;
}
export interface SessionBrief { id: number; vehicle_id: number; vehicle_label: string; symptoms: string; codes: string[]; severity: Severity; created_at: string }

export interface MaintenanceItem {
  task: string; status: "overdue" | "due_soon" | "ok" | "no_record"; detail: string; last_service?: string | null;
  vehicle_id?: number | null; vehicle_label?: string | null;
}
export interface RecurringProblem { key: string; label: string; kind: "code" | "topic"; occurrences: number; first_seen: string; last_seen: string }
export interface VehicleHealth {
  vehicle_id: number; vehicle_label: string; health_score: number; health_label: "good" | "fair" | "attention" | "poor"; score_basis: string;
  sessions_total: number; open_high_severity: number; recurring: RecurringProblem[]; maintenance: MaintenanceItem[];
  recommendations: string[]; last_session_at: string | null;
}
export interface Dashboard {
  vehicles: number; sessions: number; high_or_critical: number; recurring_problems: number;
  severity_distribution: Record<Severity, number>; trend: { date: string; sessions: number; high_or_critical: number }[];
  recent: SessionBrief[]; reminders: MaintenanceItem[]; ai: AiStatus;
}
export interface ChatSource { kind: "obd_dataset" | "knowledge_base"; id: string; title: string }
export interface ChatMessage { id: number | string; role: "user" | "assistant"; content: string; sources?: ChatSource[]; ai_mode?: string | null }
export interface Conversation { id: number; title: string; vehicle_id: number | null; created_at: string }
