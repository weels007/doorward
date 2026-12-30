# Doorward — can everyone get in?

**Public, consensus-bound accessibility barrier verdicts for web pages,
on GenLayer.**

Register a public page. GenLayer validators independently fetch it,
extract its semantic skeleton — headings,
image alt text, link text, form controls and their labels — and must
agree **exactly** on which of four barrier categories are present, on
the deterministic signal counts, and on the fingerprint of the skeleton
they judged, before a verdict is sealed on-chain under its own audit ID.

Deployed contract address: `0xB5c552214FbA4C9C5EA8eB1D0A858aEBBd7c3e75` on Studionet (chain 61999).

- Website: https://doorward.vercel.app/
- Explorer: https://explorer-studio.genlayer.com/address/0xB5c552214FbA4C9C5EA8eB1D0A858aEBBd7c3e75
- Source: https://github.com/weels007/doorward

## Why this exists

Accessibility claims are usually self-issued: a badge, a statement, an
overlay widget, or a vendor scan the site paid for. The people who need
to trust the claim — a procurement officer checking a supplier, an
agency handing over a client site, a disabled user deciding whether a
service will work for them — have no neutral record to check.

The recurring pain is concrete. Since the European Accessibility Act
began applying in June 2025, and with ADA website litigation a standing
risk in the US, site owners and agencies must repeatedly answer "is this
page accessible, and can we show our work?" Automated scanners (axe,
Lighthouse, WAVE) check mechanical rules — whether an alt attribute
*exists* — but the barriers that remain are semantic: alt text that is a
file name, a "click here" link, a form field labelled only by its
placeholder, headings that skip levels. Industry guidance consistently
puts automated coverage at roughly a third of WCAG criteria; the rest
needs judgment. A single LLM API can make that judgment, but its answer
is one vendor's say-so, unbound to evidence, and quietly editable after
the fact.

Doorward is the missing piece: **semantic judgment with validator
consensus, bound to evidence the validators fetched themselves, as a
public record anyone can cite by audit ID.** Closest alternatives and
the gap: axe/Lighthouse (mechanical rules, no semantic judgment, no
public record), overlay widgets such as accessiBe/UserWay (self-issued,
widely distrusted by accessibility practitioners), manual audits
(thorough but slow, expensive, and a PDF, not a checkable record),
single-LLM checkers (judgment without consensus or evidence binding).

## How it works

1. **Register** a site: a name (human label only — never shown to the
   model) and a public page URL, committed under your wallet.
2. **Audit**: anyone can run `audit_site`. Leader and validators fetch
   the stored URL contract-side as rendered HTML, extract the identical
   semantic skeleton with deterministic code, and judge it under a fixed
   rubric across four categories:
   - `image_alt_text` — missing, filename, or placeholder alt text
     (empty decorative alt is correct and never flagged)
   - `link_purpose` — empty or non-descriptive link text ("click here")
   - `heading_structure` — no h1, empty headings, skipped levels
   - `form_labels` — controls with no label/aria-label (placeholder
     alone does not count)
3. **Consensus binds exactly** the category set, the signal counts
   (images missing alt, empty-text links, unlabelled controls, …), and
   the sha256 fingerprint of the extracted skeleton, via a custom
   `run_nondet` validator that re-derives the whole judgment. Severity
   is derived in contract code from the category count: 1 = MINOR,
   2 = SERIOUS, 3+ = CRITICAL. The summary text is advisory and
   explicitly not consensus-bound.
4. **Cite it**: every audit is append-only, indexed per site, and read
   back by its `audit_id`. An accessibility statement or procurement
   checklist can reference the audit ID; `get_latest_audit(site_id)` is
   the integration read for wallets and checklists.

Trust model, stated plainly: validators fetch the live page
independently; no claimant-supplied evidence enters the judgment.
Doorward judges semantic barriers visible in rendered HTML structure.
It does **not** test keyboard operability, focus order, colour
contrast, motion, target size, or assistive-technology behaviour, and
a "no clear barriers" verdict is **not** a WCAG conformance claim, not
legal advice, and not a certification. Pages that cannot be fetched, or
whose skeleton exceeds the evidence caps, produce no verdict at all —
never a verdict from a partial page. The contract holds no funds,
escrows nothing, and pays nothing out.

## Repository layout

```
contracts/doorward.py        Intelligent Contract (pinned runner, genvm-lint clean)
src/                         React/Vite/TS frontend (full on-chain, zero mock data)
tests/direct/                Direct-mode state, audit, validator-replay suites
tests/adversarial/           Injection, extractor, URL, ownership, malformed-LLM suites
tests/integration/           Numbered live judgment scenarios (fresh deploy)
tests/e2e/                   Numbered live guard/refusal scenarios (fresh deploy)
scripts/smoke.py             Canonical wallet smoke (15 scenarios, pinned address)
scripts/smoke-live.mjs       Live-site smoke (shell, bundle, RPC agreement)
scripts/deploy.py            Canonical StudioNet deployment
scripts/studionet.mjs        Read-only canonical contract check
frontend-tests/              Frontend pure-rule tests (wallet gate, correlation, lookup)
evidence.json                Per-run live evidence: scenarios, tx hashes, audits
docs/ARCHITECTURE.md         Design and safety properties
DEPLOY.md                    Deployment and hosting runbook
SUBMISSION.md                Paste-ready Portal submission text
```

## Testing

| Suite | What it proves | Command |
|---|---|---|
| Contract lint | GenVM lint, pinned runner | `genvm-lint check contracts/doorward.py` |
| Direct + adversarial | Registration/URL hardening, skeleton extraction, severity derivation, malformed/contradictory LLM rejection, validator replay, injection neutralization, ownership | `pytest tests/direct/ tests/adversarial/ -q` |
| Frontend rules | Wallet write gate (no auto-connect, review/cancel, account switch), correlation by ID, filters, lookup, receipt states | `npm run test:frontend` |
| Integration (live) | 7 numbered judgment scenarios on a fresh deploy: accessible page → NONE, inaccessible page → SERIOUS/CRITICAL, URL update → NONE at rev 2, stranger audit, pagination, concurrent audits | `gltest tests/integration/ -v -s --network studionet` |
| E2E (live) | 14 numbered guard scenarios on a fresh deploy: every refusal proven on-chain (duplicate, private-IP/credentials/fragment URLs, non-owner update/pause, paused audit, unknown IDs, name rules) | `gltest tests/e2e/ -v -s --network studionet` |
| Canonical smoke | 15 numbered scenarios on the pinned deployment across two wallets, incl. a clear-barriers verdict and on-chain refusals | `python scripts/smoke.py` |
| Site smoke | Deployed shell/assets 200, bundle carries canonical address and no mock text, RPC reads agree with the UI | `npm run smoke:live` |

Live results are recorded in `evidence.json`, indexed by contract
address: canonical-address evidence (deploy + smoke + site smoke) is
kept distinct from fresh-deploy integration/e2e evidence, with every
transaction hash, decided/final status, and sealed audit.

**Recorded results (2026-12-29, `evidence.json`):** genvm-lint clean
(17 methods: 13 view, 4 write); direct 86 passed; adversarial 56 passed;
frontend rule tests 18 passed; typecheck + production build clean.
Live on StudioNet, every transaction ACCEPTED -> FINALIZED:
integration 7/7 scenarios, 11 tx on a fresh deploy
(`0xB59cc6B015ABd0E8eD5c76De2BF9Bd2bEa141a62`) — accessible page NONE,
inaccessible page CRITICAL (form_labels, image_alt_text, link_purpose),
URL update re-audited NONE at revision 2, stranger audit, pagination,
concurrent two-wallet audits; e2e 14/14 scenarios, 20 tx on a fresh
deploy (`0xdEf4cae83d6C65C0E56D2a23E9a2B8ad38501a71`) — every guard
refused on-chain by two wallets; canonical wallet smoke 15/15
scenarios, 18 tx on the pinned contract (19 canonical tx including the
deploy; canonical registry now 7 sites, 9 audits). Site smoke: 14/14
checks passed against a local preview of the production build
(shell/assets 200, bundle carries the canonical address and no mock
text, RPC reads agree: 7 sites, 9 audits); re-run `npm run smoke:live`
against https://doorward.vercel.app/ after hosting deploy. Total
recorded live transactions: 50.

## Frontend safety

Explicit Connect only — the wallet is never restored silently and a
form submit never auto-connects or auto-signs. Every write opens a
Review-before-sending modal (action, exact arguments, contract,
network, sending account) with Cancel; confirming sends exactly once.
ACCEPTED and FINALIZED are shown as distinct states, and success is
shown only after the exact record is read back by ID. The site itself
follows the standard it audits: skip link, labelled controls, visible
focus, severity never by colour alone.

## License

MIT — see `LICENSE`.
