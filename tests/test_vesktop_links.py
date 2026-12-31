"""Run the Vesktop link run script against a fake HOME."""

import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "home/.chezmoiscripts/run_after_46-vesktop-links.sh"
ENTRIES = ("settings.json", "settings/settings.json", "settings/quickCss.css")
MAC = "Library/Application Support/vesktop"
FLATPAK = ".var/app/dev.vencord.Vesktop/config/vesktop"


def fake_home(tmp: Path, *roots: str) -> tuple[dict[str, str], Path]:
    """Mirror chezmoi symlink mode: ~/.config/vesktop entries link into a repo checkout."""
    home = tmp / "home"
    src = home / ".config/vesktop"
    repo = home / ".dotfiles/home/dot_config/vesktop"
    for base in (src, repo):
        (base / "settings").mkdir(parents=True)
    for name in ENTRIES:
        (repo / name).write_text("{}\n")
        (src / name).symlink_to(repo / name)
    for root in roots:
        (home / root).mkdir(parents=True)
    bin_dir = tmp / "bin"
    bin_dir.mkdir()
    flatpak = bin_dir / "flatpak"
    flatpak.write_text(f'#!/bin/sh\necho "$*" >> {tmp / "flatpak.log"}\n')
    flatpak.chmod(0o755)
    return {"HOME": str(home), "PATH": f"{bin_dir}:/usr/bin:/bin"}, home


def flatpak_calls(home: Path) -> list[str]:
    log = home.parent / "flatpak.log"
    return log.read_text().splitlines() if log.exists() else []


def run(env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True)


def test_links_into_every_existing_root(tmp_path: Path) -> None:
    env, home = fake_home(tmp_path, MAC, FLATPAK)
    assert run(env).returncode == 0
    for root in (MAC, FLATPAK):
        for name in ENTRIES:
            assert (home / root / name).readlink() == home / ".config/vesktop" / name


def test_skips_roots_that_do_not_exist(tmp_path: Path) -> None:
    env, home = fake_home(tmp_path, FLATPAK)
    assert run(env).returncode == 0
    assert not (home / MAC).exists()
    assert (home / FLATPAK / "settings.json").is_symlink()


def test_no_roots_is_a_no_op(tmp_path: Path) -> None:
    env, _ = fake_home(tmp_path)
    assert run(env).returncode == 0


def test_backs_up_real_files_and_is_idempotent(tmp_path: Path) -> None:
    env, home = fake_home(tmp_path, FLATPAK)
    (home / FLATPAK / "settings").mkdir()
    (home / FLATPAK / "settings/settings.json").write_text("old\n")
    run(env)
    assert run(env).returncode == 0
    settings = home / FLATPAK / "settings"
    backups = [p for p in settings.iterdir() if ".bak." in p.name]
    assert [p.read_text() for p in backups] == ["old\n"]
    assert (settings / "settings.json").is_symlink()


def test_grants_flatpak_access_to_link_targets(tmp_path: Path) -> None:
    env, home = fake_home(tmp_path, FLATPAK)
    assert run(env).returncode == 0
    src, repo = home / ".config/vesktop", home / ".dotfiles/home/dot_config/vesktop"
    assert flatpak_calls(home) == [
        f"override --user --filesystem={src} --filesystem={repo} dev.vencord.Vesktop"
    ]


def test_no_flatpak_override_without_flatpak_root(tmp_path: Path) -> None:
    env, home = fake_home(tmp_path, MAC)
    assert run(env).returncode == 0
    assert flatpak_calls(home) == []


def test_fails_when_a_source_is_missing(tmp_path: Path) -> None:
    env, home = fake_home(tmp_path, FLATPAK)
    (home / ".config/vesktop/settings/quickCss.css").unlink()
    assert run(env).returncode == 1
