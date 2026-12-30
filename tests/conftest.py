"""Shared direct-mode fixtures/helpers for tests/direct/ and
tests/adversarial/ (both suites run standalone against this conftest).
Live suites use tests/live_support.py instead."""

import json
import os

import pytest

# Reproducible GenVM bundle for direct mode (official direct-tests skill).
os.environ.setdefault("GENVM_VERSION", "v0.6.0-rc14")

CONTRACT = "contracts/doorward.py"

URL = "https://example.com/"
URL_2 = "https://example.com/checkout"

PAGE_CLEAN = """<!doctype html>
<html lang="en">
<head><title>CityLights — your access to the city</title></head>
<body>
<header><nav><a href="/news">City news</a> <a href="/tickets">Buy tickets</a></nav></header>
<main>
<h1>Welcome to CityLights</h1>
<p>News, tickets and services for everyone in the city.</p>
<img src="/img/penguins.jpg" alt="Free Penguins playing on stage">
<img src="/img/divider.gif" alt="">
<h2>Citylights concert</h2>
<p>The concert starts at eight in the evening.</p>
<form action="/search" method="get">
<label for="q">Search the city portal</label>
<input id="q" name="q" type="text">
<button type="submit">Search</button>
</form>
</main>
<footer><p>CityLights portal office.</p></footer>
</body>
</html>
"""

# Every category has a clear instance: h1 -> h3 skip, a missing alt and
# a filename alt, "click here" and empty links, and a placeholder-only
# input. (No lang + generic title too, recorded as evidence fields.)
PAGE_BARRIERS = """<!doctype html>
<html>
<head><title>Home</title></head>
<body>
<h1>Welcome</h1>
<h3>News</h3>
<img src="/img/hero.jpg">
<img src="/img/team.jpg" alt="IMG_2041.jpg">
<p>Killer bees are in the city. <a href="/bees">Click here</a>.</p>
<a href="/promo"></a>
<form action="/join" method="post">
<input name="email" type="email" placeholder="Your email">
</form>
</body>
</html>
"""

# Exactly one clear category: a single image with no alt attribute.
PAGE_MINOR = PAGE_CLEAN.replace(
    '<img src="/img/penguins.jpg" alt="Free Penguins playing on stage">',
    '<img src="/img/penguins.jpg">',
)

# Two clear categories: missing alt + click-here link.
PAGE_SERIOUS = PAGE_MINOR.replace(
    '<a href="/tickets">Buy tickets</a>', '<a href="/tickets">Click here</a>'
)

VERDICT_NONE = {
    "categories": [],
    "summary": "No clear barrier was found in the audited categories.",
}
VERDICT_MINOR = {
    "categories": ["image_alt_text"],
    "summary": "One content image has no alt text.",
}
VERDICT_SERIOUS = {
    "categories": ["image_alt_text", "link_purpose"],
    "summary": "A content image has no alt text and a link says only click here.",
}
VERDICT_CRITICAL = {
    "categories": [
        "form_labels",
        "heading_structure",
        "image_alt_text",
        "link_purpose",
    ],
    "summary": "Barriers in every audited category: skipped heading "
    "level, missing and filename alt text, click-here and empty links, "
    "and a placeholder-only email field.",
}


def llm_json(obj) -> str:
    """Double-wrapped mock string per the direct-tests skill: genlayer-test
    json.loads()es string mocks once, the SDK parses JSON itself."""
    return json.dumps(json.dumps(obj))


def llm_text(text: str) -> str:
    return json.dumps(text)


@pytest.fixture()
def contract(direct_vm, direct_deploy, direct_alice):
    deployed = direct_deploy(CONTRACT)
    direct_vm.sender = direct_alice
    return deployed


def register(contract, name="CityLights home", url=URL):
    return contract.register_site(name, url)


def mock_page(direct_vm, page=PAGE_CLEAN, url_pattern=r".*example\.com/.*"):
    direct_vm.mock_web(url_pattern, {"status": 200, "body": page})


def mock_verdict(direct_vm, verdict=VERDICT_NONE):
    direct_vm.mock_llm(r".*Doorward.*", llm_json(verdict))


def mock_audit(direct_vm, page=PAGE_CLEAN, verdict=VERDICT_NONE,
               url_pattern=r".*example\.com/.*"):
    mock_page(direct_vm, page, url_pattern)
    mock_verdict(direct_vm, verdict)
