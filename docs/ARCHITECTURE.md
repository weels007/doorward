# Doorward — architecture

Doorward separates **registering** from **judging**. Registering is
deterministic: a site owner commits a public page URL under their wallet.
Judging is consensus-decided: validators fetch that page themselves,
extract the same semantic skeleton with identical pure code, and must
agree exactly on the barrier categories before anything is sealed.

Doorward answers one question: **can everyone get in?** — are there clear
accessibility barriers, in four semantic categories, on this page right
now, as judged by validators who fetched the evidence themselves?

## Contract (`contracts/doorward.py`)

- `register_site(name, url)` — owner-attributed, duplicate-refused per
  owner+URL (scheme/host case-insensitive). The name is a human label and
  is never captured into the nondet block, so claimant text cannot steer
  a verdict.
- `update_url(site_id, url)` — owner only; archives the prior URL as a
  revision record; past audits keep the URL and revision they judged.
- `set_active(site_id, active)` — owner only pause/resume.
- `audit_site(site_id)` — anyone may audit an active site. Leader and
  validators fetch the stored URL as rendered HTML
  (`gl.nondet.web.render(mode="html")`), extract the deterministic
  semantic skeleton (document lang/title, landmarks, headings, images
  with alt status, links with text, controls with label status), and
  judge it under the fixed rubric. A custom `gl.vm.run_nondet` validator
  re-derives the judgment and binds exactly: category set, signal
  counts, and the sha256 skeleton fingerprint. Severity is derived in
  contract code from the category count (1 MINOR, 2 SERIOUS, 3+
  CRITICAL). The summary is advisory, not consensus-bound.
- Views return JSON strings; aggregates page the full record set
  (`get_sites_range`, `get_audits_range`, `get_audits_for_site_range`),
  audits are indexed per site, and correlation is by returned
  `audit_id` via `get_audit_by_id`, never by "latest"
  (`get_latest_audit` is a convenience feed view only).

Safety properties: URL hardening (credentials, fragments, control
characters, localhost, private/reserved IP literals including
non-canonical forms rejected); prompt-delimiter neutralization of page
evidence; deterministic rejection of malformed/contradictory model
output (including categories the extracted evidence makes impossible);
fetch/oversize failures are explicit retryable errors that leave state
unchanged — truncated evidence never produces a verdict; zero float
division; pinned resolvable runner; genvm-lint clean. The contract
holds no funds.

## Frontend (`src/`)

React/Vite/TypeScript, hash routing, hard-set `CONTRACT_ADDRESS` in
`src/lib/genlayer.ts` as the single source. Full on-chain reads with a
paced read queue (StudioNet rate limits), zero mock data, honest
empty/error states. Wallet safety: explicit Connect only — no silent
restore, no auto-connect/auto-sign on submit — and a
Review-before-sending modal with Cancel on every write. ACCEPTED and
FINALIZED are distinct states; success is shown only after the exact
record is read back by ID (receipt audit_id first, pre-transaction
snapshot diff second). The site itself follows the standard it audits:
skip link, labelled controls, visible focus, severity never by colour
alone, reduced-motion support.

Pages: Landing (live stats + latest audits), Site Registry, Site Detail
(run audit, owner controls, URL revisions, audit history), Audit Ledger,
Audit Detail (evidence record), Register, Verdict Lookup (the public
integration surface), How Consensus Works.

## Evidence (`evidence.json`)

Every live run merges its section into `evidence.json`: suite, contract
address, numbered scenarios, every transaction hash with decided/final
status and execution outcome, sealed audits, durations. `by_contract`
indexes evidence by contract address so canonical-address evidence is
never confused with fresh-deploy integration/e2e evidence.
