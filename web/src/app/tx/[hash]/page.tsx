"use client";

import { useQuery, useQueries } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { use } from "react";

import { AddressChip } from "@/components/AddressChip";
import { ErrorState } from "@/components/DataState";
import { FlowSankey } from "@/components/sankey/FlowSankey";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api } from "@/lib/api";
import { formatExactAmount } from "@/lib/format";

interface TxPageProps {
  params: Promise<{ hash: string }>;
}

export default function TxPage({ params }: TxPageProps) {
  const { hash } = use(params);

  const {
    data: flow,
    isLoading,
    isError,
  } = useQuery({
    queryKey: ["tx-flow", hash],
    queryFn: () => api.txFlow(hash),
  });

  const addressIds = (flow?.nodes ?? []).map((n) => n.id).filter((id) => id.startsWith("0x"));
  const categoryQueries = useQueries({
    queries: addressIds.map((id) => ({
      queryKey: ["address-summary-lite", id],
      queryFn: () => api.addressSummary(id),
      staleTime: 60_000,
    })),
  });
  const categoryOf = (id: string) => {
    const idx = addressIds.indexOf(id);
    const data = idx >= 0 ? categoryQueries[idx]?.data : undefined;
    return data?.category ?? (data?.risk === "sanctioned" ? "sanctioned" : "unknown");
  };

  if (isError) return <ErrorState message="Couldn't load this transaction." />;

  return (
    <div className="flex flex-col gap-6">
      <div className="border-border flex flex-col gap-2 border-b pb-6">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-foreground font-mono text-base font-semibold break-all">{hash}</h1>
          <a
            href={`https://etherscan.io/tx/${hash}`}
            target="_blank"
            rel="noreferrer"
            className="text-text-muted hover:text-brand flex items-center gap-1 text-xs"
          >
            Etherscan <ExternalLink className="size-3" />
          </a>
        </div>
      </div>

      {isLoading ? (
        <Skeleton className="h-80 w-full" />
      ) : (
        flow && (
          <div className="border-border bg-surface-1 rounded-[var(--radius-token)] border p-4">
            <FlowSankey nodes={flow.nodes} links={flow.links} categoryOf={categoryOf} />
          </div>
        )
      )}

      {flow && (
        <div>
          <h2 className="text-text-muted mb-3 text-sm font-medium">Decoded transfers</h2>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>From</TableHead>
                <TableHead>To</TableHead>
                <TableHead>Token</TableHead>
                <TableHead className="text-right">Amount</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {flow.links.map((link, i) => (
                <TableRow key={i}>
                  <TableCell>
                    <AddressChip address={link.source} />
                  </TableCell>
                  <TableCell>
                    <AddressChip address={link.target} />
                  </TableCell>
                  <TableCell className="font-mono text-xs">{link.token ?? "ETH"}</TableCell>
                  <TableCell className="tabular-nums-all text-right font-mono text-xs">
                    {formatExactAmount(link.value)}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </div>
  );
}
