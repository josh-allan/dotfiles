"""Run the agent fish function against fake launchctl and systemctl."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
AGENT = REPO / "home/dot_config/fish/public_user/functions/agent.fish"
DOMAIN = f"gui/{os.getuid()}"

pytestmark = pytest.mark.skipif(shutil.which("fish") is None, reason="fish not installed")


@pytest.fixture
def agents(tmp_path: Path) -> Path:
    folder = tmp_path / "Library/LaunchAgents"
    folder.mkdir(parents=True)
    for label in ("com.josh.backup", "org.example.board", "com.josh.sync", "org.example.sync"):
        (folder / f"{label}.plist").touch()
    return folder


def fish(tmp_path: Path, command: str, system: str = "Darwin") -> tuple[subprocess.CompletedProcess, list[str]]:
    log = tmp_path / "calls.log"
    fakes = tmp_path / "bin"
    fakes.mkdir()
    (fakes / "uname").write_text(f"#!/bin/sh\necho {system}\n")
    for tool in ("launchctl", "systemctl"):
        (fakes / tool).write_text(f'#!/bin/sh\necho "{tool} $*" >> "{log}"\nexit 5\n')
    for fake in fakes.iterdir():
        fake.chmod(0o755)
    env = {**os.environ, "HOME": str(tmp_path), "PATH": f"{fakes}:{os.environ['PATH']}"}
    result = subprocess.run(
        ["fish", "--no-config", "-c", f"source {AGENT}; {command}"],
        env=env, capture_output=True, text=True,
    )
    return result, log.read_text().splitlines() if log.exists() else []


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("agent restart backup", f"kickstart -k {DOMAIN}/com.josh.backup"),
        ("agent restart com.josh.backup", f"kickstart -k {DOMAIN}/com.josh.backup"),
        ("agent load board", f"bootstrap {DOMAIN} AGENTS/org.example.board.plist"),
        ("agent unload backup", f"bootout {DOMAIN}/com.josh.backup"),
        ("agent unload org.example.sync", f"bootout {DOMAIN}/org.example.sync"),
    ],
)
def test_runs_launchctl(tmp_path: Path, agents: Path, command: str, expected: str) -> None:
    result, calls = fish(tmp_path, command)
    assert calls == ["launchctl " + expected.replace("AGENTS", str(agents))]
    assert result.returncode == 5, "launchctl's exit status is passed through"


@pytest.mark.parametrize(
    ("command", "message"),
    [
        ("agent", "Usage: agent"),
        ("agent restart", "Usage: agent"),
        ("agent explode backup", "Usage: agent"),
        ("agent restart nope", "No agent named nope"),
        ("agent restart sync", "com.josh.sync org.example.sync"),
    ],
)
def test_rejects_bad_input(tmp_path: Path, agents: Path, command: str, message: str) -> None:
    result, calls = fish(tmp_path, command)
    assert result.returncode == 1
    assert message in result.stderr
    assert calls == []


@pytest.mark.parametrize(
    ("typed", "expected"),
    [("agent ", {"restart", "load", "unload"}), ("agent restart b", {"backup", "board"})],
)
def test_completions(tmp_path: Path, agents: Path, typed: str, expected: set[str]) -> None:
    result, _ = fish(tmp_path, f"complete -C '{typed}'")
    assert {line.split("\t")[0] for line in result.stdout.splitlines()} == expected


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("agent restart caret", "restart caret"),
        ("agent load backup.timer", "enable --now backup.timer"),
        ("agent unload backup.timer", "disable --now backup.timer"),
    ],
)
def test_runs_systemctl_on_linux(tmp_path: Path, command: str, expected: str) -> None:
    result, calls = fish(tmp_path, command, system="Linux")
    assert calls == [f"systemctl --user {expected}"]
    assert result.returncode == 5


def test_completes_units_on_linux(tmp_path: Path) -> None:
    units = tmp_path / ".config/systemd/user"
    units.mkdir(parents=True)
    for unit in ("backup.service", "backup.timer", "notes.txt"):
        (units / unit).touch()
    result, _ = fish(tmp_path, "complete -C 'agent restart '", system="Linux")
    assert result.stdout.splitlines() == ["backup.service", "backup.timer"]
