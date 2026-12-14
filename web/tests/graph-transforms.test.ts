import { describe, expect, it } from "vitest";

import { edgeWidth, nodeSize, toElements } from "@/components/graph/transforms";
import type { GraphResponse } from "@/lib/types";

describe("nodeSize", () => {
  it("clamps to a minimum size for tiny volumes", () => {
    expect(nodeSize(0)).toBe(18);
  });

  it("grows logarithmically with volume", () => {
    expect(nodeSize(1_000_000)).toBeGreaterThan(nodeSize(1_000));
  });

  it("clamps to a maximum size for huge volumes", () => {
    expect(nodeSize(1e12)).toBe(70);
  });
});

describe("edgeWidth", () => {
  it("clamps to a minimum width for zero amount", () => {
    expect(edgeWidth(0)).toBe(1);
  });

  it("clamps to a maximum width for huge amounts", () => {
    expect(edgeWidth(1e12)).toBe(10);
  });
});

describe("toElements", () => {
  const graph: GraphResponse = {
    nodes: [
      { id: "0xcenter", label: null, category: "unknown", risk: "unknown", volume: "1.5" },
      { id: "0xOTHER", label: "Exchange X", category: "exchange", risk: "low", volume: "2.0" },
    ],
    edges: [{ source: "0xcenter", target: "0xOTHER", token: "USDC", amount: "100", tx_count: 3 }],
    truncated: false,
  };

  it("marks the center node, case-insensitively", () => {
    const elements = toElements(graph, "0xCENTER");
    const centerNode = elements.find((e) => e.data.id === "0xcenter");
    expect(centerNode?.data.isCenter).toBe(true);
  });

  it("falls back to a shortened address when label is missing", () => {
    const elements = toElements(graph, "0xcenter");
    const centerNode = elements.find((e) => e.data.id === "0xcenter");
    expect(centerNode?.data.label).toBe("0xcent…nter");
  });

  it("keeps a real label when present", () => {
    const elements = toElements(graph, "0xcenter");
    const otherNode = elements.find((e) => e.data.id === "0xOTHER");
    expect(otherNode?.data.label).toBe("Exchange X");
  });

  it("converts string amounts to numbers on edges", () => {
    const elements = toElements(graph, "0xcenter");
    const edge = elements.find((e) => e.data.source === "0xcenter");
    expect(edge?.data.amount).toBe(100);
    expect(typeof edge?.data.amount).toBe("number");
  });

  it("produces nodes.length + edges.length total elements", () => {
    expect(toElements(graph, "0xcenter")).toHaveLength(3);
  });
});
