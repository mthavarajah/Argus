import type { LucideIcon } from "lucide-react";

import { cn } from "cn";

interface StatTileProps {
  label: string;
  value: string;
  icon?: LucideIcon;
  sublabel?: string;
  accent?: boolean;
  className?: string;
}

export function StatTile({ label, value, icon: Icon, sublabel, accent, className }: StatTileProps) {
  return (
    <div
      className={cn(
        "border-border bg-surface-1 flex flex-col gap-2 rounded-[var(--radius-token)] border p-4",
        className,
      )}
    >
      <div className="text-text-muted flex items-center justify-between text-xs font-medium">
        <span>{label}</span>
        {Icon && <Icon className="size-3.5" />}
      </div>
      <div
        className={cn(
          "tabular-nums-all font-mono text-2xl leading-none font-semibold",
          accent ? "text-brand" : "text-foreground",
        )}
      >
        {value}
      </div>
      {sublabel && <div className="text-text-faint text-xs">{sublabel}</div>}
    </div>
  );
}
