"""Loads backend/seeds/*.json into the database. Every row must carry a `source` URL —
see AGENTS.md ground rule #2."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from argus.db import repo
from argus.db.session import session_scope
from argus.logging import get_logger

logger = get_logger(__name__)

SEEDS_DIR = Path(__file__).resolve().parent.parent.parent / "seeds"


def _load_json(name: str) -> list[dict[str, Any]]:
    path = SEEDS_DIR / name
    rows: list[dict[str, Any]] = json.loads(path.read_text())
    for row in rows:
        if not row.get("source"):
            raise ValueError(f"{name}: row {row} is missing a required 'source' field")
    return rows


async def run_seed() -> None:
    tokens = _load_json("tokens.json")
    labels = _load_json("labels.json")
    sanctions = _load_json("sanctions.json")

    async with session_scope() as session:
        for t in tokens:
            await repo.upsert_token(
                session,
                chain_id=t["chain_id"],
                address=t["address"].lower(),
                symbol=t["symbol"],
                decimals=t["decimals"],
                source=t["source"],
            )
        for label in labels:
            await repo.upsert_label(
                session,
                address=label["address"].lower(),
                name=label["name"],
                category=label["category"],
                source=label["source"],
            )
        for s in sanctions:
            await repo.upsert_sanctioned_address(
                session,
                address=s["address"].lower(),
                program=s["program"],
                source=s["source"],
            )
        await session.commit()

    logger.info("seed_complete", tokens=len(tokens), labels=len(labels), sanctioned=len(sanctions))
