import { cn } from "cn";

import {
  CATEGORY_LABEL,
  categoryColorVar,
  cssVar,
  RISK_LABEL,
  riskColorVar,
  severityColorVar,
} from "@/lib/colors";
import type { RiskLevel, Severity } from "@/lib/types";

export function RiskBadge({ risk, className }: { risk: RiskLevel; className?: string }) {
  const color = cssVar(riskColorVar(risk));
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap",
        className,
      )}
      style={{ backgroundColor: `color-mix(in srgb, ${color} 15%, transparent)`, color }}
    >
      {RISK_LABEL[risk]}
    </span>
  );
}

export function CategoryBadge({ category, className }: { category: string; className?: string }) {
  const color = cssVar(categoryColorVar(category));
  const label = CATEGORY_LABEL[category] ?? category;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap",
        className,
      )}
      style={{ backgroundColor: `color-mix(in srgb, ${color} 15%, transparent)`, color }}
    >
      {label}
    </span>
  );
}

export function SeverityBadge({ severity, className }: { severity: Severity; className?: string }) {
  const color = cssVar(severityColorVar(severity));
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap capitalize",
        className,
      )}
      style={{ backgroundColor: `color-mix(in srgb, ${color} 15%, transparent)`, color }}
    >
      {severity}
    </span>
  );
}
