from __future__ import annotations

import base64
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from argus.api.deps import get_session
from argus.api.routes.transfers import transfer_to_out
from argus.api.schemas import (
    ADDRESS_PATTERN,
    AddressSummary,
    GraphEdge,
    GraphNode,
    GraphResponse,
    PaginatedTransfers,
    TokenTotal,
)
from argus.config import Settings, get_settings
from argus.db.models import Alert, Label, SanctionedAddress, Token, Transfer
from argus.graph.address_graph import build_address_graph

router = APIRouter(tags=["address"])

Address = Annotated[str, Path(pattern=ADDRESS_PATTERN)]


async def _risk_for(session: AsyncSession, chain_id: int, address: str) -> tuple[str, Label | None]:
    label = (await session.execute(select(Label).where(Label.address == address))).scalar_one_or_none()
    sanctioned = (
        await session.execute(select(SanctionedAddress.address).where(SanctionedAddress.address == address))
    ).scalar_one_or_none()
    if sanctioned:
        return "sanctioned", label
    # hop=0 alert counterparty = transacted directly with a sanctioned address = 1 hop away.
    direct_counterparty = (
        await session.execute(
            select(Alert.id).where(Alert.chain_id == chain_id, Alert.hop == 0, Alert.counterparty == address)
        )
    ).first()
    if direct_counterparty:
        return "high", label
    # hop=1 alert counterparty = received from a hop-1-tainted address = 2 hops away.
    indirect_counterparty = (
        await session.execute(
            select(Alert.id).where(Alert.chain_id == chain_id, Alert.hop == 1, Alert.counterparty == address)
        )
    ).first()
    if (label and label.category == "mixer") or indirect_counterparty:
        return "medium", label
    any_transfer = (
        await session.execute(
            select(Transfer.id)
            .where(
                Transfer.chain_id == chain_id,
                or_(Transfer.from_address == address, Transfer.to_address == address),
            )
            .limit(1)
        )
    ).first()
    return ("low", label) if any_transfer else ("unknown", label)


@router.get("/address/{addr}", response_model=AddressSummary)
async def address_summary(
    addr: Address,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> AddressSummary:
    address = addr.lower()
    chain_id = settings.chain_id
    risk, label = await _risk_for(session, chain_id, address)

    first_last = (
        await session.execute(
            select(func.min(Transfer.timestamp), func.max(Transfer.timestamp)).where(
                Transfer.chain_id == chain_id,
                or_(Transfer.from_address == address, Transfer.to_address == address),
            )
        )
    ).one()

    counterparties = (
        await session.execute(
            select(Transfer.from_address, Transfer.to_address).where(
                Transfer.chain_id == chain_id,
                or_(Transfer.from_address == address, Transfer.to_address == address),
            )
        )
    ).all()
    counterparty_set = {(f if t == address else t) for f, t in counterparties if f != t}

    out_totals = await session.execute(
        select(
            Transfer.token_address,
            func.sum(Transfer.amount).label("out_amount"),
        )
        .where(Transfer.chain_id == chain_id, Transfer.from_address == address)
        .group_by(Transfer.token_address)
    )
    in_totals = await session.execute(
        select(
            Transfer.token_address,
            func.sum(Transfer.amount).label("in_amount"),
        )
        .where(Transfer.chain_id == chain_id, Transfer.to_address == address)
        .group_by(Transfer.token_address)
    )
    out_map = {row.token_address: Decimal(row.out_amount) for row in out_totals}
    in_map = {row.token_address: Decimal(row.in_amount) for row in in_totals}

    token_rows = await session.execute(select(Token).where(Token.chain_id == chain_id))
    symbol_by_addr = {t.address: t.symbol for t in token_rows.scalars().all()}
    symbol_by_addr[None] = "ETH"  # type: ignore[index]

    token_totals = [
        TokenTotal(
            token_symbol=symbol_by_addr.get(key, "UNKNOWN"),
            total_in=in_map.get(key, Decimal(0)),
            total_out=out_map.get(key, Decimal(0)),
        )
        for key in set(out_map) | set(in_map)
    ]

    return AddressSummary(
        address=address,
        label=label.name if label else None,
        category=label.category if label else None,
        risk=risk,
        first_seen=first_last[0],
        last_seen=first_last[1],
        counterparty_count=len(counterparty_set),
        token_totals=token_totals,
    )


@router.get("/address/{addr}/transfers", response_model=PaginatedTransfers)
async def address_transfers(
    addr: Address,
    limit: int = Query(50, ge=1, le=200),
    cursor: str | None = Query(None),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> PaginatedTransfers:
    address = addr.lower()
    chain_id = settings.chain_id
    stmt = (
        select(Transfer)
        .where(
            Transfer.chain_id == chain_id,
            or_(Transfer.from_address == address, Transfer.to_address == address),
        )
        .order_by(Transfer.id.desc())
        .limit(limit + 1)
    )
    if cursor:
        last_id = int(base64.urlsafe_b64decode(cursor.encode()).decode())
        stmt = stmt.where(Transfer.id < last_id)

    rows = (await session.execute(stmt)).scalars().all()
    has_more = len(rows) > limit
    rows = rows[:limit]
    next_cursor = base64.urlsafe_b64encode(str(rows[-1].id).encode()).decode() if has_more and rows else None
    items = [await transfer_to_out(session, chain_id, t) for t in rows]
    return PaginatedTransfers(items=items, next_cursor=next_cursor)


@router.get("/address/{addr}/graph", response_model=GraphResponse)
async def address_graph(
    addr: Address,
    depth: int = Query(1, ge=1, le=2),
    min_amount: Decimal = Query(Decimal(0), ge=0),
    token: str | None = Query(None),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> GraphResponse:
    result = await build_address_graph(
        session,
        chain_id=settings.chain_id,
        address=addr.lower(),
        depth=depth,
        min_amount=min_amount,
        token_symbol=token,
    )
    nodes = [GraphNode(**n) for n in result.nodes]
    edges = [
        GraphEdge(source=e.source, target=e.target, token=e.token, amount=e.amount, tx_count=e.tx_count)
        for e in result.edges
    ]
    return GraphResponse(nodes=nodes, edges=edges, truncated=result.truncated)
