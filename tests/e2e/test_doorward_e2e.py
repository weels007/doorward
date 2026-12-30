"""E2E suite: numbered live guard/refusal scenarios on StudioNet.

One fresh deployment, two real wallets. Every refusal is proven on-chain
(the committee agrees the call rolled back, the transaction finalizes,
and state is verified unchanged afterwards) - not merely simulated.

  test_01 deploy, register three sites across two owners
  test_02 duplicate registration refused
  test_03 invalid URL (private IP) refused
  test_04 invalid URL (credentials) refused
  test_05 invalid URL (fragment) refused
  test_06 non-owner URL update refused
  test_07 non-owner pause refused
  test_08 owner pause, then audit refused while paused
  test_09 resume, then audit succeeds (no clear barriers)
  test_10 unknown IDs: views error, writes refused
  test_11 empty name refused
  test_12 over-long name refused
  test_13 identical URL update refused
  test_14 registry pagination, counts, and views agree

Run: gltest tests/e2e/ -v -s --network studionet
  or: pytest tests/e2e/ -v -s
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
    audit,
    deploy_fresh,
    read_int,
    read_json,
    scenario,
    write,
)


@pytest.fixture(scope="module")
def live():
    ctx = Live("e2e")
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


def test_01_deploy_register_three_sites_two_owners(live):
    deploy_fresh(live)
    write(live, live.owner, "register_site",
          ["CityLights accessible demo (W3C WAI)", CLEAN_URL], "REGISTER_1")
    write(live, live.owner, "register_site",
          ["CityLights inaccessible demo (W3C WAI)", BARRIER_URL], "REGISTER_2")
    # Same URL under a different owner is a distinct site.
    write(live, live.stranger, "register_site",
          ["CityLights accessible demo (stranger)", CLEAN_URL], "REGISTER_3")
    assert read_int(live, "get_site_count") == 3
    assert read_json(live, "list_site_ids", []) == [1, 2, 3]
    owners = [read_json(live, "get_site", [i])["owner"].lower() for i in (1, 2, 3)]
    assert owners[0] == owners[1] == live.owner.address.lower()
    assert owners[2] == live.stranger.address.lower()


def test_02_duplicate_registration_refused(live):
    write(live, live.owner, "register_site",
          ["Duplicate", CLEAN_URL], "REGISTER_DUPLICATE",
          expect="refused", reason_contains="duplicate")
    assert read_int(live, "get_site_count") == 3


def test_03_invalid_url_private_ip_refused(live):
    write(live, live.owner, "register_site",
          ["Metadata", "https://169.254.169.254/latest/meta-data"],
          "REGISTER_PRIVATE_IP", expect="refused", reason_contains="url")
    assert read_int(live, "get_site_count") == 3


def test_04_invalid_url_credentials_refused(live):
    write(live, live.owner, "register_site",
          ["Creds", "https://user:pass@example.com/"],
          "REGISTER_CREDENTIALS", expect="refused", reason_contains="credentials")
    assert read_int(live, "get_site_count") == 3


def test_05_invalid_url_fragment_refused(live):
    write(live, live.owner, "register_site",
          ["Fragment", "https://example.com/page#section"],
          "REGISTER_FRAGMENT", expect="refused", reason_contains="fragment")
    assert read_int(live, "get_site_count") == 3


def test_06_non_owner_url_update_refused(live):
    write(live, live.stranger, "update_url", [1, EXAMPLE_URL],
          "UPDATE_URL_STRANGER", expect="refused",
          reason_contains="only the site owner")
    site = read_json(live, "get_site", [1])
    assert site["url"] == CLEAN_URL and site["url_revision"] == 1


def test_07_non_owner_pause_refused(live):
    write(live, live.stranger, "set_active", [1, False],
          "PAUSE_STRANGER", expect="refused",
          reason_contains="only the site owner")
    assert read_json(live, "get_site", [1])["active"] is True


def test_08_owner_pause_then_audit_refused(live):
    write(live, live.owner, "set_active", [2, False], "PAUSE_OWNER")
    assert read_json(live, "get_site", [2])["active"] is False
    before = read_int(live, "get_audit_count")
    write(live, live.owner, "audit_site", [2], "AUDIT_PAUSED",
          expect="refused", reason_contains="paused")
    assert read_int(live, "get_audit_count") == before


def test_09_resume_then_audit_none(live):
    write(live, live.owner, "set_active", [2, True], "RESUME_OWNER")
    assert read_json(live, "get_site", [2])["active"] is True
    record = audit(live, live.owner, 1, "AUDIT_AFTER_RESUME")
    assert record["barriers_found"] is False, record
    assert record["severity"] == "NONE"


def test_10_unknown_ids_views_error_writes_refused(live):
    assert read_json(live, "get_site", [99])["error"] == "site not found"
    assert read_json(live, "get_audit_by_id", [99])["error"] == "audit not found"
    assert read_json(live, "get_latest_audit", [99])["error"] == "site not found"
    write(live, live.owner, "audit_site", [99], "AUDIT_UNKNOWN",
          expect="refused", reason_contains="site not found")
    write(live, live.owner, "set_active", [99, True], "PAUSE_UNKNOWN",
          expect="refused", reason_contains="site not found")
    write(live, live.owner, "update_url", [99, EXAMPLE_URL],
          "UPDATE_UNKNOWN", expect="refused", reason_contains="site not found")


def test_11_empty_name_refused(live):
    write(live, live.owner, "register_site", ["", EXAMPLE_URL],
          "REGISTER_EMPTY_NAME", expect="refused", reason_contains="name")
    assert read_int(live, "get_site_count") == 3


def test_12_overlong_name_refused(live):
    write(live, live.owner, "register_site", ["x" * 121, EXAMPLE_URL],
          "REGISTER_LONG_NAME", expect="refused", reason_contains="name")
    assert read_int(live, "get_site_count") == 3


def test_13_identical_url_update_refused(live):
    write(live, live.owner, "update_url", [1, CLEAN_URL],
          "UPDATE_IDENTICAL", expect="refused", reason_contains="identical")
    assert read_json(live, "get_site", [1])["url_revision"] == 1


def test_14_registry_pagination_counts_views_agree(live):
    assert read_int(live, "get_site_count") == 3
    sites = read_json(live, "get_all_sites", [])
    assert [s["id"] for s in sites] == [1, 2, 3]
    assert [s["id"] for s in read_json(live, "get_sites_range", [1, 1])] == [2]
    assert read_json(live, "get_sites_range", [3, 50]) == []
    total = read_int(live, "get_audit_count")
    audits = read_json(live, "get_all_audits", [])
    assert len(audits) == total >= 1
    per_site_total = sum(
        len(read_json(live, "get_audits_for_site", [i])) for i in (1, 2, 3)
    )
    assert per_site_total == total
    for site in sites:
        assert site["audits"] == len(
            read_json(live, "get_audits_for_site", [site["id"]])
        )
