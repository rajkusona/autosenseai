import { cn } from "@/lib/utils";
import type { HTMLAttributes } from "react";

export const Badge = ({ className, ...p }: HTMLAttributes<HTMLSpanElement>) => (
  <span className={cn("inline-flex items-center gap-1 rounded-full border border-border bg-white/5 px-2.5 py-0.5 text-xs font-medium", className)} {...p} />
);
