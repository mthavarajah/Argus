"use client";

import Link from "next/link";

import { AddressChip } from "@/components/AddressChip";
import { EmptyState } from "@/components/DataState";
import { SeverityBadge } from "@/components/RiskBadge";
import { Skeleton } from "@/components/ui/skeleton";
import { formatAmountWithSymbol, formatRelativeTime, shortenTxHash } from "@/lib/format";
import type { AlertOut } from "@/lib/types";
import { cn } from "cn";

export function AlertsList({
  alerts,
  isLoading,
  compact = false,
}: {
  alerts: AlertOut[] | undefined;
  isLoading: boolean;
  compact?: boolean;
}) {
  if (isLoading) {
    return (
      <div className="space-y-2">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-14 w-full" />
        ))}
      </div>
    );
  }

  if (!alerts || alerts.length === 0) {
    return <EmptyState title="No alerts" description="Sanctions-exposed transfers will show up here." />;
  }

  return (
    <ul className="flex flex-col gap-2">
      {alerts.map((alert) => (
        <li key={alert.id}>
          <Link
            href={`/tx/${alert.tx_hash}`}
            className={cn(
              "border-border bg-surface-1 hover:border-border-strong flex flex-col gap-1.5 rounded-[var(--radius-token)] border p-3 transition-colors",
              alert.reorged && "opacity-50",
            )}
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <SeverityBadge severity={alert.severity} />
                <span className="text-text-faint text-xs">hop {alert.hop}</span>
                {alert.reorged && (
                  <span className="border-border text-text-faint rounded-full border px-1.5 py-0.5 text-[10px] line-through">
                    reorged
                  </span>
                )}
              </div>
              <span className="text-text-faint font-mono text-[11px]">
                {formatRelativeTime(alert.created_at)}
              </span>
            </div>
            {!compact && (
              <div className="text-text-muted flex flex-wrap items-center gap-1.5 text-xs">
                <AddressChip address={alert.sanctioned_address} link={false} />
                <span>→</span>
                <AddressChip address={alert.counterparty} link={false} />
              </div>
            )}
            <div className="text-text-muted flex items-center justify-between font-mono text-xs">
              <span>{shortenTxHash(alert.tx_hash)}</span>
              <span className="tabular-nums-all">
                {formatAmountWithSymbol(alert.amount, alert.token_symbol)}
              </span>
            </div>
          </Link>
        </li>
      ))}
    </ul>
  );
}
