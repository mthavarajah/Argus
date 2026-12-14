from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from argus.api.deps import get_session
from argus.api.schemas import HealthResponse
from argus.config import get_settings
from argus.rpc.client import RpcClient

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health(session: AsyncSession = Depends(get_session)) -> HealthResponse:
    db_ok = True
    try:
        await session.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        db_ok = False

    rpc_ok = True
    settings = get_settings()
    client = RpcClient(settings.rpc_http_url, max_rps=settings.rpc_max_rps)
    try:
        await client.get_block_number()
    except Exception:  # noqa: BLE001
        rpc_ok = False
    finally:
        await client.aclose()

    return HealthResponse(status="ok" if db_ok and rpc_ok else "degraded", db=db_ok, rpc=rpc_ok)
