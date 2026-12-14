from __future__ import annotations

import asyncio

import pytest

from argus.rpc.ratelimit import TokenBucket


@pytest.mark.asyncio
async def test_acquire_within_capacity_is_immediate() -> None:
    bucket = TokenBucket(rate=10, burst=10)
    await asyncio.wait_for(bucket.acquire(cost=5), timeout=1)


@pytest.mark.asyncio
async def test_acquire_cost_above_capacity_does_not_deadlock() -> None:
    # Regression test: a batched RPC call used to pass cost=batch_size, which could
    # exceed the bucket's capacity and wait forever since tokens never exceed capacity.
    bucket = TokenBucket(rate=10, burst=10)
    await asyncio.wait_for(bucket.acquire(cost=25), timeout=2)


@pytest.mark.asyncio
async def test_acquire_waits_when_tokens_exhausted() -> None:
    bucket = TokenBucket(rate=100, burst=1)
    await bucket.acquire(cost=1)  # drain the single token
    loop = asyncio.get_event_loop()
    start = loop.time()
    await asyncio.wait_for(bucket.acquire(cost=1), timeout=1)
    assert loop.time() - start > 0  # had to wait for a refill, not instant
