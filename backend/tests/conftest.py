from __future__ import annotations

import os
from collections.abc import AsyncIterator

import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from argus.config import get_settings
from argus.db.models import Base

# Derived from DATABASE_URL (which already differs between CI's Postgres service
# container on 5432 and a local dev instance that may be on a different port to
# avoid clashing with other local services) rather than a hardcoded URL/port.
_BASE_URL = os.environ.get("TEST_DATABASE_URL") or get_settings().database_url.rsplit("/", 1)[0]
TEST_DATABASE_URL = f"{_BASE_URL}/argus_test"
ADMIN_DATABASE_URL = f"{_BASE_URL}/postgres"


async def _ensure_test_db_exists() -> None:
    admin_engine = create_async_engine(ADMIN_DATABASE_URL, isolation_level="AUTOCOMMIT")
    async with admin_engine.connect() as conn:
        exists = await conn.scalar(text("SELECT 1 FROM pg_database WHERE datname = 'argus_test'"))
        if not exists:
            await conn.execute(text("CREATE DATABASE argus_test"))
    await admin_engine.dispose()


@pytest_asyncio.fixture
async def session() -> AsyncIterator[AsyncSession]:
    await _ensure_test_db_exists()
    engine = create_async_engine(TEST_DATABASE_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, expire_on_commit=False)
    async with maker() as s:
        yield s
    await engine.dispose()
