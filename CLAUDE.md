# genx-oracle architecture

Read [AGENTS.md](AGENTS.md) for shared development instructions, network
safety, Kubernetes configuration, tests and release steps. See
[README.md](README.md) for setup, CLI commands and deployment examples.

## Authentication and booking

The active deployment uses devnet automation. The ingester creates
`DevnetMaintenance` when a dedicated devnet wallet is configured.
It activates a subscription on first use and persists its state beside
the SQLite file. A confirmed transaction awaiting API activation is
saved so a retry can reuse its signature. Automatic booking batches
ticket lookups and uses the same quote verification and simulation path
as `txline-book`. Wallet keys stay in the ingester.

Manual mode reads the selected network's credentials file. On HTTP 401
the ingester checks for replacement credentials and can refresh the guest
JWT in memory. Fixture refresh and both streams share this recovery.
A 403 from the fixture snapshot can trigger a schedule fallback, so a
populated fixture list alone does not prove access to odds or scores.

## Data flow

**SSE streaming** (`txline/streams/`) uses `httpx-sse`. Both streams (`/api/odds/stream`, `/api/scores/stream`) support optional `fixtureId` filtering and reconnect via `Last-Event-ID`. Streams yield typed Pydantic models (`OddsUpdate | Heartbeat`, `ScoreUpdate | Heartbeat`).

**`txline-watch`** (`txline/cli/watch.py`) fans odds and scores SSE streams into an `asyncio.Queue`, applies events to a `dict[int, FixtureState]` via `apply_event`, and renders a `Rich.Live` table via `build_table`. Fixture names are resolved lazily from a one-shot REST snapshot fetch. Prices are stored as integers and displayed as decimal odds (÷ 1000).

**`txline-ingest`** (`txline/ingest.py`) owns the TxLINE credentials, the fixture
refresh, and one SSE connection per feed. It verifies the Premier League
competition ID (8) before storing the serialized fixture snapshot, and filters
stored odds to Match Odds and their available periods. A separate background
task fetches the per-fixture odds archive for recently started fixtures and
those kicking off in the next 72 hours. Archived and live messages deduplicate
by fixture and message ID, and the dashboard orders quotes by source time.
On an upstream outage the
ingester retains the previous snapshot and retries.

**`FeedStore`** (`txline/store.py`) uses SQLite WAL on a shared filesystem volume.
The ingester is the writer and the web process opens read-only connections. The
serialized fixture response and membership are updated in one transaction.
History is pruned to the latest 50 updates per odds market or score feed per
fixture, with the latest quote and scoreline retained through updates without values. Fixture refresh removes history for fixtures outside the cached window.

**`txline-server`** (`txline/api/server.py`) serves the dashboard at `/`, reads
the serialized snapshot for `/fixtures`, and tails the SQLite event log through
`/odds/stream` and `/scores/stream`. The browser replays retained history on
load and resumes from its SSE `Last-Event-ID` on reconnect. The web server
opens no TxLINE connections and can serve retained data during an upstream
outage. All Kubernetes probes point to `/healthz`, which only checks the local
web process and reports whether the stored fixture snapshot is fresh.

The browser dashboard tracks fixture metadata and live score state by fixture
ID, and odds by fixture, market type, parameters, and normalized period. It
builds its odds history, price trends, and match events from the SSE replay
and live updates. Vendor prices are integers and are displayed divided by 1000.
The dashboard assets live under `txline/api/static/`, and responses use
`Cache-Control: no-store` so asset edits take effect on the next page load.

## Solana integration

`txline/network.py` selects network constants. The subscription and
booking modules build instructions with solders. Derive associated token
accounts using Token-2022. Keep the wallet, fixture, admin signature and
price checks in `txline/cli/book.py` aligned with the booking tests.

### Git Commits
- Always author and commit as the developer.
- Never include Claude or AI attribution in commit messages.
- Do not use `Co-Authored-By` tags or any other form of AI credit.

