"use client";

import { useQuery } from "@tanstack/react-query";
import { Check, Copy, ExternalLink } from "lucide-react";
import { use, useState } from "react";

import { AddressChip } from "@/components/AddressChip";
import { ErrorState } from "@/components/DataState";
import { AddressGraph } from "@/components/graph/AddressGraph";
import { CategoryBadge, RiskBadge } from "@/components/RiskBadge";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api } from "@/lib/api";
import { formatAmountWithSymbol, formatTimestamp } from "@/lib/format";

interface AddressPageProps {
  params: Promise<{ address: string }>;
}

export default function AddressPage({ params }: AddressPageProps) {
  const { address } = use(params);
  const [selectedNode, setSelectedNode] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const {
    data: summary,
    isLoading,
    isError,
  } = useQuery({
    queryKey: ["address-summary", address],
    queryFn: () => api.addressSummary(address),
  });

  const { data: selectedSummary } = useQuery({
    queryKey: ["address-summary", selectedNode],
    queryFn: () => api.addressSummary(selectedNode as string),
    enabled: !!selectedNode && selectedNode !== address,
  });

  async function copyAddress() {
    await navigator.clipboard.writeText(address);
    setCopied(true);
    setTimeout(() => setCopied(false), 1200);
  }

  if (isError) {
    return <ErrorState message="Couldn't load this address. The API may still be starting up." />;
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="border-border flex flex-col gap-3 border-b pb-6">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-foreground font-mono text-lg font-semibold break-all">{address}</h1>
          <button onClick={copyAddress} className="text-text-muted hover:text-foreground" aria-label="Copy">
            {copied ? <Check className="size-4" /> : <Copy className="size-4" />}
          </button>
          <a
            href={`https://etherscan.io/address/${address}`}
            target="_blank"
            rel="noreferrer"
            className="text-text-muted hover:text-brand flex items-center gap-1 text-xs"
          >
            Etherscan <ExternalLink className="size-3" />
          </a>
        </div>
        {isLoading ? (
          <Skeleton className="h-6 w-64" />
        ) : (
          summary && (
            <div className="text-text-muted flex flex-wrap items-center gap-3 text-xs">
              <RiskBadge risk={summary.risk} />
              {summary.category && <CategoryBadge category={summary.category} />}
              {summary.label && <span>{summary.label}</span>}
              <span>·</span>
              <span>First seen {summary.first_seen ? formatTimestamp(summary.first_seen) : "—"}</span>
              <span>·</span>
              <span>Last seen {summary.last_seen ? formatTimestamp(summary.last_seen) : "—"}</span>
              <span>·</span>
              <span>{summary.counterparty_count} counterparties</span>
            </div>
          )
        )}
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[1fr_360px]">
        <AddressGraph address={address} onSelectNode={setSelectedNode} />

        <aside className="border-border bg-surface-1 flex flex-col gap-4 rounded-[var(--radius-token)] border p-4">
          <h2 className="text-foreground text-sm font-medium">Selected node</h2>
          {!selectedNode && (
            <p className="text-text-faint text-xs">Click a node in the graph to inspect it.</p>
          )}
          {selectedNode && selectedNode === address && (
            <p className="text-text-muted text-xs">This is the address you&apos;re investigating.</p>
          )}
          {selectedNode && selectedNode !== address && (
            <div className="flex flex-col gap-2">
              <AddressChip address={selectedNode} />
              {selectedSummary ? (
                <div className="text-text-muted flex flex-col gap-1.5 text-xs">
                  <div className="flex items-center gap-2">
                    <RiskBadge risk={selectedSummary.risk} />
                    {selectedSummary.category && <CategoryBadge category={selectedSummary.category} />}
                  </div>
                  <div>{selectedSummary.counterparty_count} counterparties</div>
                  {selectedSummary.token_totals.slice(0, 3).map((t) => (
                    <div key={t.token_symbol} className="tabular-nums-all flex justify-between font-mono">
                      <span>{t.token_symbol}</span>
                      <span>
                        in {formatAmountWithSymbol(t.total_in, "")} / out{" "}
                        {formatAmountWithSymbol(t.total_out, "")}
                      </span>
                    </div>
                  ))}
                </div>
              ) : (
                <Skeleton className="h-16 w-full" />
              )}
            </div>
          )}
        </aside>
      </div>

      <Tabs defaultValue="transfers">
        <TabsList>
          <TabsTrigger value="transfers">Transfers</TabsTrigger>
          <TabsTrigger value="totals">Token totals</TabsTrigger>
        </TabsList>
        <TabsContent value="transfers">
          <AddressTransfersTable address={address} />
        </TabsContent>
        <TabsContent value="totals">
          <TokenTotalsTable summary={summary} isLoading={isLoading} />
        </TabsContent>
      </Tabs>
    </div>
  );
}

function AddressTransfersTable({ address }: { address: string }) {
  const [cursor, setCursor] = useState<string | undefined>(undefined);
  const [cursorStack, setCursorStack] = useState<(string | undefined)[]>([]);

  const { data, isLoading } = useQuery({
    queryKey: ["address-transfers", address, cursor],
    queryFn: () => api.addressTransfers(address, 25, cursor),
  });

  if (isLoading) {
    return (
      <div className="space-y-2 pt-3">
        {Array.from({ length: 5 }).map((_, i) => (
          <Skeleton key={i} className="h-10 w-full" />
        ))}
      </div>
    );
  }

  if (!data || data.items.length === 0) {
    return <p className="text-text-muted pt-6 text-sm">No transfers found for this address.</p>;
  }

  return (
    <div className="flex flex-col gap-3 pt-3">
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
          {data.items.map((t) => (
            <TableRow key={t.id}>
              <TableCell className="text-text-muted font-mono text-xs">
                {formatTimestamp(t.timestamp)}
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
      <div className="flex justify-end gap-2">
        <button
          disabled={cursorStack.length === 0}
          onClick={() => {
            const prev = [...cursorStack];
            const last = prev.pop();
            setCursorStack(prev);
            setCursor(last);
          }}
          className="border-border text-text-muted rounded-md border px-2 py-1 text-xs disabled:opacity-40"
        >
          Previous
        </button>
        <button
          disabled={!data.next_cursor}
          onClick={() => {
            if (data.next_cursor) {
              setCursorStack((s) => [...s, cursor]);
              setCursor(data.next_cursor);
            }
          }}
          className="border-border text-text-muted rounded-md border px-2 py-1 text-xs disabled:opacity-40"
        >
          Next
        </button>
      </div>
    </div>
  );
}

function TokenTotalsTable({
  summary,
  isLoading,
}: {
  summary: Awaited<ReturnType<typeof api.addressSummary>> | undefined;
  isLoading: boolean;
}) {
  if (isLoading) return <Skeleton className="mt-3 h-24 w-full" />;
  if (!summary || summary.token_totals.length === 0) {
    return <p className="text-text-muted pt-6 text-sm">No token activity recorded.</p>;
  }
  return (
    <Table className="mt-3">
      <TableHeader>
        <TableRow>
          <TableHead>Token</TableHead>
          <TableHead className="text-right">Total in</TableHead>
          <TableHead className="text-right">Total out</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {summary.token_totals.map((t) => (
          <TableRow key={t.token_symbol}>
            <TableCell className="font-mono text-xs">{t.token_symbol}</TableCell>
            <TableCell className="tabular-nums-all text-right font-mono text-xs">
              {formatAmountWithSymbol(t.total_in, "")}
            </TableCell>
            <TableCell className="tabular-nums-all text-right font-mono text-xs">
              {formatAmountWithSymbol(t.total_out, "")}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
