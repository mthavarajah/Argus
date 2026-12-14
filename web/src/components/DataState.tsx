import { AlertTriangle, Inbox } from "lucide-react";
import type { LucideIcon } from "lucide-react";

export function EmptyState({
  icon: Icon = Inbox,
  title,
  description,
}: {
  icon?: LucideIcon;
  title: string;
  description?: string;
}) {
  return (
    <div className="border-border flex flex-col items-center justify-center gap-2 rounded-[var(--radius-token)] border border-dashed py-16 text-center">
      <Icon className="text-text-faint size-6" />
      <p className="text-text-muted text-sm font-medium">{title}</p>
      {description && <p className="text-text-faint max-w-sm text-xs">{description}</p>}
    </div>
  );
}

export function ErrorState({ message = "Something went wrong loading this data." }: { message?: string }) {
  return (
    <div className="border-sev-critical/30 bg-sev-critical/5 flex flex-col items-center justify-center gap-2 rounded-[var(--radius-token)] border py-16 text-center">
      <AlertTriangle className="text-sev-critical size-6" />
      <p className="text-sev-critical text-sm font-medium">{message}</p>
    </div>
  );
}
