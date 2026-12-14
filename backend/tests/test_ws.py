from __future__ import annotations

import json

import pytest

from argus.rpc import ws as ws_module


class _FakeRpcClient:
    def __init__(self, heads: list[int]) -> None:
        self._heads = iter(heads)

    async def get_block_number(self) -> int:
        try:
            return next(self._heads)
        except StopIteration:
            return 999


@pytest.mark.asyncio
async def test_poll_new_heads_yields_only_on_change(monkeypatch) -> None:
    monkeypatch.setattr(ws_module, "POLL_INTERVAL_S", 0)
    client = _FakeRpcClient([10, 10, 11, 11, 12])
    seen = []
    async for head in ws_module.poll_new_heads(client):
        seen.append(head)
        if len(seen) == 3:
            break
    assert seen == [10, 11, 12]


class _FakeWebsocket:
    def __init__(self, messages: list[dict]) -> None:
        self._sent: list[str] = []
        self._messages = iter(messages)

    async def send(self, payload: str) -> None:
        self._sent.append(payload)

    async def recv(self) -> str:
        return json.dumps({"id": 1, "result": "0xsubscription-id"})

    def __aiter__(self):
        return self

    async def __anext__(self) -> str:
        try:
            return json.dumps(next(self._messages))
        except StopIteration as exc:
            raise StopAsyncIteration from exc

    async def __aenter__(self) -> _FakeWebsocket:
        return self

    async def __aexit__(self, *exc: object) -> bool:
        return False


@pytest.mark.asyncio
async def test_watch_new_heads_yields_block_numbers(monkeypatch) -> None:
    messages = [
        {"params": {"result": {"number": "0x10"}}},
        {"params": {"result": {"number": "0x11"}}},
    ]
    fake_ws = _FakeWebsocket(messages)
    monkeypatch.setattr(ws_module.websockets, "connect", lambda *a, **k: fake_ws)

    seen = []
    async for head in ws_module.watch_new_heads("wss://fake"):
        seen.append(head)
        if len(seen) == 2:
            break
    assert seen == [16, 17]


@pytest.mark.asyncio
async def test_watch_new_heads_reconnects_after_disconnect(monkeypatch) -> None:
    from websockets.exceptions import ConnectionClosed

    monkeypatch.setattr(ws_module, "RECONNECT_DELAY_S", 0)

    attempts = {"n": 0}

    class _FlakyThenGood:
        def __call__(self, *a, **k):
            attempts["n"] += 1
            if attempts["n"] == 1:
                return _RaisingWs()
            return _FakeWebsocket([{"params": {"result": {"number": "0x5"}}}])

    class _RaisingWs:
        async def __aenter__(self) -> _RaisingWs:
            raise ConnectionClosed(None, None)

        async def __aexit__(self, *exc: object) -> bool:
            return False

    monkeypatch.setattr(ws_module.websockets, "connect", _FlakyThenGood())

    seen = []
    async for head in ws_module.watch_new_heads("wss://fake"):
        seen.append(head)
        break
    assert seen == [5]
    assert attempts["n"] == 2
