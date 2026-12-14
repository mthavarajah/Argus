from __future__ import annotations

import pytest
from sqlalchemy import func, select

from argus.config import Settings
from argus.db import repo
from argus.db.models import Alert, Block, Transfer
from argus.decode.erc20 import TRANSFER_TOPIC0
from argus.indexer.runner import IndexerRunner
from argus.rpc.types import RpcLog

CHAIN_ID = 1
USDC = "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"
ALICE = "0xaaaa00000000000000000000000000000000aaaa"[:42]
BOB = "0xbbbb00000000000000000000000000000000bbbb"[:42]
SANCTIONED = "0x5a5a000000000000000000000000000000005a5a"[:42]


def _raw_block(number: int, parent_hash: str, txs: list[dict]) -> dict:
    return {
        "number": hex(number),
        "hash": f"0x{'a' * 63}{number}",
        "parentHash": parent_hash,
        "timestamp": hex(1_700_000_000 + number),
        "transactions": txs,
    }


def _native_tx(tx_hash: str, from_addr: str, to_addr: str, value_wei: int) -> dict:
    return {
        "hash": tx_hash,
        "from": from_addr,
        "to": to_addr,
        "value": hex(value_wei),
        "transactionIndex": "0x0",
    }


class _FakeRpc:
    def __init__(self, blocks_by_number: dict[int, dict], logs: list[RpcLog]) -> None:
        self._blocks = blocks_by_number
        self._logs = logs
        self.get_logs_calls: list[tuple[int, int]] = []

    async def verify_chain_id(self, expected: int) -> int:
        return expected

    async def get_block_number(self) -> int:
        return max(self._blocks)

    async def get_blocks(self, numbers: list[int]) -> list[dict]:
        return [self._blocks[n] for n in numbers]

    async def get_logs(self, from_block: int, to_block: int, *, address=None, topics=None) -> list[RpcLog]:
        self.get_logs_calls.append((from_block, to_block))
        return [log for log in self._logs if from_block <= log.block_number <= to_block]

    async def call(self, method: str, params: list) -> dict | None:
        raise AssertionError("no reorg expected in this test")

    async def aclose(self) -> None:
        pass


def _erc20_log(block_number: int, from_addr: str, to_addr: str, amount_raw: int) -> RpcLog:
    def pad(addr: str) -> str:
        return "0x" + "00" * 12 + addr[2:]

    return RpcLog.model_validate(
        {
            "address": USDC,
            "topics": [TRANSFER_TOPIC0, pad(from_addr), pad(to_addr)],
            "data": "0x" + amount_raw.to_bytes(32, "big").hex(),
            "blockNumber": hex(block_number),
            "blockHash": f"0x{'a' * 63}{block_number}",
            "transactionHash": f"0x{'b' * 63}{block_number}",
            "logIndex": "0x0",
            "removed": False,
        }
    )


@pytest.fixture
def settings() -> Settings:
    return Settings(
        chain_id=CHAIN_ID,
        database_url="postgresql+asyncpg://unused/unused",
        tracked_tokens="USDC",
    )


@pytest.mark.asyncio
async def test_backfill_writes_blocks_transfers_and_raises_alert(session, settings, monkeypatch) -> None:
    import argus.indexer.runner as runner_module

    monkeypatch.setattr(runner_module, "session_scope", _session_scope_factory(session))

    await repo.upsert_token(session, chain_id=CHAIN_ID, address=USDC, symbol="USDC", decimals=6, source="t")
    await repo.upsert_sanctioned_address(session, address=SANCTIONED, program="SDN", source="t")
    await session.commit()

    blocks = {
        1: _raw_block(1, "0xgenesis", [_native_tx("0xtx1", SANCTIONED, ALICE, 10**18)]),
        2: _raw_block(2, f"0x{'a' * 63}1", []),
    }
    logs = [_erc20_log(2, ALICE, BOB, 5_000_000)]
    rpc = _FakeRpc(blocks, logs)

    runner = IndexerRunner(settings, rpc=rpc)
    cursor, head = await runner.startup()
    assert cursor == 0
    assert head == 2

    await runner.backfill(cursor, head)

    block_count = (await session.execute(select(func.count()).select_from(Block))).scalar_one()
    transfer_count = (await session.execute(select(func.count()).select_from(Transfer))).scalar_one()
    assert block_count == 2
    assert transfer_count == 2  # native (block1) + erc20 (block2)

    alerts = (await session.execute(select(Alert).order_by(Alert.id))).scalars().all()
    assert len(alerts) == 2  # hop-0 (sanctioned -> alice) then hop-1 (alice -> bob)
    assert alerts[0].severity == "critical"
    assert alerts[0].hop == 0
    assert alerts[0].counterparty == ALICE
    assert alerts[1].severity == "high"
    assert alerts[1].hop == 1
    assert alerts[1].counterparty == BOB


def _session_scope_factory(session):
    class _Ctx:
        def __call__(self):
            return self

        async def __aenter__(self):
            return session

        async def __aexit__(self, *exc: object) -> bool:
            return False

    return _Ctx()
