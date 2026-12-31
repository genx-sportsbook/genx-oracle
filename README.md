# genx-oracle

## Local devnet trial

From the repository root with the virtual environment activated, use the
separate devnet wallet and credentials under `.devnet/`. For a new setup,
create this directory with mode 700 and fund a fresh Solana devnet
keypair at `.devnet/wallet.json` with test SOL. Keep this directory private.

```bash
export TXLINE_NETWORK=devnet
# Only for initial activation or renewal
python -m txline.cli.subscribe
# List available fixtures
python -m txline.cli.book
# Start the delayed feed and local dashboard
TXLINE_HOST=127.0.0.1 bash scripts/run-local.sh
```

Open http://127.0.0.1:8000. The network defaults to mainnet in a fresh
shell. Keep the export in effect for devnet bookings. The local runner
uses .devnet/txline.sqlite3 by default on devnet. Explicit TXLINE_DATABASE
and TXLINE_CREDENTIALS variables override those defaults.

For automatic operation with a funded test wallet, skip manual activation
and run this from the repository root. It uses separate managed credentials.

```bash
TXLINE_NETWORK=devnet TXLINE_DEVNET_WALLET=.devnet/wallet.json TXLINE_HOST=127.0.0.1 bash scripts/run-local.sh
```

## Fixture booking

With an activated subscription, run these commands locally from the project
root. Keep the signing wallet off the dashboard server. The dashboard shows
Premier League fixtures and falls back to the schedule when snapshot access
is denied. Odds and scores require a ticket for each fixture.

```bash
# List EPL and NFL fixtures for the next seven days
python -m txline.cli.book
# Check for a ticket and simulate without signing
python -m txline.cli.book FIXTURE_ID
# Spend SOL on the selected network for one fixture
python -m txline.cli.book FIXTURE_ID --submit
```

Replace FIXTURE_ID with the numeric ID from the list. The command reads
`.txline-credentials.json` and `wallet.json` by default. It rejects nonzero
TxL prices and skips existing tickets. Submission requires a simulated
debit of at most 0.0005 SOL including rent and fees. This check is an
estimate, not an on-chain cap. Restart the ingester after confirmation to
reconnect both feeds. Activation alone does not book fixtures.

[TxLINE booking documentation](https://txline-docs.txodds.com/documentation/examples/booking-fixtures)

Python client and server for the [TxLINE API](https://txline-docs.txodds.com) — a cryptographically-verifiable sports data feed (odds, scores, fixtures) backed by Solana on-chain subscriptions.

## Tools

| Tool | Description |
|------|-------------|
| `txline-subscribe` | One-time wallet setup — activates your on-chain subscription and stores credentials locally |
| `txline-stream` | CLI for tailing live SSE streams (odds, scores) or fetching fixture snapshots |
| `txline-watch` | Live terminal dashboard combining odds + scores streams (Rich.Live TUI) |
| `txline-ingest` | Collects TxLINE fixtures, odds, and scores into SQLite |
| `txline-server` | Serves the browser dashboard and streams stored data from SQLite |

## Requirements

- Python 3.11+
- A funded Solana wallet (0.02 SOL is sufficient)

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

## One-time activation

```bash
.venv/bin/python3 scripts/generate_wallet.py   # creates wallet.json
.venv/bin/python3 scripts/check_wallet.py       # verify balance
.venv/bin/txline-subscribe                      # activates subscription, writes .txline-credentials.json
```

`wallet.json` and `.txline-credentials.json` are gitignored — back them up externally.

## Usage

```bash
.venv/bin/txline-stream odds                    # live odds stream
.venv/bin/txline-stream scores --fixture-id 12345
.venv/bin/txline-stream fixtures                # fixture snapshot (REST)

.venv/bin/txline-watch                          # terminal dashboard (odds + scores)

./scripts/run-local.sh                        # start the ingester and dashboard together
```

Open `http://127.0.0.1:8000` after the ingester logs `Refreshed N fixtures`.
Press Ctrl+C to stop both processes. Use `TXLINE_PORT=8001 ./scripts/run-local.sh`
if port 8000 is occupied, or run the script with `--help` for other settings.

To run the processes independently, open separate terminals and use
`.venv/bin/python -m txline.ingest` and `.venv/bin/python -m txline.api.server`.
Both commands default to `txline.sqlite3` in the working directory. Set `TXLINE_DATABASE` or
pass `--database` to both commands to use another path. The web server needs
access to the database directory and can start before the first fixture snapshot.
The ingester loads recent Match Odds history for fixtures on the board in the
background, so previous quotes can appear while it waits for new live updates.

On an upstream HTTP 401, `txline-ingest` refreshes the guest JWT in memory
and retries with the existing API token. The credentials mount stays read-only.
If TxLINE rejects the API token or the subscription expires, check the
subscription and update the credentials Secret with a valid pair.
[TxLINE authentication troubleshooting](https://txline-docs.txodds.com/documentation/examples/troubleshooting)

## Docker

```bash
docker build -t txline-server .
docker volume create txline-data
docker run -d --name txline-ingest --entrypoint txline-ingest \
  -v txline-data:/app/data \
  -v /path/to/.txline-credentials.json:/app/credentials/.txline-credentials.json:ro \
  txline-server --credentials /app/credentials/.txline-credentials.json
docker run --rm -p 8000:8000 -v txline-data:/app/data txline-server
```

## Kubernetes

### Devnet deployment with automatic renewal and booking

Use chart and image 1.4.2. Set NS, RELEASE and VALUES_FILE for your cluster.
Keep the current ingress, TLS and PVC settings. For GitOps, set the same
values in the deployment repository. Only use a dedicated test keypair
that has never held real funds. Limit access to the Secret and PVC.

```bash
kubectl -n "$NS" create secret generic txline-devnet-wallet \
  --from-file=wallet.json=.devnet/wallet.json \
  --dry-run=client -o yaml | kubectl -n "$NS" apply -f -
helm upgrade --install "$RELEASE" ./helm/txline-server -n "$NS" \
  -f "$VALUES_FILE" --set network=devnet --set-string image.tag=1.4.2 \
  --set devnetWalletSecret=txline-devnet-wallet --wait
```

The ingester alone mounts wallet.json. In this mode the API Secret is unused.
Keep persistence enabled. A new data directory triggers a 52-week activation.
The ingester stores API credentials and renewal time in a private file on
the shared PVC, separate from the SQLite database. Run one automated ingester
per wallet. Stop the local ingester before starting a cluster with its wallet.

At startup and every three hours, the ingester checks the next seven days
of EPL fixtures and books missing zero-TxL tickets. It checks simulated cost
before signing and pauses bookings below 0.001 devnet SOL. Monitor the
ingester logs for low balance, renewal failures and missing tickets.
Renewal starts one day before the requested expiry and retries every three
hours. Check /healthz and the X-TxLINE-Network header on /fixtures.
For manual operation omit devnetWalletSecret and use credentials.existingSecret
with the devnet API token file under the key .txline-credentials.json.

### Mainnet installation

```bash
helm repo add txline https://genx-sportsbook.github.io/genx-oracle
helm repo update
helm install txline-server txline/txline-server \
  --set credentials.existingSecret=txline-credentials \
  --set ingress.host=txline.example.com
```

The ingester-enabled chart runs one web container and one ingester in the same pod, with a
shared persistent volume. The cluster needs a default storage class or an existing
claim set through `persistence.existingClaim`. Set `persistence.enabled=false`
for a temporary database whose contents last for the life of the pod. Use
storage that supports local SQLite WAL file locking. If installing this chart
from source before its first release, set `image.tag` to an image built from
the same source revision.

When upgrading an existing Deployment to the SQLite chart, Kubernetes can
retain the old rolling-update settings. If reconciliation reports
`spec.strategy.rollingUpdate: Forbidden`, change the strategy and clear its
old settings in the same patch, then retry reconciliation:

```bash
kubectl -n <namespace> patch deployment <deployment-name> --type=merge \
  -p '{"spec":{"strategy":{"type":"Recreate","rollingUpdate":null}}}'
```

See `CLAUDE.md` for the Helm chart reference and release process.

## Development

```bash
.venv/bin/ruff check txline/   # lint
.venv/bin/pytest               # tests
```

See `CLAUDE.md` for architecture details.
