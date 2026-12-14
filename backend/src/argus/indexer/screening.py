"""Real-time sanctions screening: hop-0 (direct) and hop-1 (one counterparty away) alerts."""

from __future__ import annotations

import asyncio
import datetime as dt
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from argus.db import repo
from argus.logging import get_logger

logger = get_logger(__name__)

SANCTIONS_RELOAD_INTERVAL_S = 600  # 10 min


@dataclass(frozen=True, slots=True)
class AlertEvent:
    chain_id: int
    tx_hash: str
    block_number: int
    severity: str
    hop: int
    sanctioned_address: str
    counterparty: str
    amount: Decimal
    token_symbol: str
    created_at: dt.datetime


class Screener:
    """Holds the in-memory sanctioned-address set and hop-1 taint map. New alerts are
    pushed onto `queue` for the SSE endpoint to consume."""

    def __init__(self) -> None:
        self._sanctioned: set[str] = set()
        self._tainted: dict[str, str] = {}
        self.queue: asyncio.Queue[AlertEvent] = asyncio.Queue()

    async def load(self, session: AsyncSession, chain_id: int) -> None:
        self._sanctioned = await repo.load_sanctioned_addresses(session)
        self._tainted = await repo.load_hop1_tainted(session, chain_id, self._sanctioned)
        logger.info("screener_loaded", sanctioned=len(self._sanctioned), tainted=len(self._tainted))

    async def screen(
        self,
        session: AsyncSession,
        *,
        chain_id: int,
        tx_hash: str,
        block_number: int,
        from_address: str,
        to_address: str,
        amount: Decimal,
        token_symbol: str,
        at: dt.datetime,
    ) -> AlertEvent | None:
        sanctioned_address: str | None = None
        counterparty: str | None = None
        severity = ""
        hop = -1

        if from_address in self._sanctioned:
            sanctioned_address, counterparty, severity, hop = from_address, to_address, "critical", 0
        elif to_address in self._sanctioned:
            sanctioned_address, counterparty, severity, hop = to_address, from_address, "critical", 0
        elif from_address in self._tainted:
            sanctioned_address, counterparty, severity, hop = self._tainted[from_address], to_address, "high", 1
        elif to_address in self._tainted:
            sanctioned_address, counterparty, severity, hop = self._tainted[to_address], from_address, "high", 1

        if sanctioned_address is None or counterparty is None:
            return None

        await repo.insert_alert(
            session,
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

        if hop == 0:
            self._tainted.setdefault(counterparty, sanctioned_address)

        event = AlertEvent(
            chain_id=chain_id,
            tx_hash=tx_hash,
            block_number=block_number,
            severity=severity,
            hop=hop,
            sanctioned_address=sanctioned_address,
            counterparty=counterparty,
            amount=amount,
            token_symbol=token_symbol,
            created_at=at,
        )
        self.queue.put_nowait(event)
        logger.warning("alert_raised", severity=severity, hop=hop, tx_hash=tx_hash)
        return event

    async def reload_loop(self, chain_id: int) -> None:  # pragma: no cover - thin wrapper
        from argus.db.session import session_scope

        while True:
            await asyncio.sleep(SANCTIONS_RELOAD_INTERVAL_S)
            async with session_scope() as session:
                await self.load(session, chain_id)
