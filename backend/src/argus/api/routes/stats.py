from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from argus.api.deps import get_session
from argus.api.schemas import StatsResponse
from argus.config import Settings, get_settings
from argus.db.models import Alert, IndexerState, Transfer

router = APIRouter(tags=["stats"])


@router.get("/stats", response_model=StatsResponse)
async def stats(
    session: AsyncSession = Depends(get_session), settings: Settings = Depends(get_settings)
) -> StatsResponse:
    state = await session.get(IndexerState, settings.chain_id)
    since = dt.datetime.now(dt.UTC) - dt.timedelta(hours=24)

    transfers_24h = (
        await session.execute(
            select(func.count())
            .select_from(Transfer)
            .where(Transfer.chain_id == settings.chain_id, Transfer.timestamp >= since)
        )
    ).scalar_one()
    alerts_24h = (
        await session.execute(
            select(func.count())
            .select_from(Alert)
            .where(Alert.chain_id == settings.chain_id, Alert.created_at >= since)
        )
    ).scalar_one()

    head = state.head_block if state else 0
    last_indexed = state.last_indexed_block if state else 0
    return StatsResponse(
        chain_id=settings.chain_id,
        head_block=head,
        last_indexed_block=last_indexed,
        lag_blocks=max(head - last_indexed, 0),
        blocks_per_sec=float(state.blocks_per_sec) if state else 0.0,
        reorg_count=state.reorg_count if state else 0,
        transfers_24h=transfers_24h,
        alerts_24h=alerts_24h,
    )
