"""Validator replay: the validator independently fetches the stored URL,
extracts the same skeleton, and judges it; consensus binds the exact
category set, the signal counts, and the skeleton fingerprint. Severity
is derived from the category count. Summary is advisory."""

from conftest import (
    PAGE_BARRIERS,
    PAGE_CLEAN,
    VERDICT_CRITICAL,
    VERDICT_NONE,
    mock_audit,
    mock_page,
    mock_verdict,
    register,
)


def _leader_audit(contract, direct_vm, page=PAGE_CLEAN, verdict=VERDICT_NONE):
    site_id = register(contract)
    mock_audit(direct_vm, page=page, verdict=verdict)
    contract.audit_site(site_id)
    direct_vm.clear_mocks()
    return site_id


def test_validator_agrees_on_same_evidence(contract, direct_vm):
    _leader_audit(contract, direct_vm)
    mock_audit(direct_vm)
    assert direct_vm.run_validator() is True


def test_validator_agrees_despite_summary_wording(contract, direct_vm):
    _leader_audit(contract, direct_vm)
    other = dict(VERDICT_NONE, summary="Nothing blocking found at all.")
    mock_audit(direct_vm, verdict=other)
    assert direct_vm.run_validator() is True


def test_validator_agrees_despite_category_order(contract, direct_vm):
    _leader_audit(contract, direct_vm, page=PAGE_BARRIERS, verdict=VERDICT_CRITICAL)
    reordered = dict(VERDICT_CRITICAL, categories=list(reversed(VERDICT_CRITICAL["categories"])))
    mock_audit(direct_vm, page=PAGE_BARRIERS, verdict=reordered)
    assert direct_vm.run_validator() is True


def test_validator_rejects_different_category_set(contract, direct_vm):
    _leader_audit(contract, direct_vm, page=PAGE_BARRIERS, verdict=VERDICT_CRITICAL)
    mock_audit(direct_vm, page=PAGE_BARRIERS,
               verdict=dict(VERDICT_CRITICAL, categories=["image_alt_text"]))
    assert direct_vm.run_validator() is False


def test_validator_rejects_barrier_vs_clear_disagreement(contract, direct_vm):
    _leader_audit(contract, direct_vm)
    mock_audit(direct_vm, verdict={"categories": ["link_purpose"], "summary": "Bad links."})
    assert direct_vm.run_validator() is False


def test_validator_rejects_different_evidence_fingerprint(contract, direct_vm):
    _leader_audit(contract, direct_vm)
    # Same verdict, but the validator fetched a changed page.
    changed = PAGE_CLEAN.replace("Welcome to CityLights", "Welcome to CityLights, updated")
    mock_audit(direct_vm, page=changed)
    assert direct_vm.run_validator() is False


def test_validator_rejects_different_counts(contract, direct_vm):
    _leader_audit(contract, direct_vm)
    # Same verdict and heading text, but one more image: counts differ.
    changed = PAGE_CLEAN.replace(
        "</main>", '<img src="/extra.jpg" alt="Extra photo"></main>'
    )
    mock_audit(direct_vm, page=changed)
    assert direct_vm.run_validator() is False


def test_validator_rejects_malformed_leader_result(contract, direct_vm):
    _leader_audit(contract, direct_vm)
    mock_audit(direct_vm)
    base = {
        "categories": [],
        "summary": "trust me",
        "evidence_fingerprint": "0" * 64,
        "images_total": 2,
        "images_missing_alt": 0,
        "links_total": 2,
        "links_empty_text": 0,
        "headings_total": 2,
        "controls_total": 2,
        "controls_unlabelled": 0,
        "html_tag_present": True,
        "has_lang": True,
        "has_title": True,
    }
    # Fingerprint does not match the validator's own extraction.
    assert direct_vm.run_validator(leader_result=base) is False
    bogus = dict(base, evidence_fingerprint="not-a-hash")
    assert direct_vm.run_validator(leader_result=bogus) is False
    missing = {"categories": [], "summary": "x"}
    assert direct_vm.run_validator(leader_result=missing) is False
    off_enum = dict(base, categories=["vibes"])
    assert direct_vm.run_validator(leader_result=off_enum) is False


def _user_error(message):
    return Exception(message)


def test_leader_transient_validator_transient_agrees(contract, direct_vm):
    _leader_audit(contract, direct_vm)
    mock_audit(direct_vm, page="")
    err = _user_error("[TRANSIENT] page fetch failed; retry the audit")
    assert direct_vm.run_validator(leader_error=err) is True


def test_leader_transient_validator_success_disagrees(contract, direct_vm):
    _leader_audit(contract, direct_vm)
    mock_audit(direct_vm)
    err = _user_error("[TRANSIENT] page fetch failed; retry the audit")
    assert direct_vm.run_validator(leader_error=err) is False


def test_leader_external_validator_same_agrees(contract, direct_vm):
    _leader_audit(contract, direct_vm)
    huge = PAGE_CLEAN + "<p>" + ("filler text " * 40000) + "</p>"
    mock_audit(direct_vm, page=huge)
    err = _user_error(
        "[EXTERNAL] fetched page exceeds the evidence cap and is truncated; no verdict"
    )
    assert direct_vm.run_validator(leader_error=err) is True


def test_leader_external_validator_success_disagrees(contract, direct_vm):
    _leader_audit(contract, direct_vm)
    mock_audit(direct_vm)
    err = _user_error(
        "[EXTERNAL] fetched page exceeds the evidence cap and is truncated; no verdict"
    )
    assert direct_vm.run_validator(leader_error=err) is False


def test_leader_llm_error_always_disagrees(contract, direct_vm):
    _leader_audit(contract, direct_vm)
    mock_page(direct_vm)
    mock_verdict(direct_vm, {"bogus": True})
    err = _user_error("[LLM_ERROR] verdict has missing or extra fields")
    assert direct_vm.run_validator(leader_error=err) is False
