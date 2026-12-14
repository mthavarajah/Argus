from __future__ import annotations

import httpx
import pytest
import respx

from argus.rpc.client import RpcClient
from argus.rpc.types import RpcError

URL = "https://rpc.example/v1"


@pytest.mark.asyncio
@respx.mock
async def test_call_returns_result() -> None:
    respx.post(URL).mock(return_value=httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": "0x1"}))
    async with RpcClient(URL, max_rps=1000) as client:
        result = await client.call("eth_chainId")
    assert result == "0x1"


@pytest.mark.asyncio
@respx.mock
async def test_call_raises_rpc_error() -> None:
    respx.post(URL).mock(
        return_value=httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "error": {"code": -32000, "message": "boom"}})
    )
    async with RpcClient(URL, max_rps=1000) as client:
        with pytest.raises(RpcError):
            await client.call("eth_chainId")


@pytest.mark.asyncio
@respx.mock
async def test_retries_on_http_429_then_succeeds() -> None:
    route = respx.post(URL)
    route.side_effect = [
        httpx.Response(429),
        httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": "0x2"}),
    ]
    async with RpcClient(URL, max_rps=1000) as client:
        result = await client.call("eth_blockNumber")
    assert result == "0x2"
    assert route.call_count == 2


@pytest.mark.asyncio
@respx.mock
async def test_retries_on_retryable_rpc_code_then_succeeds() -> None:
    route = respx.post(URL)
    route.side_effect = [
        httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "error": {"code": -32005, "message": "limit exceeded"}}),
        httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": "0x3"}),
    ]
    async with RpcClient(URL, max_rps=1000) as client:
        result = await client.call("eth_blockNumber")
    assert result == "0x3"


@pytest.mark.asyncio
@respx.mock
async def test_batch_preserves_order() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        import json

        body = json.loads(request.content)
        return httpx.Response(200, json=[{"jsonrpc": "2.0", "id": item["id"], "result": item["id"]} for item in body])

    respx.post(URL).mock(side_effect=handler)
    async with RpcClient(URL, max_rps=1000, batch_size=25) as client:
        results = await client.batch([("m1", []), ("m2", []), ("m3", [])])
    # ids are assigned sequentially starting at 1, in call order
    assert results == [1, 2, 3]


@pytest.mark.asyncio
@respx.mock
async def test_batch_splits_above_batch_size() -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        body = json.loads(request.content)
        calls.append(len(body))
        return httpx.Response(200, json=[{"jsonrpc": "2.0", "id": item["id"], "result": None} for item in body])

    respx.post(URL).mock(side_effect=handler)
    async with RpcClient(URL, max_rps=1000, batch_size=2) as client:
        await client.batch([("m", []) for _ in range(5)])
    assert calls == [2, 2, 1]


@pytest.mark.asyncio
@respx.mock
async def test_verify_chain_id_mismatch_raises() -> None:
    respx.post(URL).mock(return_value=httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": "0x89"}))
    async with RpcClient(URL, max_rps=1000) as client:
        with pytest.raises(RuntimeError):
            await client.verify_chain_id(1)


@pytest.mark.asyncio
@respx.mock
async def test_get_logs_bisects_on_range_error() -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        body = json.loads(request.content)
        params = body["params"][0]
        from_block = int(params["fromBlock"], 16)
        to_block = int(params["toBlock"], 16)
        calls.append((from_block, to_block))
        if to_block - from_block > 1:
            return httpx.Response(
                200,
                json={
                    "jsonrpc": "2.0",
                    "id": body["id"],
                    "error": {"code": -32602, "message": "query returned more than 10000 results"},
                },
            )
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": body["id"], "result": []})

    respx.post(URL).mock(side_effect=handler)
    async with RpcClient(URL, max_rps=1000) as client:
        logs = await client.get_logs(0, 3)
    assert logs == []
    assert (0, 3) in calls
    assert len(calls) > 1  # it actually bisected
