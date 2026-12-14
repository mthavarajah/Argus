from __future__ import annotations

import datetime as dt
from decimal import Decimal

import pytest

from argus.db import repo
from argus.indexer.pruner import prune_once

CHAIN_ID = 1
NOW = dt.datetime.now(dt.UTC)


async def _seed(session, numbers: list[int]) -> None:
    for n in numbers:
        await repo.upsert_block(
            session,
            repo.BlockRow(
                chain_id=CHAIN_ID, number=n, hash=f"0xh{n}", parent_hash=f"0xh{n - 1}", timestamp=NOW, tx_count=0
            ),
        )
        await repo.insert_transfers(
            session,
            [
                repo.TransferRow(
                    chain_id=CHAIN_ID,
                    block_number=n,
                    block_hash=f"0xh{n}",
                    tx_hash=f"0xtx{n}",
                    log_index=-1,
                    kind="native",
                    token_address=None,
                    from_address="0xfrom",
                    to_address="0xto",
                    amount_raw=1,
                    amount=Decimal("0.000000000000000001"),
                    timestamp=NOW,
                )
            ],
        )


@pytest.mark.asyncio
async def test_prune_removes_blocks_below_retention_window(session) -> None:
    await _seed(session, [1, 2, 3, 4, 5])
    await repo.upsert_indexer_state(session, CHAIN_ID, head_block=5)
    await session.commit()

    removed = await prune_once(session, CHAIN_ID, retention_blocks=2)
    await session.commit()

    assert removed == 2  # blocks 1 and 2 are below cutoff (5 - 2 = 3)
    assert await repo.get_block_hash(session, CHAIN_ID, 1) is None
    assert await repo.get_block_hash(session, CHAIN_ID, 2) is None
    assert await repo.get_block_hash(session, CHAIN_ID, 3) is not None


@pytest.mark.asyncio
async def test_prune_is_noop_when_within_retention_window(session) -> None:
    await _seed(session, [1, 2, 3])
    await repo.upsert_indexer_state(session, CHAIN_ID, head_block=3)
    await session.commit()

    removed = await prune_once(session, CHAIN_ID, retention_blocks=10)
    assert removed == 0


@pytest.mark.asyncio
async def test_prune_is_noop_when_no_indexer_state_yet(session) -> None:
    removed = await prune_once(session, CHAIN_ID, retention_blocks=10)
    assert removed == 0
