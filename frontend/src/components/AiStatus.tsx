import { Bot, FlaskConical, WifiOff } from "lucide-react";
import type { AiStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

export function AiStatusBadge({ ai, className }: { ai: AiStatus; className?: string }) {
  const mock = ai.mode === "mock";
  const down = ai.status === "unavailable";
  const Icon = mock ? FlaskConical : down ? WifiOff : Bot;
  const label = mock ? "MOCK MODE (test data, not real AI)" : down ? "Local AI offline" : `Local AI: ${ai.model}`;
  const tone = mock ? "text-sev-moderate border-sev-moderate/40 bg-sev-moderate/10" : down ? "text-sev-high border-sev-high/40 bg-sev-high/10" : "text-accent border-accent/30 bg-accent/10";
  return (
    <span title={ai.message} className={cn("inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium", tone, className)} data-testid="ai-status">
      <Icon className="h-3.5 w-3.5" aria-hidden /> {label}
    </span>
  );
}
