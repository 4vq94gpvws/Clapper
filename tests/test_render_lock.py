"""The Remotion toolchain in render/ is baked into the image: keep known-vulnerable
transitive packages out of its lockfile.

@remotion/renderer pins ws exactly and pulls cross-spawn through execa, so a plain
update does not move them; render/package.json carries `overrides` for both.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RENDER = ROOT / "render"

# package -> lowest fixed version (advisory)
MINIMUM = {
    # GHSA-ghv9-86vm-4v8m, GHSA-m6qr-m48x-3xhh (7.1.0), GHSA-w3gc-668g-rf8f (7.1.1)
    "cross-spawn": (7, 1, 1),
    # GHSA-37g9-w4hg-h9qr (8.23.0)
    "ws": (8, 23, 0),
}


def _version(text):
    return tuple(int(part) for part in text.split("-")[0].split(".")[:3])


def _locked():
    packages = json.loads((RENDER / "package-lock.json").read_text())["packages"]
    for path, meta in packages.items():
        name = path.rsplit("node_modules/", 1)[-1]
        if name in MINIMUM:
            yield name, path, meta["version"]


def test_lockfile_has_no_vulnerable_cross_spawn_or_ws():
    found = list(_locked())
    assert {name for name, _, _ in found} == set(MINIMUM), found
    too_old = [
        (path, version) for name, path, version in found if _version(version) < MINIMUM[name]
    ]
    assert not too_old, f"vulnerable versions in render/package-lock.json: {too_old}"


def test_overrides_are_pinned_and_match_the_lockfile():
    overrides = json.loads((RENDER / "package.json").read_text()).get("overrides", {})
    locked = {name: version for name, _, version in _locked()}
    for name in MINIMUM:
        assert name in overrides, f"render/package.json needs an override for {name}"
        assert overrides[name] == locked[name], (name, overrides[name], locked[name])
