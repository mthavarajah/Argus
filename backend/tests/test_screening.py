from __future__ import annotations

import datetime as dt
from decimal import Decimal

import pytest

from argus.db import repo
from argus.indexer.screening import Screener

CHAIN_ID = 1
NOW = dt.datetime(2026, 1, 1, tzinfo=dt.UTC)
SANCTIONED = "0xsanctioned0000000000000000000000000000"
INNOCENT_A = "0xaaaa000000000000000000000000000000aaaa"
INNOCENT_B = "0xbbbb000000000000000000000000000000bbbb"


@pytest.mark.asyncio
async def test_hop0_alert_when_sender_is_sanctioned(session) -> None:
    await repo.upsert_sanctioned_address(session, address=SANCTIONED, program="SDN", source="test")
    await session.commit()

    screener = Screener()
    await screener.load(session, CHAIN_ID)

    event = await screener.screen(
        session,
        chain_id=CHAIN_ID,
        tx_hash="0xtx1",
        block_number=1,
        from_address=SANCTIONED,
        to_address=INNOCENT_A,
        amount=Decimal("5"),
        token_symbol="ETH",
        at=NOW,
    )
    await session.commit()

    assert event is not None
    assert event.severity == "critical"
    assert event.hop == 0
    assert event.sanctioned_address == SANCTIONED
    assert event.counterparty == INNOCENT_A


@pytest.mark.asyncio
async def test_hop0_alert_when_receiver_is_sanctioned(session) -> None:
    await repo.upsert_sanctioned_address(session, address=SANCTIONED, program="SDN", source="test")
    await session.commit()
    screener = Screener()
    await screener.load(session, CHAIN_ID)

    event = await screener.screen(
        session,
        chain_id=CHAIN_ID,
        tx_hash="0xtx2",
        block_number=1,
        from_address=INNOCENT_A,
        to_address=SANCTIONED,
        amount=Decimal("2"),
        token_symbol="ETH",
        at=NOW,
    )
    assert event is not None
    assert event.severity == "critical"
    assert event.hop == 0


@pytest.mark.asyncio
async def test_hop1_alert_for_direct_counterparty_of_sanctioned(session) -> None:
    await repo.upsert_sanctioned_address(session, address=SANCTIONED, program="SDN", source="test")
    await session.commit()
    screener = Screener()
    await screener.load(session, CHAIN_ID)

    # First: sanctioned -> A (hop 0, taints A).
    await screener.screen(
        session,
        chain_id=CHAIN_ID,
        tx_hash="0xtx1",
        block_number=1,
        from_address=SANCTIONED,
        to_address=INNOCENT_A,
        amount=Decimal("5"),
        token_symbol="ETH",
        at=NOW,
    )
    await session.commit()

    # Then: A -> B should be flagged hop 1.
    event = await screener.screen(
        session,
        chain_id=CHAIN_ID,
        tx_hash="0xtx2",
        block_number=2,
        from_address=INNOCENT_A,
        to_address=INNOCENT_B,
        amount=Decimal("3"),
        token_symbol="ETH",
        at=NOW,
    )
    await session.commit()

    assert event is not None
    assert event.severity == "high"
    assert event.hop == 1
    assert event.sanctioned_address == SANCTIONED
    assert event.counterparty == INNOCENT_B


@pytest.mark.asyncio
async def test_no_alert_for_clean_transfer(session) -> None:
    screener = Screener()
    await screener.load(session, CHAIN_ID)
    event = await screener.screen(
        session,
        chain_id=CHAIN_ID,
        tx_hash="0xtx3",
        block_number=1,
        from_address=INNOCENT_A,
        to_address=INNOCENT_B,
        amount=Decimal("1"),
        token_symbol="ETH",
        at=NOW,
    )
    assert event is None


@pytest.mark.asyncio
async def test_hop1_set_is_rebuilt_from_db_at_startup(session) -> None:
    await repo.upsert_sanctioned_address(session, address=SANCTIONED, program="SDN", source="test")
    transfer = repo.TransferRow(
        chain_id=CHAIN_ID,
        block_number=1,
        block_hash="0xh1",
        tx_hash="0xtx1",
        log_index=-1,
        kind="native",
        token_address=None,
        from_address=SANCTIONED,
        to_address=INNOCENT_A,
        amount_raw=10**18,
        amount=Decimal("1"),
        timestamp=NOW,
    )
    await repo.insert_transfers(session, [transfer])
    await session.commit()

    screener = Screener()
    await screener.load(session, CHAIN_ID)

    event = await screener.screen(
        session,
        chain_id=CHAIN_ID,
        tx_hash="0xtx2",
        block_number=2,
        from_address=INNOCENT_A,
        to_address=INNOCENT_B,
        amount=Decimal("1"),
        token_symbol="ETH",
        at=NOW,
    )
    assert event is not None
    assert event.hop == 1
