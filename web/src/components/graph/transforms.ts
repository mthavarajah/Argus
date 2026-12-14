import type { ElementDefinition } from "cytoscape";

import type { GraphEdge, GraphNode, GraphResponse } from "@/lib/types";

/** log-scaled node diameter, clamped to a sane visual range. */
export function nodeSize(volume: number): number {
  return Math.max(18, Math.min(70, 14 + Math.log10(volume + 1) * 10));
}

/** log-scaled edge width, clamped to a sane visual range. */
export function edgeWidth(amount: number): number {
  return Math.max(1, Math.min(10, 1 + Math.log10(amount + 1) * 1.6));
}

/** Converts the API's {nodes, edges} graph into Cytoscape element definitions. */
export function toElements(graph: GraphResponse, centerId: string): ElementDefinition[] {
  const nodes: ElementDefinition[] = graph.nodes.map((n: GraphNode) => ({
    data: {
      id: n.id,
      label: n.label ?? `${n.id.slice(0, 6)}…${n.id.slice(-4)}`,
      category: n.category,
      risk: n.risk,
      volume: Number(n.volume),
      isCenter: n.id.toLowerCase() === centerId.toLowerCase(),
    },
  }));
  const edges: ElementDefinition[] = graph.edges.map((e: GraphEdge, i: number) => ({
    data: {
      id: `e${i}-${e.source}-${e.target}-${e.token}`,
      source: e.source,
      target: e.target,
      amount: Number(e.amount),
      token: e.token,
      txCount: e.tx_count,
    },
  }));
  return [...nodes, ...edges];
}
