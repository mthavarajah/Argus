# Argus

**A hundred eyes on the chain.**

A custom EVM chain indexer and fund-flow investigation tool. It reads raw blockchain data
straight from a node over JSON-RPC, handles reorgs, stores decoded transfers in Postgres,
flags sanctions exposure in real time, and gives investigators a polished web UI with an
address graph and fund-flow Sankey diagrams.

> Live demo: not deployed yet. See [docs/DECISIONS.md](docs/DECISIONS.md) and the Phase 12
> section below — deploying to Neon/Fly.io/Vercel needs human-approved cloud accounts.

Named after Argus Panoptes, the hundred-eyed giant of Greek myth who never fully slept — a
watcher that sees every block, every transfer, every hop.

## What it does

- **Indexes** an EVM chain (Ethereum mainnet by default; Base also supported by config) —
  native ETH transfers, ERC-20 `Transfer` logs for tracked tokens, and internal transfers on
  demand via `debug_traceTransaction`.
- **Handles reorgs**: detects parent-hash mismatches, rolls back to the common ancestor,
  re-ingests — see [docs/REORGS.md](docs/REORGS.md).
- **Screens every transfer** against the OFAC sanctioned-address list in real time, raising
  hop-0 (direct) and hop-1 (one counterparty away) alerts.
- **Serves a REST + SSE API** (FastAPI) and visualizes everything in a Next.js dashboard: a
  live transfer feed, an address investigation graph (Cytoscape), transaction and
  entity-category Sankey diagrams, and a live alerts feed.
- **Built to run on free tiers**: a rolling retention window on Postgres, token-bucket rate
  limiting and batching against free RPC providers.

## Architecture

```mermaid
flowchart LR
    RPC["EVM Node (JSON-RPC)"] --> Indexer["Indexer (backfill + live tail)"]
    Indexer --> DB[(Postgres)]
    DB --> API["FastAPI (REST + SSE)"]
    API --> Web["Next.js web UI"]
    DB -.polled.-> API
    API -.SSE.-> Web
```

Full diagram and request-flow notes: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Key engineering details

- **Raw JSON-RPC, not an SDK** (`backend/src/argus/rpc/client.py`): a hand-rolled async
  client over `httpx` with JSON-RPC 2.0 batching, a token-bucket rate limiter, exponential
  backoff with full jitter on 429s/transient errors, and recursive bisection of
  `eth_getLogs` ranges when a provider rejects a window as too wide.
- **Reorg handling**: parent-hash comparison on every incoming block; on mismatch, walk back
  to the common ancestor and roll back blocks/transfers/alerts in one transaction. See
  [docs/REORGS.md](docs/REORGS.md).
- **Idempotent writes**: `ON CONFLICT DO NOTHING` on `(chain_id, number)` for blocks and
  `(chain_id, tx_hash, log_index)` for transfers — re-processing a range never duplicates
  rows.
- **Real-time sanctions screening**: an in-memory sanctioned-address set plus a hop-1 taint
  map, rebuilt from the database on every restart.
- **Retention window**: a background pruner deletes blocks/transfers older than
  `RETENTION_BLOCKS` every 5 minutes, to stay inside free-tier Postgres storage.

## Screenshots

Pending — see [docs/screenshots/README.md](docs/screenshots/README.md).

## Run locally

Requires Docker, [uv](https://docs.astral.sh/uv/), Node.js 20+, and `pnpm`.

```bash
cp .env.example .env
make up          # starts Postgres (and api/indexer/web if you want the full docker stack)
make migrate
make seed
```

Then, in separate terminals (faster dev loop than the dockerized `web`/`api`/`indexer`
services in `make up`):

```bash
cd backend && uv run argus index   # backfill + live tail
cd backend && uv run argus api     # REST + SSE API, on API_PORT
cd web && pnpm dev                 # Next.js dev server on :3000
```

Run the test suites with `make test`, lint with `make lint`.

## Tech stack

| Layer | Choice |
|---|---|
| Monorepo | Single repo; `pnpm` workspace for web, `uv` for Python |
| Indexer + API | Python 3.12, `httpx` (async), `websockets`, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0 (async) + `asyncpg`, Alembic |
| Database | PostgreSQL 16 (Neon in prod, Docker locally) |
| Frontend | Next.js 16 (App Router), TypeScript, Tailwind CSS v4, shadcn/ui, TanStack Query, Cytoscape.js (+ fcose layout), d3-sankey, lucide-react, framer-motion |
| Testing | pytest, pytest-asyncio, respx; Vitest + Testing Library; Playwright |
| Lint / format | ruff, mypy --strict; ESLint + Prettier |
| Containers | Docker, docker-compose for local dev |
| Deploy (planned) | Frontend → Vercel. API + indexer → Fly.io. DB → Neon. |
| CI | GitHub Actions |

## Data sources

- **Sanctioned addresses**: the OFAC SDN list, via the maintained extraction at
  [0xB10C/ofac-sanctioned-digital-currency-addresses](https://github.com/0xB10C/ofac-sanctioned-digital-currency-addresses).
- **Token contracts**: issuer docs and verified Etherscan/Basescan token pages (USDC, USDT,
  DAI, WETH on Ethereum mainnet and Base) — see `backend/seeds/tokens.json` for sources.
- **Entity labels**: a small, hand-verified set (an exchange cold wallet, a DeFi router,
  historically-sanctioned mixer contracts) — see `backend/seeds/labels.json`.

## Limitations and roadmap

- Rolling retention window, not full historical sync.
- EVM chains only — no Bitcoin UTXO clustering.
- Internal (traced) transfers are decoded on demand per transaction, not for every block.
- Roadmap: ClickHouse for historical analytics, multi-chain bridge matching, UTXO
  clustering, a light theme.

## License

No license file is included — all rights reserved by default. See
[docs/DECISIONS.md](docs/DECISIONS.md).
