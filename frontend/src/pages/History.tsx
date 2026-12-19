import { ArrowLeft, Download, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import DiagnosisView from "@/components/DiagnosisView";
import { ErrorNote, PageHeader } from "@/components/Layout";
import { SeverityBadge } from "@/components/Severity";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Select } from "@/components/ui/form";
import { api } from "@/lib/api";
import type { DiagnosticSession, SessionBrief, Vehicle } from "@/lib/types";
import { fmtDateTime } from "@/lib/utils";

export function HistoryList() {
  const [items, setItems] = useState<SessionBrief[] | null>(null);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [vid, setVid] = useState("");
  const [sev, setSev] = useState("");
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { api.vehicles().then(setVehicles).catch(() => {}); }, []);
  useEffect(() => {
    api.history({ ...(vid ? { vehicle_id: vid } : {}), ...(sev ? { severity: sev } : {}) }).then(setItems).catch((e) => setErr(e.message));
  }, [vid, sev]);

  return (
    <>
      <PageHeader title="Diagnostic history" subtitle="Every analysis is saved. Open one to review it or download the PDF report.">
        <Select aria-label="Filter by vehicle" className="w-48" value={vid} onChange={(e) => setVid(e.target.value)}>
          <option value="">All vehicles</option>{vehicles.map((v) => <option key={v.id} value={v.id}>{v.year} {v.manufacturer} {v.model}</option>)}</Select>
        <Select aria-label="Filter by severity" className="w-40" value={sev} onChange={(e) => setSev(e.target.value)}>
          <option value="">All severities</option>{["low", "moderate", "high", "critical"].map((s) => <option key={s} value={s}>{s[0].toUpperCase() + s.slice(1)}</option>)}</Select>
      </PageHeader>
      <ErrorNote message={err} />
      {items === null ? <div className="text-muted" role="status">Loading…</div> : items.length === 0 ? (
        <Card><CardContent className="py-12 text-center text-sm text-muted">No diagnostic sessions found. <Link className="text-accent underline" to="/diagnose">Run a diagnosis.</Link></CardContent></Card>
      ) : (
        <Card><ul className="divide-y divide-border">{items.map((s) => (
          <li key={s.id} className="flex items-center gap-3 px-4 py-3 hover:bg-white/5">
            <Link to={`/history/${s.id}`} className="flex min-w-0 flex-1 items-center justify-between gap-3">
              <div className="min-w-0"><div className="truncate text-sm font-medium">{s.symptoms || `Codes: ${s.codes.join(", ")}`}</div>
                <div className="text-xs text-muted">#{s.id} · {s.vehicle_label} · {fmtDateTime(s.created_at)}{s.codes.length > 0 && <span className="font-mono"> · {s.codes.join(", ")}</span>}</div></div>
              <SeverityBadge severity={s.severity} /></Link>
            <Button size="icon" variant="ghost" aria-label={`Download report ${s.id}`} onClick={() => api.downloadReport(s.id).catch((e) => alert(e.message))}><Download className="h-4 w-4" /></Button>
          </li>))}</ul></Card>
      )}
    </>
  );
}

export function HistoryDetail() {
  const id = Number(useParams().id);
  const nav = useNavigate();
  const [s, setS] = useState<DiagnosticSession | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { api.session(id).then(setS).catch((e) => setErr(e.message)); }, [id]);
  async function del() {
    if (!confirm("Delete this diagnostic session?")) return;
    await api.deleteSession(id).catch((e) => setErr(e.message)); nav("/history");
  }
  return (
    <>
      <PageHeader title={`Diagnostic #${id}`}>
        <Button asChild variant="outline"><Link to="/history"><ArrowLeft className="h-4 w-4" /> Back</Link></Button>
        <Button variant="destructive" onClick={del}><Trash2 className="h-4 w-4" /> Delete</Button>
      </PageHeader>
      <ErrorNote message={err} />
      {s ? (<>
        <Card className="mb-4"><CardContent className="space-y-1 pt-5 text-sm"><div><span className="text-muted">Symptoms: </span>{s.symptoms || "—"}</div>
          {s.observations && <div><span className="text-muted">Observations: </span>{s.observations}</div>}
          {s.codes.length > 0 && <div><span className="text-muted">Codes: </span><span className="font-mono">{s.codes.join(", ")}</span></div>}</CardContent></Card>
        <DiagnosisView session={s} /></>) : !err && <div className="text-muted" role="status">Loading…</div>}
    </>
  );
}
