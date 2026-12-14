"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";

import { AlertsList } from "@/components/AlertsList";
import { API_URL, api } from "@/lib/api";
import type { AlertOut, Severity } from "@/lib/types";

const SEVERITIES: (Severity | "all")[] = ["all", "critical", "high", "medium"];
const HOPS = ["all", "0", "1"] as const;

export default function AlertsPage() {
  const [severity, setSeverity] = useState<Severity | "all">("all");
  const [hop, setHop] = useState<(typeof HOPS)[number]>("all");
  const [token, setToken] = useState("");
  const [live, setLive] = useState<AlertOut[]>([]);

  const { data, isLoading } = useQuery({
    queryKey: ["alerts-page", severity],
    queryFn: () => api.alerts(severity === "all" ? undefined : severity, 100),
    refetchInterval: 15000,
  });

  useEffect(() => {
    const source = new EventSource(`${API_URL}/stream/alerts`);
    source.addEventListener("alert", (event) => {
      const alert = JSON.parse((event as MessageEvent).data) as AlertOut;
      setLive((prev) => [alert, ...prev].slice(0, 200));
    });
    return () => source.close();
  }, []);

  const combined = useMemo(() => {
    const byId = new Map<number, AlertOut>();
    for (const a of data ?? []) byId.set(a.id, a);
    for (const a of live) byId.set(a.id, a);
    return [...byId.values()]
      .filter((a) => hop === "all" || a.hop === Number(hop))
      .filter((a) => !token || a.token_symbol.toLowerCase() === token.toLowerCase())
      .sort((a, b) => b.id - a.id);
  }, [data, live, hop, token]);

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-foreground text-lg font-semibold">Alerts</h1>
        <p className="text-text-muted text-sm">Direct and one-hop sanctions exposure, in real time.</p>
      </div>

      <div className="flex flex-wrap items-center gap-3 text-xs">
        <div className="border-border flex overflow-hidden rounded-md border">
          {SEVERITIES.map((s) => (
            <button
              key={s}
              onClick={() => setSeverity(s)}
              className={`px-2.5 py-1 font-medium capitalize ${
                severity === s ? "bg-surface-2 text-foreground" : "text-text-muted hover:text-foreground"
              }`}
            >
              {s}
            </button>
          ))}
        </div>
        <div className="border-border flex overflow-hidden rounded-md border">
          {HOPS.map((h) => (
            <button
              key={h}
              onClick={() => setHop(h)}
              className={`px-2.5 py-1 font-medium ${
                hop === h ? "bg-surface-2 text-foreground" : "text-text-muted hover:text-foreground"
              }`}
            >
              {h === "all" ? "All hops" : `Hop ${h}`}
            </button>
          ))}
        </div>
        <input
          value={token}
          onChange={(e) => setToken(e.target.value)}
          placeholder="Filter token (e.g. USDC)"
          className="border-border bg-surface-1 text-text-muted placeholder:text-text-faint rounded-md border px-2 py-1"
        />
      </div>

      <AlertsList alerts={combined} isLoading={isLoading} />
    </div>
  );
}
