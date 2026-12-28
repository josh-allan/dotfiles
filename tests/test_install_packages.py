"""install-packages.py leaves personal packages off the work Mac and picks the server's set."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SCRIPT = _REPO_ROOT / "scripts/install-packages.py"


def _personal_names():
    with open(_REPO_ROOT / "packages/packages.json") as f:
        data = json.load(f)
    return {
        e.get("pacman", e["name"])
        for e in data["tools"] + data["apps"]
        # AUR entries need yay, absent where the tests run, so the dry run skips them anyway.
        if e.get("personal") and not e.get("aur") and "arch" in e.get("platforms", ["macos", "arch", "fedora"])
    }


def _planned(*flags):
    """Package names the arch dry run would install."""
    out = subprocess.run(
        [sys.executable, str(_SCRIPT), "--platform", "arch", "--dry-run", *flags],
        capture_output=True, text=True, check=True,
    ).stdout
    return {line.split()[-1] for line in out.splitlines() if line.startswith("  + ")}


def test_some_packages_are_personal():
    assert {"pass", "hugo", "cowsay"} <= _personal_names()


@pytest.mark.parametrize("flags, expect_personal", [((), True), (("--skip-personal",), False)])
def test_skip_personal(flags, expect_personal):
    planned = _planned(*flags)
    assert "git" in planned
    personal = _personal_names()
    if expect_personal:
        assert personal <= planned
    else:
        assert not personal & planned


@pytest.mark.parametrize("flags, server", [((), False), (("--server",), True)])
def test_server_set(flags, server):
    planned = _planned(*flags)
    server_only = {"grub", "openssh", "linux-firmware-amdgpu", "docker-compose"}
    skipped_on_server = {"steam", "greetd", "hyprpaper", "openvpn"}
    # The emergency desktop is on both.
    assert {"git", "docker", "hyprland", "ghostty", "fuzzel"} <= planned
    assert server_only & planned == (server_only if server else set())
    assert skipped_on_server & planned == (set() if server else skipped_on_server)


def test_server_script_flag():
    template = (_REPO_ROOT / "home/.chezmoiscripts/run_onchange_after_10-packages.sh.tmpl").read_text()
    assert "{{ if .server }} --server{{ end }}" in template
