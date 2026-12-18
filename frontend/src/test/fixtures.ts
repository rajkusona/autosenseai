import type { DiagnosticSession } from "@/lib/types";

export const session: DiagnosticSession = {
  id: 7, vehicle_id: 1, vehicle_label: "2018 Toyota Corolla", symptoms: "rough idle", observations: null, codes: ["P0301", "P3999"],
  severity: "high", odometer_km: 84500, created_at: "2026-12-01T10:00:00Z",
  result: {
    severity: "high", severity_reasons: ["P0301 is rated high in the reference dataset."],
    verified_findings: [
      { code: "P0301", status: "verified", title: "Cylinder 1 Misfire Detected", system: "Ignition", severity: "high", causes: [], inspection: [], symptoms: [] },
      { code: "P3999", status: "not_in_dataset", note: "This code is not in the local OBD-II dataset." },
    ],
    knowledge_matches: [], possible_causes: [{ cause: "Worn spark plugs", source: "obd_dataset", evidence: "Listed for P0301" }],
    ai_hypotheses: [{ cause: "Bad ignition coil", reasoning: "Common on misfire.", confidence: "medium" }],
    ai_summary: "Preliminary overview.", follow_up_questions: ["Does it happen cold?"], inspection_steps: ["Inspect spark plug"],
    safety_warnings: ["Active misfire can damage the catalytic converter."], uncertainty: "Many faults share these symptoms.",
    disclaimer: "This is a preliminary, automated analysis and NOT a confirmed mechanical diagnosis.",
    ai: { mode: "ollama", model: "qwen2.5:3b", status: "ok", message: "ok" },
  },
};
