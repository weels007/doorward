#!/usr/bin/env python3
"""Canonical live suite: numbered scenarios on the PINNED deployment.

The integration/e2e suites deploy fresh contracts for isolation; this suite
drives the canonical contract the frontend points at (CONTRACT_ADDRESS in
src/lib/genlayer.ts, the address in the explorer) with the two dedicated
test wallets, so its on-chain history shows the full method surface, not
just deploy + one audit. Existing sites owned by others are never touched;
every scenario uses new sites created by this run, and the run's sites are
paused at the end.

  smoke_01 register owner site A (accessible W3C demo page)
  smoke_02 audit A -> no clear barriers, read by ID
  smoke_03 register stranger site B (inaccessible W3C demo page)
  smoke_04 audit B -> clear barriers SERIOUS/CRITICAL, categories, read by ID
  smoke_05 stranger (B owner) moves B to the accessible URL, rev 1 archived
  smoke_06 re-audit B -> no clear barriers at revision 2
  smoke_07 register owner site C (example domain)
  smoke_08 duplicate registration of A refused on canonical
  smoke_09 invalid URL (private IP) refused on canonical
  smoke_10 non-owner URL update of A refused on canonical
  smoke_11 non-owner pause of A refused on canonical
  smoke_12 owner pauses A -> audit on paused A refused on canonical
  smoke_13 owner resumes A -> stranger audits A -> NONE, attributed
  smoke_14 guard reads agree (counts, pagination, latest, by-ID)
  smoke_15 pause this run's sites (A, B, C)

~18 transactions on the canonical address. Every write asserts
ACCEPTED -> FINALIZED; refusals assert execution failure with the
contract's [EXPECTED] reason; every audit is read back by audit_id.
Hashes and audits are recorded in evidence.json under runs.smoke and
indexed by contract address in by_contract (canonical vs fresh-deploy).

Duplicate registration is per owner+URL, so a second smoke run against
the same deployment must set DOORWARD_SMOKE_SUFFIX (appended as a query
string to each registered URL) to register distinct sites.

    python scripts/smoke.py            # canonical address from the frontend
    python scripts/smoke.py 0x...      # or an explicit contract address

Wallet keys live outside the repo (see tests/live_support.py); never printed.
"""

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

from live_support import (  # noqa: E402
    BARRIER_URL,
    CLEAN_URL,
    EXAMPLE_URL,
    Live,
    assert_audit_shape,
    audit,
    canonical_address,
    read_int,
    read_json,
    scenario,
    write,
)

SUFFIX = os.environ.get("DOORWARD_SMOKE_SUFFIX", "")


def url(base: str) -> str:
    return base + ("?doorward-smoke=" + SUFFIX if SUFFIX else "")


def main() -> int:
    address = sys.argv[1].strip() if len(sys.argv) > 1 else canonical_address()
    live = Live("smoke", address)
    print(f"[smoke] canonical contract {address}")
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    clean_url, barrier_url, example_url = url(CLEAN_URL), url(BARRIER_URL), url(EXAMPLE_URL)
    state = {}
    try:
        sites_before = read_int(live, "get_site_count")
        audits_before = read_int(live, "get_audit_count")
        print(f"[smoke] before: {sites_before} sites, "
              f"{audits_before} audits (existing sites untouched)")

        with scenario("smoke_01_register_owner_site_a"):
            write(live, live.owner, "register_site",
                  [f"CityLights accessible demo (W3C WAI) {stamp}", clean_url],
                  "SMOKE_REGISTER_A")
            state["a"] = sites_before + 1
            site = read_json(live, "get_site", [state["a"]])
            assert site["owner"].lower() == live.owner.address.lower()
            assert site["active"] is True
            print(f"[smoke] site A = #{state['a']}")

        with scenario("smoke_02_audit_a_none"):
            record = audit(live, live.owner, state["a"], "SMOKE_AUDIT_A")
            assert_audit_shape(record, site_id=state["a"], url=clean_url,
                               url_revision=1, audited_by=live.owner.address)
            assert record["barriers_found"] is False
            assert record["severity"] == "NONE"
            state["audit_a1"] = record

        with scenario("smoke_03_register_stranger_site_b"):
            write(live, live.stranger, "register_site",
                  [f"CityLights inaccessible demo (W3C WAI) {stamp}", barrier_url],
                  "SMOKE_REGISTER_B")
            state["b"] = sites_before + 2
            site = read_json(live, "get_site", [state["b"]])
            assert site["owner"].lower() == live.stranger.address.lower()
            print(f"[smoke] site B = #{state['b']} (stranger-owned)")

        with scenario("smoke_04_audit_b_barriers"):
            record = audit(live, live.stranger, state["b"],
                           "SMOKE_AUDIT_B_BARRIERS", attempts=6)
            assert_audit_shape(record, site_id=state["b"], url=barrier_url,
                               url_revision=1, audited_by=live.stranger.address)
            assert record["barriers_found"] is True
            assert record["severity"] in ("SERIOUS", "CRITICAL")
            assert "image_alt_text" in record["categories"]
            assert "link_purpose" in record["categories"]
            assert "form_labels" in record["categories"]
            state["audit_b1"] = record
            print(f"[smoke] barrier audit #{record['audit_id']} "
                  f"{record['severity']} {record['categories']}")

        with scenario("smoke_05_update_url_b"):
            write(live, live.stranger, "update_url",
                  [state["b"], clean_url], "SMOKE_UPDATE_B")
            site = read_json(live, "get_site", [state["b"]])
            assert site["url_revision"] == 2
            revisions = read_json(live, "get_url_revisions", [state["b"]])
            assert len(revisions) == 2
            assert revisions[0]["current"] is False
            assert revisions[0]["url"] == barrier_url
            assert revisions[1]["current"] is True
            assert revisions[1]["url"] == clean_url

        with scenario("smoke_06_reaudit_b_none_rev2"):
            record = audit(live, live.owner, state["b"], "SMOKE_AUDIT_B_REV2")
            assert_audit_shape(record, site_id=state["b"], url=clean_url,
                               url_revision=2, audited_by=live.owner.address)
            assert record["barriers_found"] is False
            assert record["severity"] == "NONE"
            state["audit_b2"] = record
            # Barrier history intact, still citing revision 1.
            assert read_json(live, "get_audit_by_id",
                             [state["audit_b1"]["audit_id"]]) == state["audit_b1"]

        with scenario("smoke_07_register_owner_site_c"):
            write(live, live.owner, "register_site",
                  [f"Example Domain {stamp}", example_url],
                  "SMOKE_REGISTER_C")
            state["c"] = sites_before + 3
            site = read_json(live, "get_site", [state["c"]])
            assert site["owner"].lower() == live.owner.address.lower()
            print(f"[smoke] site C = #{state['c']}")

        with scenario("smoke_08_duplicate_refused"):
            before = read_int(live, "get_site_count")
            write(live, live.owner, "register_site",
                  ["Duplicate of A", clean_url],
                  "SMOKE_DUPLICATE", expect="refused",
                  reason_contains="duplicate")
            assert read_int(live, "get_site_count") == before

        with scenario("smoke_09_invalid_url_refused"):
            before = read_int(live, "get_site_count")
            write(live, live.owner, "register_site",
                  ["Canonical smoke private IP", "https://192.168.1.10/admin"],
                  "SMOKE_PRIVATE_IP", expect="refused",
                  reason_contains="url host is not allowed")
            assert read_int(live, "get_site_count") == before

        with scenario("smoke_10_non_owner_update_refused"):
            before = read_json(live, "get_site", [state["a"]])
            write(live, live.stranger, "update_url",
                  [state["a"], example_url],
                  "SMOKE_UPDATE_BY_STRANGER", expect="refused",
                  reason_contains="only the site owner")
            assert read_json(live, "get_site", [state["a"]]) == before

        with scenario("smoke_11_non_owner_pause_refused"):
            write(live, live.stranger, "set_active", [state["a"], False],
                  "SMOKE_PAUSE_BY_STRANGER", expect="refused",
                  reason_contains="only the site owner")
            assert read_json(live, "get_site", [state["a"]])["active"] is True

        with scenario("smoke_12_pause_then_audit_refused"):
            write(live, live.owner, "set_active", [state["a"], False],
                  "SMOKE_PAUSE_A")
            assert read_json(live, "get_site", [state["a"]])["active"] is False
            before = read_int(live, "get_audit_count")
            write(live, live.owner, "audit_site", [state["a"]],
                  "SMOKE_AUDIT_PAUSED", expect="refused",
                  reason_contains="site is paused")
            assert read_int(live, "get_audit_count") == before

        with scenario("smoke_13_resume_stranger_audit_none"):
            write(live, live.owner, "set_active", [state["a"], True],
                  "SMOKE_RESUME_A")
            record = audit(live, live.stranger, state["a"],
                           "SMOKE_AUDIT_A_BY_STRANGER")
            assert_audit_shape(record, site_id=state["a"], url=clean_url,
                               url_revision=1, audited_by=live.stranger.address)
            assert record["barriers_found"] is False
            assert record["severity"] == "NONE"
            state["audit_a2"] = record

        with scenario("smoke_14_guard_reads_agree"):
            site_count = read_int(live, "get_site_count")
            audit_count = read_int(live, "get_audit_count")
            assert site_count == sites_before + 3
            assert audit_count >= audits_before + 4  # submit-retry duplicates may add more
            ids = read_json(live, "list_site_ids", [])
            assert ids[-3:] == [state["a"], state["b"], state["c"]]
            page = read_json(live, "get_sites_range", [sites_before, 3])
            assert [s["id"] for s in page] == [state["a"], state["b"], state["c"]]
            for site_id, record in ((state["a"], state["audit_a2"]),
                                    (state["b"], state["audit_b2"])):
                assert read_json(live, "get_latest_audit", [site_id]) == record
                assert read_json(live, "get_audit_by_id",
                                 [record["audit_id"]]) == record
            per_b = read_json(live, "get_audits_for_site", [state["b"]])
            assert [a["audit_id"] for a in per_b] == [
                state["audit_b1"]["audit_id"], state["audit_b2"]["audit_id"]]
            print(f"[smoke] canonical registry: {site_count} sites, "
                  f"{audit_count} audits")

        with scenario("smoke_15_pause_smoke_sites"):
            write(live, live.owner, "set_active", [state["a"], False],
                  "SMOKE_FINAL_PAUSE_A")
            write(live, live.stranger, "set_active", [state["b"], False],
                  "SMOKE_FINAL_PAUSE_B")
            write(live, live.owner, "set_active", [state["c"], False],
                  "SMOKE_FINAL_PAUSE_C")
            for site_id in (state["a"], state["b"], state["c"]):
                assert read_json(live, "get_site", [site_id])["active"] is False
            print("[smoke] this run's sites paused; others untouched")
    except BaseException:
        live.finish("failed")
        raise
    live.finish("passed")
    print("[smoke] canonical live suite passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
