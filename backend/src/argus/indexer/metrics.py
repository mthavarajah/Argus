"""Tracks indexer throughput/lag and flushes it into `indexer_state` every few seconds."""

from __future__ import annotations

import asyncio
import time

from argus.db import repo
from argus.db.session import session_scope
from argus.logging import get_logger

logger = get_logger(__name__)

FLUSH_INTERVAL_S = 5


class MetricsTracker:
    def __init__(self) -> None:
        self.last_indexed_block = 0
        self.head_block = 0
        self._blocks_since_flush = 0
        self._last_flush_at = time.monotonic()

    def record_block_indexed(self, number: int) -> None:
        self.last_indexed_block = max(self.last_indexed_block, number)
        self._blocks_since_flush += 1

    def record_head(self, head: int) -> None:
        self.head_block = head

    def _blocks_per_sec(self) -> float:
        now = time.monotonic()
        elapsed = max(now - self._last_flush_at, 1e-6)
        rate = self._blocks_since_flush / elapsed
        self._blocks_since_flush = 0
        self._last_flush_at = now
        return rate

    async def flush(self, chain_id: int) -> None:
        rate = self._blocks_per_sec()
        async with session_scope() as session:
            await repo.upsert_indexer_state(
                session,
                chain_id,
                last_indexed_block=self.last_indexed_block,
                last_finalized_block=self.last_indexed_block,
                head_block=self.head_block,
                blocks_per_sec=round(rate, 3),
            )
            await session.commit()

    async def flush_loop(self, chain_id: int) -> None:  # pragma: no cover - thin wrapper
        while True:
            await asyncio.sleep(FLUSH_INTERVAL_S)
            try:
                await self.flush(chain_id)
            except Exception as exc:  # noqa: BLE001 - metrics must never kill the indexer
                logger.warning("metrics_flush_failed", error=str(exc))
