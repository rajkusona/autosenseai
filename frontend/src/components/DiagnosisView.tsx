import { Bot, Download, FileWarning, HelpCircle, ListChecks, ShieldAlert, ShieldCheck, Sparkles } from "lucide-react";
import { AiStatusBadge } from "@/components/AiStatus";
import { SeverityBadge, SEV_COLOR } from "@/components/Severity";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { api } from "@/lib/api";
import type { DiagnosticSession } from "@/lib/types";
import { fmtDateTime } from "@/lib/utils";

const List = ({ items }: { items: string[] }) => (
  <ul className="space-y-1.5 text-sm">{items.map((i) => <li key={i} className="flex gap-2"><span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-accent" />{i}</li>)}</ul>
);

/** Verified (local dataset) information and LLM hypotheses are visually and textually separated. */
export default function DiagnosisView({ session }: { session: DiagnosticSession }) {
  const r = session.result;
  return (
    <div className="space-y-4 fade-in">
      <Card style={{ borderColor: `${SEV_COLOR[r.severity]}55` }}>
        <CardContent className="flex flex-wrap items-center justify-between gap-3 pt-5">
          <div>
            <div className="flex items-center gap-2 text-xs text-muted">{session.vehicle_label} · {fmtDateTime(session.created_at)} · {session.odometer_km.toLocaleString()} km</div>
            <div className="mt-1 flex items-center gap-3"><span className="text-lg font-bold">Preliminary severity</span><SeverityBadge severity={r.severity} /></div>
            <ul className="mt-2 space-y-0.5 text-sm text-muted">{r.severity_reasons.map((x) => <li key={x}>• {x}</li>)}</ul>
          </div>
          <Button variant="outline" onClick={() => api.downloadReport(session.id).catch((e) => alert(e.message))}><Download className="h-4 w-4" /> Download PDF report</Button>
        </CardContent>
      </Card>

      {r.safety_warnings.length > 0 && (
        <div role="alert" className="rounded-xl border border-sev-critical/50 bg-sev-critical/10 p-4">
          <div className="mb-2 flex items-center gap-2 font-semibold text-sev-high"><ShieldAlert className="h-5 w-5" /> Safety warnings</div>
          <List items={r.safety_warnings} />
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle className="flex items-center gap-2"><ShieldCheck className="h-4 w-4 text-accent" /> Verified reference information <Badge className="ml-auto text-accent">Local dataset</Badge></CardTitle></CardHeader>
          <CardContent className="space-y-4">
            {r.verified_findings.length === 0 && <p className="text-sm text-muted">No OBD-II codes were entered.</p>}
            {r.verified_findings.map((f) => (
              <div key={f.code} className="rounded-lg border border-border bg-surface/60 p-3">
                <div className="flex flex-wrap items-center gap-2"><span className="font-mono text-sm font-medium text-accent">{f.code}</span>
                  {f.severity && <SeverityBadge severity={f.severity} />}</div>
                {f.status === "verified" ? <>
                  <div className="mt-1 text-sm font-medium">{f.title}</div><div className="text-xs text-muted">System: {f.system}</div></>
                  : <div className="mt-1 flex gap-2 text-sm text-sev-moderate"><FileWarning className="mt-0.5 h-4 w-4 shrink-0" />{f.note}</div>}
              </div>
            ))}
            {r.knowledge_matches.map((m) => (
              <div key={m.id} className="rounded-lg border border-border bg-surface/60 p-3">
                <div className="text-sm font-medium">{m.title}</div><p className="mt-1 text-xs text-muted">{m.summary}</p>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card className="border-dashed border-primary/40">
          <CardHeader><CardTitle className="flex items-center gap-2"><Sparkles className="h-4 w-4 text-primary" /> AI hypotheses <Badge className="ml-auto text-sev-moderate border-sev-moderate/40">Unverified</Badge></CardTitle></CardHeader>
          <CardContent className="space-y-3">
            <AiStatusBadge ai={r.ai} />
            {r.ai.status === "unavailable" || r.ai.status === "invalid_output" ? (
              <p className="text-sm text-muted">{r.ai.message}</p>
            ) : (
              <>
                {r.ai_summary && <p className="text-sm">{r.ai_summary}</p>}
                {r.ai_hypotheses.map((h) => (
                  <div key={h.cause} className="rounded-lg border border-border bg-surface/60 p-3">
                    <div className="flex items-start justify-between gap-2"><span className="text-sm font-medium">{h.cause}</span><Badge className="shrink-0 text-xs">{h.confidence} confidence</Badge></div>
                    <p className="mt-1 text-xs text-muted">{h.reasoning}</p>
                  </div>
                ))}
                {r.follow_up_questions.length > 0 && (
                  <div><div className="mb-1 flex items-center gap-1.5 text-xs font-medium text-muted"><HelpCircle className="h-3.5 w-3.5" /> Questions that could narrow it down</div><List items={r.follow_up_questions} /></div>
                )}
              </>
            )}
            <p className="flex gap-1.5 text-xs text-muted"><Bot className="mt-0.5 h-3.5 w-3.5 shrink-0" />Generated by a local language model. These are guesses to investigate, not findings.</p>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card><CardHeader><CardTitle>Possible causes (general, unconfirmed)</CardTitle></CardHeader><CardContent>
          {r.possible_causes.length ? <ul className="space-y-2 text-sm">{r.possible_causes.map((c) => (
            <li key={c.cause}><div>{c.cause}</div><div className="text-xs text-muted">{c.evidence}</div></li>))}</ul> : <p className="text-sm text-muted">No reference-based causes matched.</p>}
        </CardContent></Card>
        <Card><CardHeader><CardTitle className="flex items-center gap-2"><ListChecks className="h-4 w-4 text-accent" /> Recommended inspection steps</CardTitle></CardHeader>
          <CardContent><List items={r.inspection_steps} /></CardContent></Card>
      </div>

      <Card><CardContent className="space-y-2 pt-5 text-sm">
        <div><span className="font-semibold">Uncertainty. </span><span className="text-muted">{r.uncertainty}</span></div>
        <div className="rounded-lg border border-sev-critical/30 bg-sev-critical/5 p-3 text-xs text-muted">{r.disclaimer}</div>
      </CardContent></Card>
    </div>
  );
}
