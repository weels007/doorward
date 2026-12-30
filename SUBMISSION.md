# Doorward — Portal Project submission (paste-ready)

## Name

Doorward

## Tagline

Can everyone get in? Public, consensus-bound accessibility barrier
verdicts for web pages.

## Description

Doorward is public verdict infrastructure for web accessibility.
Anyone can register a public page; GenLayer validators then
independently fetch that page contract-side, extract its semantic
skeleton (headings, image alt text, link
text, form controls and their labels), and must agree exactly — via a
custom run_nondet validator that re-derives the judgment — on which of
four barrier categories are present (image alt text, link purpose,
heading structure, form labels), on the deterministic
signal counts, and on the sha256 fingerprint of the skeleton they
judged. Severity is derived in contract code from the category count
(MINOR / SERIOUS / CRITICAL); the summary is advisory and explicitly
not consensus-bound. Every audit is append-only, indexed per site, and
read back by its own audit ID, so an accessibility statement,
procurement checklist, or agency handover can cite a verdict nobody
issued themselves instead of a badge they have to trust.

Why GenLayer is materially necessary: automated scanners (axe,
Lighthouse) check mechanical rules — whether an alt attribute exists —
but the remaining barriers are semantic (filename alt text, "click
here" links, placeholder-only form fields) and need judgment. A single
LLM API can judge, but its answer is one vendor's say-so, unbound to
evidence. Doorward binds semantic judgment to validator consensus and
to evidence validators fetched themselves, as a neutral public record.
Since the European Accessibility Act began applying in June 2025, and
with ADA website litigation a standing risk, owners and agencies must
repeatedly answer "is this page accessible, and can we show our work?"
— Doorward is the checkable record for that answer.

Honest limits: Doorward judges semantic barriers visible in rendered
HTML structure. It does not test keyboard operability, focus order,
contrast, motion, or assistive-technology behaviour, and a "no clear
barriers" verdict is not a WCAG conformance claim or legal
certification. Pages that cannot be fetched or exceed the evidence
caps produce no verdict — never a verdict from a partial page. The
contract holds no funds.

The frontend (landing, site registry, site detail with run-audit and
owner controls, audit ledger, audit detail with the evidence record,
register, verdict lookup, how-consensus-works) is full on-chain with
zero mock data, explicit Connect only (no silent restore, no
auto-connect/auto-sign), a Review-before-sending modal with Cancel on
every write, ACCEPTED vs FINALIZED distinguished, and read-back by ID.
It follows the standard it audits: skip link, labelled controls,
visible focus, severity never by colour alone.

## Evidence

Repo link only (Portal Project evidence format):
https://github.com/weels007/doorward

## Contract

Explorer: https://explorer-studio.genlayer.com/address/0xB5c552214FbA4C9C5EA8eB1D0A858aEBBd7c3e75

Contract address: 0xB5c552214FbA4C9C5EA8eB1D0A858aEBBd7c3e75 (GenLayer
Studionet, chain 61999). The canonical deployment's history shows the
full method surface: the W3C WAI accessible demo page audited to no
clear barriers, the deliberately inaccessible demo page audited to
clear barriers, a URL update to the accessible page re-audited clean
at revision 2, plus on-chain refusals — see evidence.json in the repo,
which indexes canonical-address evidence separately from fresh-deploy
integration/e2e evidence, with every transaction hash.

## Website

https://doorward.vercel.app/

## Testing summary

genvm-lint clean (17 methods); direct 86 passed; adversarial 56
passed; frontend rule tests 22 passed; typecheck and production build
clean. Live on StudioNet (every tx ACCEPTED -> FINALIZED, hashes in
evidence.json, canonical kept separate from fresh-deploy): integration
7/7 scenarios / 11 tx (accessible page NONE, inaccessible page
CRITICAL, URL update re-audited NONE at revision 2, stranger audit,
pagination, concurrent two-wallet audits); e2e 14/14 scenarios / 20 tx
(every guard refused on-chain, two wallets); canonical wallet smoke
15/15 scenarios / 18 tx on the pinned contract (19 canonical tx with
deploy; registry 7 sites, 9 audits); site smoke 14/14 checks against a
local preview of the production build, to be re-run against the hosted
site after deploy. 50 recorded live transactions in total.
