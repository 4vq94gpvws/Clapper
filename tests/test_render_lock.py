"""The Remotion toolchain in render/ is baked into the image: keep known-vulnerable
transitive packages out of its lockfile.

@remotion/renderer pins ws exactly and pulls cross-spawn through execa, so a plain
update does not move them; render/package.json carries `overrides` for both.

@remotion/cli, @remotion/studio and @remotion/studio-server pin semver 7.5.3 exactly, so
semver 7 gets an override too. Babel needs semver 6 next to it: that line is fixed in its
own patch release and must not be forced onto 7, so the override key is `semver@^7`.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RENDER = ROOT / "render"

# package -> lowest fixed version (advisory)
MINIMUM = {
    # GHSA-ghv9-86vm-4v8m, GHSA-m6qr-m48x-3xhh (7.1.0), GHSA-w3gc-668g-rf8f (7.1.1)
    "cross-spawn": (7, 1, 1),
    # GHSA-37g9-w4hg-h9qr (8.23.0), GHSA-rx28-c24h-x234, GHSA-w7p6-25gg-jppr (8.23.2),
    # GHSA-8862-65x6-997w, GHSA-25qv-j4h4-x525 (8.23.4)
    "ws": (8, 23, 4),
}


# package -> {major: lowest fixed version} for packages that live in two major lines
MINIMUM_PER_MAJOR = {
    # GHSA-rfgr-cjwv-66j6 (6.3.2, 7.8.6)
    "semver": {6: (6, 3, 2), 7: (7, 8, 6)},
}
SEMVER_7_OVERRIDE = "semver@^7"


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


def _locked_semver():
    packages = json.loads((RENDER / "package-lock.json").read_text())["packages"]
    for path, meta in packages.items():
        if path.rsplit("node_modules/", 1)[-1] == "semver":
            yield path, meta["version"]


def test_lockfile_has_no_vulnerable_semver():
    found = list(_locked_semver())
    assert found, "semver is no longer in render/package-lock.json: drop this test"
    minimum = MINIMUM_PER_MAJOR["semver"]
    too_old = [
        (path, version)
        for path, version in found
        if _version(version)[0] in minimum and _version(version) < minimum[_version(version)[0]]
    ]
    assert not too_old, f"vulnerable semver in render/package-lock.json: {too_old}"


def test_semver_7_override_is_pinned_and_matches_the_lockfile():
    overrides = json.loads((RENDER / "package.json").read_text()).get("overrides", {})
    assert "semver" not in overrides, "a plain semver override would force Babel onto semver 7"
    assert SEMVER_7_OVERRIDE in overrides, f"render/package.json needs {SEMVER_7_OVERRIDE!r}"
    locked_7 = {version for _, version in _locked_semver() if _version(version)[0] == 7}
    assert locked_7 == {overrides[SEMVER_7_OVERRIDE]}, (overrides[SEMVER_7_OVERRIDE], locked_7)


def _is_remotion(name):
    return name == "remotion" or name.startswith("@remotion/")


def test_all_remotion_packages_share_one_version():
    # Remotion requires the same version for every package; two versions side by side break
    # renders in ways that are hard to trace.
    wanted = {
        name: version
        for name, version in json.loads((RENDER / "package.json").read_text())[
            "dependencies"
        ].items()
        if _is_remotion(name)
    }
    packages = json.loads((RENDER / "package-lock.json").read_text())["packages"]
    locked = {
        path: meta["version"]
        for path, meta in packages.items()
        if _is_remotion(path.rsplit("node_modules/", 1)[-1])
    }
    assert wanted and locked
    assert len(set(wanted.values()) | set(locked.values())) == 1, (wanted, locked)


def test_dependabot_updates_remotion_as_one_group():
    # Without the group Dependabot opens one PR per package, and each of those mixes versions.
    config = (ROOT / ".github" / "dependabot.yml").read_text()
    npm = config.split("package-ecosystem: npm", 1)[1].split("package-ecosystem:", 1)[0]
    assert "groups:" in npm, "the npm entry needs a group for the remotion packages"
    assert '"remotion"' in npm and '"@remotion/*"' in npm, npm


def test_lockfile_has_no_duplicate_keys():
    # json.loads keeps the last of two equal keys, so a bad merge hides an entry silently.
    duplicates = []

    def pairs(items):
        seen = set()
        for key, _ in items:
            if key in seen:
                duplicates.append(key)
            seen.add(key)
        return dict(items)

    json.loads((RENDER / "package-lock.json").read_text(), object_pairs_hook=pairs)
    assert not duplicates, f"duplicate keys in render/package-lock.json: {duplicates}"
