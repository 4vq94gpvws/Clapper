"""The HTTP client and its exact-version core must update together."""

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_httpx2_core_versions_match():
    lock = (ROOT / "requirements.txt").read_text()
    client = re.search(r"^httpx2==([^\s]+)", lock, re.MULTILINE)
    core = re.search(r"^httpcore2==([^\s]+)", lock, re.MULTILINE)
    assert client and core
    assert client.group(1) == core.group(1)


def test_dependabot_groups_httpx2_with_its_core():
    # Limit the check to pip, not the independent Remotion npm group.
    config = (ROOT / ".github" / "dependabot.yml").read_text()
    pip = config.split("package-ecosystem: pip", 1)[1].split("  - package-ecosystem:", 1)[0]
    assert re.search(r"(?m)^    groups:\s*\n      httpx2:\s*\n", pip)
    assert 'patterns: ["httpx2", "httpcore2"]' in pip
