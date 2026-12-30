import json

import pytest

from conftest import URL, URL_2, register


def test_register_commits_site(contract, direct_alice):
    site_id = register(contract)
    assert int(site_id) == 1
    site = json.loads(contract.get_site(site_id))
    assert site["id"] == 1
    assert site["name"] == "CityLights home"
    assert site["url"] == URL
    assert site["url_revision"] == 1
    assert site["active"] is True
    assert site["audits"] == 0
    assert site["last_severity"] == "NONE"
    assert site["last_categories"] == []
    assert site["owner"].lower() == "0x" + direct_alice.hex()
    assert int(contract.get_site_count()) == 1
    assert json.loads(contract.list_site_ids()) == [1]


def test_register_name_normalized(contract):
    site_id = register(contract, name="  City   Lights \n home ")
    assert json.loads(contract.get_site(site_id))["name"] == "City Lights home"


@pytest.mark.parametrize(
    "name,url",
    [
        ("", URL),
        ("   ", URL),
        ("x" * 121, URL),
        ("Name", ""),
        ("Name", "example.com"),
        ("Name", "ftp://example.com/"),
        ("Name", "https://example.com/" + "a" * 500),
    ],
)
def test_register_validation_boundaries(contract, direct_vm, name, url):
    with direct_vm.expect_revert("[EXPECTED]"):
        contract.register_site(name, url)
    assert int(contract.get_site_count()) == 0


def test_register_name_at_cap_allowed(contract):
    site_id = register(contract, name="x" * 120)
    assert int(site_id) == 1


@pytest.mark.parametrize(
    "bad_url",
    [
        "https://user:pass@example.com/",
        "https://user@example.com/",
        "https://example.com/page#fragment",
        "https://exam ple.com/",
        "https://example.com\\@evil.com/",
        "https://localhost/admin",
        "https://app.localhost/admin",
        "https://127.0.0.1/admin",
        "https://10.0.0.5/admin",
        "https://172.16.0.9/admin",
        "https://192.168.1.1/admin",
        "https://169.254.169.254/latest/meta-data",
        "https://100.64.0.1/admin",
        "https://0.0.0.0/admin",
        "https://2130706433/admin",
        "https://0177.0.0.1/admin",
        "https://example.123/admin",
        "https://nodot/admin",
        "https://-bad.example.com/",
        "https://bad-.example.com/",
        "https://exa_mple.com/",
        "https://example.com:99999/",
        "https://example.com:0/",
        "https://[::1]/admin",
        "javascript://example.com/%0aalert(1)",
    ],
)
def test_url_tricks_rejected(contract, direct_vm, bad_url):
    with direct_vm.expect_revert("[EXPECTED]"):
        contract.register_site("Name", bad_url)
    assert int(contract.get_site_count()) == 0


def test_public_ip_and_port_urls_allowed(contract):
    assert int(register(contract, name="IP", url="https://8.8.8.8/status")) == 1
    assert int(register(contract, name="Port", url="https://example.com:8443/app")) == 2


def test_duplicate_registration_reverts(contract, direct_vm, direct_bob):
    register(contract)
    with direct_vm.expect_revert("duplicate site"):
        register(contract, name="Same URL, other name")
    # A different owner may register the same URL: the record is per-owner.
    with direct_vm.prank(direct_bob):
        assert int(register(contract)) == 2
    assert int(contract.get_site_count()) == 2


def test_update_url_archives_prior_and_preserves_history(contract, direct_vm):
    site_id = register(contract)
    revision = contract.update_url(site_id, URL_2)
    assert int(revision) == 2
    site = json.loads(contract.get_site(site_id))
    assert site["url"] == URL_2
    assert site["url_revision"] == 2
    revisions = json.loads(contract.get_url_revisions(site_id))
    assert [(r["revision"], r["url"], r["current"]) for r in revisions] == [
        (1, URL, False),
        (2, URL_2, True),
    ]
    # The old URL is free again for this owner.
    assert int(register(contract, name="Old page", url=URL)) == 2
    # Identical update reverts.
    with direct_vm.expect_revert("identical"):
        contract.update_url(site_id, URL_2)


def test_update_url_colliding_with_sibling_reverts(contract, direct_vm):
    first = register(contract)
    register(contract, name="Checkout", url=URL_2)
    with direct_vm.expect_revert("duplicate site"):
        contract.update_url(first, URL_2)
    assert json.loads(contract.get_site(first))["url"] == URL


def test_unauthorized_mutation_reverts(contract, direct_vm, direct_bob):
    site_id = register(contract)
    with direct_vm.prank(direct_bob):
        with direct_vm.expect_revert("only the site owner"):
            contract.update_url(site_id, URL_2)
        with direct_vm.expect_revert("only the site owner"):
            contract.set_active(site_id, False)
    site = json.loads(contract.get_site(site_id))
    assert site["url"] == URL and site["active"] is True


def test_no_poisoning_another_site(contract, direct_vm, direct_bob):
    mine = register(contract)
    with direct_vm.prank(direct_bob):
        theirs = register(contract, name="Bob page", url=URL_2)
        # Bob moving his own site onto my URL is his record, not mine.
        contract.update_url(theirs, URL)
    site = json.loads(contract.get_site(mine))
    assert site["url"] == URL and site["url_revision"] == 1
    assert json.loads(contract.get_url_revisions(mine))[0]["current"] is True


def test_pause_resume_and_nonexistent(contract, direct_vm):
    site_id = register(contract)
    contract.set_active(site_id, False)
    assert json.loads(contract.get_site(site_id))["active"] is False
    with direct_vm.expect_revert("site is paused"):
        contract.audit_site(site_id)
    contract.set_active(site_id, True)
    assert json.loads(contract.get_site(site_id))["active"] is True
    with direct_vm.expect_revert("site not found"):
        contract.set_active(99, True)
    with direct_vm.expect_revert("site not found"):
        contract.audit_site(99)
    with direct_vm.expect_revert("site not found"):
        contract.update_url(99, URL_2)


def test_views_for_missing_records(contract):
    assert json.loads(contract.get_site(7))["error"] == "site not found"
    assert json.loads(contract.get_audit_by_id(7))["error"] == "audit not found"
    assert json.loads(contract.get_audit_by_id(0))["error"] == "audit not found"
    assert json.loads(contract.get_audits_for_site(7))["error"] == "site not found"
    assert json.loads(contract.get_latest_audit(7))["error"] == "site not found"
    assert json.loads(contract.get_url_revisions(7))["error"] == "site not found"
    site_id = register(contract)
    assert json.loads(contract.get_latest_audit(site_id))["error"] == "no audits yet"
    assert json.loads(contract.get_audits_for_site(site_id)) == []


def test_aggregate_views_cover_all_sites(contract):
    for i in range(5):
        register(contract, name=f"Site {i}", url=f"https://example.com/p{i}")
    assert int(contract.get_site_count()) == 5
    assert [s["id"] for s in json.loads(contract.get_all_sites())] == [1, 2, 3, 4, 5]
    assert [s["id"] for s in json.loads(contract.get_sites_range(2, 2))] == [3, 4]
    assert [s["id"] for s in json.loads(contract.get_sites_range(4, 50))] == [5]
    assert json.loads(contract.get_sites_range(5, 50)) == []
    assert json.loads(contract.get_all_audits()) == []
    assert int(contract.get_audit_count()) == 0
