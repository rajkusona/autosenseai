import { Loader2, Mail, Phone, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { ErrorNote, Logo } from "@/components/Layout";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/form";
import { api } from "@/lib/api";
import { setSession } from "@/lib/auth";
import { cn } from "@/lib/utils";

type Method = "email" | "phone";

/** Two-step login by email or phone number, then a one-time code. TEMPORARY: the server accepts a fixed dev code. */
export default function Login() {
  const [method, setMethod] = useState<Method>("email");
  const [value, setValue] = useState("");
  const [otp, setOtp] = useState("");
  const [step, setStep] = useState<"id" | "otp">("id");
  const [hint, setHint] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function run(fn: () => Promise<void>) {
    setBusy(true); setErr(null);
    try { await fn(); } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  }
  const sendCode = (ev: React.FormEvent) => { ev.preventDefault(); run(async () => { const r = await api.requestOtp(value); setHint(r.message); setStep("otp"); }); };
  const verify = (ev: React.FormEvent) => { ev.preventDefault(); run(async () => { const r = await api.verifyOtp(value, otp); setSession({ token: r.token, identifier: r.identifier, kind: r.kind, expires_at: r.expires_at }); }); };
  const pick = (m: Method) => { setMethod(m); setValue(""); setErr(null); };

  return (
    <div className="grid min-h-full place-items-center p-4">
      <div className="w-full max-w-sm space-y-6 fade-in">
        <div className="flex justify-center"><Logo /></div>
        <Card>
          <CardContent className="pt-5">
            <h1 className="text-lg font-bold tracking-tight">Sign in</h1>
            <p className="mb-4 mt-1 text-xs text-muted">{step === "id" ? "Use your email or phone number to receive a one-time code." : `Enter the code for ${value}.`}</p>
            {step === "id" ? (
              <form onSubmit={sendCode} className="space-y-4">
                <div role="tablist" aria-label="Sign in method" className="grid grid-cols-2 gap-1 rounded-lg border border-border p-1">
                  {([["email", "Email", Mail], ["phone", "Phone", Phone]] as const).map(([m, label, Icon]) => (
                    <button key={m} type="button" role="tab" aria-selected={method === m} onClick={() => pick(m)}
                      className={cn("flex items-center justify-center gap-1.5 rounded-md py-1.5 text-sm font-medium transition-colors", method === m ? "bg-primary/15 text-accent" : "text-muted hover:text-foreground")}>
                      <Icon className="h-4 w-4" aria-hidden /> {label}
                    </button>
                  ))}
                </div>
                {method === "email" ? (
                  <div><Label htmlFor="identifier">Email</Label><Input id="identifier" type="email" autoComplete="email" autoFocus required value={value} onChange={(e) => setValue(e.target.value)} placeholder="you@example.com" /></div>
                ) : (
                  <div><Label htmlFor="identifier">Phone number</Label><Input id="identifier" type="tel" autoComplete="tel" autoFocus required value={value} onChange={(e) => setValue(e.target.value)} placeholder="+1 555 123 4567" pattern="\+?[\d\s().\-]{7,20}" /></div>
                )}
                <ErrorNote message={err} />
                <Button type="submit" className="w-full" disabled={busy}>{busy && <Loader2 className="h-4 w-4 animate-spin" />} Send code</Button>
              </form>
            ) : (
              <form onSubmit={verify} className="space-y-4">
                <div className="flex items-start gap-2 rounded-lg border border-accent/30 bg-accent/10 p-2.5 text-xs" data-testid="otp-hint"><ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden /> {hint}</div>
                <div><Label htmlFor="otp">One-time code</Label><Input id="otp" inputMode="numeric" autoComplete="one-time-code" autoFocus required maxLength={8} pattern="[0-9]{4,8}" value={otp} onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))} className="text-center font-mono text-lg tracking-[0.5em]" /></div>
                <ErrorNote message={err} />
                <Button type="submit" className="w-full" disabled={busy || otp.length < 4}>{busy && <Loader2 className="h-4 w-4 animate-spin" />} Verify and sign in</Button>
                <button type="button" onClick={() => { setStep("id"); setOtp(""); setErr(null); }} className="w-full text-center text-xs text-accent hover:underline">Use a different {method === "email" ? "email" : "number"}</button>
              </form>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
