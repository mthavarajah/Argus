import { ArchitectureDiagram } from "@/components/ArchitectureDiagram";

export default function AboutPage() {
  return (
    <div className="flex max-w-3xl flex-col gap-10 pb-16">
      <div>
        <h1 className="text-foreground text-xl font-semibold">About Argus</h1>
        <p className="text-text-muted mt-2 text-sm">
          Argus is a custom EVM chain indexer and fund-flow investigation tool. It reads raw blockchain data
          directly over JSON-RPC, handles reorgs, stores decoded transfers in Postgres, flags sanctions
          exposure in real time, and visualizes fund flow through an address graph and Sankey diagrams.
        </p>
      </div>

      <section className="flex flex-col gap-3">
        <h2 className="text-foreground text-sm font-semibold">Architecture</h2>
        <div className="border-border bg-surface-1 rounded-[var(--radius-token)] border p-4">
          <ArchitectureDiagram />
        </div>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-foreground text-sm font-semibold">How it works</h2>
        <div className="text-text-muted flex flex-col gap-4 text-sm">
          <div>
            <h3 className="text-foreground font-medium">RPC ingestion</h3>
            <p>
              A hand-rolled async JSON-RPC client talks to the node directly over HTTP — no SDK in between. It
              batches <code className="font-mono text-xs">eth_getBlockByNumber</code> calls, rate-limits
              itself with a token-bucket limiter, retries with exponential backoff and full jitter on 429s and
              transient RPC errors, and recursively bisects{" "}
              <code className="font-mono text-xs">eth_getLogs</code> ranges when a provider rejects a window
              as too wide.
            </p>
          </div>
          <div>
            <h3 className="text-foreground font-medium">Reorg handling</h3>
            <p>
              Before writing a block, Argus compares its parent hash against the hash it already stored for
              the previous height. On a mismatch it walks backward — fetching canonical hashes from the node —
              until it finds the common ancestor, then deletes everything above that point (blocks, transfers,
              and marks affected alerts as reorged) in one transaction before re-ingesting forward.
            </p>
          </div>
          <div>
            <h3 className="text-foreground font-medium">Sanctions screening</h3>
            <p>
              Every new transfer is checked against an in-memory OFAC sanctioned-address set. A direct hit
              raises a <em>critical</em>, hop-0 alert; a transfer touching an address that previously received
              funds directly from a sanctioned address raises a <em>high</em>, hop-1 alert. The hop-1 taint
              map is rebuilt from the database on every restart.
            </p>
          </div>
        </div>
      </section>

      <section className="flex flex-col gap-2">
        <h2 className="text-foreground text-sm font-semibold">Data sources</h2>
        <ul className="text-text-muted list-inside list-disc text-sm">
          <li>
            Sanctioned addresses: OFAC SDN list, via the maintained extraction at{" "}
            <a
              href="https://github.com/0xB10C/ofac-sanctioned-digital-currency-addresses"
              target="_blank"
              rel="noreferrer"
              className="text-brand hover:underline"
            >
              0xB10C/ofac-sanctioned-digital-currency-addresses
            </a>
            .
          </li>
          <li>
            Token contracts: issuer documentation and verified Etherscan/Basescan token pages (USDC, USDT,
            DAI, WETH on Ethereum mainnet and Base).
          </li>
          <li>
            Entity labels: a small, hand-verified set (e.g. a labelled exchange cold wallet, a DeFi router,
            historically-sanctioned mixer contracts) — every row cites its source.
          </li>
        </ul>
      </section>

      <section className="flex flex-col gap-2">
        <h2 className="text-foreground text-sm font-semibold">Limitations &amp; roadmap</h2>
        <ul className="text-text-muted list-inside list-disc text-sm">
          <li>Rolling retention window, not full historical sync (free-tier Postgres storage).</li>
          <li>EVM chains only — no Bitcoin UTXO clustering or other non-EVM chains yet.</li>
          <li>Internal (traced) transfers are decoded on demand per transaction, not for every block.</li>
          <li>Roadmap: ClickHouse for historical analytics, multi-chain bridge matching, UTXO clustering.</li>
        </ul>
      </section>
    </div>
  );
}
