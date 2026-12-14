from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from argus.api.routes import address, alerts, flows, health, stats, stream, transfers, tx
from argus.config import get_settings
from argus.logging import configure_logging

configure_logging()
settings = get_settings()

app = FastAPI(
    title="Argus API",
    description="A hundred eyes on the chain — EVM indexer and fund-flow investigation API.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(stats.router)
app.include_router(transfers.router)
app.include_router(address.router)
app.include_router(tx.router)
app.include_router(flows.router)
app.include_router(alerts.router)
app.include_router(stream.router)
