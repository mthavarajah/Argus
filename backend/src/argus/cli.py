"""`argus index|api|seed|prune|backfill|rpc-check` — see README for usage."""

from __future__ import annotations

import asyncio

import typer
import uvicorn

from argus.config import get_settings
from argus.logging import configure_logging, get_logger

app = typer.Typer(add_completion=False, help="Argus — a hundred eyes on the chain.")
logger = get_logger(__name__)


@app.command()
def index() -> None:
    """Run the indexer: backfill then tail the chain live."""
    configure_logging()
    from argus.indexer.runner import IndexerRunner

    settings = get_settings()
    runner = IndexerRunner(settings)
    asyncio.run(runner.run())


@app.command()
def api(host: str = "0.0.0.0", port: int | None = None) -> None:
    """Run the FastAPI server."""
    configure_logging()
    settings = get_settings()
    uvicorn.run("argus.api.main:app", host=host, port=port or settings.api_port)


@app.command()
def seed() -> None:
    """Load backend/seeds/*.json (tokens, labels, sanctioned addresses) into the database."""
    configure_logging()
    from argus.seed import run_seed

    asyncio.run(run_seed())


@app.command()
def prune() -> None:
    """Run one pruning pass against RETENTION_BLOCKS and exit."""
    configure_logging()
    from argus.db.session import session_scope
    from argus.indexer.pruner import prune_once

    settings = get_settings()

    async def _run() -> None:
        async with session_scope() as session:
            removed = await prune_once(session, settings.chain_id, settings.retention_blocks)
            await session.commit()
            logger.info("prune_once_complete", removed=removed)

    asyncio.run(_run())


@app.command()
def backfill() -> None:
    """Run only the backfill phase (head - BACKFILL_BLOCKS .. head) and exit."""
    configure_logging()
    from argus.indexer.runner import IndexerRunner

    settings = get_settings()

    async def _run() -> None:
        runner = IndexerRunner(settings)
        try:
            cursor, head = await runner.startup()
            await runner.backfill(cursor, head)
            await runner.metrics.flush(settings.chain_id)
        finally:
            await runner.rpc.aclose()

    asyncio.run(_run())


@app.command(name="rpc-check")
def rpc_check() -> None:
    """Prints chain id + head block from RPC_HTTP_URL, to sanity-check connectivity."""
    configure_logging()
    from argus.rpc.client import RpcClient

    settings = get_settings()

    async def _run() -> None:
        client = RpcClient(settings.rpc_http_url, batch_size=settings.rpc_batch_size, max_rps=settings.rpc_max_rps)
        try:
            chain_id = await client.verify_chain_id(settings.chain_id)
            head = await client.get_block_number()
            typer.echo(f"chain_id={chain_id} head_block={head} rpc={settings.rpc_http_url}")
        finally:
            await client.aclose()

    asyncio.run(_run())


def main() -> None:
    app()


if __name__ == "__main__":
    main()
