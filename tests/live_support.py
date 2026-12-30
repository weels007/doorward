"""Shared helpers for the numbered live StudioNet suites and smoke scripts.

Shape follows the mature live suites in Bolt's repos (clause-guard et al.):
one fresh deployment per suite module, numbered scenarios, two real wallets
(owner + stranger), every write a real fee-aware transaction whose hash is
printed and recorded, refusals proven on-chain (the committee agrees the
call rolled back), and every audit read back by its own audit_id.

Fee posture mirrors the frontend (src/lib/genlayer.ts): light deterministic
writes at 125/250 leader/validator timeunits, audit_site (live web fetch +
live LLM on leader and every validator) at the 600/600 ceiling. Fees are
quoted from the network (estimate_transaction_fees[_for_write]) and the
distribution/messageAllocations/feeValue are passed through when the fee
policy is enabled; the decision comes from estimate["policy"]["enabled"],
not the network name.

Lifecycle: every successful or refused write is asserted ACCEPTED (decided,
majority agree) and then FINALIZED, with execution success/failure checked
separately -- ACCEPTED alone is not proof the call did anything. An
UNDETERMINED audit (validators could not agree exactly) writes nothing by
design; audit() retries it with a fresh transaction and records every
attempt honestly in evidence.json.

Wallets: keys live OUTSIDE the repo and are never printed or committed.
Owner: env DOORWARD_TEST_WALLET_KEY, else file DOORWARD_TEST_WALLET_FILE,
else ../.private/test-wallet.json. Stranger: DOORWARD_STRANGER_WALLET_KEY,
else DOORWARD_STRANGER_WALLET_FILE, else ../.private/termsigil-stranger.json.
CI passes the keys as repository secrets.

Evidence: start_run()/scenario()/finish_run() maintain evidence.json at the
repo root (canonical address, per-suite contract, scenario names, tx hashes,
audits, finalized status, timestamps, counts). Each suite run replaces
only its own section, so integration/e2e/smoke/site-smoke accumulate.
"""

import json
import os
import re
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from genlayer_py import create_account, create_client, studionet

REPO_ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = REPO_ROOT / "contracts" / "doorward.py"
EVIDENCE_PATH = REPO_ROOT / "evidence.json"

# Canonical live pages: the W3C Web Accessibility Initiative Before/After
# demonstration. The "before" page is deliberately inaccessible (33 images without alt, click-here and empty links, an unlabelled select);
# the "after" page is the same portal made accessible (lang, descriptive
# alt and link text, labelled controls). Both are small, stable, and
# skeleton-sized, so consensus has a clear single judgment to converge on.
CLEAN_URL = "https://www.w3.org/WAI/demos/bad/after/home.html"
BARRIER_URL = "https://www.w3.org/WAI/demos/bad/before/home.html"
EXAMPLE_URL = "https://example.com/"

FEE_KEYS = ("distribution", "messageAllocations", "feeValue")
LIGHT = {"leaderTimeunitsAllocation": 125, "validatorTimeunitsAllocation": 250}
HEAVY = {"leaderTimeunitsAllocation": 600, "validatorTimeunitsAllocation": 600}
SEVERITIES = ("NONE", "MINOR", "SERIOUS", "CRITICAL")
CATEGORIES = ("image_alt_text", "link_purpose", "heading_structure",
              "form_labels")

# StudioNet rate-limits hard (the frontend paces reads for the same reason):
# poll receipts at 8s, pace reads, back off on 429/busy instead of hammering.
POLL_INTERVAL_MS = 8_000
POLL_RETRIES = 90  # ~12 minutes per lifecycle stage


def canonical_address() -> str:
    """The pinned deployment, read from its single source in the frontend."""
    source = (REPO_ROOT / "src" / "lib" / "genlayer.ts").read_text()
    match = re.search(r'CONTRACT_ADDRESS = "(0x[0-9a-fA-F]{40})"', source)
    assert match, "CONTRACT_ADDRESS not found in src/lib/genlayer.ts"
    return match.group(1)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_wallet(kind: str):
    """kind is 'owner' or 'stranger'. Returns a signing account."""
    if kind == "owner":
        key_env, file_env, default = (
            "DOORWARD_TEST_WALLET_KEY",
            "DOORWARD_TEST_WALLET_FILE",
            REPO_ROOT.parent / ".private" / "test-wallet.json",
        )
    else:
        key_env, file_env, default = (
            "DOORWARD_STRANGER_WALLET_KEY",
            "DOORWARD_STRANGER_WALLET_FILE",
            REPO_ROOT.parent / ".private" / "termsigil-stranger.json",
        )
    if os.environ.get(key_env):
        account = create_account(os.environ[key_env])
    else:
        path = Path(os.environ[file_env]) if os.environ.get(file_env) else default
        if not path.is_file():
            raise RuntimeError(
                f"{kind} wallet not found: set {key_env} or {file_env} "
                f"(looked for {path})"
            )
        account = create_account(json.loads(path.read_text())["privateKey"])
    print(f"WALLET {kind} {account.address}")
    return account


class _Run:
    def __init__(self, suite: str, contract_address):
        self.suite = suite
        self.started = time.time()
        self.data = {
            "suite": suite,
            "contract_address": contract_address,
            "started_at": _now(),
            "finished_at": None,
            "duration_s": None,
            "status": "running",
            "scenarios": [],
        }
        self.current = None

    def scenario_start(self, name: str):
        entry = {
            "name": name,
            "status": "running",
            "started_at": _now(),
            "duration_s": None,
            "txs": [],
            "audits": [],
            "notes": [],
        }
        self.data["scenarios"].append(entry)
        self.current = (entry, time.time())
        return entry

    def scenario_end(self, status: str):
        entry, started = self.current
        entry["status"] = status
        entry["duration_s"] = round(time.time() - started, 1)
        self.current = None

    def record_tx(self, tx: dict):
        # Copy without the full receipt: evidence.json is a tx ledger,
        # not a receipt dump.
        clean = {k: v for k, v in tx.items() if k != "receipt"}
        if self.current is not None:
            self.current[0]["txs"].append(clean)
        else:
            self.data.setdefault("txs", []).append(clean)

    def record_audit(self, audit: dict):
        if self.current is not None:
            self.current[0]["audits"].append(audit)

    def note(self, text: str):
        if self.current is not None:
            self.current[0]["notes"].append(text)
        print("NOTE", text)


_RUN = None


def start_run(suite: str, contract_address=None) -> _Run:
    global _RUN
    _RUN = _Run(suite, contract_address)
    return _RUN


def finish_run(status: str = "passed") -> dict:
    """Merge this run into evidence.json and return the whole document."""
    global _RUN
    run = _RUN
    assert run is not None, "finish_run without start_run"
    run.data["finished_at"] = _now()
    run.data["duration_s"] = round(time.time() - run.started, 1)
    run.data["status"] = status
    run.data["tx_count"] = sum(
        len(s["txs"]) for s in run.data["scenarios"]
    ) + len(run.data.get("txs", []))
    run.data["scenario_count"] = len(run.data["scenarios"])

    doc = {}
    if EVIDENCE_PATH.is_file():
        try:
            doc = json.loads(EVIDENCE_PATH.read_text())
        except json.JSONDecodeError:
            doc = {}
    doc["network"] = "GenLayer StudioNet"
    doc["chain_id"] = 61999
    doc["canonical_address"] = canonical_address()
    doc["updated_at"] = _now()
    doc.setdefault("runs", {})[run.suite] = run.data
    doc["counts"] = {
        name: {
            "scenarios": r.get("scenario_count", len(r.get("scenarios", []))),
            "txs": r.get("tx_count", 0),
            "status": r.get("status"),
            "duration_s": r.get("duration_s"),
        }
        for name, r in doc["runs"].items()
    }
    doc["counts"]["total_txs"] = sum(
        r.get("tx_count", 0) for r in doc["runs"].values()
    )
    # Index evidence by contract address so canonical-address evidence is
    # never confused with fresh-deploy suite evidence: the explorer history
    # of the canonical contract is runs.smoke (+ site_smoke reads), while
    # integration/e2e each ran on their own throwaway deployment.
    by_contract = {}
    for name, r in doc["runs"].items():
        addr = r.get("contract_address")
        if not addr:
            continue
        entry = by_contract.setdefault(addr, {
            "canonical": addr.lower() == doc["canonical_address"].lower(),
            "suites": [], "tx_count": 0, "scenario_count": 0,
            "tx_hashes": [],
        })
        entry["suites"].append(name)
        entry["tx_count"] += r.get("tx_count", 0)
        entry["scenario_count"] += r.get("scenario_count", 0)
        for sc in r.get("scenarios", []):
            entry["tx_hashes"].extend(tx["hash"] for tx in sc.get("txs", []))
        entry["tx_hashes"].extend(tx["hash"] for tx in r.get("txs", []))
    doc["by_contract"] = by_contract
    EVIDENCE_PATH.write_text(json.dumps(doc, indent=2) + "\n")
    print(
        f"EVIDENCE {run.suite}: {run.data['scenario_count']} scenarios, "
        f"{run.data['tx_count']} txs, {run.data['duration_s']}s -> evidence.json"
    )
    _RUN = None
    return doc


@contextmanager
def scenario(name: str):
    """One numbered scenario: timed, recorded, status honest on failure."""
    assert _RUN is not None, "scenario() outside start_run()"
    _RUN.scenario_start(name)
    print(f"\n=== SCENARIO {name} ===")
    try:
        yield
    except BaseException:
        _RUN.scenario_end("failed")
        raise
    _RUN.scenario_end("passed")


def note(text: str):
    if _RUN is not None:
        _RUN.note(text)
    else:
        print("NOTE", text)


class Live:
    """Client + two wallets + target contract + evidence run."""

    def __init__(self, suite: str, address=None):
        self.suite = suite
        self.owner = load_wallet("owner")
        self.stranger = load_wallet("stranger")
        assert self.owner.address.lower() != self.stranger.address.lower()
        self.client = create_client(studionet, account=self.owner)
        self.address = address
        start_run(suite, address)

    def finish(self, status: str = "passed"):
        return finish_run(status)


def _retry(fn, what: str, attempts: int = 6):
    """Retry transient RPC failures (429 / server busy) with backoff."""
    for i in range(attempts):
        try:
            return fn()
        except Exception as exc:
            text = str(exc).lower()
            transient = any(
                s in text
                for s in ("429", "too many", "rate", "busy", "timeout", "fee policy",
                          "502", "503", "connection", "incompleteread",
                          "chunkedencoding", "max retries", "eof", "reset")
            )
            if not transient or i == attempts - 1:
                raise
            wait = 15 * (i + 1)
            print(f"RETRY {what} after {wait}s ({text[:120]})")
            time.sleep(wait)


def read_raw(live: Live, method: str, args=None):
    time.sleep(0.4)  # pace reads under the StudioNet rate limit
    return _retry(
        lambda: live.client.read_contract(
            live.address, method, args=args or [], account=live.owner
        ),
        f"read {method}",
    )


def read_json(live: Live, method: str, args=None):
    return json.loads(read_raw(live, method, args))


def read_int(live: Live, method: str, args=None) -> int:
    return int(read_raw(live, method, args))


def _leader(receipt: dict) -> dict:
    leader = (receipt.get("consensus_data") or {}).get("leader_receipt")
    if isinstance(leader, list):
        leader = leader[0] if leader else {}
    return leader if isinstance(leader, dict) else {}


def receipt_status(receipt: dict) -> str:
    lifecycle = receipt.get("lifecycle")
    if isinstance(lifecycle, dict) and lifecycle.get("state"):
        state = str(lifecycle["state"]).lower()
        outcome = str(lifecycle.get("outcome") or "").lower()
        if state == "finalized":
            return "FINALIZED"
        if state == "decided":
            if outcome == "accepted":
                return "ACCEPTED"
            return outcome.upper() or "DECIDED"
        return state.upper()
    raw = receipt.get("status_name", receipt.get("status"))
    value = getattr(raw, "value", raw)
    return str(value).upper() if value is not None else "UNKNOWN"


def execution_succeeded(receipt: dict) -> bool:
    if receipt_status(receipt) not in ("ACCEPTED", "FINALIZED"):
        return False
    if _leader(receipt).get("execution_result") == "SUCCESS":
        return True
    return str(receipt.get("tx_execution_result_name") or
               receipt.get("txExecutionResultName") or "") == "FINISHED_WITH_RETURN"


def rollback_reason(receipt: dict) -> str:
    leader = _leader(receipt)
    result = leader.get("result")
    if isinstance(result, dict) and isinstance(result.get("payload"), str):
        return result["payload"]
    genvm = leader.get("genvm_result") or {}
    for key in ("error_description", "stderr"):
        if genvm.get(key):
            return str(genvm[key])
    match = re.search(
        r"\[(EXPECTED|EXTERNAL|TRANSIENT|LLM_ERROR)\][^\"]{0,200}",
        json.dumps(receipt, default=str),
    )
    return match.group(0) if match else str(receipt.get("result_name") or "")


def _fees(estimate: dict) -> dict:
    if not estimate.get("policy", {}).get("enabled"):
        return {}
    return {key: estimate[key] for key in FEE_KEYS if key in estimate}


def _wait(live: Live, tx_hash: str, wait_until: str) -> dict:
    return _retry(
        lambda: live.client.wait_for_transaction_receipt(
            tx_hash,
            wait_until=wait_until,
            interval=POLL_INTERVAL_MS,
            retries=POLL_RETRIES,
            full_transaction=True,
        ),
        f"wait {wait_until} {tx_hash}",
        attempts=3,
    )


def submit_write(live: Live, account, method: str, args, label: str) -> dict:
    """Estimate fees and submit; return a pending record (hash known).

    Split from finish_write so concurrent scenarios can submit from two
    wallets before either is waited on.
    """
    allocation = HEAVY if method == "audit_site" else LIGHT

    def send():
        try:
            estimate = live.client.estimate_transaction_fees_for_write(
                address=live.address,
                function_name=method,
                account=account,
                args=args,
                options=allocation,
            )
        except Exception as exc:
            # Fee estimation simulates the write; a call the contract will
            # refuse (duplicate, invalid URL, non-owner, paused, unknown
            # id) fails estimation with "execution failed". That must not
            # stop the transaction: refusals are proven on-chain, so fall
            # back to the generic fee quote and submit anyway.
            if "execution failed" not in str(exc) and "fee policy" not in str(exc).lower():
                raise
            print(f"ESTIMATE_FALLBACK {label}: simulation refused the call; "
                  f"submitting with generic fees so the refusal lands "
                  f"on-chain")
            estimate = live.client.estimate_transaction_fees(allocation)
        return live.client.write_contract(
            live.address, method, account=account, args=args,
            fees=_fees(estimate),
        ), estimate

    for attempt in range(4):
        try:
            tx_hash, estimate = _retry(send, f"submit {method}")
            break
        except Exception as exc:
            # NonceTooLow means the tx never landed; resending cannot
            # double-execute (the owner wallet may be shared across runs).
            if "NonceTooLow" not in str(exc) or attempt == 3:
                raise
            print(f"NONCE_RACE retry {label}")
            time.sleep(10)
    tx_hash = str(tx_hash)
    print(f"TX_SUBMITTED {label} {method} by {account.address} {tx_hash}")
    return {
        "label": label,
        "method": method,
        "account": account.address,
        "hash": tx_hash,
        "submitted_at": _now(),
        "fee_value_wei": str(estimate.get("feeValue", "")),
    }


def finish_write(live: Live, pending: dict, expect: str = "success",
                 reason_contains=None) -> dict:
    """Wait ACCEPTED -> FINALIZED and assert execution outcome.

    expect='success': execution must succeed.
    expect='refused': committee agrees the call rolled back; execution must
    fail, the reason must match when given, and the tx still finalizes.
    expect='audit': like success, but an UNDETERMINED / transient / LLM-error
    outcome is returned as {'undetermined': True, ...} for the caller to
    retry with a fresh transaction instead of failing the scenario.
    """
    tx_hash = pending["hash"]
    decided = _wait(live, tx_hash, "decided")
    decided_status = receipt_status(decided)
    record = {
        **pending,
        "expected": expect,
        "decided_status": decided_status,
        "final_status": decided_status,
        "execution": "SUCCESS" if execution_succeeded(decided) else "ERROR",
        "reason": rollback_reason(decided) if not execution_succeeded(decided) else "",
    }
    if decided_status not in ("ACCEPTED", "FINALIZED"):
        # UNDETERMINED / canceled: consensus could not agree; nothing was
        # written. Recorded honestly; only audit() may retry this.
        record["undetermined"] = True
        # Undetermined transactions still finalize (outcome undetermined);
        # verify that too when the network settles it promptly.
        try:
            finalized = _wait(live, tx_hash, "finalized")
            record["final_status"] = receipt_status(finalized)
            record["outcome"] = "undetermined"
        except Exception:
            pass
        record["finalized_at"] = _now()
        print(f"TX_{pending['label']} {tx_hash} {decided_status} (undetermined)")
        if _RUN is not None:
            _RUN.record_tx(record)
        assert expect == "audit", (
            f"{pending['label']} ended {decided_status}, expected {expect}"
        )
        return record

    finalized = _wait(live, tx_hash, "finalized")
    final_status = receipt_status(finalized)
    succeeded = execution_succeeded(finalized)
    record.update(
        final_status=final_status,
        execution="SUCCESS" if succeeded else "ERROR",
        reason=rollback_reason(finalized) if not succeeded else "",
        finalized_at=_now(),
    )
    print(
        f"TX_{pending['label']} {tx_hash} {decided_status} -> {final_status} "
        f"execution={record['execution']}"
        + (f" reason={record['reason'][:160]}" if record["reason"] else "")
    )
    if _RUN is not None:
        _RUN.record_tx(record)
    assert final_status == "FINALIZED", f"{pending['label']} not finalized"
    if expect == "success":
        assert succeeded, f"{pending['label']} execution failed: {record['reason']}"
    elif expect == "refused":
        assert not succeeded, f"{pending['label']} should have been refused"
        if reason_contains:
            assert reason_contains.lower() in record["reason"].lower(), (
                f"{pending['label']} refusal reason {record['reason']!r} "
                f"does not contain {reason_contains!r}"
            )
    elif expect == "audit":
        if not succeeded:
            record["undetermined"] = True  # transient/LLM/external: retryable
    else:
        raise ValueError(expect)
    record["receipt"] = finalized
    return record


def write(live: Live, account, method: str, args, label: str,
          expect: str = "success", reason_contains=None) -> dict:
    pending = submit_write(live, account, method, args, label)
    return finish_write(live, pending, expect=expect,
                        reason_contains=reason_contains)


def deploy_fresh(live: Live, label: str = "DEPLOY") -> str:
    """Deploy a fresh Doorward from the current source; wait FINALIZED."""
    code = CONTRACT_PATH.read_text(encoding="utf-8")

    def send():
        estimate = live.client.estimate_transaction_fees(LIGHT)
        return live.client.deploy_contract(
            code=code, account=live.owner, args=[], fees=_fees(estimate)
        ), estimate

    for attempt in range(6):
        try:
            tx_hash, estimate = _retry(send, "deploy")
            break
        except Exception as exc:
            # Shared test wallet: a parallel run may take the nonce first.
            # NonceTooLow means this deploy never landed; resend safely.
            if "NonceTooLow" not in str(exc) or attempt == 5:
                raise
            print("NONCE_RACE retry DEPLOY")
            time.sleep(15)
    tx_hash = str(tx_hash)
    print(f"TX_SUBMITTED {label} deploy by {live.owner.address} {tx_hash}")
    pending = {
        "label": label, "method": "deploy", "account": live.owner.address,
        "hash": tx_hash, "submitted_at": _now(),
        "fee_value_wei": str(estimate.get("feeValue", "")),
    }
    record = finish_write(live, pending, expect="success")
    receipt = record.pop("receipt")
    address = (receipt.get("data") or {}).get("contract_address")
    if not address:
        from gltest.utils import extract_contract_address
        address = extract_contract_address(receipt)
    assert address, f"deploy produced no address: {receipt.get('data')}"
    live.address = address
    if _RUN is not None:
        _RUN.data["contract_address"] = address
    print("CONTRACT_ADDRESS", address)
    return address


def audit(live: Live, account, site_id: int, label: str,
          attempts: int = 4) -> dict:
    """audit_site with undetermined/transient retry; audit read by ID.

    The audit_id is predicted from the count before submission and then
    verified against the stored record (site, auditor) -- never correlated
    via 'latest'.
    """
    for attempt in range(1, attempts + 1):
        before = read_int(live, "get_audit_count")
        record = write(live, account, "audit_site", [site_id],
                       f"{label}_A{attempt}" if attempt > 1 else label,
                       expect="audit")
        record.pop("receipt", None)
        if record.get("undetermined"):
            after = read_int(live, "get_audit_count")
            assert after == before, "undetermined audit must write nothing"
            note(
                f"{label} attempt {attempt} undetermined/transient "
                f"({record['decided_status']}, {record['reason'][:120]}); "
                f"state unchanged, retrying"
            )
            time.sleep(10)
            continue
        # A submit retry after a connection error can land a duplicate
        # audit tx (the first attempt reached the node). Correlate by
        # site + auditor among the new IDs instead of assuming +1.
        after = read_int(live, "get_audit_count")
        assert after > before, "successful audit wrote no record"
        candidates = [
            read_json(live, "get_audit_by_id", [i])
            for i in range(before + 1, after + 1)
        ]
        matching = [
            c for c in candidates
            if c["site_id"] == site_id
            and c["audited_by"].lower() == account.address.lower()
        ]
        assert matching, f"no new audit for site {site_id} by {account.address}"
        if len(candidates) > 1:
            note(f"{label}: {len(candidates)} new audits landed "
                 f"(submit retry duplicate); correlated #{matching[-1]['audit_id']}")
        audit_record = matching[-1]
        audit_id = audit_record["audit_id"]
        assert audit_record["audit_id"] == audit_id
        assert audit_record["site_id"] == site_id
        assert audit_record["audited_by"].lower() == account.address.lower()
        print("AUDIT", json.dumps(audit_record))
        if _RUN is not None:
            _RUN.record_audit(audit_record)
        return audit_record
    raise AssertionError(f"{label}: audit undetermined after {attempts} attempts")


def assert_audit_shape(audit_record: dict, *, site_id: int, url: str,
                       url_revision: int, audited_by=None):
    """Pin the record's shape and internal consistency."""
    assert audit_record["site_id"] == site_id
    assert audit_record["url"] == url
    assert audit_record["url_revision"] == url_revision
    assert len(audit_record["evidence_fingerprint"]) == 64
    assert audit_record["summary_is_advisory"] is True
    assert audit_record["severity"] in SEVERITIES
    assert set(audit_record["categories"]) <= set(CATEGORIES)
    if audited_by:
        assert audit_record["audited_by"].lower() == audited_by.lower()
    # Severity is derived from the category count in contract code.
    expected = {0: "NONE", 1: "MINOR", 2: "SERIOUS"}.get(
        len(audit_record["categories"]), "CRITICAL"
    )
    assert audit_record["severity"] == expected
    assert audit_record["barriers_found"] is (len(audit_record["categories"]) > 0)
