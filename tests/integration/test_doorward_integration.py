"""Integration suite: numbered live judgment scenarios on StudioNet.

One fresh deployment for the whole module, two real wallets (owner +
stranger), live web fetch + live LLM consensus on every audit. Scenarios
run in order against shared state, like Bolt's mature live suites:

  test_01 deploy, empty registry
  test_02 register accessible W3C demo page -> audit -> no clear barriers
  test_03 register inaccessible W3C demo page -> audit -> clear barriers,
          severity SERIOUS or CRITICAL, image/link/form categories flagged
  test_04 owner (stranger) moves the barrier site to the accessible URL -> re-audit
          -> no clear barriers at revision 2, revision 1 archived,
          barrier audit history intact
  test_05 stranger audits the accessible site (anyone may audit),
          audit attributed to stranger
  test_06 guard/pagination reads agree (latest, per-site index, ranges)
  test_07 concurrent audits from two wallets on two sites, no
          cross-selection of audit records

Every audit is read back by its own audit_id; every write asserts
ACCEPTED -> FINALIZED. UNDETERMINED audits are retried with a fresh
transaction and recorded in evidence.json.

Run: gltest tests/integration/ -v -s --network studionet
  or: pytest tests/integration/ -v -s
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import live_support as ls  # noqa: E402
from live_support import (  # noqa: E402
    BARRIER_URL,
    CLEAN_URL,
    EXAMPLE_URL,
    Live,
    assert_audit_shape,
    audit,
    deploy_fresh,
    finish_write,
    read_int,
    read_json,
    scenario,
    submit_write,
    write,
)

STATE = {}


@pytest.fixture(scope="module")
def live():
    ctx = Live("integration")
    yield ctx
    run = ls._RUN
    ok = run is not None and all(
        s["status"] == "passed" for s in run.data["scenarios"]
    )
    ctx.finish("passed" if ok else "failed")


@pytest.fixture(autouse=True)
def _scenario(request):
    with scenario(request.node.name):
        yield


def test_01_deploy_empty_registry(live):
    deploy_fresh(live)
    assert read_int(live, "get_site_count") == 0
    assert read_int(live, "get_audit_count") == 0
    assert read_json(live, "list_site_ids", []) == []
    assert read_json(live, "get_all_sites", []) == []
    assert read_json(live, "get_all_audits", []) == []
    assert read_json(live, "get_latest_audit", [1])["error"] == "site not found"


def test_02_register_accessible_page_audit_none(live):
    write(live, live.owner, "register_site",
          ["CityLights accessible demo (W3C WAI)", CLEAN_URL], "REGISTER_CLEAN")
    site = read_json(live, "get_site", [1])
    assert site["id"] == 1
    assert site["owner"].lower() == live.owner.address.lower()
    assert site["url"] == CLEAN_URL
    assert site["url_revision"] == 1
    record = audit(live, live.owner, 1, "AUDIT_CLEAN")
    assert_audit_shape(record, site_id=1, url=CLEAN_URL, url_revision=1,
                       audited_by=live.owner.address)
    assert record["barriers_found"] is False, record
    assert record["severity"] == "NONE"
    assert record["categories"] == []
    assert record["images_missing_alt"] == 0
    assert record["controls_unlabelled"] == 0
    assert record["html_tag_present"] is False  # rendered-HTML fetch carries body markup
    STATE["clean_audit_id"] = record["audit_id"]


def test_03_register_inaccessible_page_audit_barriers(live):
    # Stranger-owned, so test_04 can move it onto the accessible URL
    # without colliding with the owner's site 1 (duplicate is owner+URL).
    write(live, live.stranger, "register_site",
          ["CityLights inaccessible demo (W3C WAI)", BARRIER_URL],
          "REGISTER_BARRIER")
    record = audit(live, live.owner, 2, "AUDIT_BARRIER")
    assert_audit_shape(record, site_id=2, url=BARRIER_URL, url_revision=1,
                       audited_by=live.owner.address)
    assert record["barriers_found"] is True, record
    assert record["severity"] in ("SERIOUS", "CRITICAL"), record
    # The two objectively-clearest categories on this page.
    assert "image_alt_text" in record["categories"], record
    assert "link_purpose" in record["categories"], record
    assert "form_labels" in record["categories"], record
    assert record["images_missing_alt"] >= 10
    assert record["images_missing_alt"] >= 10
    STATE["barrier_audit_id"] = record["audit_id"]
    STATE["barrier_categories"] = record["categories"]


def test_04_url_update_reaudit_none_rev2_archived(live):
    write(live, live.stranger, "update_url", [2, CLEAN_URL], "UPDATE_URL_BARRIER")
    site = read_json(live, "get_site", [2])
    assert site["url"] == CLEAN_URL
    assert site["url_revision"] == 2
    revisions = read_json(live, "get_url_revisions", [2])
    assert [(r["revision"], r["url"], r["current"]) for r in revisions] == [
        (1, BARRIER_URL, False),
        (2, CLEAN_URL, True),
    ]
    record = audit(live, live.owner, 2, "AUDIT_AFTER_UPDATE")
    assert_audit_shape(record, site_id=2, url=CLEAN_URL, url_revision=2)
    assert record["barriers_found"] is False, record
    # Barrier history intact under its own audit ID and revision.
    prior = read_json(live, "get_audit_by_id", [STATE["barrier_audit_id"]])
    assert prior["url"] == BARRIER_URL
    assert prior["url_revision"] == 1
    assert prior["barriers_found"] is True


def test_05_stranger_audit_allowed_attributed(live):
    record = audit(live, live.stranger, 1, "AUDIT_STRANGER")
    assert_audit_shape(record, site_id=1, url=CLEAN_URL, url_revision=1,
                       audited_by=live.stranger.address)
    assert record["barriers_found"] is False, record


def test_06_guard_pagination_reads_agree(live):
    assert read_int(live, "get_site_count") == 2
    total = read_int(live, "get_audit_count")
    all_audits = read_json(live, "get_all_audits", [])
    assert len(all_audits) == total
    assert [a["audit_id"] for a in all_audits] == list(range(1, total + 1))
    ranged = read_json(live, "get_audits_range", [1, 2])
    assert [a["audit_id"] for a in ranged] == [2, 3]
    for site_id in (1, 2):
        per_site = read_json(live, "get_audits_for_site", [site_id])
        assert per_site
        assert all(a["site_id"] == site_id for a in per_site)
        latest = read_json(live, "get_latest_audit", [site_id])
        assert latest["audit_id"] == per_site[-1]["audit_id"]
        first_page = read_json(live, "get_audits_for_site_range", [site_id, 0, 1])
        assert first_page[0]["audit_id"] == per_site[0]["audit_id"]
    sites = read_json(live, "get_sites_range", [0, 50])
    assert [s["id"] for s in sites] == [1, 2]


def test_07_concurrent_audits_two_wallets_no_cross_selection(live):
    # A third site so the two concurrent audits judge different pages.
    write(live, live.stranger, "register_site",
          ["Example Domain", EXAMPLE_URL], "REGISTER_EXAMPLE")
    before = read_int(live, "get_audit_count")
    pending_owner = submit_write(live, live.owner, "audit_site", [1],
                                 "AUDIT_CONCURRENT_OWNER")
    pending_stranger = submit_write(live, live.stranger, "audit_site", [3],
                                    "AUDIT_CONCURRENT_STRANGER")
    rec_owner = finish_write(live, pending_owner, expect="audit")
    rec_stranger = finish_write(live, pending_stranger, expect="audit")
    assert not rec_owner.get("undetermined"), rec_owner
    assert not rec_stranger.get("undetermined"), rec_stranger
    after = read_int(live, "get_audit_count")
    assert after == before + 2
    new_records = [read_json(live, "get_audit_by_id", [i])
                   for i in (before + 1, before + 2)]
    by_site = {r["site_id"]: r for r in new_records}
    assert set(by_site) == {1, 3}, new_records
    assert by_site[1]["audited_by"].lower() == live.owner.address.lower()
    assert by_site[3]["audited_by"].lower() == live.stranger.address.lower()
    assert by_site[1]["url"] == CLEAN_URL
    assert by_site[3]["url"] == EXAMPLE_URL
    for record in new_records:
        assert_audit_shape(record, site_id=record["site_id"],
                           url=record["url"], url_revision=1)
