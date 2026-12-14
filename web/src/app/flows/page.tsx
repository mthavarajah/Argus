"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { CATEGORY_LABEL } from "@/lib/colors";
import { FlowSankey } from "@/components/sankey/FlowSankey";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";

const WINDOWS = [
  { label: "1h", hours: 1 },
  { label: "6h", hours: 6 },
  { label: "24h", hours: 24 },
];

const TOKENS = ["All", "ETH", "USDC", "USDT", "DAI", "WETH"];

export default function FlowsPage() {
  const [hours, setHours] = useState(24);
  const [token, setToken] = useState("All");

  const { data, isLoading } = useQuery({
    queryKey: ["flows-sankey", hours, token],
    queryFn: () => api.flowsSankey(token === "All" ? undefined : token, hours),
  });

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-foreground text-lg font-semibold">Entity-category flows</h1>
        <p className="text-text-muted text-sm">
          Where funds move between exchanges, DeFi, bridges and mixers.
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <div className="border-border flex overflow-hidden rounded-md border text-xs">
          {WINDOWS.map((w) => (
            <button
              key={w.hours}
              onClick={() => setHours(w.hours)}
              className={`px-3 py-1.5 font-medium ${
                hours === w.hours ? "bg-surface-2 text-foreground" : "text-text-muted hover:text-foreground"
              }`}
            >
              {w.label}
            </button>
          ))}
        </div>
        <select
          value={token}
          onChange={(e) => setToken(e.target.value)}
          className="border-border bg-surface-1 text-text-muted rounded-md border px-2 py-1.5 text-xs"
        >
          {TOKENS.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
      </div>

      <div className="border-border bg-surface-1 rounded-[var(--radius-token)] border p-4">
        {isLoading ? (
          <Skeleton className="h-96 w-full" />
        ) : (
          data && (
            <FlowSankey
              nodes={data.nodes}
              links={data.links}
              categoryOf={(id) => id}
              formatNodeLabel={(id) => CATEGORY_LABEL[id] ?? id}
              height={420}
            />
          )
        )}
      </div>
    </div>
  );
}
