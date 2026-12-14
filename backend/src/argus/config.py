"""Centralized, typed application settings loaded from the environment / .env file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(REPO_ROOT / ".env", ".env"), env_file_encoding="utf-8", extra="ignore")

    # --- chain / rpc ---
    chain_id: int = 1
    rpc_http_url: str = "https://ethereum-rpc.publicnode.com"
    rpc_ws_url: str = "wss://ethereum-rpc.publicnode.com"
    rpc_batch_size: int = 25
    rpc_max_rps: int = 10
    enable_traces: bool = False

    # --- indexer ---
    confirmations: int = 12
    backfill_blocks: int = 2000
    retention_blocks: int = 10000
    reorg_max_depth: int = 64
    tracked_tokens: str = "USDC,USDT,DAI,WETH"

    # --- database ---
    database_url: str = "postgresql+asyncpg://argus:argus@localhost:55432/argus"

    # --- api ---
    api_cors_origins: str = "http://localhost:3000"
    api_port: int = 8000

    @field_validator("tracked_tokens")
    @classmethod
    def _non_empty_tokens(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("TRACKED_TOKENS must not be empty")
        return v

    @property
    def tracked_token_symbols(self) -> list[str]:
        return [t.strip().upper() for t in self.tracked_tokens.split(",") if t.strip()]

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.api_cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
