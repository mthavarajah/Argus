from __future__ import annotations

import datetime as dt
from decimal import Decimal

import httpx
import pytest

from argus.api.deps import get_session
from argus.api.main import app
from argus.db import repo

CHAIN_ID = 1
NOW = dt.datetime.now(dt.UTC)

USDC = "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"
ALICE = "0xaaaa00000000000000000000000000000000aaaa"[:42]
BOB = "0xbbbb00000000000000000000000000000000bbbb"[:42]
SANCTIONED = "0x5a5a000000000000000000000000000000005a5a"[:42]
TX_HASH = "0x" + "11" * 32


@pytest.fixture
async def seeded(session):
    await repo.upsert_token(session, chain_id=CHAIN_ID, address=USDC, symbol="USDC", decimals=6, source="test")
    await repo.upsert_sanctioned_address(session, address=SANCTIONED, program="SDN", source="test")
    await repo.upsert_block(
        session,
        repo.BlockRow(chain_id=CHAIN_ID, number=1, hash="0xh1", parent_hash="0xgenesis", timestamp=NOW, tx_count=1),
    )
    await repo.insert_transfers(
        session,
        [
            repo.TransferRow(
                chain_id=CHAIN_ID,
                block_number=1,
                block_hash="0xh1",
                tx_hash=TX_HASH,
                log_index=0,
                kind="erc20",
                token_address=USDC,
                from_address=ALICE,
                to_address=BOB,
                amount_raw=1_000_000,
                amount=Decimal("1"),
                timestamp=NOW,
            )
        ],
    )
    await repo.insert_alert(
        session,
        chain_id=CHAIN_ID,
        tx_hash=TX_HASH,
        block_number=1,
        severity="critical",
        hop=0,
        sanctioned_address=SANCTIONED,
        counterparty=ALICE,
        amount=Decimal("1"),
        token_symbol="USDC",
    )
    await repo.upsert_indexer_state(
        session, CHAIN_ID, last_indexed_block=1, last_finalized_block=1, head_block=1, blocks_per_sec=2.5
    )
    await session.commit()
    return session


@pytest.fixture
async def client(seeded):
    async def override_get_session():
        yield seeded

    app.dependency_overrides[get_session] = override_get_session
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_health(client) -> None:
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["db"] is True


@pytest.mark.asyncio
async def test_stats(client) -> None:
    resp = await client.get("/stats")
    assert resp.status_code == 200
    body = resp.json()
    assert body["head_block"] == 1
    assert body["reorg_count"] == 0
    assert body["transfers_24h"] == 1
    assert body["alerts_24h"] == 1


@pytest.mark.asyncio
async def test_latest_transfers(client) -> None:
    resp = await client.get("/transfers/latest")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 1
    assert body[0]["token_symbol"] == "USDC"
    assert body[0]["from_address"] == ALICE


@pytest.mark.asyncio
async def test_address_summary(client) -> None:
    resp = await client.get(f"/address/{ALICE}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["address"] == ALICE
    assert body["risk"] == "high"  # Alice is the hop-1 counterparty in the seeded alert


@pytest.mark.asyncio
async def test_address_summary_rejects_bad_address(client) -> None:
    resp = await client.get("/address/not-an-address")
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_address_transfers(client) -> None:
    resp = await client.get(f"/address/{ALICE}/transfers")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["items"]) == 1


@pytest.mark.asyncio
async def test_address_graph(client) -> None:
    resp = await client.get(f"/address/{ALICE}/graph", params={"depth": 1})
    assert resp.status_code == 200
    body = resp.json()
    ids = {n["id"] for n in body["nodes"]}
    assert ALICE in ids
    assert BOB in ids


@pytest.mark.asyncio
async def test_tx_flow(client) -> None:
    resp = await client.get(f"/tx/{TX_HASH}/flow")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["links"]) == 1
    assert body["links"][0]["token"] == "USDC"


@pytest.mark.asyncio
async def test_tx_flow_rejects_bad_hash(client) -> None:
    resp = await client.get("/tx/0xdeadbeef/flow")
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_flows_sankey(client) -> None:
    resp = await client.get("/flows/sankey", params={"hours": 24})
    assert resp.status_code == 200
    body = resp.json()
    assert "nodes" in body and "links" in body


@pytest.mark.asyncio
async def test_alerts_list(client) -> None:
    resp = await client.get("/alerts")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 1
    assert body[0]["severity"] == "critical"


@pytest.mark.asyncio
async def test_alerts_filter_by_severity_excludes_others(client) -> None:
    resp = await client.get("/alerts", params={"severity": "medium"})
    assert resp.status_code == 200
    assert resp.json() == []
