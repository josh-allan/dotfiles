"""Runs the `apk` fish function against a fake adb that records its installs."""

import os
import subprocess
from pathlib import Path

import pytest

FISH = Path(__file__).parents[1] / "home/dot_config/fish"
FUNCTION = FISH / "public_user/functions/apk.fish"
PHONE = "adb-R5X-abc._adb-tls-connect._tcp"


def fish(tmp_path: Path, command: str, devices: dict[str, str], cwd: Path | None = None):
    """`devices` maps each adb serial to its state, or to its hardware serial when online."""
    log = tmp_path / "installs.log"
    fakes = tmp_path / "bin"
    fakes.mkdir()
    states = ("offline", "unauthorized")
    listing = "".join(f"{s}\t{v if v in states else 'device'}\n" for s, v in devices.items())
    (tmp_path / "devices").write_text(f"List of devices attached\n{listing}\n")
    cases = "".join(f"'{s}') echo '{v}';; " for s, v in devices.items())
    (fakes / "adb").write_text(
        f"""#!/bin/sh
[ "$1" = devices ] && exec cat '{tmp_path}/devices'
if [ "$3" = shell ]; then case "$2" in {cases} esac; exit; fi
printf '%s\\n' "$@" >> '{log}'
exit 5
"""
    )
    (fakes / "adb").chmod(0o755)
    env = {**os.environ, "HOME": str(tmp_path), "PATH": f"{fakes}:{os.environ['PATH']}"}
    result = subprocess.run(
        ["fish", "--no-config", "-c", f"source {FUNCTION}; {command}"],
        env=env, cwd=cwd or tmp_path, capture_output=True, text=True, timeout=20,
    )
    return result, log.read_text().splitlines() if log.exists() else []


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A repo with ignored build output, where the newest installable APK is `bin/new app.apk`."""
    root = tmp_path / "project"
    subprocess.run(["git", "init", "-q", root], check=True)
    (root / ".gitignore").write_text("bin/\nbuild/\nnode_modules/\n")
    for age, name in enumerate(
        [
            "node_modules/dep/dep.apk",
            "build/intermediates/apk/debug/app.apk",
            "build/outputs/apk/androidTest/debug/app-debug-androidTest.apk",
            "build/outputs/apk/release/app-release-unsigned.apk",
            "bin/new app.apk",
            "bin/old.apk",
        ]
    ):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
        os.utime(path, (2_000_000_000 - age * 60,) * 2)
    (root / "src").mkdir()
    return root


def test_installs_the_newest_apk_of_the_project_from_a_subdirectory(tmp_path, project) -> None:
    result, installs = fish(tmp_path, "apk", {PHONE: "R5X"}, project / "src")
    assert installs == ["-s", PHONE, "install", "-r", str(project.resolve() / "bin/new app.apk")]
    assert "new app.apk" in result.stdout
    assert result.returncode == 5


def test_installs_a_given_file(tmp_path, project) -> None:
    _, installs = fish(tmp_path, "apk bin/old.apk", {PHONE: "R5X"}, project)
    assert installs == ["-s", PHONE, "install", "-r", "bin/old.apk"]


def test_prefers_the_phone_over_an_emulator(tmp_path) -> None:
    _, installs = fish(tmp_path, "apk a.apk", {"emulator-5554": "EMU", PHONE: "R5X"})
    assert installs[:2] == ["-s", PHONE]


def test_treats_one_phone_connected_twice_as_one(tmp_path) -> None:
    _, installs = fish(tmp_path, "apk a.apk", {"10.0.0.5:35123": "R5X", PHONE: "R5X"})
    assert installs == ["-s", "10.0.0.5:35123", "install", "-r", "a.apk"]


@pytest.mark.parametrize(
    ("command", "devices", "message"),
    [
        ("apk a.apk", {}, "No phone connected"),
        ("apk a.apk", {"emulator-5554": "EMU"}, "No phone connected"),
        ("apk a.apk", {PHONE: "unauthorized"}, f"{PHONE} unauthorized"),
        ("apk a.apk", {"one": "A", "two": "B"}, "Several phones connected: one two"),
        ("apk", {PHONE: "R5X"}, "No APK found"),
        ("apk a.apk b.apk", {PHONE: "R5X"}, "Usage: apk"),
    ],
)
def test_installs_nothing_when_the_target_is_unclear(tmp_path, command, devices, message) -> None:
    result, installs = fish(tmp_path, command, devices)
    assert message in result.stderr
    assert result.returncode == 1
    assert installs == []


def test_completes_only_apk_files_and_directories(tmp_path) -> None:
    work = tmp_path / "work"
    (work / "build").mkdir(parents=True)
    (work / "app.apk").touch()
    (work / "notes.txt").touch()
    command = f"set -p fish_complete_path {FISH}/completions; complete -C 'apk '"
    result, _ = fish(tmp_path, command, {}, work)
    names = [line.split("\t")[0] for line in result.stdout.splitlines()]
    assert sorted(names) == ["app.apk", "build/"]
