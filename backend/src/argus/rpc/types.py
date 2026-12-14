"""Typed views over raw JSON-RPC results (eth_getBlockByNumber, eth_getLogs, callTracer)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


def _hex_to_int(v: Any) -> int:
    if v is None:
        return 0
    if isinstance(v, int):
        return v
    return int(v, 16)


class RpcTransaction(BaseModel):
    model_config = ConfigDict(extra="ignore")

    hash: str
    from_address: str = Field(alias="from")
    to_address: str | None = Field(default=None, alias="to")
    value_raw: str = Field(alias="value")
    transaction_index: str = Field(alias="transactionIndex")

    @property
    def value(self) -> int:
        return _hex_to_int(self.value_raw)

    @property
    def index(self) -> int:
        return _hex_to_int(self.transaction_index)


class RpcBlock(BaseModel):
    model_config = ConfigDict(extra="ignore")

    number_raw: str = Field(alias="number")
    hash: str
    parent_hash: str = Field(alias="parentHash")
    timestamp_raw: str = Field(alias="timestamp")
    transactions: list[RpcTransaction] = Field(default_factory=list)

    @property
    def number(self) -> int:
        return _hex_to_int(self.number_raw)

    @property
    def timestamp(self) -> int:
        return _hex_to_int(self.timestamp_raw)


class RpcLog(BaseModel):
    model_config = ConfigDict(extra="ignore")

    address: str
    topics: list[str]
    data: str
    block_number_raw: str = Field(alias="blockNumber")
    block_hash: str = Field(alias="blockHash")
    transaction_hash: str = Field(alias="transactionHash")
    log_index_raw: str = Field(alias="logIndex")
    removed: bool = False

    @property
    def block_number(self) -> int:
        return _hex_to_int(self.block_number_raw)

    @property
    def log_index(self) -> int:
        return _hex_to_int(self.log_index_raw)


class TraceCall(BaseModel):
    """One frame of a debug_traceTransaction(callTracer) result tree."""

    model_config = ConfigDict(extra="ignore")

    type: str = "CALL"
    from_address: str = Field(alias="from")
    to_address: str | None = Field(default=None, alias="to")
    value_raw: str | None = Field(default=None, alias="value")
    calls: list[TraceCall] = Field(default_factory=list)

    @property
    def value(self) -> int:
        return _hex_to_int(self.value_raw) if self.value_raw else 0


class RpcError(Exception):
    """A JSON-RPC level error response (has a numeric `code`)."""

    def __init__(self, code: int, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"RPC error {code}: {message}")


class RpcTransportError(Exception):
    """Transport-level failure (HTTP status, timeout, connection error) worth retrying."""
