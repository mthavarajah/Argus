import { describe, expect, it } from "vitest";

import { buildSankeyGraph } from "@/components/sankey/transforms";
import type { SankeyLink, SankeyNode } from "@/lib/types";

const nodes: SankeyNode[] = [
  { id: "exchange", label: "exchange" },
  { id: "mixer", label: "mixer" },
];
const links: SankeyLink[] = [{ source: "exchange", target: "mixer", value: "0", token: "USDC" }];

describe("buildSankeyGraph", () => {
  it("resolves node category via the provided lookup", () => {
    const graph = buildSankeyGraph(nodes, links, (id) => id.toUpperCase());
    expect(graph.nodes.map((n) => n.category)).toEqual(["EXCHANGE", "MIXER"]);
  });

  it("defaults category to 'unknown' with no lookup", () => {
    const graph = buildSankeyGraph(nodes, links);
    expect(graph.nodes.every((n) => n.category === "unknown")).toBe(true);
  });

  it("floors zero/negative values so d3-sankey can still lay them out", () => {
    const graph = buildSankeyGraph(nodes, links);
    expect(graph.links[0].value).toBeGreaterThan(0);
  });

  it("preserves source/target/token on links", () => {
    const graph = buildSankeyGraph(nodes, links);
    expect(graph.links[0]).toMatchObject({ source: "exchange", target: "mixer", token: "USDC" });
  });
});
