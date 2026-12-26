"""Runs the `failed` fish function against fake systemctl and journalctl."""

import os
import subprocess
from pathlib import Path

FUNCTION = Path(__file__).parents[1] / "home/dot_config/fish/public_user/functions/failed.fish"


def failed(tmp_path: Path, systemctl: str) -> subprocess.CompletedProcess[str]:
    fakes = tmp_path / "bin"
    fakes.mkdir()
    (fakes / "systemctl").write_text(f"#!/bin/sh\n{systemctl}\n")
    (fakes / "journalctl").write_text('#!/bin/sh\necho "log: $*"\n')
    for fake in fakes.iterdir():
        fake.chmod(0o755)
    env = {**os.environ, "HOME": str(tmp_path), "PATH": f"{fakes}:{os.environ['PATH']}"}
    return subprocess.run(
        ["fish", "--no-config", "-c", f"source {FUNCTION}; failed"],
        env=env, capture_output=True, text=True, timeout=20,
    )


def test_shows_logs_of_failed_system_and_user_units(tmp_path: Path) -> None:
    result = failed(
        tmp_path,
        'case "$1" in --system) echo "borg.service loaded failed failed Borg backup";;'
        ' --user) echo "caret.service loaded failed failed Caret";; esac',
    )
    assert "borg.service (system)" in result.stdout
    assert "log: --system -u borg.service -n 20 --no-pager" in result.stdout
    assert "caret.service (user)" in result.stdout
    assert "log: --user -u caret.service -n 20 --no-pager" in result.stdout


def test_says_when_nothing_failed(tmp_path: Path) -> None:
    result = failed(tmp_path, "true")
    assert result.stdout == "No failed services\n"
    assert result.returncode == 0


def test_does_not_report_all_clear_when_systemctl_fails(tmp_path: Path) -> None:
    result = failed(tmp_path, 'echo "Failed to connect to bus" >&2; exit 1')
    assert "No failed services" not in result.stdout
    assert result.returncode != 0
