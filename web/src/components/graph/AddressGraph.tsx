"use client";

import cytoscape, { type Core, type ElementDefinition, type NodeSingular } from "cytoscape";
import fcose from "cytoscape-fcose";
import { Download, Maximize2, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { EmptyState } from "@/components/DataState";
import { edgeWidth, nodeSize, toElements } from "@/components/graph/transforms";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import { categoryColorVar, cssVar, riskColorVar } from "@/lib/colors";

let registered = false;
function ensureRegistered() {
  if (!registered) {
    cytoscape.use(fcose);
    registered = true;
  }
}

function resolveVar(name: string): string {
  if (typeof window === "undefined") return "#888";
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#888";
}

interface AddressGraphProps {
  address: string;
  onSelectNode?: (nodeId: string | null) => void;
}

export function AddressGraph({ address, onSelectNode }: AddressGraphProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const cyRef = useRef<Core | null>(null);
  const [depth, setDepth] = useState<1 | 2>(1);
  const [minAmount, setMinAmount] = useState(0);
  const [token, setToken] = useState<string | undefined>(undefined);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [empty, setEmpty] = useState(false);
  const [truncated, setTruncated] = useState(false);

  ensureRegistered();

  const style = [
    {
      selector: "node",
      style: {
        "background-color": (n: NodeSingular) => cssVar(categoryColorVar(n.data("category"))),
        label: "data(label)",
        "font-size": 9,
        "font-family": "var(--font-mono)",
        color: resolveVar("--text-muted"),
        "text-valign": "bottom",
        "text-margin-y": 4,
        width: (n: NodeSingular) => nodeSize(n.data("volume")),
        height: (n: NodeSingular) => nodeSize(n.data("volume")),
        "border-width": (n: NodeSingular) =>
          n.data("risk") === "sanctioned" ? 3 : n.data("isCenter") ? 2 : 0,
        "border-color": (n: NodeSingular) =>
          n.data("risk") === "sanctioned" ? cssVar(riskColorVar("sanctioned")) : resolveVar("--text"),
      },
    },
    {
      selector: "edge",
      style: {
        width: (e: cytoscape.EdgeSingular) => edgeWidth(e.data("amount")),
        "line-color": resolveVar("--border-strong"),
        "target-arrow-color": resolveVar("--border-strong"),
        "target-arrow-shape": "triangle",
        "arrow-scale": 0.7,
        "curve-style": "bezier",
        opacity: 0.6,
      },
    },
    {
      selector: "node:selected",
      style: {
        "border-width": 3,
        "border-color": resolveVar("--accent"),
      },
    },
  ];

  const fetchAndRender = useCallback(async () => {
    if (!containerRef.current) return;
    setLoading(true);
    setError(false);
    try {
      const graph = await api.addressGraph(address, depth, minAmount, token);
      setEmpty(graph.nodes.length === 0);
      setTruncated(graph.truncated);
      cyRef.current?.destroy();
      const cy = cytoscape({
        container: containerRef.current,
        elements: toElements(graph, address),
        style: style as cytoscape.StylesheetJson,
        minZoom: 0.2,
        maxZoom: 3,
      });
      cy.layout({ name: "fcose", animate: false, nodeRepulsion: 8000, idealEdgeLength: 90 } as never).run();
      cy.on("tap", "node", (evt) => onSelectNode?.(evt.target.id()));
      cy.on("tap", (evt) => {
        if (evt.target === cy) onSelectNode?.(null);
      });
      cy.on("dbltap", "node", async (evt) => {
        const nodeId = evt.target.id();
        try {
          const neighborGraph = await api.addressGraph(nodeId, 1, minAmount, token);
          const existingIds = new Set(cy.nodes().map((n) => n.id()));
          const newEls = toElements(neighborGraph, nodeId).filter(
            (el) => !el.data.id || !existingIds.has(el.data.id as string) || !el.data.source,
          );
          cy.add(newEls as ElementDefinition[]);
          cy.layout({ name: "fcose", animate: true, randomize: false } as never).run();
        } catch {
          // best-effort expansion; ignore failures
        }
      });
      cyRef.current = cy;
    } catch {
      setError(true);
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [address, depth, minAmount, token]);

  useEffect(() => {
    // Cytoscape setup is imperative (canvas/DOM), not pure React state sync.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    fetchAndRender();
    return () => cyRef.current?.destroy();
  }, [fetchAndRender]);

  function handleFit() {
    cyRef.current?.fit(undefined, 40);
  }

  function handleRelayout() {
    cyRef.current?.layout({ name: "fcose", animate: true, randomize: true } as never).run();
  }

  function handleExport() {
    const cy = cyRef.current;
    if (!cy) return;
    const uri = cy.png({ full: true, scale: 2, bg: resolveVar("--bg") });
    const a = document.createElement("a");
    a.href = uri;
    a.download = `argus-graph-${address.slice(0, 8)}.png`;
    a.click();
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <div className="border-border flex overflow-hidden rounded-md border">
          {[1, 2].map((d) => (
            <button
              key={d}
              onClick={() => setDepth(d as 1 | 2)}
              className={`px-2.5 py-1 font-medium ${
                depth === d ? "bg-surface-2 text-foreground" : "text-text-muted hover:text-foreground"
              }`}
            >
              {d}-hop
            </button>
          ))}
        </div>
        <select
          value={token ?? ""}
          onChange={(e) => setToken(e.target.value || undefined)}
          className="border-border bg-surface-1 text-text-muted rounded-md border px-2 py-1"
        >
          <option value="">All tokens</option>
          <option value="ETH">ETH</option>
          <option value="USDC">USDC</option>
          <option value="USDT">USDT</option>
          <option value="DAI">DAI</option>
          <option value="WETH">WETH</option>
        </select>
        <input
          type="number"
          min={0}
          placeholder="Min amount"
          onChange={(e) => setMinAmount(Number(e.target.value) || 0)}
          className="border-border bg-surface-1 text-text-muted placeholder:text-text-faint w-28 rounded-md border px-2 py-1"
        />
        <button
          onClick={handleRelayout}
          className="border-border text-text-muted hover:text-foreground flex items-center gap-1 rounded-md border px-2 py-1"
        >
          <RefreshCw className="size-3" /> Re-layout
        </button>
        <button
          onClick={handleFit}
          className="border-border text-text-muted hover:text-foreground flex items-center gap-1 rounded-md border px-2 py-1"
        >
          <Maximize2 className="size-3" /> Fit
        </button>
        <button
          onClick={handleExport}
          className="border-border text-text-muted hover:text-foreground flex items-center gap-1 rounded-md border px-2 py-1"
        >
          <Download className="size-3" /> Export PNG
        </button>
        {truncated && <span className="text-sev-medium">Graph truncated to top 150 nodes by volume</span>}
      </div>

      <div className="border-border bg-surface-1 relative h-[520px] w-full overflow-hidden rounded-[var(--radius-token)] border">
        {loading && <Skeleton className="absolute inset-0" />}
        {!loading && error && (
          <div className="absolute inset-0 flex items-center justify-center">
            <EmptyState title="Couldn't load the graph" description="Try a smaller depth or check the API." />
          </div>
        )}
        {!loading && !error && empty && (
          <div className="absolute inset-0 flex items-center justify-center">
            <EmptyState
              title="No connections found"
              description="This address has no transfers matching the current filters."
            />
          </div>
        )}
        <div ref={containerRef} className="h-full w-full" />
      </div>
    </div>
  );
}
