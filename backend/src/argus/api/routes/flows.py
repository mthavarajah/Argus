from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from argus.api.deps import get_session
from argus.api.schemas import SankeyResponse
from argus.config import Settings, get_settings
from argus.db.models import Token
from argus.graph.sankey import build_category_flow_sankey

router = APIRouter(tags=["flows"])


@router.get("/flows/sankey", response_model=SankeyResponse)
async def flows_sankey(
    token: str | None = Query(None),
    hours: int = Query(24, ge=1, le=24 * 30),
    group_by: str = Query("category"),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> SankeyResponse:
    token_address_filter: str | None = None
    token_filter_is_native = False
    if token:
        if token.upper() == "ETH":
            token_filter_is_native = True
        else:
            result = await session.execute(
                select(Token.address).where(Token.chain_id == settings.chain_id, Token.symbol == token.upper())
            )
            token_address_filter = result.scalar_one_or_none()

    nodes, links = await build_category_flow_sankey(
        session,
        chain_id=settings.chain_id,
        hours=hours,
        token_address_filter=token_address_filter,
        token_filter_is_native=token_filter_is_native,
    )
    return SankeyResponse(nodes=nodes, links=links)
