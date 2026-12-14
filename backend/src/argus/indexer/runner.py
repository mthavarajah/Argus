"""Main indexer loop: backfill a fixed window, then tail the chain live. See AGENTS.md §6.3."""

from __future__ import annotations

import asyncio
import datetime as dt

from sqlalchemy.ext.asyncio import AsyncSession

from argus.amounts import ETH_DECIMALS, to_decimal
from argus.config import Settings
from argus.db import repo
from argus.db.repo import TransferRow
from argus.db.session import session_scope
from argus.decode.erc20 import TRANSFER_TOPIC0, decode_transfer_log
from argus.indexer import reorg
from argus.indexer.metrics import MetricsTracker
from argus.indexer.pruner import prune_loop
from argus.indexer.screening import Screener
from argus.logging import get_logger
from argus.rpc.client import RpcClient
from argus.rpc.types import RpcBlock, RpcLog
from argus.rpc.ws import poll_new_heads, watch_new_heads

logger = get_logger(__name__)

BACKFILL_RANGE_SIZE = 50


class ReorgRestart(Exception):
    """Raised to unwind block processing back to the caller's control loop after a reorg
    rollback has been committed; the caller resumes from `resume_from`."""

    def __init__(self, resume_from: int) -> None:
        self.resume_from = resume_from
        super().__init__(f"reorg handled, resume from {resume_from}")


class IndexerRunner:
    def __init__(self, settings: Settings, rpc: RpcClient | None = None) -> None:
        self.settings = settings
        self.rpc = rpc or RpcClient(
            settings.rpc_http_url,
            batch_size=settings.rpc_batch_size,
            max_rps=settings.rpc_max_rps,
        )
        self.screener = Screener()
        self.metrics = MetricsTracker()
        self.token_symbol_by_address: dict[str, str] = {}
        self.token_decimals_by_address: dict[str, int] = {}

    async def load_tokens(self, session: AsyncSession) -> None:
        tokens = await repo.load_tokens(session, self.settings.chain_id)
        wanted = set(self.settings.tracked_token_symbols)
        self.token_symbol_by_address = {t.address: t.symbol for t in tokens if t.symbol.upper() in wanted}
        self.token_decimals_by_address = {t.address: t.decimals for t in tokens}

    async def startup(self) -> tuple[int, int]:
        """Verifies chain id, loads tokens/sanctions, returns (cursor, head)."""
        await self.rpc.verify_chain_id(self.settings.chain_id)
        head = await self.rpc.get_block_number()
        self.metrics.record_head(head)
        async with session_scope() as session:
            await self.load_tokens(session)
            await self.screener.load(session, self.settings.chain_id)
            state = await repo.get_indexer_state(session, self.settings.chain_id)

        if state is None or state.last_indexed_block == 0:
            cursor = max(head - self.settings.backfill_blocks, 0)
        else:
            cursor = state.last_indexed_block
        logger.info("indexer_startup", cursor=cursor, head=head, chain_id=self.settings.chain_id)
        return cursor, head

    def _token_addresses(self) -> list[str]:
        return list(self.token_symbol_by_address.keys())

    async def _fetch_range(self, numbers: list[int]) -> tuple[list[RpcBlock], dict[int, list[RpcLog]]]:
        raw_blocks = await self.rpc.get_blocks(numbers)
        blocks = [RpcBlock.model_validate(b) for b in raw_blocks if b is not None]
        logs_by_block: dict[int, list[RpcLog]] = {n: [] for n in numbers}
        token_addrs = self._token_addresses()
        if token_addrs and blocks:
            logs = await self.rpc.get_logs(numbers[0], numbers[-1], address=token_addrs, topics=[[TRANSFER_TOPIC0]])
            for log in logs:
                logs_by_block.setdefault(log.block_number, []).append(log)
        return blocks, logs_by_block

    def _build_transfer_rows(self, block: RpcBlock, logs: list[RpcLog]) -> list[TransferRow]:
        chain_id = self.settings.chain_id
        ts = dt.datetime.fromtimestamp(block.timestamp, tz=dt.UTC)
        rows: list[TransferRow] = []

        for tx in block.transactions:
            if tx.value > 0 and tx.to_address:
                rows.append(
                    TransferRow(
                        chain_id=chain_id,
                        block_number=block.number,
                        block_hash=block.hash,
                        tx_hash=tx.hash,
                        log_index=-1,
                        kind="native",
                        token_address=None,
                        from_address=tx.from_address.lower(),
                        to_address=tx.to_address.lower(),
                        amount_raw=tx.value,
                        amount=to_decimal(tx.value, ETH_DECIMALS),
                        timestamp=ts,
                    )
                )

        for log in logs:
            decoded = decode_transfer_log(log)
            if decoded is None:
                continue
            decimals = self.token_decimals_by_address.get(decoded.token_address)
            if decimals is None:
                continue
            rows.append(
                TransferRow(
                    chain_id=chain_id,
                    block_number=decoded.block_number,
                    block_hash=decoded.block_hash,
                    tx_hash=decoded.tx_hash,
                    log_index=decoded.log_index,
                    kind="erc20",
                    token_address=decoded.token_address,
                    from_address=decoded.from_address,
                    to_address=decoded.to_address,
                    amount_raw=decoded.amount_raw,
                    amount=to_decimal(decoded.amount_raw, decimals),
                    timestamp=ts,
                )
            )
        return rows

    def _symbol_for(self, row: TransferRow) -> str:
        if row.kind == "native":
            return "ETH"
        return self.token_symbol_by_address.get(row.token_address or "", "UNKNOWN")

    async def process_block(self, session: AsyncSession, block: RpcBlock, logs: list[RpcLog]) -> None:
        chain_id = self.settings.chain_id

        if await reorg.is_reorg(session, chain_id, block.number, block.parent_hash):
            ancestor = await reorg.find_common_ancestor(
                self.rpc,
                session,
                chain_id,
                start_number=block.number,
                max_depth=self.settings.reorg_max_depth,
            )
            await reorg.handle_reorg(session, chain_id, ancestor, at=dt.datetime.now(dt.UTC))
            await session.commit()
            raise ReorgRestart(resume_from=ancestor + 1)

        await repo.upsert_block(
            session,
            repo.BlockRow(
                chain_id=chain_id,
                number=block.number,
                hash=block.hash,
                parent_hash=block.parent_hash,
                timestamp=dt.datetime.fromtimestamp(block.timestamp, tz=dt.UTC),
                tx_count=len(block.transactions),
            ),
        )

        rows = self._build_transfer_rows(block, logs)
        await repo.insert_transfers(session, rows)
        for row in rows:
            await self.screener.screen(
                session,
                chain_id=chain_id,
                tx_hash=row.tx_hash,
                block_number=row.block_number,
                from_address=row.from_address,
                to_address=row.to_address,
                amount=row.amount,
                token_symbol=self._symbol_for(row),
                at=row.timestamp,
            )
        self.metrics.record_block_indexed(block.number)

    async def process_range(self, numbers: list[int]) -> int | None:
        """Processes a contiguous block range in one transaction. Returns a resume
        cursor if a reorg forced a restart, else None."""
        blocks, logs_by_block = await self._fetch_range(numbers)
        async with session_scope() as session:
            try:
                for block in blocks:
                    await self.process_block(session, block, logs_by_block.get(block.number, []))
            except ReorgRestart as restart:
                return restart.resume_from
            await session.commit()
        return None

    async def backfill(self, cursor: int, head: int) -> int:
        number = cursor + 1
        while number <= head:
            batch_end = min(number + BACKFILL_RANGE_SIZE - 1, head)
            resume = await self.process_range(list(range(number, batch_end + 1)))
            number = resume if resume is not None else batch_end + 1
        logger.info("backfill_complete", chain_id=self.settings.chain_id, up_to=head)
        return head

    async def catch_up(self, cursor: int, new_head: int) -> int:
        """Processes cursor+1..new_head one block at a time (used by the live phase)."""
        number = cursor + 1
        while number <= new_head:
            resume = await self.process_range([number])
            number = resume if resume is not None else number + 1
        return new_head

    async def run_live(self, cursor: int) -> None:
        async def heads() -> None:
            nonlocal cursor
            try:
                async for head in watch_new_heads(self.settings.rpc_ws_url):
                    cursor = await self.catch_up(cursor, head)
            except Exception as exc:  # noqa: BLE001 - fall back to polling on any WS failure
                logger.warning("ws_failed_falling_back_to_poll", error=str(exc))
                async for head in poll_new_heads(self.rpc):
                    cursor = await self.catch_up(cursor, head)

        await heads()

    async def run(self) -> None:
        cursor, head = await self.startup()
        await self.backfill(cursor, head)

        tasks = [
            asyncio.create_task(prune_loop(self.settings.chain_id, self.settings.retention_blocks)),
            asyncio.create_task(self.metrics.flush_loop(self.settings.chain_id)),
            asyncio.create_task(self.run_live(head)),
        ]
        try:
            await asyncio.gather(*tasks)
        finally:
            for t in tasks:
                t.cancel()
            await self.rpc.aclose()
