"""Builds the n-hop address neighborhood graph for the Investigate page."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy import Select, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from argus.db.models import Label, SanctionedAddress, Token, Transfer

JsonDict = dict[str, Any]

MAX_NODES = 150
HOP1_ROW_LIMIT = 2000
HOP2_NEIGHBOR_CAP = 40
HOP2_ROW_LIMIT_PER_NEIGHBOR = 200


@dataclass
class EdgeAgg:
    source: str
    target: str
    token: str
    amount: Decimal = Decimal(0)
    tx_count: int = 0


@dataclass
class GraphResult:
    nodes: list[JsonDict]
    edges: list[EdgeAgg]
    truncated: bool


async def _token_symbol(session: AsyncSession, chain_id: int, token_address: str | None) -> str:
    if token_address is None:
        return "ETH"
    result = await session.execute(
        select(Token.symbol).where(Token.chain_id == chain_id, Token.address == token_address)
    )
    symbol = result.scalar_one_or_none()
    return symbol or token_address[:8]


async def _resolve_token_filter(session: AsyncSession, chain_id: int, token_symbol: str | None) -> str | None:
    """Returns the token_address to filter on, or the literal 'ETH' sentinel, or None (no filter)."""
    if not token_symbol:
        return None
    if token_symbol.upper() == "ETH":
        return "ETH"
    result = await session.execute(
        select(Token.address).where(Token.chain_id == chain_id, Token.symbol == token_symbol.upper())
    )
    return result.scalar_one_or_none()


def _apply_token_filter(stmt: Select[Any], resolved_token: str | None) -> Select[Any]:
    if resolved_token is None:
        return stmt
    if resolved_token == "ETH":
        return stmt.where(Transfer.token_address.is_(None))
    return stmt.where(Transfer.token_address == resolved_token)


async def _fetch_edges_for(
    session: AsyncSession,
    chain_id: int,
    address: str,
    *,
    min_amount: Decimal,
    resolved_token: str | None,
    limit: int,
) -> list[Transfer]:
    stmt = (
        select(Transfer)
        .where(
            Transfer.chain_id == chain_id,
            or_(Transfer.from_address == address, Transfer.to_address == address),
            Transfer.amount >= min_amount,
        )
        .order_by(Transfer.amount.desc())
        .limit(limit)
    )
    stmt = _apply_token_filter(stmt, resolved_token)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def _label_and_risk_map(session: AsyncSession, chain_id: int, addresses: set[str]) -> dict[str, JsonDict]:
    if not addresses:
        return {}
    labels = await session.execute(select(Label).where(Label.address.in_(addresses)))
    label_by_addr = {lbl.address: lbl for lbl in labels.scalars().all()}

    sanctioned = await session.execute(
        select(SanctionedAddress.address).where(SanctionedAddress.address.in_(addresses))
    )
    sanctioned_set = set(sanctioned.scalars().all())

    from argus.db.models import Alert

    # hop=0 alert counterparty = transacted directly with a sanctioned address = 1 hop away ("high").
    direct = await session.execute(
        select(Alert.counterparty)
        .where(Alert.chain_id == chain_id, Alert.hop == 0, Alert.counterparty.in_(addresses))
        .distinct()
    )
    direct_set = set(direct.scalars().all())

    # hop=1 alert counterparty = received from a hop-1-tainted address = 2 hops away ("medium").
    indirect = await session.execute(
        select(Alert.counterparty)
        .where(Alert.chain_id == chain_id, Alert.hop == 1, Alert.counterparty.in_(addresses))
        .distinct()
    )
    indirect_set = set(indirect.scalars().all())

    out: dict[str, JsonDict] = {}
    for addr in addresses:
        label = label_by_addr.get(addr)
        if addr in sanctioned_set:
            risk = "sanctioned"
        elif addr in direct_set:
            risk = "high"
        elif (label and label.category == "mixer") or addr in indirect_set:
            risk = "medium"
        else:
            risk = "low"
        out[addr] = {
            "label": label.name if label else None,
            "category": label.category if label else "unknown",
            "risk": risk,
        }
    return out


async def build_address_graph(
    session: AsyncSession,
    *,
    chain_id: int,
    address: str,
    depth: int,
    min_amount: Decimal,
    token_symbol: str | None,
) -> GraphResult:
    address = address.lower()
    resolved_token = await _resolve_token_filter(session, chain_id, token_symbol)

    all_transfers: list[Transfer] = await _fetch_edges_for(
        session, chain_id, address, min_amount=min_amount, resolved_token=resolved_token, limit=HOP1_ROW_LIMIT
    )
    hop1_neighbors = {(t.to_address if t.from_address == address else t.from_address) for t in all_transfers}

    truncated = False
    if depth >= 2 and hop1_neighbors:
        by_volume: dict[str, Decimal] = defaultdict(Decimal)
        for t in all_transfers:
            other = t.to_address if t.from_address == address else t.from_address
            by_volume[other] += Decimal(t.amount)
        top_neighbors = sorted(by_volume, key=lambda a: by_volume[a], reverse=True)[:HOP2_NEIGHBOR_CAP]
        if len(by_volume) > HOP2_NEIGHBOR_CAP:
            truncated = True
        for neighbor in top_neighbors:
            extra = await _fetch_edges_for(
                session,
                chain_id,
                neighbor,
                min_amount=min_amount,
                resolved_token=resolved_token,
                limit=HOP2_ROW_LIMIT_PER_NEIGHBOR,
            )
            all_transfers.extend(extra)

    edge_agg: dict[tuple[str, str, str], EdgeAgg] = {}
    node_volume: dict[str, Decimal] = defaultdict(Decimal)
    token_symbol_cache: dict[str | None, str] = {}

    for t in all_transfers:
        if t.token_address not in token_symbol_cache:
            token_symbol_cache[t.token_address] = await _token_symbol(session, chain_id, t.token_address)
        symbol = token_symbol_cache[t.token_address]
        key = (t.from_address, t.to_address, symbol)
        agg = edge_agg.setdefault(key, EdgeAgg(t.from_address, t.to_address, symbol))
        amount = Decimal(t.amount)
        agg.amount += amount
        agg.tx_count += 1
        node_volume[t.from_address] += amount
        node_volume[t.to_address] += amount

    node_volume.setdefault(address, Decimal(0))
    all_addresses = set(node_volume.keys())

    if len(all_addresses) > MAX_NODES:
        truncated = True
        kept = set(sorted(all_addresses, key=lambda a: node_volume[a], reverse=True)[: MAX_NODES - 1])
        kept.add(address)
        all_addresses = kept
        edge_agg = {k: v for k, v in edge_agg.items() if v.source in all_addresses and v.target in all_addresses}

    meta = await _label_and_risk_map(session, chain_id, all_addresses)
    nodes = [
        {
            "id": addr,
            "label": meta.get(addr, {}).get("label"),
            "category": meta.get(addr, {}).get("category", "unknown"),
            "risk": meta.get(addr, {}).get("risk", "unknown"),
            "volume": node_volume[addr],
        }
        for addr in all_addresses
    ]
    return GraphResult(nodes=nodes, edges=list(edge_agg.values()), truncated=truncated)
