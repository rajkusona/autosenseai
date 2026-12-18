import { Search, Stethoscope } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ErrorNote, PageHeader } from "@/components/Layout";
import { SeverityBadge } from "@/components/Severity";
import { Card, CardContent } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/form";
import { api } from "@/lib/api";
import type { ObdCode } from "@/lib/types";
import { cn } from "@/lib/utils";

const Section = ({ title, items }: { title: string; items: string[] }) => items.length === 0 ? null : (
  <div><div className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted">{title}</div>
    <ul className="space-y-1 text-sm">{items.map((i) => <li key={i} className="flex gap-2"><span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-accent" />{i}</li>)}</ul></div>
);

export default function ObdExplorer() {
  const [q, setQ] = useState("");
  const [sev, setSev] = useState("");
  const [data, setData] = useState<{ total: number; items: ObdCode[]; source: string } | null>(null);
  const [sel, setSel] = useState<ObdCode | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    const t = setTimeout(() => api.searchCodes(q, sev).then((d) => { setData(d); setErr(null); setSel((s) => (s && d.items.find((i) => i.code === s.code)) || d.items[0] || null); }).catch((e) => setErr(e.message)), 200);
    return () => clearTimeout(t);
  }, [q, sev]);

  return (
    <>
      <PageHeader title="OBD-II Code Explorer" subtitle="Search generic diagnostic trouble codes by code, symptom, system or cause." />
      <div className="mb-4 flex flex-wrap gap-3">
        <div className="relative min-w-[240px] flex-1"><Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-muted" aria-hidden />
          <Input aria-label="Search codes" className="pl-9" placeholder="Search: P0420, misfire, coolant, rough idle…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        <Select aria-label="Filter by severity" className="w-44" value={sev} onChange={(e) => setSev(e.target.value)}>
          <option value="">All severities</option>{["low", "moderate", "high", "critical"].map((s) => <option key={s} value={s}>{s[0].toUpperCase() + s.slice(1)}</option>)}</Select>
      </div>
      <ErrorNote message={err} />
      {data && <p className="mb-3 text-xs text-muted">{data.total} code{data.total === 1 ? "" : "s"} · Source: {data.source}</p>}
      <div className="grid gap-4 lg:grid-cols-5">
        <Card className="lg:col-span-2"><CardContent className="max-h-[68vh] overflow-y-auto p-2">
          {data?.items.length === 0 && <p className="p-4 text-sm text-muted">No matching code in the local dataset. Codes that are not listed here are never guessed.</p>}
          <ul>{data?.items.map((c) => (
            <li key={c.code}><button onClick={() => setSel(c)} aria-pressed={sel?.code === c.code}
              className={cn("flex w-full cursor-pointer items-center gap-3 rounded-lg px-3 py-2.5 text-left transition-colors hover:bg-white/5", sel?.code === c.code && "bg-primary/15")}>
              <span className="w-14 shrink-0 font-mono text-sm font-medium text-accent">{c.code}</span><span className="min-w-0 flex-1 truncate text-sm">{c.title}</span></button></li>))}</ul>
        </CardContent></Card>
        <Card className="lg:col-span-3 self-start">
          {sel ? (
            <CardContent className="space-y-4 pt-5" data-testid="code-detail">
              <div className="flex flex-wrap items-center gap-2"><span className="font-mono text-2xl font-bold text-accent">{sel.code}</span><SeverityBadge severity={sel.severity} /></div>
              <div><div className="text-lg font-semibold">{sel.title}</div><div className="text-xs text-muted">System: {sel.system}</div></div>
              {sel.safety && <div role="alert" className="rounded-lg border border-sev-critical/40 bg-sev-critical/10 p-3 text-sm text-sev-high">{sel.safety}</div>}
              <Section title="Common symptoms" items={sel.symptoms} /><Section title="Possible causes" items={sel.causes} /><Section title="Inspection recommendations" items={sel.inspection} />
              <Link to={`/diagnose?code=${sel.code}`} className="inline-flex items-center gap-2 text-sm text-accent hover:underline"><Stethoscope className="h-4 w-4" /> Diagnose with this code</Link>
            </CardContent>) : <CardContent className="py-12 text-center text-sm text-muted">Select a code to see details.</CardContent>}
        </Card>
      </div>
    </>
  );
}
