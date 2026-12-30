import json

import pytest

from conftest import (
    PAGE_BARRIERS,
    PAGE_CLEAN,
    PAGE_MINOR,
    PAGE_SERIOUS,
    URL,
    URL_2,
    VERDICT_CRITICAL,
    VERDICT_MINOR,
    VERDICT_NONE,
    VERDICT_SERIOUS,
    llm_text,
    mock_audit,
    mock_page,
    mock_verdict,
    register,
)


def test_audit_clean_page(contract, direct_vm):
    site_id = register(contract)
    mock_audit(direct_vm)
    result = json.loads(contract.audit_site(site_id))
    assert result["audit_id"] == 1
    assert result["site_id"] == 1
    assert result["barriers_found"] is False
    assert result["severity"] == "NONE"
    assert result["categories"] == []
    assert result["url"] == URL
    assert result["url_revision"] == 1
    assert len(result["evidence_fingerprint"]) == 64
    assert result["summary_is_advisory"] is True
    # Deterministic signal counts from the skeleton.
    assert result["images_total"] == 2
    assert result["images_missing_alt"] == 0
    assert result["links_total"] == 2
    assert result["links_empty_text"] == 0
    assert result["headings_total"] == 2
    assert result["controls_total"] == 2
    assert result["controls_unlabelled"] == 0
    assert result["html_tag_present"] is True
    assert result["has_lang"] is True
    assert result["has_title"] is True
    # Correlated read by returned audit_id returns the same record.
    assert json.loads(contract.get_audit_by_id(result["audit_id"])) == result
    site = json.loads(contract.get_site(site_id))
    assert site["audits"] == 1
    assert site["last_severity"] == "NONE"
    assert int(contract.get_audit_count()) == 1


@pytest.mark.parametrize(
    "page,verdict,severity,count",
    [
        (PAGE_MINOR, VERDICT_MINOR, "MINOR", 1),
        (PAGE_SERIOUS, VERDICT_SERIOUS, "SERIOUS", 2),
        (PAGE_BARRIERS, VERDICT_CRITICAL, "CRITICAL", 4),
    ],
)
def test_severity_derived_from_category_count(contract, direct_vm, page, verdict, severity, count):
    site_id = register(contract)
    mock_audit(direct_vm, page=page, verdict=verdict)
    result = json.loads(contract.audit_site(site_id))
    assert result["barriers_found"] is True
    assert result["severity"] == severity
    assert len(result["categories"]) == count
    assert result["categories"] == sorted(result["categories"])
    site = json.loads(contract.get_site(site_id))
    assert site["last_barriers_found"] is True
    assert site["last_severity"] == severity
    assert site["last_categories"] == result["categories"]


def test_audit_barriers_counts(contract, direct_vm, direct_bob):
    site_id = register(contract)
    mock_audit(direct_vm, page=PAGE_BARRIERS, verdict=VERDICT_CRITICAL)
    # Anyone may trigger an audit; the caller is recorded.
    with direct_vm.prank(direct_bob):
        result = json.loads(contract.audit_site(site_id))
    assert result["images_total"] == 2
    assert result["images_missing_alt"] == 1
    assert result["links_total"] == 2
    assert result["links_empty_text"] == 1
    assert result["headings_total"] == 2
    assert result["controls_total"] == 1
    assert result["controls_unlabelled"] == 1
    assert result["has_lang"] is False
    assert result["has_title"] is True
    assert json.loads(contract.get_latest_audit(site_id))["audit_id"] == 1


def test_fingerprint_deterministic_and_page_sensitive(contract, direct_vm):
    site_id = register(contract)
    mock_audit(direct_vm)
    first = json.loads(contract.audit_site(site_id))
    direct_vm.clear_mocks()
    mock_audit(direct_vm)
    second = json.loads(contract.audit_site(site_id))
    assert first["evidence_fingerprint"] == second["evidence_fingerprint"]
    direct_vm.clear_mocks()
    mock_audit(direct_vm, page=PAGE_MINOR, verdict=VERDICT_MINOR)
    third = json.loads(contract.audit_site(site_id))
    assert third["evidence_fingerprint"] != first["evidence_fingerprint"]


def test_audits_indexed_per_site_no_cross_selection(contract, direct_vm):
    first = register(contract)
    second = register(contract, name="Checkout", url=URL_2)
    mock_audit(direct_vm)
    r1 = json.loads(contract.audit_site(first))
    direct_vm.clear_mocks()
    mock_audit(direct_vm, page=PAGE_BARRIERS, verdict=VERDICT_CRITICAL,
               url_pattern=r".*example\.com/checkout.*")
    r2 = json.loads(contract.audit_site(second))
    direct_vm.clear_mocks()
    mock_audit(direct_vm)
    r3 = json.loads(contract.audit_site(first))

    assert (r1["audit_id"], r2["audit_id"], r3["audit_id"]) == (1, 2, 3)
    first_audits = json.loads(contract.get_audits_for_site(first))
    second_audits = json.loads(contract.get_audits_for_site(second))
    assert [a["audit_id"] for a in first_audits] == [1, 3]
    assert [a["audit_id"] for a in second_audits] == [2]
    assert all(a["site_id"] == 1 and a["url"] == URL for a in first_audits)
    assert second_audits[0]["url"] == URL_2
    assert json.loads(contract.get_audit_by_id(1)) == r1
    assert json.loads(contract.get_audit_by_id(2)) == r2
    assert [a["audit_id"] for a in json.loads(contract.get_all_audits())] == [1, 2, 3]
    ranged = json.loads(contract.get_audits_for_site_range(first, 1, 1))
    assert [a["audit_id"] for a in ranged] == [3]
    assert [a["audit_id"] for a in json.loads(contract.get_audits_range(1, 2))] == [2, 3]


def test_audit_after_url_update_uses_new_revision(contract, direct_vm):
    site_id = register(contract)
    mock_audit(direct_vm)
    first = json.loads(contract.audit_site(site_id))
    contract.update_url(site_id, URL_2)
    site = json.loads(contract.get_site(site_id))
    assert site["last_severity"] == "NONE" and site["audits"] == 1
    direct_vm.clear_mocks()
    mock_audit(direct_vm, page=PAGE_BARRIERS, verdict=VERDICT_CRITICAL,
               url_pattern=r".*example\.com/checkout.*")
    second = json.loads(contract.audit_site(site_id))
    assert first["url_revision"] == 1 and first["url"] == URL
    assert second["url_revision"] == 2 and second["url"] == URL_2
    # History preserved: the first audit still cites revision 1.
    assert json.loads(contract.get_audit_by_id(1))["url_revision"] == 1
    assert len(json.loads(contract.get_audits_for_site(site_id))) == 2


@pytest.mark.parametrize(
    "bad_verdict",
    [
        {"categories": ["vibes"], "summary": "x"},
        {"categories": ["IMAGE_ALT_TEXT"], "summary": "x"},
        {"categories": ["image_alt_text", "image_alt_text"], "summary": "x"},
        {"categories": "image_alt_text", "summary": "x"},
        {"categories": [42], "summary": "x"},
        {"summary": "x"},
        {"categories": []},
        {"categories": [], "summary": "x", "confidence": 0.9},
        {"categories": [], "summary": ""},
        {"categories": [], "summary": "   "},
        {"categories": [], "summary": "x" * 601},
        {"categories": [], "summary": 42},
        {"categories": ["image_alt_text"] * 6, "summary": "x"},
    ],
)
def test_malformed_llm_rejected(contract, direct_vm, bad_verdict):
    site_id = register(contract)
    mock_page(direct_vm, page=PAGE_BARRIERS)
    mock_verdict(direct_vm, bad_verdict)
    with direct_vm.expect_revert("[LLM_ERROR]"):
        contract.audit_site(site_id)
    assert int(contract.get_audit_count()) == 0
    assert json.loads(contract.get_site(site_id))["audits"] == 0


@pytest.mark.parametrize(
    "page,category",
    [
        # No images on the page, but an image barrier is claimed.
        (PAGE_CLEAN.replace('<img src="/img/penguins.jpg" alt="Free Penguins playing on stage">', "")
                   .replace('<img src="/img/divider.gif" alt="">', ""), "image_alt_text"),
        # No links, but a link barrier is claimed.
        (PAGE_CLEAN.replace('<a href="/news">City news</a> <a href="/tickets">Buy tickets</a>', ""),
         "link_purpose"),
        # No controls, but a form barrier is claimed.
        (PAGE_CLEAN.replace('<label for="q">Search the city portal</label>', "")
                   .replace('<input id="q" name="q" type="text">', "")
                   .replace('<button type="submit">Search</button>', ""), "form_labels"),
        # No headings at all is a heading barrier, but a form barrier
        # claimed on a page with no controls is contradictory.
        ("<body><h1>Fragment</h1><p>Only a body fragment was returned by the "
         "renderer, with enough text to pass the size floor. " * 4 + "</p></body>", "form_labels"),
    ],
)
def test_contradictory_llm_rejected(contract, direct_vm, page, category):
    site_id = register(contract)
    mock_audit(direct_vm, page=page,
               verdict={"categories": [category], "summary": "Barrier claimed."})
    with direct_vm.expect_revert("[LLM_ERROR]"):
        contract.audit_site(site_id)
    assert int(contract.get_audit_count()) == 0


def test_non_object_llm_answer_rejected(contract, direct_vm):
    site_id = register(contract)
    mock_page(direct_vm)
    direct_vm.mock_llm(r".*Doorward.*", llm_text("I cannot decide."))
    with direct_vm.expect_revert("[LLM_ERROR]"):
        contract.audit_site(site_id)
    assert int(contract.get_audit_count()) == 0


def test_fetch_failures_leave_state_unchanged_then_retry_succeeds(contract, direct_vm):
    site_id = register(contract)
    for page in ("", "<html><body>tiny</body></html>",
                 "<html><head></head><body><div class='a'></div></body></html>" * 10):
        direct_vm.clear_mocks()
        mock_audit(direct_vm, page=page)
        with direct_vm.expect_revert("[TRANSIENT]"):
            contract.audit_site(site_id)
    assert int(contract.get_audit_count()) == 0
    site = json.loads(contract.get_site(site_id))
    assert site["audits"] == 0 and site["last_severity"] == "NONE"
    direct_vm.clear_mocks()
    mock_audit(direct_vm)
    result = json.loads(contract.audit_site(site_id))
    assert result["audit_id"] == 1
    assert int(contract.get_audit_count()) == 1


def test_oversized_page_cannot_yield_verdict(contract, direct_vm):
    site_id = register(contract)
    huge = PAGE_CLEAN + "<p>" + ("filler text " * 40000) + "</p>"
    assert len(huge) > 400000
    mock_audit(direct_vm, page=huge)
    with direct_vm.expect_revert("[EXTERNAL]"):
        contract.audit_site(site_id)
    assert int(contract.get_audit_count()) == 0


def test_element_caps_cannot_yield_verdict(contract, direct_vm):
    site_id = register(contract)
    many_images = PAGE_CLEAN.replace(
        "</main>", "".join(f'<img src="/i{i}.jpg" alt="Image {i}">' for i in range(130)) + "</main>"
    )
    mock_audit(direct_vm, page=many_images)
    with direct_vm.expect_revert("[EXTERNAL]"):
        contract.audit_site(site_id)
    direct_vm.clear_mocks()
    many_links = PAGE_CLEAN.replace(
        "</main>", "".join(f'<a href="/p{i}">Page {i}</a>' for i in range(160)) + "</main>"
    )
    mock_audit(direct_vm, page=many_links)
    with direct_vm.expect_revert("[EXTERNAL]"):
        contract.audit_site(site_id)
    assert int(contract.get_audit_count()) == 0
