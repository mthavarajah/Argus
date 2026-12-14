# Decisions

Short ADR-style log of choices made while building Argus, especially where the implementation
deviates from the original brief in `AGENTS.md`.

## No LICENSE file

The brief specified an MIT `LICENSE`. The human operator explicitly asked not to add one
mid-build, so the repository ships without a license file (all rights reserved by default).
If a license is wanted later, re-add `LICENSE` and the "License" section in `docs/ARCHITECTURE.md`
and `README.md`.

## SSE via Postgres polling, not an in-process queue

§6.5 describes alerts being pushed to "an in-process async queue consumed by the SSE
endpoint." But the tech stack (and `fly.toml`) runs the API and indexer as **separate
processes** (two Fly.io process groups; separate containers in `docker-compose`), so they
don't share memory. The SSE endpoints (`/stream/alerts`, `/stream/transfers`) instead poll
Postgres for rows newer than the last-seen id, about once a second. Simpler than adding
`LISTEN/NOTIFY` or a broker, and fast enough for this use case.

## Tailwind v4, CSS-first config (no `tailwind.config.ts`)

The repo layout in §3 lists `web/tailwind.config.ts`. `create-next-app` now defaults to
Tailwind v4, which configures itself via `@theme` blocks in CSS rather than a JS/TS config
file. The design tokens from §8.2 live in `web/src/styles/tokens.css` and are wired into
Tailwind's theme via `@theme inline` in `globals.css` instead.

## Experimental Next.js "Cache Components" / PPR disabled

Next 16 ships `cacheComponents`/`partialPrefetching` as defaults aimed at mostly-static
apps. Every page here is live, runtime data (stats, graphs, alerts, SSE feeds) — nothing
should be statically prerendered — so these were turned off in `next.config.ts` rather than
wrapping every dynamic hook in `<Suspense>` boundaries for no benefit.

## Dark theme only for v1

§8.2 allows this explicitly ("ship dark first"). No light theme was built.

## About page diagram is hand-drawn SVG, not literally rendered mermaid

§10 Phase 9 and the About page spec ask for the mermaid diagram from `docs/ARCHITECTURE.md`
"rendered as SVG" in the web UI. `mermaid` (the JS library) isn't in the approved tech stack
(§2), and adding a new frontend dependency to execute Mermaid syntax at runtime would be a
stack change. `docs/ARCHITECTURE.md` and `docs/REORGS.md` keep real mermaid fences (GitHub
renders these natively); the About page ships an equivalent hand-authored inline SVG
component (`ArchitectureDiagram.tsx`) instead of pulling in a new runtime dependency.

## Address/tx virtualized table is paginated, not windowed

§8.4.2 calls for a "virtualized table" of transfers. No virtualization library (e.g.
`react-window`) is in the approved stack. Implemented as cursor-based pagination against
`/address/{addr}/transfers` instead — same practical effect (bounded DOM size) without a new
dependency.

## Alerts page filters hop/token client-side

The `/alerts` REST endpoint (§7) only accepts `severity` and `limit`. The frontend's
severity filter uses the real query param; hop and token filters are applied client-side
over a larger fetched page, rather than inventing new backend query params not in spec.

## Local dev ports moved off 5432 / 8000

This machine already had unrelated services bound to `127.0.0.1:5432` (a native Postgres)
and `8000` (another project's container), which silently intercepted traffic meant for
Argus. Local dev now uses Postgres on `55432` (`docker-compose.yml`, `.env`) and the API on
`8010` (`.env`, `web/.env.local`) to avoid the collision. `.env.example` keeps the clean
`5432`/`8000` defaults for anyone without that conflict.

## RPC rate limiter bug found and fixed during this build

The original token-bucket limiter costed `acquire()` by the number of JSON-RPC calls in a
batch (e.g. 25 for `RPC_BATCH_SIZE=25`), but the bucket's capacity was `RPC_MAX_RPS` (10).
Since tokens never exceed capacity, any batch larger than the configured RPS would wait
forever — a real deadlock, caught by actually running a backfill against mainnet. Fixed by
costing rate-limiting per HTTP POST (one request = one unit, matching how providers actually
count "requests per second"), plus a defensive clamp in `TokenBucket.acquire` itself. See
`backend/tests/test_ratelimit.py` for the regression test and `backend/src/argus/rpc/client.py`
/ `backend/src/argus/rpc/ratelimit.py` for the fix.

## Risk-level hierarchy, precise definition

§7 states the hierarchy as `sanctioned > high (hop-1) > medium (mixer category or
counterparty) > low > unknown` without fully defining "counterparty" for the medium tier.
Implemented as:
- **sanctioned** — the address itself is on the sanctions list.
- **high** — the address is the counterparty of a **hop-0** alert (it transacted *directly*
  with a sanctioned address — one hop away).
- **medium** — the address is labeled `mixer`, *or* it's the counterparty of a **hop-1**
  alert (received from an address that itself received directly from a sanctioned address —
  two hops away).
- **low** — has transfer history but none of the above.
- **unknown** — no data at all.

## Demo addresses on the dashboard are real, verified mainnet entities

The "Try a demo" card links to a real Binance cold wallet
(`0xF977814e90dA44bFA03b6295A0616a897441aceC`, verified on Etherscan) and a real indexed
transaction, not placeholder addresses — consistent with the "never invent addresses" rule
in `AGENTS.md` ground rule #2.
