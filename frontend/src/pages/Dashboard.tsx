import { AlertTriangle, CalendarClock, Car, Repeat, Stethoscope, Activity } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AiStatusBadge } from "@/components/AiStatus";
import { ErrorNote, PageHeader } from "@/components/Layout";
import { SeverityBadge, SEV_COLOR } from "@/components/Severity";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import type { Dashboard as D, Severity } from "@/lib/types";
import { fmtDateTime } from "@/lib/utils";

const SEVS: Severity[] = ["low", "moderate", "high", "critical"];
const TIP = { background: "#0d1424", border: "1px solid #1f2b44", borderRadius: 8, fontSize: 12, color: "#e6edf7" };

function Stat({ icon: Icon, label, value, tone }: { icon: typeof Car; label: string; value: number; tone: string }) {
  return (
    <Card><CardContent className="flex items-center gap-4 pt-5">
      <div className="grid h-11 w-11 place-items-center rounded-xl" style={{ background: `${tone}22`, color: tone }}><Icon className="h-5 w-5" aria-hidden /></div>
      <div><div className="text-2xl font-bold tabular-nums">{value}</div><div className="text-xs text-muted">{label}</div></div>
    </CardContent></Card>
  );
}

export default function Dashboard() {
  const [d, setD] = useState<D | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { api.dashboard().then(setD).catch((e) => setErr(e.message)); }, []);

  if (err) return <ErrorNote message={err} />;
  if (!d) return <div className="text-muted" role="status">Loading dashboard…</div>;

  const dist = SEVS.map((s) => ({ name: s, value: d.severity_distribution[s] }));
  const trend = d.trend.map((t) => ({ ...t, label: t.date.slice(5) }));

  return (
    <>
      <PageHeader title="Dashboard" subtitle="Your fleet at a glance: findings, trends and upcoming maintenance.">
        <AiStatusBadge ai={d.ai} />
        <Button asChild><Link to="/diagnose"><Stethoscope className="h-4 w-4" /> New diagnosis</Link></Button>
      </PageHeader>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat icon={Car} label="Registered vehicles" value={d.vehicles} tone="#22d3ee" />
        <Stat icon={Activity} label="Diagnostic sessions" value={d.sessions} tone="#338ced" />
        <Stat icon={AlertTriangle} label="High / critical findings" value={d.high_or_critical} tone={SEV_COLOR.high} />
        <Stat icon={Repeat} label="Recurring problems" value={d.recurring_problems} tone="#9887ef" />
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-5">
        <Card className="lg:col-span-3">
          <CardHeader><CardTitle>Diagnostic trend (last 30 days)</CardTitle><CardDescription>Sessions per day, with high and critical findings shown separately.</CardDescription></CardHeader>
          <CardContent className="h-64" aria-label="Line chart of diagnostic sessions per day over the last 30 days">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trend} margin={{ left: -20, right: 8, top: 8 }}>
                <CartesianGrid stroke="#303030" strokeOpacity={0.6} vertical={false} />
                <XAxis dataKey="label" tick={{ fill: "#9c9c9c", fontSize: 11 }} tickLine={false} axisLine={{ stroke: "#474747" }} interval={4} />
                <YAxis allowDecimals={false} tick={{ fill: "#9c9c9c", fontSize: 11 }} tickLine={false} axisLine={false} />
                <Tooltip contentStyle={TIP} cursor={{ stroke: "#474747" }} />
                <Legend wrapperStyle={{ fontSize: 12, color: "#9c9c9c" }} iconType="plainline" />
                <Line isAnimationActive={false} type="monotone" dataKey="sessions" name="All sessions" stroke="#338ced" strokeWidth={2} dot={false} activeDot={{ r: 5, stroke: "#0d1424", strokeWidth: 2 }} />
                <Line isAnimationActive={false} type="monotone" dataKey="high_or_critical" name="High / critical" stroke="#e76624" strokeWidth={2} dot={false} activeDot={{ r: 5, stroke: "#0d1424", strokeWidth: 2 }} />
              </LineChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader><CardTitle>Severity distribution</CardTitle><CardDescription>Rule-based severity of all sessions.</CardDescription></CardHeader>
          <CardContent className="h-64" aria-label="Bar chart of sessions by severity">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dist} layout="vertical" margin={{ left: 8, right: 24 }}>
                <XAxis type="number" allowDecimals={false} hide />
                <YAxis type="category" dataKey="name" tick={{ fill: "#e6edf7", fontSize: 12 }} tickLine={false} axisLine={false} width={72} tickFormatter={(v: string) => v[0].toUpperCase() + v.slice(1)} />
                <Tooltip contentStyle={TIP} cursor={{ fill: "#ffffff0d" }} />
                <Bar isAnimationActive={false} dataKey="value" name="Sessions" radius={[0, 4, 4, 0]} barSize={22} label={{ position: "right", fill: "#e6edf7", fontSize: 12 }}>
                  {dist.map((x) => <Cell key={x.name} fill={SEV_COLOR[x.name]} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Recent findings</CardTitle></CardHeader>
          <CardContent>
            {d.recent.length === 0 ? <p className="text-sm text-muted">No diagnostics yet. <Link className="text-accent underline" to="/diagnose">Run your first one.</Link></p> : (
              <ul className="divide-y divide-border">
                {d.recent.map((s) => (
                  <li key={s.id}><Link to={`/history/${s.id}`} className="flex items-center justify-between gap-3 rounded px-1 py-2.5 hover:bg-white/5">
                    <div className="min-w-0"><div className="truncate text-sm font-medium">{s.symptoms || `Codes: ${s.codes.join(", ")}`}</div>
                      <div className="text-xs text-muted">{s.vehicle_label} · {fmtDateTime(s.created_at)}{s.codes.length > 0 && ` · ${s.codes.join(", ")}`}</div></div>
                    <SeverityBadge severity={s.severity} />
                  </Link></li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle className="flex items-center gap-2"><CalendarClock className="h-4 w-4 text-accent" /> Maintenance reminders</CardTitle>
            <CardDescription>Generic guide intervals. Always follow your owner's manual.</CardDescription></CardHeader>
          <CardContent>
            {d.reminders.length === 0 ? <p className="text-sm text-muted">Nothing due. Log services on a vehicle's page to track reminders.</p> : (
              <ul className="divide-y divide-border">{d.reminders.map((m, i) => (
                <li key={i} className="py-2.5"><div className="flex items-center justify-between gap-2"><span className="text-sm font-medium">{m.task}</span>
                  <span className={m.status === "overdue" ? "text-xs font-semibold text-sev-critical" : "text-xs font-semibold text-sev-moderate"}>{m.status === "overdue" ? "Overdue" : "Due soon"}</span></div>
                  <div className="text-xs text-muted">{m.vehicle_label} · {m.detail}</div></li>))}</ul>
            )}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
