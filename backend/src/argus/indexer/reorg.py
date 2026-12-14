"""Reorg detection and rollback. See docs/REORGS.md for the sequence diagram."""

from __future__ import annotations

import datetime as dt

from sqlalchemy.ext.asyncio import AsyncSession

from argus.db import repo
from argus.logging import get_logger
from argus.rpc.client import RpcClient

logger = get_logger(__name__)


class ReorgDepthExceeded(Exception):
    """No common ancestor was found within REORG_MAX_DEPTH blocks. The caller should halt."""


async def is_reorg(session: AsyncSession, chain_id: int, block_number: int, parent_hash: str) -> bool:
    """True if the parent hash of `block_number` doesn't match what we have stored for
    `block_number - 1`. False if we have nothing stored yet (first block / backfill start)."""
    stored_hash = await repo.get_block_hash(session, chain_id, block_number - 1)
    if stored_hash is None:
        return False
    return stored_hash.lower() != parent_hash.lower()


async def find_common_ancestor(
    rpc: RpcClient,
    session: AsyncSession,
    chain_id: int,
    *,
    start_number: int,
    max_depth: int,
) -> int:
    """Walk back from `start_number - 1`, comparing our stored hash against the RPC's
    canonical hash at each height, until they match. Raises ReorgDepthExceeded past max_depth."""
    number = start_number - 1
    for depth in range(max_depth + 1):
        stored_hash = await repo.get_block_hash(session, chain_id, number)
        if stored_hash is None:
            return number  # nothing stored this far back; this is the boundary
        canonical = await rpc.call("eth_getBlockByNumber", [hex(number), False])
        if canonical is None or stored_hash.lower() == canonical["hash"].lower():
            return number
        number -= 1
        logger.warning("reorg_walking_back", chain_id=chain_id, number=number, depth=depth)
    raise ReorgDepthExceeded(f"no common ancestor found within {max_depth} blocks of {start_number}")


async def handle_reorg(session: AsyncSession, chain_id: int, ancestor: int, *, at: dt.datetime) -> int:
    """Deletes blocks/transfers above `ancestor`, marks their alerts reorged, bumps
    reorg_count. Returns the number of blocks removed. Caller commits the transaction."""
    removed = await repo.rollback_to_ancestor(session, chain_id, ancestor)
    await repo.record_reorg(session, chain_id, at)
    logger.warning("reorg_handled", chain_id=chain_id, ancestor=ancestor, blocks_removed=removed)
    return removed
