#!/usr/bin/env python3
"""Deploy the canonical Doorward contract to StudioNet.

Uses the dedicated test wallet (outside the repo, never printed) and
records the deploy transaction in evidence.json under runs.deploy.
After it prints the address, pin it everywhere with:

    node scripts/record-address.mjs 0x...

then run the canonical smoke suite (scripts/smoke.py).
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

from live_support import Live, deploy_fresh, read_int, scenario  # noqa: E402


def main() -> int:
    live = Live("deploy")
    try:
        with scenario("deploy_canonical"):
            address = deploy_fresh(live, label="DEPLOY_CANONICAL")
            assert read_int(live, "get_site_count") == 0
            assert read_int(live, "get_audit_count") == 0
    except BaseException:
        live.finish("failed")
        raise
    live.finish("passed")
    print(f"[deploy] canonical Doorward at {address}")
    print(f"[deploy] next: node scripts/record-address.mjs {address}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
