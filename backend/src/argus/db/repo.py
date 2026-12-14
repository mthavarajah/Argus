"""Idempotent upsert helpers and reorg rollback, shared by the indexer and CLI."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from argus.db.models import Alert, Block, IndexerState, Label, SanctionedAddress, Token, Transfer


@dataclass(frozen=True, slots=True)
class BlockRow:
    chain_id: int
    number: int
    hash: str
    parent_hash: str
    timestamp: dt.datetime
    tx_count: int


@dataclass(frozen=True, slots=True)
class TransferRow:
    chain_id: int
    block_number: int
    block_hash: str
    tx_hash: str
    log_index: int
    kind: str
    token_address: str | None
    from_address: str
    to_address: str
    amount_raw: int
    amount: Decimal
    timestamp: dt.datetime


async def upsert_block(session: AsyncSession, row: BlockRow) -> None:
    stmt = (
        pg_insert(Block)
        .values(
            chain_id=row.chain_id,
            number=row.number,
            hash=row.hash,
            parent_hash=row.parent_hash,
            timestamp=row.timestamp,
            tx_count=row.tx_count,
        )
        .on_conflict_do_nothing(index_elements=["chain_id", "number"])
    )
    await session.execute(stmt)


async def insert_transfers(session: AsyncSession, rows: list[TransferRow]) -> None:
    if not rows:
        return
    values = [
        {
            "chain_id": r.chain_id,
            "block_number": r.block_number,
            "block_hash": r.block_hash,
            "tx_hash": r.tx_hash,
            "log_index": r.log_index,
            "kind": r.kind,
            "token_address": r.token_address,
            "from_address": r.from_address,
            "to_address": r.to_address,
            "amount_raw": r.amount_raw,
            "amount": r.amount,
            "timestamp": r.timestamp,
        }
        for r in rows
    ]
    stmt = pg_insert(Transfer).values(values)
    stmt = stmt.on_conflict_do_nothing(index_elements=["chain_id", "tx_hash", "log_index"])
    await session.execute(stmt)


async def get_block_hash(session: AsyncSession, chain_id: int, number: int) -> str | None:
    result = await session.execute(select(Block.hash).where(Block.chain_id == chain_id, Block.number == number))
    return result.scalar_one_or_none()


async def rollback_to_ancestor(session: AsyncSession, chain_id: int, ancestor: int) -> int:
    """Delete blocks/transfers above `ancestor`, mark their alerts reorged. Returns the number
    of blocks removed."""
    result = await session.execute(
        delete(Block).where(Block.chain_id == chain_id, Block.number > ancestor).returning(Block.number)
    )
    removed = result.scalars().all()
    await session.execute(delete(Transfer).where(Transfer.chain_id == chain_id, Transfer.block_number > ancestor))
    await session.execute(
        update(Alert).where(Alert.chain_id == chain_id, Alert.block_number > ancestor).values(reorged=True)
    )
    return len(removed)


async def get_indexer_state(session: AsyncSession, chain_id: int) -> IndexerState | None:
    result = await session.execute(select(IndexerState).where(IndexerState.chain_id == chain_id))
    return result.scalar_one_or_none()


async def upsert_indexer_state(
    session: AsyncSession,
    chain_id: int,
    **fields: object,
) -> None:
    stmt = pg_insert(IndexerState).values(chain_id=chain_id, **fields)
    update_fields = {k: stmt.excluded[k] for k in fields}
    stmt = stmt.on_conflict_do_update(index_elements=["chain_id"], set_=update_fields)
    await session.execute(stmt)


async def record_reorg(session: AsyncSession, chain_id: int, at: dt.datetime) -> None:
    state = await get_indexer_state(session, chain_id)
    reorg_count = (state.reorg_count if state else 0) + 1
    await upsert_indexer_state(session, chain_id, reorg_count=reorg_count, last_reorg_at=at)


async def upsert_token(
    session: AsyncSession, *, chain_id: int, address: str, symbol: str, decimals: int, source: str
) -> None:
    stmt = (
        pg_insert(Token)
        .values(chain_id=chain_id, address=address, symbol=symbol, decimals=decimals, source=source)
        .on_conflict_do_update(
            index_elements=["chain_id", "address"],
            set_={"symbol": symbol, "decimals": decimals, "source": source},
        )
    )
    await session.execute(stmt)


async def upsert_label(session: AsyncSession, *, address: str, name: str, category: str, source: str) -> None:
    stmt = (
        pg_insert(Label)
        .values(address=address, name=name, category=category, source=source)
        .on_conflict_do_update(index_elements=["address"], set_={"name": name, "category": category, "source": source})
    )
    await session.execute(stmt)


async def upsert_sanctioned_address(session: AsyncSession, *, address: str, program: str, source: str) -> None:
    stmt = (
        pg_insert(SanctionedAddress)
        .values(address=address, program=program, source=source)
        .on_conflict_do_update(index_elements=["address"], set_={"program": program, "source": source})
    )
    await session.execute(stmt)


async def load_sanctioned_addresses(session: AsyncSession) -> set[str]:
    result = await session.execute(select(SanctionedAddress.address))
    return set(result.scalars().all())


async def load_hop1_tainted(session: AsyncSession, chain_id: int, sanctioned: set[str]) -> dict[str, str]:
    """Addresses that have directly received a transfer from a sanctioned address,
    mapped to the sanctioned address that tainted them (first one found)."""
    if not sanctioned:
        return {}
    result = await session.execute(
        select(Transfer.from_address, Transfer.to_address).where(
            Transfer.chain_id == chain_id, Transfer.from_address.in_(sanctioned)
        )
    )
    tainted: dict[str, str] = {}
    for from_address, to_address in result.all():
        tainted.setdefault(to_address, from_address)
    return tainted


async def load_tokens(session: AsyncSession, chain_id: int) -> list[Token]:
    result = await session.execute(select(Token).where(Token.chain_id == chain_id))
    return list(result.scalars().all())


async def insert_alert(
    session: AsyncSession,
    *,
    chain_id: int,
    tx_hash: str,
    block_number: int,
    severity: str,
    hop: int,
    sanctioned_address: str,
    counterparty: str,
    amount: Decimal,
    token_symbol: str,
) -> None:
    session.add(
        Alert(
            chain_id=chain_id,
            tx_hash=tx_hash,
            block_number=block_number,
            severity=severity,
            hop=hop,
            sanctioned_address=sanctioned_address,
            counterparty=counterparty,
            amount=amount,
            token_symbol=token_symbol,
        )
    )
