import { Car, Gauge, Pencil, Plus, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ErrorNote, PageHeader } from "@/components/Layout";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { VehicleForm } from "@/components/VehicleForm";
import { api } from "@/lib/api";
import type { Vehicle, VehicleInput } from "@/lib/types";

export default function Vehicles() {
  const [items, setItems] = useState<Vehicle[] | null>(null);
  const [editing, setEditing] = useState<Vehicle | "new" | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const load = () => api.vehicles().then(setItems).catch((e) => setErr(e.message));
  useEffect(() => { load(); }, []);

  async function save(v: VehicleInput) {
    setBusy(true); setErr(null);
    try {
      if (editing && editing !== "new") await api.updateVehicle(editing.id, v); else await api.createVehicle(v);
      setEditing(null); await load();
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }
  async function remove(v: Vehicle) {
    if (!confirm(`Delete ${v.year} ${v.manufacturer} ${v.model} and all of its diagnostic history?`)) return;
    try { await api.deleteVehicle(v.id); await load(); } catch (e: any) { setErr(e.message); }
  }

  return (
    <>
      <PageHeader title="Vehicles" subtitle="Register and manage the vehicles you diagnose.">
        {!editing && <Button onClick={() => setEditing("new")}><Plus className="h-4 w-4" /> Add vehicle</Button>}
      </PageHeader>
      <ErrorNote message={err} />
      {editing && (
        <Card className="mb-4"><CardContent className="pt-5">
          <h2 className="mb-4 font-semibold">{editing === "new" ? "Register a vehicle" : "Edit vehicle"}</h2>
          <VehicleForm initial={editing === "new" ? undefined : editing} onSubmit={save} onCancel={() => setEditing(null)} busy={busy} />
        </CardContent></Card>
      )}
      {items === null ? <div className="text-muted" role="status">Loading…</div> : items.length === 0 ? (
        <Card><CardContent className="py-12 text-center text-muted"><Car className="mx-auto mb-3 h-10 w-10 opacity-50" />No vehicles yet. Add one to start diagnosing.</CardContent></Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {items.map((v) => (
            <Card key={v.id} className="transition-colors hover:border-accent/40"><CardContent className="pt-5">
              <div className="flex items-start justify-between gap-2">
                <div><div className="text-xs text-muted">{v.nickname || `${v.year}`}</div><div className="text-lg font-semibold leading-tight">{v.manufacturer} {v.model}</div></div>
                <div className="flex"><Button size="icon" variant="ghost" aria-label={`Edit ${v.model}`} onClick={() => setEditing(v)}><Pencil className="h-4 w-4" /></Button>
                  <Button size="icon" variant="ghost" aria-label={`Delete ${v.model}`} onClick={() => remove(v)}><Trash2 className="h-4 w-4" /></Button></div>
              </div>
              <div className="mt-3 flex flex-wrap gap-1.5">
                <Badge>{v.year}</Badge><Badge className="capitalize">{v.fuel_type}</Badge><Badge className="uppercase">{v.transmission}</Badge>
                {v.engine_capacity_cc && <Badge>{(v.engine_capacity_cc / 1000).toFixed(1)} L</Badge>}
              </div>
              <div className="mt-3 flex items-center gap-2 text-sm text-muted"><Gauge className="h-4 w-4" />{v.odometer_km.toLocaleString()} km</div>
              <Button asChild variant="outline" size="sm" className="mt-4 w-full"><Link to={`/vehicles/${v.id}`}>Health &amp; maintenance</Link></Button>
            </CardContent></Card>
          ))}
        </div>
      )}
    </>
  );
}
