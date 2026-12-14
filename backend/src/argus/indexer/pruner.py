"""Deletes blocks/transfers older than RETENTION_BLOCKS, to fit Neon's free-tier storage cap."""

from __future__ import annotations

import asyncio

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from argus.db import repo
from argus.db.models import Block, Transfer
from argus.db.session import session_scope
from argus.logging import get_logger

logger = get_logger(__name__)

PRUNE_INTERVAL_S = 300  # 5 min


async def prune_once(session: AsyncSession, chain_id: int, retention_blocks: int) -> int:
    state = await repo.get_indexer_state(session, chain_id)
    if state is None or state.head_block <= retention_blocks:
        return 0
    cutoff = state.head_block - retention_blocks
    result = await session.execute(
        delete(Block).where(Block.chain_id == chain_id, Block.number < cutoff).returning(Block.number)
    )
    removed = len(result.scalars().all())
    await session.execute(delete(Transfer).where(Transfer.chain_id == chain_id, Transfer.block_number < cutoff))
    return removed


async def prune_loop(chain_id: int, retention_blocks: int) -> None:  # pragma: no cover - thin wrapper
    while True:
        await asyncio.sleep(PRUNE_INTERVAL_S)
        async with session_scope() as session:
            removed = await prune_once(session, chain_id, retention_blocks)
            await session.commit()
            if removed:
                logger.info("pruned_blocks", chain_id=chain_id, removed=removed)
