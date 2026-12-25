"""setup-snapper.sh against a fake root, with stub package managers, snapper and systemctl."""

import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts/setup-snapper.sh"
CONFIGS = REPO / "system/snapper/configs"


def read_config(name: str) -> dict[str, str]:
    pairs = (
        line.split("=", 1)
        for line in (CONFIGS / name).read_text().splitlines()
        if line and not line.startswith("#")
    )
    return {k: v.strip('"') for k, v in pairs}


def set_config_call(name: str) -> str:
    """The set-config call that applies a repo config through snapper itself."""
    settings = (
        f"{k}={v}"
        for k, v in read_config(name).items()
        if k not in ("SUBVOLUME", "FSTYPE")
    )
    return f"snapper -c {name} set-config {' '.join(settings)}"


@pytest.mark.parametrize("name, subvolume", [("root", "/"), ("home", "/home")])
def test_config_targets_its_subvolume(name: str, subvolume: str) -> None:
    config = read_config(name)
    assert config["SUBVOLUME"] == subvolume
    assert config["FSTYPE"] == "btrfs"
    assert config["ALLOW_GROUPS"] == "wheel"
    assert config["TIMELINE_CREATE"] == "yes"


STUB = """#!/usr/bin/env bash
echo "$(basename "$0") $*" >>"$FAKE_LOG"
"""
SNAPPER_STUB = (
    STUB
    + """configs="$SNAPPER_ROOT/etc/snapper/configs"
case "$3" in
get-config) [[ -e "$configs/$2" ]] ;;
create-config) mkdir -p "$configs" && : >"$configs/$2" ;;
esac
"""
)
SUDO_STUB = '#!/usr/bin/env bash\nexec "$@"\n'
STUBS = {
    "sudo": SUDO_STUB,
    "snapper": SNAPPER_STUB,
    "pacman": STUB,
    "dnf": STUB,
    "systemctl": STUB,
}


def fake_host(
    tmp: Path, distro: str, existing: tuple[str, ...] = ()
) -> tuple[dict[str, str], Path, Path]:
    root, bin_dir, log = tmp / "root", tmp / "bin", tmp / "log"
    (root / "etc/snapper/configs").mkdir(parents=True)
    (root / "etc/os-release").write_text(f"ID={distro}\n")
    for name in existing:
        (root / "etc/snapper/configs" / name).write_text("old\n")
    bin_dir.mkdir()
    for name, body in STUBS.items():
        (bin_dir / name).write_text(body)
        (bin_dir / name).chmod(0o755)
    log.touch()
    env = {
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "SNAPPER_ROOT": str(root),
        "FAKE_LOG": str(log),
    }
    return env, root, log


def run(env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(SCRIPT)], env=env, capture_output=True, text=True
    )


def test_arch_installs_snap_pac_and_grub_btrfs(tmp_path: Path) -> None:
    env, root, log = fake_host(tmp_path, "arch")
    assert run(env).returncode == 0
    calls = log.read_text().splitlines()
    assert (
        "pacman -S --needed --noconfirm snapper snap-pac grub-btrfs inotify-tools"
        in calls
    )
    assert "snapper -c root create-config /" in calls
    assert "snapper -c home create-config /home" in calls
    assert (
        "systemctl enable --now snapper-timeline.timer snapper-cleanup.timer grub-btrfsd.service"
        in calls
    )
    assert set_config_call("root") in calls
    assert set_config_call("home") in calls
    assert not (root / "etc/dnf").exists()


def test_fedora_uses_the_dnf5_actions_plugin(tmp_path: Path) -> None:
    env, root, log = fake_host(tmp_path, "fedora")
    assert run(env).returncode == 0
    calls = log.read_text().splitlines()
    assert "dnf install -y snapper libdnf5-plugin-actions" in calls
    assert (
        "systemctl enable --now snapper-timeline.timer snapper-cleanup.timer" in calls
    )
    actions = root / "etc/dnf/libdnf5-plugins/actions.d/snapper.actions"
    assert actions.read_text() == (REPO / "system/snapper/snapper.actions").read_text()


def test_dnf_snapshots_use_the_number_cleanup_algorithm() -> None:
    # snap-pac marks its pairs for number cleanup; without it dnf pairs are never pruned.
    text = (REPO / "system/snapper/snapper.actions").read_text()
    creates = [line for line in text.splitlines() if "snapper\\ create" in line]
    assert len(creates) == 2
    assert all("--cleanup-algorithm\\ number" in line for line in creates)


def test_rerun_skips_create_config_and_reapplies_settings(tmp_path: Path) -> None:
    env, _, log = fake_host(tmp_path, "arch", existing=("root", "home"))
    assert run(env).returncode == 0
    calls = log.read_text().splitlines()
    assert not any("create-config" in call for call in calls)
    assert set_config_call("home") in calls


def test_unregistered_snapshots_dir_stops_with_its_path(tmp_path: Path) -> None:
    env, root, log = fake_host(tmp_path, "arch")
    (root / "home/.snapshots").mkdir(parents=True)
    result = run(env)
    assert result.returncode != 0
    assert "/home/.snapshots exists" in result.stderr
    assert "create-config /home" not in log.read_text()


def test_unknown_distro_fails_before_changing_anything(tmp_path: Path) -> None:
    env, _, log = fake_host(tmp_path, "debian")
    result = run(env)
    assert result.returncode != 0
    assert "unsupported distro debian" in result.stderr
    assert log.read_text() == ""
