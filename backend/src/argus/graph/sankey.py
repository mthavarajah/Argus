"""Sankey node/link builders: one for a single tx's flow, one for entity-category flow."""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from decimal import Decimal
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from argus.db.models import Label, SanctionedAddress, Token, Transfer


class TransferLike(Protocol):
    from_address: str
    to_address: str
    token_address: str | None
    amount: Any
    kind: str


JsonDict = dict[str, Any]


async def token_symbol_lookup(session: AsyncSession, chain_id: int) -> dict[str | None, str]:
    result = await session.execute(select(Token.address, Token.symbol).where(Token.chain_id == chain_id))
    mapping: dict[str | None, str] = {None: "ETH"}
    for address, symbol in result.all():
        mapping[address] = symbol
    return mapping


def build_tx_flow_sankey(
    rows: list[TransferLike], token_symbols: dict[str | None, str]
) -> tuple[list[JsonDict], list[JsonDict]]:
    node_ids: dict[str, None] = {}
    links: list[JsonDict] = []
    for r in rows:
        node_ids.setdefault(r.from_address, None)
        node_ids.setdefault(r.to_address, None)
        symbol = "ETH" if r.kind in ("native", "internal") else token_symbols.get(r.token_address, "?")
        links.append(
            {
                "source": r.from_address,
                "target": r.to_address,
                "value": Decimal(r.amount),
                "token": symbol,
            }
        )
    nodes = [{"id": addr, "label": addr} for addr in node_ids]
    return nodes, links


async def _category_of_map(session: AsyncSession, addresses: set[str]) -> dict[str, str]:
    if not addresses:
        return {}
    labels = await session.execute(select(Label.address, Label.category).where(Label.address.in_(addresses)))
    categories = dict(labels.all())
    sanctioned = await session.execute(
        select(SanctionedAddress.address).where(SanctionedAddress.address.in_(addresses))
    )
    for addr in sanctioned.scalars().all():
        categories[addr] = "sanctioned"
    return {addr: categories.get(addr, "unknown") for addr in addresses}


async def build_category_flow_sankey(
    session: AsyncSession,
    *,
    chain_id: int,
    hours: int,
    token_address_filter: str | None,
    token_filter_is_native: bool,
) -> tuple[list[JsonDict], list[JsonDict]]:
    since = dt.datetime.now(dt.UTC) - dt.timedelta(hours=hours)
    stmt = select(Transfer.from_address, Transfer.to_address, Transfer.amount).where(
        Transfer.chain_id == chain_id, Transfer.timestamp >= since
    )
    if token_filter_is_native:
        stmt = stmt.where(Transfer.token_address.is_(None))
    elif token_address_filter is not None:
        stmt = stmt.where(Transfer.token_address == token_address_filter)
    stmt = stmt.limit(20000)

    result = await session.execute(stmt)
    rows = result.all()

    addresses = {a for row in rows for a in (row.from_address, row.to_address)}
    category_of = await _category_of_map(session, addresses)

    flows: dict[tuple[str, str], Decimal] = defaultdict(Decimal)
    for from_address, to_address, amount in rows:
        pair = (category_of[from_address], category_of[to_address])
        flows[pair] += Decimal(amount)

    node_ids = {cat for pair in flows for cat in pair}
    nodes = [{"id": cat, "label": cat} for cat in sorted(node_ids)]
    links = [
        {"source": src, "target": dst, "value": value, "token": None}
        for (src, dst), value in flows.items()
        if value > 0
    ]
    return nodes, links
