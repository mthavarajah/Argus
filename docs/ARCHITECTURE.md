# Architecture

Argus has four moving pieces: an async RPC client, an indexer process, a Postgres database,
and a FastAPI service that feeds both REST and Server-Sent Events to the Next.js web UI.

```mermaid
flowchart LR
    RPC["EVM Node\n(JSON-RPC over HTTP/WS)"] -->|batched calls,\nrate-limited| Indexer["Indexer\n(backfill + live tail)"]
    Indexer -->|idempotent upserts,\none tx per range| DB[(Postgres\nblocks / transfers / alerts)]
    DB --> API["FastAPI\nREST + SSE"]
    API -->|JSON| Web["Next.js web UI"]
    DB -.->|polled every 1s| API
    API -.->|SSE: new transfers / alerts| Web

    subgraph Screening
        Indexer -->|every transfer| Screen["Sanctions screener\n(in-memory set + hop-1 taint map)"]
        Screen -->|hop-0 / hop-1 alert| DB
    end
```

## Why polling instead of an in-process queue for SSE

The API and indexer run as **separate Fly.io process groups** (and separate containers in
`docker-compose`), so they don't share memory. Rather than stand up Postgres `LISTEN/NOTIFY`
or a message broker for a free-tier deployment, the SSE endpoints (`/stream/alerts`,
`/stream/transfers`) poll Postgres for new rows every ~1s. It's simpler, needs no extra
infrastructure, and is fast enough for an investigation dashboard. See `docs/DECISIONS.md`.

## Request flow for a page load

1. The browser hits a Next.js route (e.g. `/address/0x…`), which is a client component.
2. It calls the FastAPI backend directly over REST (`NEXT_PUBLIC_API_URL`), using TanStack
   Query for caching/retries.
3. FastAPI reads from Postgres (read-only for all REST routes — writes only happen from the
   indexer process).
4. The Dashboard and Alerts pages additionally open an `EventSource` to the SSE endpoints for
   live updates without polling the whole page.

## Reorg safety

See `docs/REORGS.md` for the full reorg detection and rollback sequence.

## Data retention

Postgres on Neon's free tier has limited storage, so a pruner background task deletes
blocks/transfers older than `RETENTION_BLOCKS` (default 10,000) every 5 minutes.
