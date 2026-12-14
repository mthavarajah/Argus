"use client";

import {
  sankey,
  sankeyLinkHorizontal,
  type SankeyLink as D3SankeyLink,
  type SankeyNode as D3SankeyNode,
} from "d3-sankey";
import { useMemo, useState } from "react";

import { EmptyState } from "@/components/DataState";
import { buildSankeyGraph, type LinkDatum, type NodeDatum } from "@/components/sankey/transforms";
import { categoryColorVar, cssVar } from "@/lib/colors";
import { formatExactAmount, shortenAddress } from "@/lib/format";
import type { SankeyLink, SankeyNode } from "@/lib/types";

type LayoutNode = D3SankeyNode<NodeDatum, LinkDatum>;
type LayoutLink = D3SankeyLink<NodeDatum, LinkDatum>;

interface FlowSankeyProps {
  nodes: SankeyNode[];
  links: SankeyLink[];
  categoryOf?: (id: string) => string;
  height?: number;
  formatNodeLabel?: (id: string, label: string) => string;
}

export function FlowSankey({ nodes, links, categoryOf, height = 360, formatNodeLabel }: FlowSankeyProps) {
  const [hovered, setHovered] = useState<LayoutLink | null>(null);
  const width = 880;

  const layout = useMemo(() => {
    if (nodes.length === 0 || links.length === 0) return null;
    const graph = buildSankeyGraph(nodes, links, categoryOf);
    const generator = sankey<NodeDatum, LinkDatum>()
      .nodeId((d) => d.id)
      .nodeWidth(14)
      .nodePadding(18)
      .extent([
        [1, 6],
        [width - 1, height - 6],
      ]);
    try {
      return generator(graph);
    } catch {
      return null;
    }
  }, [nodes, links, categoryOf, height]);

  if (!layout || layout.nodes.length === 0) {
    return <EmptyState title="No flow to display" description="No transfers match this view yet." />;
  }

  const pathGen = sankeyLinkHorizontal();

  return (
    <div className="overflow-x-auto">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        width="100%"
        height={height}
        className="min-w-[640px] font-mono text-[10px]"
      >
        <g>
          {layout.links.map((link, i) => {
            const source = link.source as LayoutNode;
            const color = cssVar(categoryColorVar(source.category));
            return (
              <path
                key={i}
                d={pathGen(link as never) ?? undefined}
                fill="none"
                stroke={color}
                strokeOpacity={hovered === link ? 0.75 : 0.35}
                strokeWidth={Math.max(1, link.width ?? 1)}
                onMouseEnter={() => setHovered(link)}
                onMouseLeave={() => setHovered(null)}
              >
                <title>
                  {`${(link.source as LayoutNode).label} → ${(link.target as LayoutNode).label}: ${formatExactAmount(
                    link.value,
                  )}${link.token ? ` ${link.token}` : ""}`}
                </title>
              </path>
            );
          })}
        </g>
        <g>
          {layout.nodes.map((node, i) => {
            const color = cssVar(categoryColorVar(node.category));
            const label = formatNodeLabel
              ? formatNodeLabel(node.id, node.label)
              : node.id.startsWith("0x")
                ? shortenAddress(node.id)
                : node.label;
            return (
              <g key={i}>
                <rect
                  x={node.x0}
                  y={node.y0}
                  width={(node.x1 ?? 0) - (node.x0 ?? 0)}
                  height={Math.max(1, (node.y1 ?? 0) - (node.y0 ?? 0))}
                  fill={color}
                  rx={2}
                >
                  <title>{node.label}</title>
                </rect>
                <text
                  x={(node.x0 ?? 0) < width / 2 ? (node.x1 ?? 0) + 6 : (node.x0 ?? 0) - 6}
                  y={((node.y0 ?? 0) + (node.y1 ?? 0)) / 2}
                  dy="0.32em"
                  textAnchor={(node.x0 ?? 0) < width / 2 ? "start" : "end"}
                  fill="var(--text-muted)"
                >
                  {label}
                </text>
              </g>
            );
          })}
        </g>
      </svg>
    </div>
  );
}
