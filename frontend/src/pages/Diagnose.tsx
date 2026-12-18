import { Loader2, Plus, Stethoscope, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import DiagnosisView from "@/components/DiagnosisView";
import { ErrorNote, PageHeader } from "@/components/Layout";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input, Label, Select, Textarea } from "@/components/ui/form";
import { api } from "@/lib/api";
import type { DiagnosticSession, Vehicle } from "@/lib/types";

const CODE_RE = /^[PBCU][0-3][0-9A-F]{3}$/;
const STEPS = ["Looking up OBD-II codes in the local dataset", "Retrieving matching troubleshooting knowledge", "Asking the local AI model for hypotheses (this can take a minute on CPU)"];

export default function Diagnose() {
  const [params] = useSearchParams();
  const [vehicles, setVehicles] = useState<Vehicle[] | null>(null);
  const [vehicleId, setVehicleId] = useState(params.get("vehicle") ?? "");
  const [symptoms, setSymptoms] = useState("");
  const [obs, setObs] = useState("");
  const [codes, setCodes] = useState<string[]>(params.get("code") ? [params.get("code")!.toUpperCase()] : []);
  const [codeInput, setCodeInput] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [step, setStep] = useState(0);
  const [result, setResult] = useState<DiagnosticSession | null>(null);

  useEffect(() => { api.vehicles().then((v) => { setVehicles(v); if (!vehicleId && v[0]) setVehicleId(String(v[0].id)); }).catch((e) => setErr(e.message)); }, []);
  useEffect(() => { if (!busy) return; const t = setInterval(() => setStep((s) => Math.min(s + 1, STEPS.length - 1)), 1500); return () => clearInterval(t); }, [busy]);

  function addCode() {
    const c = codeInput.trim().toUpperCase();
    if (!c) return;
    if (!CODE_RE.test(c)) return setErr(`'${codeInput}' is not a valid OBD-II code format (example: P0301).`);
    setErr(null);
    if (!codes.includes(c)) setCodes([...codes, c]);
    setCodeInput("");
  }

  async function run(e: React.FormEvent) {
    e.preventDefault();
    const pending = codeInput.trim().toUpperCase();
    const all = pending && CODE_RE.test(pending) && !codes.includes(pending) ? [...codes, pending] : codes;
    if (!vehicleId) return setErr("Select a vehicle first.");
    if (!symptoms.trim() && all.length === 0) return setErr("Describe the symptoms or enter at least one OBD-II code.");
    setErr(null); setBusy(true); setStep(0); setResult(null);
    try {
      setResult(await api.analyze({ vehicle_id: Number(vehicleId), symptoms: symptoms.trim(), codes: all, observations: obs.trim() || undefined }));
      setCodes(all); setCodeInput("");
    } catch (x: any) { setErr(x.message); } finally { setBusy(false); }
  }

  if (vehicles && vehicles.length === 0)
    return <><PageHeader title="Diagnose" /><Card><CardContent className="py-10 text-center text-muted">Register a vehicle first. <Link className="text-accent underline" to="/vehicles">Go to Vehicles</Link></CardContent></Card></>;

  return (
    <>
      <PageHeader title="Diagnose" subtitle="Describe what you notice and add any OBD-II codes. You get verified reference data plus clearly labelled AI hypotheses." />
      <Card><CardContent className="pt-5">
        <form onSubmit={run} className="grid gap-4 md:grid-cols-2" aria-label="Diagnostic form">
          <div><Label htmlFor="vehicle">Vehicle</Label>
            <Select id="vehicle" value={vehicleId} onChange={(e) => setVehicleId(e.target.value)}>
              {(vehicles ?? []).map((v) => <option key={v.id} value={v.id}>{v.year} {v.manufacturer} {v.model}{v.nickname ? ` (${v.nickname})` : ""}</option>)}</Select></div>
          <div><Label htmlFor="code">OBD-II trouble codes</Label>
            <div className="flex gap-2"><Input id="code" value={codeInput} placeholder="P0301" maxLength={5} className="font-mono uppercase"
              onChange={(e) => setCodeInput(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" || e.key === ",") { e.preventDefault(); addCode(); } }} />
              <Button type="button" variant="outline" onClick={addCode} aria-label="Add code"><Plus className="h-4 w-4" /></Button></div>
            {codes.length > 0 && <div className="mt-2 flex flex-wrap gap-1.5">{codes.map((c) => (
              <span key={c} className="inline-flex items-center gap-1 rounded-md border border-accent/30 bg-accent/10 px-2 py-0.5 font-mono text-xs text-accent">{c}
                <button type="button" aria-label={`Remove ${c}`} onClick={() => setCodes(codes.filter((x) => x !== c))} className="cursor-pointer"><X className="h-3 w-3" /></button></span>))}</div>}
          </div>
          <div className="md:col-span-2"><Label htmlFor="symptoms">Symptoms</Label>
            <Textarea id="symptoms" value={symptoms} onChange={(e) => setSymptoms(e.target.value)} maxLength={3000} placeholder="e.g. The engine shakes at idle and hesitates when I accelerate. The check engine light was flashing." /></div>
          <div className="md:col-span-2"><Label htmlFor="obs">Additional observations (optional)</Label>
            <Textarea id="obs" value={obs} onChange={(e) => setObs(e.target.value)} className="min-h-[60px]" maxLength={3000} placeholder="When does it happen? Cold or hot, speed, noises, smells, recent repairs…" /></div>
          <div className="md:col-span-2"><ErrorNote message={err} /></div>
          <div className="md:col-span-2 flex justify-end"><Button type="submit" disabled={busy}>{busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Stethoscope className="h-4 w-4" />} {busy ? "Analyzing…" : "Analyze"}</Button></div>
        </form>
      </CardContent></Card>

      {busy && (
        <Card className="mt-4" role="status"><CardContent className="space-y-2 pt-5">
          {STEPS.map((s, i) => <div key={s} className={`flex items-center gap-2 text-sm ${i <= step ? "text-foreground" : "text-muted/50"}`}>
            {i < step ? <span className="text-sev-low">✓</span> : i === step ? <Loader2 className="h-3.5 w-3.5 animate-spin text-accent" /> : <span className="w-3.5" />}{s}</div>)}
        </CardContent></Card>
      )}
      {result && <div className="mt-4"><DiagnosisView session={result} /></div>}
    </>
  );
}
