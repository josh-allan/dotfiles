"""Run the rnvim fish function against a fake ssh that records its arguments."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
RNVIM = REPO / "home/dot_config/fish/public_user/functions/rnvim.fish"

pytestmark = pytest.mark.skipif(shutil.which("fish") is None, reason="fish not installed")


def rnvim(tmp_path: Path, args: str) -> tuple[subprocess.CompletedProcess, list[str]]:
    log = tmp_path / "ssh.log"
    ssh = tmp_path / "bin/ssh"
    ssh.parent.mkdir()
    ssh.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > "{log}"\nexit 7\n')
    ssh.chmod(0o755)
    env = {**os.environ, "HOME": str(tmp_path / "home"), "PATH": f"{ssh.parent}:{os.environ['PATH']}"}
    result = subprocess.run(
        ["fish", "--no-config", "-c", f"source {RNVIM}; rnvim {args}"],
        env=env, capture_output=True, text=True,
    )
    return result, log.read_text().splitlines() if log.exists() else []


@pytest.mark.parametrize(
    ("args", "command"),
    [
        ("server", "nvim"),
        ("server /etc/fstab", "nvim /etc/fstab"),
        ("server ~/.config/x.toml", "nvim ./.config/x.toml"),
        ("server '~/.config/x.toml'", "nvim ./.config/x.toml"),
        ("server ~", "nvim ./"),
        ("server +12 a.txt b.txt", "nvim +12 a.txt b.txt"),
        ("server 'my file.txt'", "nvim 'my file.txt'"),
        ("/etc/fstab", "nvim /etc/fstab"),
        ("~/.config/x.toml", "nvim ./.config/x.toml"),
        ("'~/.config/x.toml'", "nvim ./.config/x.toml"),
    ],
)
def test_opens_nvim_on_host(tmp_path: Path, args: str, command: str) -> None:
    result, ssh_args = rnvim(tmp_path, args)
    assert ssh_args == ["-t", "server", command]
    assert result.returncode == 7, "ssh's exit status is passed through"


def test_without_host_prints_usage(tmp_path: Path) -> None:
    result, ssh_args = rnvim(tmp_path, "")
    assert result.returncode == 1
    assert "Usage: rnvim" in result.stderr
    assert ssh_args == []


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("", ["notes/", "my file.txt"]),
        ("no", ["notes/"]),
        ("notes/", ["notes/todo.md"]),
        ("~/no", ["~/notes/"]),
        ("~/.c", ["~/.config/"]),
        ("my\\ f", ["my file.txt"]),
        ("ROOT/no", ["ROOT/notes/"]),
        ("missing/", []),
    ],
)
def test_completes_remote_paths(tmp_path: Path, typed: str, expected: list[str]) -> None:
    """The fake ssh runs the remote command in a stand-in remote home."""
    remote = tmp_path / "remote"
    (remote / "notes").mkdir(parents=True)
    (remote / ".config").mkdir()
    (remote / "notes/todo.md").touch()
    (remote / "my file.txt").touch()
    ssh = tmp_path / "bin/ssh"
    ssh.parent.mkdir()
    ssh.write_text(f'#!/bin/sh\nfor last; do :; done\ncd "{remote}" && HOME="{remote}" exec sh -c "$last"\n')
    ssh.chmod(0o755)
    env = {**os.environ, "HOME": str(tmp_path / "home"), "PATH": f"{ssh.parent}:{os.environ['PATH']}"}
    line = f"rnvim server {typed}".replace("ROOT", str(remote))
    result = subprocess.run(
        ["fish", "--no-config", "-c", f"source {RNVIM}; complete -C $argv[1]", "--", line],
        env=env, capture_output=True, text=True, cwd=tmp_path,
    )
    assert sorted(result.stdout.splitlines()) == sorted(e.replace("ROOT", str(remote)) for e in expected)
    assert result.stderr == ""


def test_completes_paths_without_a_host(tmp_path: Path) -> None:
    ssh = tmp_path / "bin/ssh"
    ssh.parent.mkdir()
    ssh.write_text('#!/bin/sh\ncase "$*" in *" server command ls "*" /etc/") echo fstab;; esac\n')
    ssh.chmod(0o755)
    env = {**os.environ, "HOME": str(tmp_path / "home"), "PATH": f"{ssh.parent}:{os.environ['PATH']}"}
    result = subprocess.run(
        ["fish", "--no-config", "-c", f"source {RNVIM}; complete -C 'rnvim /etc/fs'"],
        env=env, capture_output=True, text=True,
    )
    assert result.stdout.splitlines() == ["/etc/fstab"]
