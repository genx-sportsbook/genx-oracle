# Working on genx-oracle

Read [README.md](README.md) for setup and deployment commands and
[CLAUDE.md](CLAUDE.md) for the feed, storage and dashboard architecture.

## Network and wallet safety

The working deployment uses **devnet**. An unset `TXLINE_NETWORK` selects
**mainnet**. Set it before starting Python. The network settings in
`txline/network.py` select the API, RPC, program, mint and quote verification
key together. Keep both processes on the same network and database.

- Use a dedicated test wallet for devnet. Never use the root mainnet wallet
  as the devnet keypair. Keep automatic signing disabled on mainnet.
- Keep wallets, JWTs, API tokens, managed state and kubeconfigs out of logs,
  patches, images and commits. Check staged filenames before pushing.
  Treat `local.yaml`, `*.kubeconfig`, `info.txt`, `.devnet/` and
  `.devnet-*.json` as private. Avoid dumping Kubernetes Secret contents.
- Run one automated ingester per wallet. Check whether Kubernetes already
  owns the wallet before launching local automation. For UI work use the
  web process alone against a local snapshot or use a separate test wallet.

## Runtime

- `txline/ingest.py` runs the fixture refresh, odds backfill and live feeds.
  The web process in `txline/api/server.py` reads SQLite. Keep the dashboard
  footer free of the devnet label. Check the `X-TxLINE-Network` header on
  a successful `/fixtures` response to identify the network.
- `TXLINE_DEVNET_WALLET` or `--devnet-wallet` enables `txline/automation.py`.
  A fresh state directory triggers a 52-week subscription. Renewal starts
  one day before calculated expiry. The three-hour loop also checks seven
  days of Premier League fixtures (competition 8). It skips existing tickets,
  verifies signed zero-TxL quotes and limits estimated cost to 500,000
  lamports per booking. Below 0.001 devnet SOL, replenish the test wallet.
- Preserve the wallet-specific state beside the database across restarts.
  It holds API credentials, renewal timing and any pending activation.
  Guest JWT recovery on HTTP 401 is separate from subscription renewal.
  Manual CLI credentials and automated state are separate files.
- `/healthz` checks local availability and snapshot freshness. Check
  ingester logs for ticket counts, booking failures, low SOL or renewal
  errors. Verify odds and scores separately when testing the feed.

## Kubernetes

The Rancher `local` context uses the private `local.yaml` kubeconfig.
The existing source Secret is `cattle-secrets-system/txline-devnet-wallet`
with key `wallet.json`. The chart references a Secret in the **workload
namespace**. Verify its availability there before rollout. Do not assume
the source namespace is the release namespace or recreate the source
Secret during upgrades. See the [deployment notes](README.md#devnet-deployment-with-automatic-renewal-and-booking).

Use `network=devnet`, `devnetWalletSecret=txline-devnet-wallet`, persistence
and one replica. Only the ingester mounts the wallet. Keep the existing
ingress, TLS and storage settings. If the bundled Rancher CA fails, use
the trusted system CA bundle where applicable. Keep TLS verification on.

## Verification

From the repository root after installing the development dependencies:

```bash
TXLINE_NETWORK=mainnet .venv/bin/python -m pytest -q
TXLINE_NETWORK=devnet .venv/bin/python -m pytest -q
node --test tests/test_dashboard_odds.js
helm lint helm/txline-server --set credentials.existingSecret=test
helm lint helm/txline-server --set network=devnet,devnetWalletSecret=test
```

Tests use mocks for signing flows. For chart changes also verify that
`helm template test helm/txline-server --set network=mainnet,devnetWalletSecret=test`
fails with the devnet-only guard.

## Release workflow

1. Check the current branch, remote and existing tags. Update `version` and
   `appVersion` together in `helm/txline-server/Chart.yaml`, the changelog
   and any pinned README examples. Run the checks above.
2. For an authorized release, commit on main and push main with the matching
   `vX.Y.Z` tag. Preserve existing release tags. Use a current authenticated
   GitHub CLI. The workflows are manual, so a push alone publishes no artifacts.
3. Run `gh workflow run docker.yml --ref vX.Y.Z` and verify success with
   `gh run watch RUN_ID --exit-status`. The tag builds
   `ghcr.io/genx-sportsbook/txline-server:X.Y.Z`. Running on main builds
   `edge`. The chart uses appVersion unless image.tag is pinned.
4. Run `gh workflow run helm-pages.yml --ref vX.Y.Z`. Verify the workflow
   and Pages deployment, then check the published package with
   `helm show chart txline-server --repo https://genx-sportsbook.github.io/genx-oracle --version X.Y.Z`.
5. Publication and cluster rollout are separate operations. Report the
   published version and any required deployment values. Preserve the
   user's deployment workflow.
