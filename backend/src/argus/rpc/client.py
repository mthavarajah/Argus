"""Async JSON-RPC 2.0 client over HTTP with batching, rate limiting, retries and
eth_getLogs range bisection.

Deliberately raw (`httpx` + hand-rolled JSON-RPC envelopes) rather than a high-level
SDK, to show the request/response mechanics of talking to an Ethereum node directly.
"""

from __future__ import annotations

import asyncio
import random
from typing import Any

import httpx

from argus.logging import get_logger
from argus.rpc.ratelimit import TokenBucket
from argus.rpc.types import RpcError, RpcLog, RpcTransportError

logger = get_logger(__name__)

# JSON-RPC error codes worth retrying: -32005 = request rate limited, -32603 = internal error.
RETRYABLE_RPC_CODES = {-32005, -32603}
RETRYABLE_HTTP_STATUS = {429, 500, 502, 503, 504}

MAX_ATTEMPTS = 5
BACKOFF_BASE = 0.5
BACKOFF_MAX = 8.0

# "range too large" style errors vary by provider; match on substrings of the message.
RANGE_ERROR_HINTS = (
    "query returned more than",
    "exceed maximum block range",
    "block range is too large",
    "limit exceeded",
    "range limit",
    "more than 10000 results",
    "too many results",
)


class RpcClient:
    def __init__(
        self,
        http_url: str,
        *,
        batch_size: int = 25,
        max_rps: float = 10.0,
        timeout: float = 15.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._url = http_url
        self._batch_size = batch_size
        self._rate_limiter = TokenBucket(rate=max_rps, burst=max(max_rps, 1.0))
        self._client = http_client or httpx.AsyncClient(timeout=timeout)
        self._owns_client = http_client is None
        self._id_counter = 0

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def __aenter__(self) -> RpcClient:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    def _next_id(self) -> int:
        self._id_counter += 1
        return self._id_counter

    async def _post(self, payload: dict[str, Any] | list[dict[str, Any]]) -> Any:
        last_exc: Exception | None = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            # One HTTP POST = one unit of rate, whether it carries a single call or a
            # whole batch — RPC_MAX_RPS limits requests/sec, not JSON-RPC calls/sec.
            await self._rate_limiter.acquire(cost=1.0)
            try:
                resp = await self._client.post(self._url, json=payload)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = RpcTransportError(str(exc))
            else:
                if resp.status_code in RETRYABLE_HTTP_STATUS:
                    last_exc = RpcTransportError(f"HTTP {resp.status_code}")
                elif resp.status_code >= 400:
                    raise RpcTransportError(f"HTTP {resp.status_code}: {resp.text[:200]}")
                else:
                    return resp.json()

            if attempt == MAX_ATTEMPTS:
                break
            await self._sleep_backoff(attempt)

        assert last_exc is not None
        logger.error("rpc_transport_exhausted", url=self._url, attempts=MAX_ATTEMPTS)
        raise last_exc

    @staticmethod
    async def _sleep_backoff(attempt: int) -> None:
        delay = min(BACKOFF_BASE * (2 ** (attempt - 1)), BACKOFF_MAX)
        await asyncio.sleep(random.uniform(0, delay))  # noqa: S311 - jitter, not security-sensitive

    def _envelope(self, method: str, params: list[Any]) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": self._next_id(), "method": method, "params": params}

    async def call(self, method: str, params: list[Any] | None = None) -> Any:
        """Single JSON-RPC call, with retry on transient JSON-RPC error codes too."""
        params = params or []
        last_exc: Exception | None = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            body = await self._post(self._envelope(method, params))
            if "error" in body:
                code = body["error"].get("code")
                message = body["error"].get("message", "")
                if code in RETRYABLE_RPC_CODES and attempt < MAX_ATTEMPTS:
                    last_exc = RpcError(code, message)
                    await self._sleep_backoff(attempt)
                    continue
                raise RpcError(code, message)
            return body["result"]
        assert last_exc is not None
        raise last_exc

    async def batch(self, requests: list[tuple[str, list[Any]]]) -> list[Any]:
        """Batched JSON-RPC call, chunked to `batch_size`, preserving request order."""
        results: list[Any] = []
        for i in range(0, len(requests), self._batch_size):
            chunk = requests[i : i + self._batch_size]
            envelopes = [self._envelope(method, params) for method, params in chunk]
            id_to_envelope = {e["id"]: e for e in envelopes}
            raw = await self._post(envelopes)
            by_id = {item["id"]: item for item in raw}
            for envelope in envelopes:
                item = by_id.get(envelope["id"])
                if item is None:
                    raise RpcTransportError(f"missing response for id {envelope['id']}")
                if "error" in item:
                    raise RpcError(item["error"].get("code", -1), item["error"].get("message", ""))
                results.append(item["result"])
            del id_to_envelope
        return results

    async def verify_chain_id(self, expected_chain_id: int) -> int:
        raw = await self.call("eth_chainId")
        actual = int(raw, 16)
        if actual != expected_chain_id:
            raise RuntimeError(
                f"RPC endpoint reports chain id {actual}, expected {expected_chain_id}. Check RPC_HTTP_URL / CHAIN_ID."
            )
        return actual

    async def get_block_number(self) -> int:
        raw = await self.call("eth_blockNumber")
        return int(raw, 16)

    async def get_blocks(self, numbers: list[int]) -> list[dict[str, Any]]:
        """Batch-fetch full blocks (with transactions) by number."""
        requests = [("eth_getBlockByNumber", [hex(n), True]) for n in numbers]
        return await self.batch(requests)

    async def get_logs(
        self,
        from_block: int,
        to_block: int,
        *,
        address: list[str] | None = None,
        topics: list[Any] | None = None,
    ) -> list[RpcLog]:
        """eth_getLogs with recursive range bisection when the provider rejects a wide range."""
        params: dict[str, Any] = {
            "fromBlock": hex(from_block),
            "toBlock": hex(to_block),
        }
        if address:
            params["address"] = address
        if topics:
            params["topics"] = topics

        try:
            raw = await self.call("eth_getLogs", [params])
        except RpcError as exc:
            message = exc.message.lower()
            if any(hint in message for hint in RANGE_ERROR_HINTS) and from_block < to_block:
                mid = (from_block + to_block) // 2
                left = await self.get_logs(from_block, mid, address=address, topics=topics)
                right = await self.get_logs(mid + 1, to_block, address=address, topics=topics)
                return left + right
            raise
        return [RpcLog.model_validate(item) for item in raw]

    async def trace_transaction(self, tx_hash: str) -> dict[str, Any]:
        result: dict[str, Any] = await self.call(
            "debug_traceTransaction",
            [tx_hash, {"tracer": "callTracer"}],
        )
        return result
