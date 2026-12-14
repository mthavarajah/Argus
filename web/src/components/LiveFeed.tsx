"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { AddressChip } from "@/components/AddressChip";
import { EmptyState } from "@/components/DataState";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api, API_URL } from "@/lib/api";
import { formatAmountWithSymbol, formatRelativeTime } from "@/lib/format";
import type { TransferOut } from "@/lib/types";
import { cn } from "cn";

const MAX_ROWS = 40;

export function LiveFeed() {
  const {
    data: initial,
    isLoading,
    isError,
  } = useQuery({
    queryKey: ["latest-transfers"],
    queryFn: () => api.latestTransfers(30),
  });

  const [rows, setRows] = useState<TransferOut[]>([]);
  const [paused, setPaused] = useState(false);
  const pausedRef = useRef(false);
  const [freshIds, setFreshIds] = useState<Set<number>>(new Set());
  const seeded = useRef(false);

  useEffect(() => {
    pausedRef.current = paused;
  }, [paused]);

  useEffect(() => {
    if (initial && !seeded.current) {
      setRows(initial);
      seeded.current = true;
    }
  }, [initial]);

  useEffect(() => {
    if (!seeded.current) return;
    const source = new EventSource(`${API_URL}/stream/transfers`);
    source.addEventListener("transfer", (event) => {
      if (pausedRef.current) return;
      const transfer = JSON.parse((event as MessageEvent).data) as TransferOut;
      setRows((prev) => [transfer, ...prev].slice(0, MAX_ROWS));
      setFreshIds((prev) => new Set(prev).add(transfer.id));
      setTimeout(() => {
        setFreshIds((prev) => {
          const next = new Set(prev);
          next.delete(transfer.id);
          return next;
        });
      }, 1200);
    });
    return () => source.close();
  }, [initial]);

  if (isLoading) {
    return (
      <div className="space-y-2">
        {Array.from({ length: 6 }).map((_, i) => (
          <Skeleton key={i} className="h-10 w-full" />
        ))}
      </div>
    );
  }

  if (isError) {
    return <EmptyState title="Couldn't load the live feed" description="The API may still be starting up." />;
  }

  if (rows.length === 0) {
    return (
      <EmptyState
        title="No transfers yet"
        description="Once the indexer catches up, transfers will stream in here."
      />
    );
  }

  return (
    <div onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Time</TableHead>
            <TableHead>Token</TableHead>
            <TableHead>From</TableHead>
            <TableHead>To</TableHead>
            <TableHead className="text-right">Amount</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((t) => (
            <TableRow
              key={t.id}
              className={cn("transition-colors duration-150", freshIds.has(t.id) && "bg-brand/10")}
            >
              <TableCell className="text-text-muted tabular-nums-all font-mono text-xs">
                {formatRelativeTime(t.timestamp)}
              </TableCell>
              <TableCell className="font-mono text-xs">{t.token_symbol ?? "ETH"}</TableCell>
              <TableCell>
                <AddressChip address={t.from_address} />
              </TableCell>
              <TableCell>
                <AddressChip address={t.to_address} />
              </TableCell>
              <TableCell className="tabular-nums-all text-right font-mono text-xs">
                {formatAmountWithSymbol(t.amount, t.token_symbol ?? "ETH")}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}
