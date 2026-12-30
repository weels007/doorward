# Deploying Doorward

Contract source: `contracts/doorward.py` (class `Doorward`, no constructor
arguments, pinned runner header on line 2). Canonical deployment is on
GenLayer StudioNet (chain 61999); the frontend hard-sets the address in
`src/lib/genlayer.ts` (`CONTRACT_ADDRESS`) as the single source.

## Canonical contract

Deployed contract address: `0xB5c552214FbA4C9C5EA8eB1D0A858aEBBd7c3e75` on Studionet (chain 61999).

Deploy transaction and every subsequent canonical transaction are
recorded in `evidence.json` (`runs.deploy`, `runs.smoke`, indexed under
`by_contract` with `canonical: true`).

To redeploy from scratch:

1. Fund a dedicated test wallet from the StudioNet faucet
   (`sim_fundAccount`) and keep its key file **outside** the repo
   (default `../.private/test-wallet.json`; stranger wallet
   `../.private/termsigil-stranger.json`, reused across projects).
   Keys are never printed or committed.
2. `python scripts/deploy.py` — deploys, waits ACCEPTED -> FINALIZED,
   records the deploy tx in `evidence.json`, prints the address.
3. `node scripts/record-address.mjs 0x...` — pins the address in
   `src/lib/genlayer.ts`, `README.md`, and `SUBMISSION.md`.
4. `python scripts/smoke.py` — 15 numbered canonical scenarios across
   two wallets (clear + barrier audits, URL update, on-chain refusals,
   pause/resume). Duplicate registration is per owner+URL, so a second
   smoke run on the same deployment needs
   `DOORWARD_SMOKE_SUFFIX=<unique>` (appended as a query string).
5. `npm run studionet` — read-only check that the pinned contract
   answers its views.

Fee posture: writes quote fees from the network
(`estimate_transaction_fees[_for_write]`); deterministic writes use
125/250 leader/validator timeunits, `audit_site` (live fetch + live
model on leader and every validator) uses the 600/600 ceiling. Unused
budget is refunded at finalization.

## Frontend hosting

Static React/Vite build (`npm run build` -> `dist/`), hash routing so
every deep link works on static hosting. Canonical website:
**https://doorward.vercel.app/** (`vercel.json` in repo root: Vite
framework, security headers, immutable asset caching). GitHub Pages can
mirror the same `dist/` output.

After hosting: `npm run smoke:live` verifies the deployed shell,
assets, bundle (canonical address present, no mock text), and that
StudioNet RPC reads agree with what the UI renders; results merge into
`evidence.json` as `runs.site_smoke`. Set `DOORWARD_SITE_URL` to smoke
a different deployment (e.g. a local preview).

## CI

- `ci.yml` — contract lint, direct tests, adversarial tests, frontend
  rule tests on push/PR.
- `live.yml` — manual-dispatch integration (7 scenarios) and e2e
  (14 scenarios) on fresh deployments; needs repository secrets
  `DOORWARD_TEST_WALLET_KEY` and `DOORWARD_STRANGER_WALLET_KEY`
  (StudioNet test-GEN wallets only).
- `smoke.yml` — manual-dispatch canonical wallet smoke (same secrets)
  plus live-site smoke (no secrets).

Workflow files cannot be pushed by the GitHub App connector; add them
through the GitHub web UI after repo creation, then set the two wallet
secrets in repository settings.
