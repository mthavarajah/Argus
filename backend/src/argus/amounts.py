"""Raw integer <-> human decimal amount conversion, shared across decode/indexer/api."""

from __future__ import annotations

from decimal import Decimal

ETH_DECIMALS = 18


def to_decimal(raw: int, decimals: int) -> Decimal:
    return Decimal(raw) / (Decimal(10) ** decimals)
