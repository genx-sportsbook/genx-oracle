# Changelog

All notable changes to this project are documented here.

## [1.4.4] - 2027-01-01

- Make fixture tiles transparent and add a Website link to the Genx Sportsbook homepage.

## [1.4.3] - 2027-01-01

- Refresh the live odds dashboard with Genx branding, a charcoal and red palette, and locally hosted typography.

## [1.4.2] - 2026-12-31

- Remove the delayed-feed label from the dashboard footer.

## [1.4.1] - 2026-12-31

- Remove unused AnchorPy dependency conflicting with the Solana client in clean builds.

## [1.4.0] - 2026-12-31

- Automate devnet subscription renewal and zero-TxL Premier League bookings.
- Support an optional ingester-only devnet wallet Secret in Helm.

## [1.3.0] - 2026-12-31

- Support devnet activation, fixture booking and delayed feeds with separate local files.
- Add a Helm network setting and isolate devnet history on the shared volume.
- Display the bookable schedule when fixture snapshots return 403.

## [1.2.2] - 2026-11-28

### Fixed

- Shut down the TxLINE ingester cleanly on SIGTERM.
- Allow the web server up to five seconds to drain active connections and
  set a 15-second pod termination grace period for Helm deployments.

## [1.2.1] - 2026-11-28

### Fixed

- Serialize ingester writes and retry temporary SQLite locks without dropping
  the pending update. Keep serving the last good fixture snapshot if a read
  fails, and retry the initial dashboard request sooner.
- Expire stale live and halftime badges and remove fixtures after their
  kickoff window. Display full time when the scores feed confirms it.
- Explicitly clear rolling-update settings when rendering the Helm
  Deployment with the Recreate strategy.

### Changed

- Show up to six fixtures initially in a grid of up to two cards per row.

## [1.2.0] - 2026-11-28

### Added

- Run a dedicated TxLINE ingester that stores fixtures, odds, and scores in
  SQLite. Replay recent updates when the dashboard opens or reconnects.
- Backfill recent Match Odds from TxLINE's archive so fixtures have a quote
  and price history before the next live update arrives.
- Run the ingester and dashboard together with `scripts/run-local.sh`. The
  Helm chart gives both containers a shared SQLite PVC. Configure
  `persistence.storageClass` on clusters without a default storage class.

### Changed

- Count odds updates for the fixture cards shown on the board.
- Make fixture typography more compact, with smaller text for long odds.

## [1.1.7] - 2026-11-27

### Added

- Show confirmed in-running fixtures first, with live scores and an expandable
  match event timeline on each card.
- Plot price trends in Odds History and highlight increases and decreases.
  Show a compact full-match odds chart with a Home, Draw, and Away legend
  beside the fixture name and score.

### Fixed

- Keep recently started fixtures visible while awaiting live status, and
  guard against stale in-running states using the scheduled kickoff time.
- Keep the last quoted odds on the card when an update contains no prices.

## [1.1.6] - 2026-11-26

### Fixed

- Identify the English Premier League by its verified TxLINE competition ID
  so other leagues with the same name cannot appear in the dashboard.

### Changed

- Present fixtures and odds history as responsive cards. Show all available
  markets for a fixture with one click on Half markets.
- List fixtures with prices first. Within each group, sort by kickoff and
  then home team name. Show up to nine fixtures initially, with access to
  more fixtures and search across the full schedule.
- Move live status to the bottom, enlarge the GENX-SPORTSBOOK wordmark,
  update the TxLine link, and add the GenX favicon.

## [1.1.5] - 2026-11-26

### Changed

- Limit the dashboard to English Premier League fixtures.
- Remove the Market column and make odds history available in the Prices column.

## [1.1.4] - 2026-11-26

### Changed

- Show fixtures kicking off in the next 72 hours, with a waiting indicator
  until Match Odds prices arrive.
- Remove the competition dropdown from the top bar. Fixture search and
  filtering by competition from individual fixture rows remain available.

## [1.1.3] - 2026-11-26

### Changed

- Limit dashboard fixtures and scores to the English Premier League and
  international friendlies, and forward only Match Odds (1X2) for those fixtures.

## [1.1.2] - 2026-11-26

### Fixed

- Recognize TxLINE's explicit full-time period and prefer full-match odds in
  collapsed fixture rows.
- Show fixture participant names beside their prices in the odds table and
  market history.

## [1.1.1] - 2026-11-26

### Fixed

- Renew the TxLINE guest JWT on upstream HTTP 401 and retry with the existing
  API token. Fixtures, odds, and scores share the refresh.
- Start dashboard streams while fixtures load and display authentication and
  feed failures in the connection indicator.

## [1.1.0] - 2026-11-02

### Fixed

- **Pod kept going not-ready in Kubernetes.** The readiness probe pointed at
  `/fixtures` with `timeoutSeconds: 10`, but that endpoint fetches and parses
  two day-buckets of the global fixture catalog — ~68MB, ~230k records,
  measured at ~9s cold and ~3.2s warm. The probe was failing on its own cost,
  with no load involved. All probes now target a new process-local `/healthz`,
  and a `startupProbe` covers slow starts.
- Concurrent requests arriving on a cold cache each started their own full
  68MB fetch: the single-flight check ran *before* the lock was acquired, which
  serialized the callers without deduplicating them.
- A failed fixture refresh no longer errors the endpoint — the previous copy is
  served instead, so an upstream blip can't take the dashboard down.

### Changed

- `/fixtures` responses are cached as serialized bytes rather than Pydantic
  models, and refreshed by a background task every 240s instead of inline on a
  request. FastAPI was re-encoding ~116k models on every call, ~3.2s of
  synchronous CPU that also stalled the SSE streams sharing the event loop.
  A cache hit is now ~1ms, and startup no longer blocks on the fetch.
- `/fixtures` is trimmed to the five fields the dashboard actually reads
  (`FixtureId`, `Participant1`, `Participant2`, `Competition`, `StartTime`),
  halving the payload from 34MB to 16MB.
- The Helm chart now sets `resources` (512Mi request, 1Gi limit). A refresh
  peaks near 600MB RSS, so a tighter limit OOM-kills the pod mid-refresh.

## [1.0.9] - 2026-09-28

### Added

- Expanding a fixture now shows its last 10 match events (icon, description,
  timestamp) inline under the kickoff/competition line, styled subtly so it
  reads as ambient detail rather than competing with the fixture name/score.

### Fixed

- NFL (and other non-soccer) fixtures' markets weren't grouping correctly —
  none of the American-football market codes (`MONEYLINE_PARTICIPANT_RESULT`,
  `EUROHANDICAP_PARTICIPANT_POINTS`, `OVERUNDER_PARTICIPANT_POINTS`) were
  recognized, so they tied at the same sort rank and fell through to a
  comparison with no type awareness at all. Added proper names/ordering for
  them and a type-string tie-break so same-type lines always sort together.
- Dropped the "Hide markets" label (redundant — the whole fixture name is
  already clickable to toggle) and the "N match events" link/count once a
  fixture is expanded (redundant next to the new inline preview above); the
  count stays on collapsed fixtures, where it's the only summary shown.

## [1.0.8] - 2026-09-27

### Fixed

- `ScoreUpdate` was modeled with camelCase field names, but the live scores
  SSE stream sends plain PascalCase (same convention as `OddsUpdate`) — every
  score event was silently failing validation and being dropped. This broke
  score data everywhere it's consumed: `txline-watch`, the web dashboard, and
  the scores-coverage diagnostic script (`scripts/check_scores_coverage.py`),
  which is what surfaced it. Aliased the model to the real wire keys.

## [1.0.7] - 2026-09-26

### Changed

- `v1.0.6` added `Friendlies` plus its `Club`/`Youth`/`Women's` variants to
  the competition dropdown; trimmed back to just `Friendlies`.

## [1.0.6] - 2026-09-26

### Fixed

- International-friendly fixtures (`Friendlies`, `Club Friendlies`,
  `Youth Friendlies`, `Friendlies Women`) show up constantly in the odds
  feed but weren't selectable in the competition filter — `v1.0.4`
  hardcoded that dropdown to just TxLINE's confirmed-*scores*-coverage
  leagues (MLS/NFL/Premier League), which isn't the same universe as odds
  coverage. Added them to the hardcoded list.

## [1.0.5] - 2026-09-26

### Fixed

- Clicking the GENX-SPORTSBOOK logo did a real page navigation (`href="/"`),
  reloading the SPA and losing every fixture/odds/score received so far.
  It now just resets the competition filter to "All Competitions" in place
  (`preventDefault` + the same `selectCompetition('', ...)` path the
  dropdown's own "All Competitions" option uses), so live data already in
  memory is kept.

## [1.0.4] - 2026-09-26

### Fixed

- Web dashboard's competition filter dropdown was slow to populate: it
  derived its options by scanning the full `/fixtures` snapshot (tens of
  thousands of fixtures worldwide, thousands of distinct competition names),
  which the dropdown had to wait on before it could render at all.
  Hardcoded instead to the competitions TxLINE's own coverage schedule
  confirms are actually supported (`MLS`, `NFL`, `Premier League`) — the
  dropdown now populates instantly at page load instead of waiting on that
  fetch.

## [1.0.3] - 2026-09-24

### Added

- `scripts/check_scores_coverage.py` — watches the odds and scores streams
  concurrently and, for every fixture the odds stream marks `InRunning`,
  reports whether the scores stream is actually producing events for it.
  Distinguishes a real scores-feed outage from a fixture simply not being on
  TxLINE's scores coverage schedule (which only lists specific leagues, e.g.
  NFL/MLS/Premier League — much narrower than odds coverage).

### Fixed

- `txline-watch` and the web dashboard's per-fixture state badge could get
  stuck showing "Not Started"/`NS` for a match that had actually kicked off:
  both seeded the badge from `/fixtures/snapshot`'s `GameState` field, which
  isn't live-updated (it stayed `1`/`Not Started` for fixtures observed hours
  into play). The badge is now set only from real live score events, so it
  stays blank until one arrives instead of showing a stale, misleading status.
- `stream_odds`/`stream_scores` raised a confusing `httpx_sse.SSEError`
  ("Expected ... 'text/event-stream', got 'text/plain'") when the server
  rejected a request (e.g. no ticket held for the given fixture), burying the
  server's actual error message. Both now check the response status first and
  raise a `TxLineStreamError` carrying the real body (e.g. "Bundle access
  denied and no tickets held for fixture ...").

## [1.0.2] - 2026-09-22

### Fixed

- `v1.0.1`'s `docker.yml` still pushed a floating `:latest` tag despite
  removing the explicit `latest` entry from its tags list: `metadata-action`'s
  `type=semver` tag carries an implicit `flavor.latest=auto` that adds
  `:latest` on top whenever the ref is the highest semver version,
  independent of the tags list. Now disabled explicitly
  (`flavor: latest=false`) — a version-tag build produces only its exact
  version tag (plus the always-present `:sha-<short>`), full stop.

## [1.0.1] - 2026-09-22

### Fixed

- Helm releases silently not deploying: `values.yaml`'s default
  `image.repository` had `:latest` baked into it, and the deployment
  template appended another `:{{ .Values.image.tag }}` on top, so
  `--set image.tag=<new-version>` rendered a broken double-tagged image
  reference instead of the version being deployed.
  - `image.repository` is now a bare repo; `image.tag` defaults to the
    chart's own `appVersion`, so bumping `appVersion` and deploying that
    chart version is enough on its own — no `--set image.tag` needed.
  - `docker.yml` no longer pushes a floating `:latest` at all (it was
    landing even on tagged-release builds): a version tag gets only its
    exact version, `main` gets `:edge` (explicitly not for production),
    and every build gets an immutable `:sha-<short>` tag.

## [1.0.0] - 2026-09-22

First full release. `v0.0.1` was an early placeholder tag from the very
start of the project; this is the first version with the complete feature
set below.

### Added

- **On-chain subscription** — `txline-subscribe` end-to-end: guest JWT,
  zero-cost `subscribe` transaction (Token-2022 ATAs, hand-built via
  `solders`), wallet-signed activation, credential persistence.
- **Streaming client** — `txline-stream` for tailing the live odds/scores
  SSE streams or pulling a REST fixtures snapshot; automatic reconnect via
  `Last-Event-ID`.
- **`txline-watch`** — a `Rich.Live` terminal dashboard combining odds and
  scores into one table: decimal prices, labeled price/percentage columns,
  kickoff-sorted fixtures, update-flash highlighting, and (new this
  release) a live match `State`, `Cards/Corners`, and `Last Event` column.
- **`txline-server` web dashboard** — a FastAPI SSE proxy serving a
  GENX-SPORTSBOOK-branded browser dashboard:
  - Live odds table grouped by fixture, sorted by soonest kickoff.
  - Boxed, color-coded market chips (type / line / period as separate
    facets) with a price-history side panel per market.
  - Competition filter (custom-themed listbox, not a native `<select>`),
    fixture search, per-competition and session-wide update counters, and
    a "recently updated" indicator.
  - **Live scores** (new this release): a per-fixture state badge
    (`NS`/`1H`/`HT`/`2H`/`FT`/…, decoded from TxODDS' Status Id table),
    inline score, a goals/cards/corners summary, and a match-events panel
    describing goals, cards, VAR reviews, shots, and more in plain
    English — all decoded from the previously-unused `/scores/stream`.
  - **Market grouping** (new this release): a market type with several
    variants (e.g. every Asian Handicap line) now collapses to one
    representative row with a "N variants" toggle instead of listing every
    line flat.
- **Deployment** — a non-root Docker image, a Helm chart (inline-secret or
  pre-existing-secret credential injection), and a published Helm
  repository via GitHub Pages.

### Fixed

- Fixture name/competition resolution for matches that started "yesterday"
  in UTC (common for US-evening kickoffs, e.g. MLS): `/fixtures/snapshot`
  buckets by scheduled UTC day and silently drops still-live matches once
  the day rolls over, showing them as a bare numeric ID. The dashboard now
  fetches and merges yesterday's bucket too.
- `txline-subscribe`'s activation flow (Token-2022 ATA derivation, IDL
  parsing, activation message format).
- Stale cached `app.js`/`style.css` being served after an edit (missing
  `Cache-Control`); the fixture list now sorts by soonest kickoff instead
  of most-recently-added.
