"use client";

import { useQuery } from "@tanstack/react-query";
import { Activity, Blocks, Gauge, Sparkles } from "lucide-react";
import Link from "next/link";

import { AlertsList } from "@/components/AlertsList";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { LiveFeed } from "@/components/LiveFeed";
import { StatTile } from "@/components/StatTile";
import { api } from "@/lib/api";
import { formatBlockNumber } from "@/lib/format";

const DEMO_ADDRESS = "0xF977814e90dA44bFA03b6295A0616a897441aceC";
const DEMO_TX = "0x5f26fdccd16d844459d9d9c353c638e2ddac90b1027b0a64a55fd94a88d1042c";

export default function DashboardPage() {
  const { data: stats } = useQuery({
    queryKey: ["dashboard-stats"],
    queryFn: () => api.stats(),
    refetchInterval: 5000,
  });
  const { data: alerts, isLoading: alertsLoading } = useQuery({
    queryKey: ["dashboard-alerts"],
    queryFn: () => api.alerts(undefined, 5),
    refetchInterval: 10000,
  });

  return (
    <div className="flex flex-col gap-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile
          label="Head block"
          value={stats ? formatBlockNumber(stats.head_block) : "—"}
          icon={Blocks}
          accent
        />
        <StatTile
          label="Indexer lag"
          value={stats ? `${stats.lag_blocks} blocks` : "—"}
          icon={Gauge}
          sublabel={stats ? `${stats.blocks_per_sec.toFixed(1)} blocks/sec` : undefined}
        />
        <StatTile
          label="Transfers (24h)"
          value={stats ? formatBlockNumber(stats.transfers_24h) : "—"}
          icon={Sparkles}
        />
        <StatTile
          label="Open alerts"
          value={stats ? formatBlockNumber(stats.alerts_24h) : "—"}
          icon={Activity}
        />
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="text-text-muted text-sm font-medium">Live transfers</CardTitle>
          </CardHeader>
          <CardContent>
            <LiveFeed />
          </CardContent>
        </Card>

        <div className="flex flex-col gap-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-text-muted text-sm font-medium">Latest alerts</CardTitle>
            </CardHeader>
            <CardContent>
              <AlertsList alerts={alerts} isLoading={alertsLoading} compact />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-text-muted text-sm font-medium">Indexer health</CardTitle>
            </CardHeader>
            <CardContent className="text-text-muted flex flex-col gap-2 font-mono text-xs">
              <Row label="Blocks/sec" value={stats ? stats.blocks_per_sec.toFixed(2) : "—"} />
              <Row label="Reorgs seen" value={stats ? String(stats.reorg_count) : "—"} />
              <Row label="Last indexed" value={stats ? formatBlockNumber(stats.last_indexed_block) : "—"} />
            </CardContent>
          </Card>

          <Card className="border-accent-dim bg-brand/5">
            <CardHeader>
              <CardTitle className="text-foreground text-sm font-medium">Try a demo</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-2 text-xs">
              <Link href={`/address/${DEMO_ADDRESS}`} className="text-brand hover:underline">
                Investigate a Binance cold wallet →
              </Link>
              <Link href={`/tx/${DEMO_TX}`} className="text-brand hover:underline">
                View a real transaction flow →
              </Link>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between">
      <span className="text-text-faint">{label}</span>
      <span className="tabular-nums-all text-foreground">{value}</span>
    </div>
  );
}
