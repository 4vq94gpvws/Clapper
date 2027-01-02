"""Keep the production lock as an executable protocol compatibility gate."""

import os
import re
from importlib.metadata import version
from pathlib import Path

import pytest
from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parents[1]


def test_ci_runs_full_suite_in_separate_hashlocked_environment():
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    assert 'LOCKED_VENV="$RUNNER_TEMP/clapper-locked"' in workflow
    assert 'python -m venv "$LOCKED_VENV"' in workflow
    assert ".venv-locked" not in workflow
    assert (
        '"$LOCKED_VENV/bin/python" -m pip install --require-hashes -r requirements.txt' in workflow
    )
    # Match the production wheel install; editable builds need unlocked editables.
    assert '"$LOCKED_VENV/bin/python" -m pip install --no-deps --no-build-isolation .' in workflow
    assert (
        '"$LOCKED_VENV/bin/python" -m pip install --no-deps --no-build-isolation -e .'
        not in workflow
    )
    assert '"$LOCKED_VENV/bin/python" -m pip check' in workflow
    assert 'CLAPPER_PRODUCTION_LOCK=1 "$LOCKED_VENV/bin/python" -m pytest -q -rs' in workflow
    # Preserve the original unconstrained dependency suite and image smoke checks.
    assert 'pip install -e ".[dev]"' in workflow
    assert "docker run --rm clapper:ci --doctor" in workflow


@pytest.mark.skipif(
    os.environ.get("CLAPPER_PRODUCTION_LOCK") != "1", reason="production-lock CI only"
)
def test_installed_server_dependencies_match_complete_production_lock():
    checked = {}
    for line in (ROOT / "requirements.txt").read_text().splitlines():
        if not re.match(r"^[A-Za-z0-9][A-Za-z0-9_.-]*==", line):
            continue
        requirement = Requirement(line.removesuffix("\\").strip())
        if requirement.marker and not requirement.marker.evaluate():
            continue
        installed = version(requirement.name)
        assert installed in requirement.specifier, (requirement.name, installed, str(requirement))
        checked[requirement.name] = installed
    assert {"mcp", "httpx2", "httpcore2", "sse-starlette"} <= checked.keys()
    assert checked["httpx2"] == checked["httpcore2"]
    print(f"Production lock verified ({len(checked)} packages): {checked}")
