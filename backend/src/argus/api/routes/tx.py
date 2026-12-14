from __future__ import annotations

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from argus.amounts import ETH_DECIMALS, to_decimal
from argus.api.deps import get_session
from argus.api.schemas import TX_HASH_PATTERN, SankeyResponse
from argus.config import Settings, get_settings
from argus.db import repo
from argus.db.models import Transfer
from argus.decode.traces import decode_internal_transfers
from argus.graph.sankey import build_tx_flow_sankey, token_symbol_lookup
from argus.rpc.client import RpcClient

router = APIRouter(tags=["tx"])

TxHash = Annotated[str, Path(pattern=TX_HASH_PATTERN)]


@router.get("/tx/{hash}/flow", response_model=SankeyResponse)
async def tx_flow(
    hash: TxHash,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> SankeyResponse:
    result = await session.execute(
        select(Transfer)
        .where(Transfer.chain_id == settings.chain_id, Transfer.tx_hash == hash)
        .order_by(Transfer.log_index)
    )
    rows: list[object] = list(result.scalars().all())

    if settings.enable_traces and not any(getattr(r, "kind", None) == "internal" for r in rows):
        rows = await _augment_with_traces(session, settings, hash, rows)

    if not rows:
        raise HTTPException(status_code=404, detail="no transfers found for this transaction")

    symbols = await token_symbol_lookup(session, settings.chain_id)
    nodes, links = build_tx_flow_sankey(rows, symbols)  # type: ignore[arg-type]
    return SankeyResponse(nodes=nodes, links=links)


async def _augment_with_traces(
    session: AsyncSession, settings: Settings, tx_hash: str, rows: list[object]
) -> list[object]:
    if rows:
        anchor = rows[0]
        block_number, block_hash, timestamp = anchor.block_number, anchor.block_hash, anchor.timestamp  # type: ignore[attr-defined]
    else:
        client = RpcClient(settings.rpc_http_url, max_rps=settings.rpc_max_rps)
        try:
            tx = await client.call("eth_getTransactionByHash", [tx_hash])
            if tx is None:
                return rows
            block_number = int(tx["blockNumber"], 16)
            block_hash = tx["blockHash"]
            blk = await client.call("eth_getBlockByNumber", [tx["blockNumber"], False])
            timestamp = dt.datetime.fromtimestamp(int(blk["timestamp"], 16), tz=dt.UTC)
        finally:
            await client.aclose()

    client = RpcClient(settings.rpc_http_url, max_rps=settings.rpc_max_rps)
    try:
        trace = await client.trace_transaction(tx_hash)
    finally:
        await client.aclose()

    internal = decode_internal_transfers(trace)
    if not internal:
        return rows

    new_rows = [
        repo.TransferRow(
            chain_id=settings.chain_id,
            block_number=block_number,
            block_hash=block_hash,
            tx_hash=tx_hash,
            log_index=it.log_index,
            kind="internal",
            token_address=None,
            from_address=it.from_address,
            to_address=it.to_address,
            amount_raw=it.amount_raw,
            amount=to_decimal(it.amount_raw, ETH_DECIMALS),
            timestamp=timestamp,
        )
        for it in internal
    ]
    await repo.insert_transfers(session, new_rows)
    await session.commit()
    return rows + new_rows
