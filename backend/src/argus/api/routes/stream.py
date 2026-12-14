"""Server-Sent Events: new alerts and new transfers. Implemented by polling Postgres
rather than an in-process queue, since the API and indexer are separate Fly.io
processes (see docs/DECISIONS.md)."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import StreamingResponse

from argus.api.deps import get_session
from argus.api.routes.transfers import transfer_to_out
from argus.config import Settings, get_settings
from argus.db.models import Alert, Transfer
from argus.db.session import session_scope
from argus.rpc.ratelimit import TokenBucket

router = APIRouter(tags=["stream"])

POLL_INTERVAL_S = 1.0
TRANSFER_STREAM_MAX_RPS = 10.0


def _sse(event: str, data: dict[str, Any]) -> bytes:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n".encode()


@router.get("/stream/alerts")
async def stream_alerts(
    session: AsyncSession = Depends(get_session), settings: Settings = Depends(get_settings)
) -> StreamingResponse:
    async def generator() -> AsyncIterator[bytes]:
        last_id = (
            await session.execute(
                select(Alert.id).where(Alert.chain_id == settings.chain_id).order_by(Alert.id.desc()).limit(1)
            )
        ).scalar_one_or_none() or 0
        yield b": connected\n\n"
        while True:
            async with session_scope() as s:
                rows = (
                    (
                        await s.execute(
                            select(Alert)
                            .where(Alert.chain_id == settings.chain_id, Alert.id > last_id)
                            .order_by(Alert.id)
                        )
                    )
                    .scalars()
                    .all()
                )
            for alert in rows:
                last_id = alert.id
                yield _sse(
                    "alert",
                    {
                        "id": alert.id,
                        "chain_id": alert.chain_id,
                        "severity": alert.severity,
                        "hop": alert.hop,
                        "tx_hash": alert.tx_hash,
                        "block_number": alert.block_number,
                        "sanctioned_address": alert.sanctioned_address,
                        "counterparty": alert.counterparty,
                        "amount": str(alert.amount),
                        "token_symbol": alert.token_symbol,
                        "created_at": alert.created_at.isoformat(),
                        "reorged": alert.reorged,
                    },
                )
            await asyncio.sleep(POLL_INTERVAL_S)

    return StreamingResponse(generator(), media_type="text/event-stream")


@router.get("/stream/transfers")
async def stream_transfers(
    session: AsyncSession = Depends(get_session), settings: Settings = Depends(get_settings)
) -> StreamingResponse:
    async def generator() -> AsyncIterator[bytes]:
        bucket = TokenBucket(rate=TRANSFER_STREAM_MAX_RPS, burst=TRANSFER_STREAM_MAX_RPS)
        last_id = (
            await session.execute(
                select(Transfer.id).where(Transfer.chain_id == settings.chain_id).order_by(Transfer.id.desc()).limit(1)
            )
        ).scalar_one_or_none() or 0
        yield b": connected\n\n"
        while True:
            async with session_scope() as s:
                rows = (
                    (
                        await s.execute(
                            select(Transfer)
                            .where(Transfer.chain_id == settings.chain_id, Transfer.id > last_id)
                            .order_by(Transfer.id)
                            .limit(200)
                        )
                    )
                    .scalars()
                    .all()
                )
                for t in rows:
                    last_id = t.id
                    await bucket.acquire()
                    out = await transfer_to_out(s, settings.chain_id, t)
                    yield _sse("transfer", json.loads(out.model_dump_json()))
            await asyncio.sleep(0.2)

    return StreamingResponse(generator(), media_type="text/event-stream")
