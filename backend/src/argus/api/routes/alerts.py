from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from argus.api.deps import get_session
from argus.api.schemas import AlertOut, Severity
from argus.config import Settings, get_settings
from argus.db.models import Alert

router = APIRouter(tags=["alerts"])


@router.get("/alerts", response_model=list[AlertOut])
async def list_alerts(
    severity: Severity | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> list[AlertOut]:
    stmt = select(Alert).where(Alert.chain_id == settings.chain_id).order_by(Alert.created_at.desc()).limit(limit)
    if severity:
        stmt = stmt.where(Alert.severity == severity)
    rows = (await session.execute(stmt)).scalars().all()
    return [AlertOut.model_validate(a, from_attributes=True) for a in rows]
