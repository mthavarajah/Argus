import type { SankeyGraph } from "d3-sankey";

import type { SankeyLink, SankeyNode } from "@/lib/types";

export interface NodeDatum {
  id: string;
  label: string;
  category: string;
}

export interface LinkDatum {
  source: string;
  target: string;
  value: number;
  token: string | null;
}

/** Converts the API's {nodes, links} response into a d3-sankey input graph.
 * Zero/negative values are floored to a tiny positive number since d3-sankey
 * cannot lay out zero-width links. */
export function buildSankeyGraph(
  nodes: SankeyNode[],
  links: SankeyLink[],
  categoryOf?: (id: string) => string,
): SankeyGraph<NodeDatum, LinkDatum> {
  return {
    nodes: nodes.map((n) => ({ id: n.id, label: n.label, category: categoryOf?.(n.id) ?? "unknown" })),
    links: links.map((l) => ({
      source: l.source,
      target: l.target,
      value: Math.max(Number(l.value), 0.000001),
      token: l.token,
    })),
  };
}
