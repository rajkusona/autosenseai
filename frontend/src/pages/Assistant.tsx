import { Bot, Database, Loader2, MessageSquarePlus, Send, Trash2, User } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { PageHeader, ErrorNote } from "@/components/Layout";
import { RichText } from "@/components/RichText";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Select, Textarea } from "@/components/ui/form";
import { api, streamChat } from "@/lib/api";
import type { ChatMessage, Conversation, Vehicle } from "@/lib/types";
import { cn } from "@/lib/utils";

const SUGGESTIONS = ["What does code P0420 mean?", "My car shakes at idle. What could cause it?", "Why do my brakes squeal?", "Is it safe to drive with the check engine light on?"];

export default function Assistant() {
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [vehicleId, setVehicleId] = useState("");
  const [convs, setConvs] = useState<Conversation[]>([]);
  const [cid, setCid] = useState<number | null>(null);
  const [msgs, setMsgs] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const end = useRef<HTMLDivElement>(null);

  const loadConvs = () => api.conversations().then(setConvs).catch(() => {});
  useEffect(() => { api.vehicles().then(setVehicles).catch(() => {}); loadConvs(); }, []);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [msgs]);

  async function open(id: number) {
    try { const c = await api.conversation(id); setCid(id); setMsgs(c.messages); setErr(null); } catch (e: any) { setErr(e.message); }
  }
  async function remove(id: number) {
    await api.deleteConversation(id).catch(() => {});
    if (cid === id) { setCid(null); setMsgs([]); }
    loadConvs();
  }

  async function send(text: string) {
    const message = text.trim();
    if (!message || busy) return;
    setErr(null); setBusy(true); setInput("");
    const aid = `a-${Date.now()}`;
    setMsgs((m) => [...m, { id: `u-${Date.now()}`, role: "user", content: message }, { id: aid, role: "assistant", content: "" }]);
    try {
      let newId = cid;
      const done = await streamChat({ message, conversation_id: cid, vehicle_id: vehicleId ? Number(vehicleId) : null }, {
        onMeta: (m) => { newId = m.conversation_id; setMsgs((all) => all.map((x) => x.id === aid ? { ...x, sources: m.sources } : x)); },
        onToken: (t) => setMsgs((all) => all.map((x) => x.id === aid ? { ...x, content: x.content + t } : x)),
      });
      if (done.status === "interrupted") setErr(done.message);
      setCid(newId); loadConvs();
    } catch (e: any) {
      setMsgs((all) => all.filter((x) => x.id !== aid));
      setErr(e.message);
    } finally { setBusy(false); }
  }

  return (
    <>
      <PageHeader title="AI Mechanic" subtitle="Ask in plain language. Answers use verified local references where available and follow up on earlier messages.">
        <Select aria-label="Vehicle context" className="w-56" value={vehicleId} onChange={(e) => setVehicleId(e.target.value)}>
          <option value="">No vehicle selected</option>{vehicles.map((v) => <option key={v.id} value={v.id}>{v.year} {v.manufacturer} {v.model}</option>)}</Select>
      </PageHeader>
      <div className="grid gap-4 lg:grid-cols-[220px_1fr]">
        <Card className="max-h-[70vh] self-start overflow-y-auto p-2">
          <Button variant="outline" size="sm" className="mb-2 w-full" onClick={() => { setCid(null); setMsgs([]); setErr(null); }}><MessageSquarePlus className="h-4 w-4" /> New chat</Button>
          {convs.length === 0 && <p className="p-2 text-xs text-muted">No saved conversations.</p>}
          {convs.map((c) => (
            <div key={c.id} className={cn("group flex items-center rounded-lg", cid === c.id && "bg-primary/15")}>
              <button onClick={() => open(c.id)} className="min-w-0 flex-1 cursor-pointer truncate px-2 py-2 text-left text-sm hover:text-accent">{c.title}</button>
              <button aria-label={`Delete conversation ${c.title}`} onClick={() => remove(c.id)} className="cursor-pointer px-2 text-muted opacity-0 hover:text-sev-critical focus:opacity-100 group-hover:opacity-100"><Trash2 className="h-3.5 w-3.5" /></button>
            </div>))}
        </Card>

        <Card className="flex h-[70vh] flex-col">
          <div className="flex-1 space-y-4 overflow-y-auto p-5" aria-live="polite">
            {msgs.length === 0 && (
              <div className="grid h-full place-items-center text-center"><div>
                <div className="mx-auto mb-3 grid h-12 w-12 place-items-center rounded-2xl bg-gradient-to-br from-primary to-accent text-slate-950"><Bot className="h-6 w-6" /></div>
                <p className="text-sm text-muted">Ask anything about your vehicle.</p>
                <div className="mt-4 flex flex-wrap justify-center gap-2">{SUGGESTIONS.map((s) => (
                  <button key={s} onClick={() => send(s)} className="cursor-pointer rounded-full border border-border px-3 py-1.5 text-xs text-muted transition-colors hover:border-accent/50 hover:text-foreground">{s}</button>))}</div>
              </div></div>)}
            {msgs.map((m) => (
              <div key={m.id} className={cn("flex gap-3", m.role === "user" && "flex-row-reverse")}>
                <div className={cn("grid h-8 w-8 shrink-0 place-items-center rounded-full", m.role === "user" ? "bg-primary/20 text-primary" : "bg-accent/15 text-accent")}>{m.role === "user" ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}</div>
                <div className={cn("max-w-[85%] rounded-2xl px-4 py-2.5 text-sm", m.role === "user" ? "bg-primary/20" : "border border-border bg-surface/70")}>
                  {m.role === "assistant" && m.content === "" ? <span className="flex items-center gap-2 text-muted"><Loader2 className="h-3.5 w-3.5 animate-spin" /> Thinking locally…</span> : <RichText text={m.content} />}
                  {m.sources && m.sources.length > 0 && (
                    <div className="mt-2 flex flex-wrap items-center gap-1.5 border-t border-border pt-2 text-[11px] text-muted"><Database className="h-3 w-3" /> Verified sources:
                      {m.sources.map((s) => <span key={s.id} className="rounded bg-white/5 px-1.5 py-0.5">{s.kind === "obd_dataset" ? s.id : s.title}</span>)}</div>)}
                  {m.ai_mode === "fallback" && <div className="mt-2 text-[11px] text-sev-moderate">AI offline: showing verified reference only.</div>}
                </div>
              </div>))}
            <div ref={end} />
          </div>
          <div className="border-t border-border p-3">
            <ErrorNote message={err} />
            <form onSubmit={(e) => { e.preventDefault(); send(input); }} className="mt-1 flex items-end gap-2">
              <Textarea aria-label="Message" value={input} onChange={(e) => setInput(e.target.value)} maxLength={2000} rows={1} className="min-h-10 flex-1 resize-none"
                placeholder="Ask a question or a follow-up…" onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(input); } }} />
              <Button type="submit" size="icon" disabled={busy || !input.trim()} aria-label="Send">{busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}</Button>
            </form>
            <p className="mt-2 text-[11px] text-muted">Preliminary guidance generated by a local model. Not a confirmed diagnosis; have safety-critical issues inspected by a professional.</p>
          </div>
        </Card>
      </div>
    </>
  );
}
