const NODES = [
  { id: "rpc", label: "EVM Node\n(JSON-RPC)", x: 20 },
  { id: "indexer", label: "Indexer\n(backfill + live tail)", x: 220 },
  { id: "db", label: "Postgres\n(blocks, transfers, alerts)", x: 440 },
  { id: "api", label: "FastAPI\n(REST + SSE)", x: 660 },
  { id: "web", label: "Next.js\nweb UI", x: 860 },
];

export function ArchitectureDiagram() {
  const y = 50;
  return (
    <svg
      viewBox="0 0 980 170"
      className="w-full"
      role="img"
      aria-label="Argus architecture: RPC node feeds the indexer, which writes to Postgres; the API reads from Postgres and serves the web UI over REST and SSE."
    >
      <defs>
        <marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
          <path d="M0,0 L8,4 L0,8 Z" fill="var(--border-strong)" />
        </marker>
      </defs>
      {NODES.slice(0, -1).map((n, i) => (
        <line
          key={n.id}
          x1={n.x + 150}
          y1={y + 25}
          x2={NODES[i + 1].x}
          y2={y + 25}
          stroke="var(--border-strong)"
          strokeWidth={1.5}
          markerEnd="url(#arrow)"
        />
      ))}
      <line
        x1={760}
        y1={y + 50}
        x2={220}
        y2={y + 90}
        stroke="var(--accent)"
        strokeWidth={1.2}
        strokeDasharray="3 3"
        markerEnd="url(#arrow)"
      />
      <text
        x={490}
        y={y + 100}
        textAnchor="middle"
        fontSize="10"
        fill="var(--text-faint)"
        fontFamily="var(--font-mono)"
      >
        SSE: alerts / transfers (polled from Postgres)
      </text>
      {NODES.map((n) => (
        <g key={n.id}>
          <rect x={n.x} y={y} width={150} height={50} rx={8} fill="var(--surface-2)" stroke="var(--border)" />
          {n.label.split("\n").map((line, i) => (
            <text
              key={i}
              x={n.x + 75}
              y={y + 22 + i * 14}
              textAnchor="middle"
              fontSize="11"
              fontFamily="var(--font-mono)"
              fill="var(--text)"
            >
              {line}
            </text>
          ))}
        </g>
      ))}
    </svg>
  );
}
