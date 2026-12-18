import { AlertCircle, CheckCircle2, OctagonAlert, TriangleAlert } from "lucide-react";
import type { Severity } from "@/lib/types";
import { cn } from "@/lib/utils";

export const SEV_COLOR: Record<Severity, string> = { low: "#0aac23", moderate: "#fbb315", high: "#f18a59", critical: "#dc3c3d" };
const ICON = { low: CheckCircle2, moderate: AlertCircle, high: TriangleAlert, critical: OctagonAlert };

/** Status always ships with icon + text, never color alone. */
export function SeverityBadge({ severity, className }: { severity: Severity; className?: string }) {
  const Icon = ICON[severity];
  const c = SEV_COLOR[severity];
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold capitalize", className)}
      style={{ color: c, borderColor: `${c}66`, background: `${c}1a` }} data-testid="severity-badge">
      <Icon className="h-3.5 w-3.5" aria-hidden /> {severity}
    </span>
  );
}
