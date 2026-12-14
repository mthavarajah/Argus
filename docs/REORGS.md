# Reorg handling

Argus detects a reorg by comparing the parent hash of each new block against the hash it
already stored for the previous height. If they don't match, the chain forked somewhere
behind the tip, and Argus has to find where.

```mermaid
sequenceDiagram
    participant Indexer
    participant RPC as EVM Node
    participant DB as Postgres

    Indexer->>DB: get stored hash for block N-1
    Indexer->>Indexer: compare to incoming block N's parentHash
    alt hashes match
        Indexer->>DB: upsert block N (no reorg)
    else hashes differ (reorg detected)
        loop walk back until a match, up to REORG_MAX_DEPTH
            Indexer->>RPC: eth_getBlockByNumber(N-k, false)
            Indexer->>DB: get stored hash for block N-k
            Indexer->>Indexer: compare hashes
        end
        alt common ancestor found
            Indexer->>DB: BEGIN
            Indexer->>DB: DELETE blocks, transfers WHERE number > ancestor
            Indexer->>DB: UPDATE alerts SET reorged = true WHERE block_number > ancestor
            Indexer->>DB: increment indexer_state.reorg_count
            Indexer->>DB: COMMIT
            Indexer->>Indexer: resume ingestion from ancestor + 1
        else depth exceeded
            Indexer->>Indexer: log critical, halt
        end
    end
```

## Implementation

- `argus.indexer.reorg.is_reorg` — the parent-hash comparison (`indexer/reorg.py`).
- `argus.indexer.reorg.find_common_ancestor` — walks backward via `eth_getBlockByNumber`,
  comparing the node's canonical hash against what Argus stored, up to `REORG_MAX_DEPTH`
  blocks. Raises `ReorgDepthExceeded` if no match is found in that window — Argus logs a
  critical error and halts rather than guessing.
- `argus.indexer.reorg.handle_reorg` — the single-transaction rollback: deletes everything
  above the ancestor, marks affected alerts `reorged = true` (so the UI can show them
  struck through instead of silently vanishing), and bumps `indexer_state.reorg_count`.
- `argus.indexer.runner.IndexerRunner.process_block` raises `ReorgRestart` after a rollback
  commits, so the backfill/live loop resumes cleanly from `ancestor + 1` instead of
  continuing to process blocks that are about to be deleted.

## Why this is safe to re-run

All writes are idempotent (`ON CONFLICT DO NOTHING` on `blocks(chain_id, number)` and
`transfers(chain_id, tx_hash, log_index)`), so re-ingesting the same range after a restart —
reorg or not — never produces duplicate rows. This is covered by
`backend/tests/test_reorg.py::test_reprocessing_same_block_is_idempotent`.

## Test coverage

`backend/tests/test_reorg.py` covers: no-reorg (parent hash matches), a 1-block reorg, a
3-block reorg, a reorg deeper than `REORG_MAX_DEPTH` (raises and halts), the rollback
transaction (blocks/transfers deleted, alerts marked `reorged`), and idempotent re-processing.
