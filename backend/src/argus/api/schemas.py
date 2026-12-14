"""Pydantic response models for the REST/SSE API. All responses are snake_case."""

from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

ADDRESS_PATTERN = r"^0x[a-fA-F0-9]{40}$"
TX_HASH_PATTERN = r"^0x[a-fA-F0-9]{64}$"

RiskLevel = Literal["sanctioned", "high", "medium", "low", "unknown"]
Severity = Literal["critical", "high", "medium"]


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    db: bool
    rpc: bool


class StatsResponse(BaseModel):
    chain_id: int
    head_block: int
    last_indexed_block: int
    lag_blocks: int
    blocks_per_sec: float
    reorg_count: int
    transfers_24h: int
    alerts_24h: int


class TransferOut(BaseModel):
    id: int
    chain_id: int
    block_number: int
    tx_hash: str
    log_index: int
    kind: Literal["native", "erc20", "internal"]
    token_address: str | None
    token_symbol: str | None
    from_address: str
    to_address: str
    amount: Decimal
    timestamp: dt.datetime


class PaginatedTransfers(BaseModel):
    items: list[TransferOut]
    next_cursor: str | None


class TokenTotal(BaseModel):
    token_symbol: str
    total_in: Decimal
    total_out: Decimal


class AddressSummary(BaseModel):
    address: str
    label: str | None
    category: str | None
    risk: RiskLevel
    first_seen: dt.datetime | None
    last_seen: dt.datetime | None
    counterparty_count: int
    token_totals: list[TokenTotal]


class GraphNode(BaseModel):
    id: str
    label: str | None
    category: str
    risk: RiskLevel
    volume: Decimal


class GraphEdge(BaseModel):
    source: str
    target: str
    token: str
    amount: Decimal
    tx_count: int


class GraphResponse(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    truncated: bool


class SankeyNode(BaseModel):
    id: str
    label: str


class SankeyLink(BaseModel):
    source: str
    target: str
    value: Decimal
    token: str | None = None


class SankeyResponse(BaseModel):
    nodes: list[SankeyNode]
    links: list[SankeyLink]


class AlertOut(BaseModel):
    id: int
    chain_id: int
    tx_hash: str
    block_number: int
    severity: Severity
    hop: int
    sanctioned_address: str
    counterparty: str
    amount: Decimal
    token_symbol: str
    created_at: dt.datetime
    reorged: bool
