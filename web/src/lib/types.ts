export type RiskLevel = "sanctioned" | "high" | "medium" | "low" | "unknown";
export type Severity = "critical" | "high" | "medium";
export type TransferKind = "native" | "erc20" | "internal";

export interface HealthResponse {
  status: "ok" | "degraded";
  db: boolean;
  rpc: boolean;
}

export interface StatsResponse {
  chain_id: number;
  head_block: number;
  last_indexed_block: number;
  lag_blocks: number;
  blocks_per_sec: number;
  reorg_count: number;
  transfers_24h: number;
  alerts_24h: number;
}

export interface TransferOut {
  id: number;
  chain_id: number;
  block_number: number;
  tx_hash: string;
  log_index: number;
  kind: TransferKind;
  token_address: string | null;
  token_symbol: string | null;
  from_address: string;
  to_address: string;
  amount: string;
  timestamp: string;
}

export interface PaginatedTransfers {
  items: TransferOut[];
  next_cursor: string | null;
}

export interface TokenTotal {
  token_symbol: string;
  total_in: string;
  total_out: string;
}

export interface AddressSummary {
  address: string;
  label: string | null;
  category: string | null;
  risk: RiskLevel;
  first_seen: string | null;
  last_seen: string | null;
  counterparty_count: number;
  token_totals: TokenTotal[];
}

export interface GraphNode {
  id: string;
  label: string | null;
  category: string;
  risk: RiskLevel;
  volume: string;
}

export interface GraphEdge {
  source: string;
  target: string;
  token: string;
  amount: string;
  tx_count: number;
}

export interface GraphResponse {
  nodes: GraphNode[];
  edges: GraphEdge[];
  truncated: boolean;
}

export interface SankeyNode {
  id: string;
  label: string;
}

export interface SankeyLink {
  source: string;
  target: string;
  value: string;
  token: string | null;
}

export interface SankeyResponse {
  nodes: SankeyNode[];
  links: SankeyLink[];
}

export interface AlertOut {
  id: number;
  chain_id: number;
  tx_hash: string;
  block_number: number;
  severity: Severity;
  hop: number;
  sanctioned_address: string;
  counterparty: string;
  amount: string;
  token_symbol: string;
  created_at: string;
  reorged: boolean;
}
