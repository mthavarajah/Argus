"""eth_subscribe('newHeads') over WebSocket, with automatic reconnect and HTTP-poll fallback."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator

import websockets
from websockets.exceptions import WebSocketException

from argus.logging import get_logger
from argus.rpc.client import RpcClient

logger = get_logger(__name__)

RECONNECT_DELAY_S = 2.0
POLL_INTERVAL_S = 3.0


async def watch_new_heads(ws_url: str) -> AsyncIterator[int]:
    """Yields new head block numbers as they arrive. Reconnects forever on drop."""
    while True:
        try:
            async with websockets.connect(ws_url, ping_interval=20, ping_timeout=20) as ws:
                await ws.send(
                    json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "id": 1,
                            "method": "eth_subscribe",
                            "params": ["newHeads"],
                        }
                    )
                )
                await ws.recv()  # subscription confirmation
                logger.info("ws_subscribed", url=ws_url)
                async for raw in ws:
                    msg = json.loads(raw)
                    params = msg.get("params")
                    if not params:
                        continue
                    number_hex = params["result"]["number"]
                    yield int(number_hex, 16)
        except (TimeoutError, WebSocketException, OSError) as exc:
            logger.warning("ws_disconnected", error=str(exc), retry_in=RECONNECT_DELAY_S)
            await asyncio.sleep(RECONNECT_DELAY_S)


async def poll_new_heads(client: RpcClient) -> AsyncIterator[int]:
    """Fallback for providers without WS: poll eth_blockNumber on an interval."""
    last_seen = -1
    while True:
        try:
            head = await client.get_block_number()
        except Exception as exc:  # noqa: BLE001 - keep polling regardless of transient errors
            logger.warning("poll_head_failed", error=str(exc))
        else:
            if head != last_seen:
                last_seen = head
                yield head
        await asyncio.sleep(POLL_INTERVAL_S)
