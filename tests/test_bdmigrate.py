"""Runs the `bdmigrate` fish function against a fake bd and a fake ~/dev."""

import os
import subprocess
from pathlib import Path

FUNCTION = Path(__file__).parents[1] / "home/dot_config/fish/public_user/functions/bdmigrate.fish"


def bdmigrate(tmp_path: Path, repos: list[str], bd: str = "") -> tuple[subprocess.CompletedProcess[str], list[str]]:
    fakes = tmp_path / "bin"
    fakes.mkdir()
    calls = tmp_path / "calls"
    calls.touch()
    (fakes / "bd").write_text(f'#!/bin/sh\necho "$*" >> "{calls}"\n{bd}\n')
    (fakes / "bd").chmod(0o755)
    (tmp_path / "dev/no-beads").mkdir(parents=True)
    for repo in repos:
        beads = tmp_path / "dev" / repo / ".beads"
        beads.mkdir(parents=True)
        (beads / "metadata.json").write_text("{}")
    env = {**os.environ, "HOME": str(tmp_path), "PATH": f"{fakes}:{os.environ['PATH']}"}
    result = subprocess.run(
        ["fish", "--no-config", "-c", f"source {FUNCTION}; bdmigrate"],
        env=env, capture_output=True, text=True, timeout=20,
    )
    return result, calls.read_text().splitlines()


def test_migrates_schema_then_version_in_each_beads_repo(tmp_path: Path) -> None:
    result, calls = bdmigrate(tmp_path, ["one", "two words"])
    dev = tmp_path / "dev"
    assert calls == [
        f"--sandbox -C {dev}/one migrate schema",
        f"--sandbox -C {dev}/one migrate --yes",
        f"--sandbox -C {dev}/two words migrate schema",
        f"--sandbox -C {dev}/two words migrate --yes",
    ]
    assert result.returncode == 0


def test_continues_past_a_refused_repo_and_reports_it(tmp_path: Path) -> None:
    result, calls = bdmigrate(tmp_path, ["one", "two"], 'case "$*" in *"/one migrate schema") exit 1;; esac')
    dev = tmp_path / "dev"
    assert f"--sandbox -C {dev}/one migrate --yes" not in calls
    assert f"--sandbox -C {dev}/two migrate --yes" in calls
    assert result.stderr == "Not migrated: one\n"
    assert result.returncode == 1


def test_says_when_there_are_no_databases(tmp_path: Path) -> None:
    result, calls = bdmigrate(tmp_path, [])
    assert calls == []
    assert result.stdout == "No beads databases in ~/dev\n"
    assert result.returncode == 0
