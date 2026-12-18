import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input, Label, Select } from "@/components/ui/form";
import type { FuelType, Transmission, Vehicle, VehicleInput } from "@/lib/types";

export const FUELS: FuelType[] = ["petrol", "diesel", "hybrid", "electric", "lpg", "cng"];
export const TRANSMISSIONS: Transmission[] = ["manual", "automatic", "cvt", "dct"];

export function VehicleForm({ initial, onSubmit, onCancel, busy }: {
  initial?: Vehicle; onSubmit: (v: VehicleInput) => void; onCancel?: () => void; busy?: boolean;
}) {
  const [f, setF] = useState({
    manufacturer: initial?.manufacturer ?? "", model: initial?.model ?? "", year: String(initial?.year ?? new Date().getFullYear()),
    fuel_type: initial?.fuel_type ?? "petrol", transmission: initial?.transmission ?? "manual",
    engine_capacity_cc: initial?.engine_capacity_cc ? String(initial.engine_capacity_cc) : "", odometer_km: String(initial?.odometer_km ?? ""),
    nickname: initial?.nickname ?? "",
  });
  const [err, setErr] = useState<string | null>(null);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF((p) => ({ ...p, [k]: e.target.value }));

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const year = Number(f.year), odo = Number(f.odometer_km);
    if (!f.manufacturer.trim() || !f.model.trim()) return setErr("Manufacturer and model are required.");
    if (!Number.isInteger(year) || year < 1980 || year > new Date().getFullYear() + 1) return setErr("Enter a valid manufacturing year (1980 onwards).");
    if (f.odometer_km === "" || !Number.isFinite(odo) || odo < 0) return setErr("Enter the odometer reading in km (0 or more).");
    if (f.fuel_type !== "electric" && f.engine_capacity_cc && (Number(f.engine_capacity_cc) < 50 || Number(f.engine_capacity_cc) > 10000)) return setErr("Engine capacity must be between 50 and 10000 cc.");
    setErr(null);
    onSubmit({
      manufacturer: f.manufacturer.trim(), model: f.model.trim(), year, fuel_type: f.fuel_type as FuelType, transmission: f.transmission as Transmission,
      engine_capacity_cc: f.fuel_type === "electric" || !f.engine_capacity_cc ? null : Number(f.engine_capacity_cc), odometer_km: Math.round(odo),
      nickname: f.nickname.trim() || null,
    });
  }

  return (
    <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2" aria-label="Vehicle form">
      <div><Label htmlFor="manufacturer">Manufacturer</Label><Input id="manufacturer" value={f.manufacturer} onChange={set("manufacturer")} placeholder="Toyota" /></div>
      <div><Label htmlFor="model">Model</Label><Input id="model" value={f.model} onChange={set("model")} placeholder="Corolla" /></div>
      <div><Label htmlFor="year">Manufacturing year</Label><Input id="year" type="number" value={f.year} onChange={set("year")} /></div>
      <div><Label htmlFor="odometer">Odometer (km)</Label><Input id="odometer" type="number" value={f.odometer_km} onChange={set("odometer_km")} placeholder="84500" /></div>
      <div><Label htmlFor="fuel">Fuel type</Label><Select id="fuel" value={f.fuel_type} onChange={set("fuel_type")}>{FUELS.map((x) => <option key={x} value={x}>{x[0].toUpperCase() + x.slice(1)}</option>)}</Select></div>
      <div><Label htmlFor="trans">Transmission</Label><Select id="trans" value={f.transmission} onChange={set("transmission")}>{TRANSMISSIONS.map((x) => <option key={x} value={x}>{x.length <= 3 ? x.toUpperCase() : x[0].toUpperCase() + x.slice(1)}</option>)}</Select></div>
      <div><Label htmlFor="cc">Engine capacity (cc)</Label><Input id="cc" type="number" value={f.engine_capacity_cc} disabled={f.fuel_type === "electric"} onChange={set("engine_capacity_cc")} placeholder={f.fuel_type === "electric" ? "Not applicable" : "1798"} /></div>
      <div><Label htmlFor="nick">Nickname (optional)</Label><Input id="nick" value={f.nickname} onChange={set("nickname")} placeholder="Daily commuter" /></div>
      {err && <div role="alert" className="text-sm text-sev-high sm:col-span-2">{err}</div>}
      <div className="flex justify-end gap-2 sm:col-span-2">
        {onCancel && <Button type="button" variant="outline" onClick={onCancel}>Cancel</Button>}
        <Button type="submit" disabled={busy}>{initial ? "Save changes" : "Add vehicle"}</Button>
      </div>
    </form>
  );
}
