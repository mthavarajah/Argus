from __future__ import annotations

import datetime as dt
from decimal import Decimal

import pytest

from argus.db import repo
from argus.indexer import reorg

CHAIN_ID = 1
NOW = dt.datetime(2026, 1, 1, tzinfo=dt.UTC)


class FakeRpc:
    """Stands in for RpcClient.call('eth_getBlockByNumber', [hex(n), False]) during
    find_common_ancestor: returns the canonical hash configured for block `n`."""

    def __init__(self, canonical_hashes: dict[int, str]) -> None:
        self.canonical_hashes = canonical_hashes

    async def call(self, method: str, params: list) -> dict | None:
        assert method == "eth_getBlockByNumber"
        number = int(params[0], 16)
        if number not in self.canonical_hashes:
            return None
        return {"hash": self.canonical_hashes[number]}


async def _seed_chain(session, length: int) -> None:
    for n in range(1, length + 1):
        await repo.upsert_block(
            session,
            repo.BlockRow(
                chain_id=CHAIN_ID,
                number=n,
                hash=f"0xh{n}",
                parent_hash=f"0xh{n - 1}" if n > 1 else "0xgenesis",
                timestamp=NOW,
                tx_count=0,
            ),
        )
    await session.commit()


@pytest.mark.asyncio
async def test_no_reorg_when_parent_matches(session) -> None:
    await _seed_chain(session, 5)
    assert await reorg.is_reorg(session, CHAIN_ID, 6, "0xh5") is False


@pytest.mark.asyncio
async def test_reorg_detected_on_parent_mismatch(session) -> None:
    await _seed_chain(session, 5)
    assert await reorg.is_reorg(session, CHAIN_ID, 6, "0xSOMETHING_ELSE") is True


@pytest.mark.asyncio
async def test_one_block_reorg_finds_ancestor_at_4(session) -> None:
    await _seed_chain(session, 5)
    # Canonical chain agrees up to block 4; block 5 is different on-chain now.
    rpc = FakeRpc({5: "0xh5_new", 4: "0xh4"})
    ancestor = await reorg.find_common_ancestor(rpc, session, CHAIN_ID, start_number=6, max_depth=64)
    assert ancestor == 4


@pytest.mark.asyncio
async def test_three_block_reorg_finds_ancestor_at_2(session) -> None:
    await _seed_chain(session, 5)
    rpc = FakeRpc({5: "0xh5_new", 4: "0xh4_new", 3: "0xh3_new", 2: "0xh2"})
    ancestor = await reorg.find_common_ancestor(rpc, session, CHAIN_ID, start_number=6, max_depth=64)
    assert ancestor == 2


@pytest.mark.asyncio
async def test_reorg_deeper_than_max_depth_raises(session) -> None:
    await _seed_chain(session, 5)
    # Canonical never matches stored hashes -> no ancestor within max_depth.
    rpc = FakeRpc({n: f"0xdiverged{n}" for n in range(1, 6)})
    with pytest.raises(reorg.ReorgDepthExceeded):
        await reorg.find_common_ancestor(rpc, session, CHAIN_ID, start_number=6, max_depth=2)


@pytest.mark.asyncio
async def test_handle_reorg_deletes_above_ancestor_and_marks_alerts(session) -> None:
    await _seed_chain(session, 5)
    await repo.insert_alert(
        session,
        chain_id=CHAIN_ID,
        tx_hash="0xtx5",
        block_number=5,
        severity="critical",
        hop=0,
        sanctioned_address="0xsanctioned",
        counterparty="0xcounterparty",
        amount=Decimal("1.5"),
        token_symbol="ETH",
    )
    await session.commit()

    removed = await reorg.handle_reorg(session, CHAIN_ID, ancestor=4, at=NOW)
    await session.commit()

    assert removed == 1
    assert await repo.get_block_hash(session, CHAIN_ID, 5) is None
    assert await repo.get_block_hash(session, CHAIN_ID, 4) is not None

    state = await repo.get_indexer_state(session, CHAIN_ID)
    assert state is not None
    assert state.reorg_count == 1

    from sqlalchemy import select

    from argus.db.models import Alert

    alert = (await session.execute(select(Alert))).scalar_one()
    assert alert.reorged is True


@pytest.mark.asyncio
async def test_reprocessing_same_block_is_idempotent(session) -> None:
    row = repo.BlockRow(chain_id=CHAIN_ID, number=1, hash="0xh1", parent_hash="0xgenesis", timestamp=NOW, tx_count=1)
    await repo.upsert_block(session, row)
    await repo.upsert_block(session, row)
    await session.commit()

    transfer = repo.TransferRow(
        chain_id=CHAIN_ID,
        block_number=1,
        block_hash="0xh1",
        tx_hash="0xtx1",
        log_index=-1,
        kind="native",
        token_address=None,
        from_address="0xfrom",
        to_address="0xto",
        amount_raw=10**18,
        amount=Decimal("1"),
        timestamp=NOW,
    )
    await repo.insert_transfers(session, [transfer])
    await repo.insert_transfers(session, [transfer])
    await session.commit()

    from sqlalchemy import func, select

    from argus.db.models import Block, Transfer

    block_count = (await session.execute(select(func.count()).select_from(Block))).scalar_one()
    transfer_count = (await session.execute(select(func.count()).select_from(Transfer))).scalar_one()
    assert block_count == 1
    assert transfer_count == 1
