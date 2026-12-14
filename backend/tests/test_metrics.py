from __future__ import annotations

import pytest

import argus.indexer.metrics as metrics_module
from argus.db import repo

CHAIN_ID = 1


class _FakeSessionScope:
    def __init__(self, session) -> None:
        self._session = session

    def __call__(self):
        return self

    async def __aenter__(self):
        return self._session

    async def __aexit__(self, *exc: object) -> bool:
        return False


def test_record_block_indexed_tracks_max() -> None:
    tracker = metrics_module.MetricsTracker()
    tracker.record_block_indexed(5)
    tracker.record_block_indexed(3)
    tracker.record_block_indexed(9)
    assert tracker.last_indexed_block == 9


def test_record_head_sets_head_block() -> None:
    tracker = metrics_module.MetricsTracker()
    tracker.record_head(42)
    assert tracker.head_block == 42


@pytest.mark.asyncio
async def test_flush_upserts_indexer_state(session, monkeypatch) -> None:
    monkeypatch.setattr(metrics_module, "session_scope", _FakeSessionScope(session))

    tracker = metrics_module.MetricsTracker()
    tracker.record_head(10)
    tracker.record_block_indexed(8)
    await tracker.flush(CHAIN_ID)

    state = await repo.get_indexer_state(session, CHAIN_ID)
    assert state is not None
    assert state.head_block == 10
    assert state.last_indexed_block == 8
