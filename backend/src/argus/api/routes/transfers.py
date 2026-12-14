from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from argus.api.deps import get_session
from argus.api.schemas import TransferOut
from argus.config import Settings, get_settings
from argus.db.models import Token, Transfer

router = APIRouter(tags=["transfers"])


async def transfer_to_out(session: AsyncSession, chain_id: int, t: Transfer) -> TransferOut:
    symbol = "ETH"
    if t.token_address is not None:
        result = await session.execute(
            select(Token.symbol).where(Token.chain_id == chain_id, Token.address == t.token_address)
        )
        symbol = result.scalar_one_or_none() or t.token_address[:8]
    return TransferOut(
        id=t.id,
        chain_id=t.chain_id,
        block_number=t.block_number,
        tx_hash=t.tx_hash,
        log_index=t.log_index,
        kind=t.kind,
        token_address=t.token_address,
        token_symbol=symbol,
        from_address=t.from_address,
        to_address=t.to_address,
        amount=t.amount,
        timestamp=t.timestamp,
    )


@router.get("/transfers/latest", response_model=list[TransferOut])
async def latest_transfers(
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> list[TransferOut]:
    result = await session.execute(
        select(Transfer)
        .where(Transfer.chain_id == settings.chain_id)
        .order_by(Transfer.block_number.desc(), Transfer.id.desc())
        .limit(limit)
    )
    rows = result.scalars().all()
    return [await transfer_to_out(session, settings.chain_id, t) for t in rows]
