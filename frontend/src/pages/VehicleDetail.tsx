import { CheckCircle2, CircleDashed, Clock, Repeat, TriangleAlert } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ErrorNote, PageHeader } from "@/components/Layout";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/form";
import { api } from "@/lib/api";
import type { MaintenanceItem, VehicleHealth } from "@/lib/types";
import { fmtDate } from "@/lib/utils";

const STATUS = {
  overdue: { icon: TriangleAlert, label: "Overdue", cls: "text-sev-critical" },
  due_soon: { icon: Clock, label: "Due soon", cls: "text-sev-moderate" },
  ok: { icon: CheckCircle2, label: "OK", cls: "text-sev-low" },
  no_record: { icon: CircleDashed, label: "No record", cls: "text-muted" },
} as const;
const TONE = { good: "#0aac23", fair: "#fbb315", attention: "#f18a59", poor: "#dc3c3d" } as const;

export default function VehicleDetail() {
  const id = Number(useParams().id);
  const [h, setH] = useState<VehicleHealth | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [task, setTask] = useState<MaintenanceItem | null>(null);
  const [form, setForm] = useState({ date: new Date().toISOString().slice(0, 10), odo: "" });
  const load = () => api.health(id).then(setH).catch((e) => setErr(e.message));
  useEffect(() => { load(); }, [id]);

  async function logService(e: React.FormEvent) {
    e.preventDefault();
    if (!task) return;
    try {
      const v = await api.vehicle(id);
      await api.addService(id, { task: task.task, service_date: form.date, odometer_km: form.odo ? Number(form.odo) : v.odometer_km });
      setTask(null); await load();
    } catch (x: any) { setErr(x.message); }
  }

  if (err && !h) return <ErrorNote message={err} />;
  if (!h) return <div className="text-muted" role="status">Loading…</div>;
  const c = TONE[h.health_label];

  return (
    <>
      <PageHeader title={h.vehicle_label} subtitle="Vehicle health summary, recurring problems and maintenance.">
        <Button asChild><Link to={`/diagnose?vehicle=${id}`}>Diagnose this vehicle</Link></Button>
      </PageHeader>
      <ErrorNote message={err} />
      <div className="grid gap-4 lg:grid-cols-3">
        <Card><CardHeader><CardTitle>Health summary</CardTitle></CardHeader><CardContent>
          <div className="flex items-center gap-4">
            <div className="grid h-24 w-24 place-items-center rounded-full border-4" style={{ borderColor: c }} aria-label={`Health score ${h.health_score} out of 100`}>
              <div className="text-center"><div className="text-3xl font-bold tabular-nums">{h.health_score}</div><div className="text-[10px] uppercase tracking-wide" style={{ color: c }}>{h.health_label}</div></div>
            </div>
            <div className="text-sm text-muted"><div>{h.sessions_total} diagnostic sessions</div><div>{h.open_high_severity} high/critical (90 days)</div>
              <div>{h.last_session_at ? `Last: ${fmtDate(h.last_session_at)}` : "No sessions yet"}</div></div>
          </div>
          <p className="mt-3 text-[11px] leading-relaxed text-muted">{h.score_basis}</p>
        </CardContent></Card>
        <Card className="lg:col-span-2"><CardHeader><CardTitle>Recommendations</CardTitle></CardHeader><CardContent>
          <ul className="space-y-2 text-sm">{h.recommendations.map((r) => <li key={r} className="flex gap-2"><span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-accent" />{r}</li>)}</ul>
        </CardContent></Card>
      </div>

      <Card className="mt-4"><CardHeader><CardTitle className="flex items-center gap-2"><Repeat className="h-4 w-4 text-accent" /> Recurring problems</CardTitle>
        <CardDescription>Codes or symptom topics that appeared in 2+ diagnostic sessions.</CardDescription></CardHeader><CardContent>
        {h.recurring.length === 0 ? <p className="text-sm text-muted">No recurring problems detected.</p> : (
          <ul className="divide-y divide-border">{h.recurring.map((r) => (
            <li key={r.key} className="flex items-center justify-between gap-3 py-2 text-sm"><span>{r.label}</span>
              <span className="text-xs text-muted">{r.occurrences}× · {fmtDate(r.first_seen)} → {fmtDate(r.last_seen)}</span></li>))}</ul>)}
      </CardContent></Card>

      <Card className="mt-4"><CardHeader><CardTitle>Maintenance</CardTitle>
        <CardDescription>Intervals are generic rules of thumb, not manufacturer specifications. Check your owner's manual.</CardDescription></CardHeader><CardContent>
        <ul className="divide-y divide-border">{h.maintenance.map((m) => { const S = STATUS[m.status]; return (
          <li key={m.task} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <div className="min-w-0"><div className="text-sm font-medium">{m.task}</div><div className="text-xs text-muted">{m.detail}</div></div>
            <div className="flex items-center gap-3"><span className={`flex items-center gap-1 text-xs font-semibold ${S.cls}`}><S.icon className="h-3.5 w-3.5" />{S.label}</span>
              <Button size="sm" variant="outline" onClick={() => { setTask(m); setForm((f) => ({ ...f, odo: "" })); }}>Log service</Button></div>
          </li>); })}</ul>
        {task && (
          <form onSubmit={logService} className="mt-4 grid gap-3 rounded-lg border border-border bg-surface/60 p-4 sm:grid-cols-3" aria-label="Log service">
            <div className="sm:col-span-3 text-sm font-medium">Log: {task.task}</div>
            <div><Label htmlFor="sd">Date</Label><Input id="sd" type="date" required value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} /></div>
            <div><Label htmlFor="so">Odometer km (blank = current)</Label><Input id="so" type="number" min={0} value={form.odo} onChange={(e) => setForm({ ...form, odo: e.target.value })} /></div>
            <div className="flex items-end gap-2"><Button type="submit">Save</Button><Button type="button" variant="outline" onClick={() => setTask(null)}>Cancel</Button></div>
          </form>)}
      </CardContent></Card>
    </>
  );
}
