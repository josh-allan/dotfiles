"""Run worktree-purge against throwaway repos, with fake gh and lsof."""

import os
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "home/dot_local/bin/worktree-purge"


class Sandbox:
    def __init__(self, tmp: Path) -> None:
        home = tmp / "home"
        self.repo = home / "dev/project"
        self.tree = self.repo / ".worktrees/topic"
        # The script puts mise's shims first on PATH, so fakes there win.
        self.shims = home / ".local/share/mise/shims"
        self.shims.mkdir(parents=True)
        self.repo.mkdir(parents=True)
        self.variables = {
            "HOME": str(home),
            "PATH": os.environ["PATH"],
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "t",
            "GIT_AUTHOR_EMAIL": "t@example.com",
            "GIT_COMMITTER_NAME": "t",
            "GIT_COMMITTER_EMAIL": "t@example.com",
        }
        self.git(self.repo, "init", "-q", "-b", "main")
        (self.repo / ".gitignore").write_text(".worktrees/\nnode_modules/\ndocs/\n")
        self.commit(self.repo)
        self.git(self.repo, "worktree", "add", "-q", "-b", "topic", str(self.tree))
        self.commit(self.tree)
        self.fake("lsof", "echo n/somewhere/else")
        head = self.git(self.tree, "rev-parse", "HEAD")
        self.fake("gh", f'case "$*" in *"--state merged --head topic "*) echo {head} ;; esac')

    def git(self, cwd: Path, *args: str) -> str:
        done = subprocess.run(
            ["git", *args], cwd=cwd, env=self.variables, capture_output=True, text=True, check=True
        )
        return done.stdout.strip()

    def commit(self, cwd: Path) -> None:
        with (cwd / "file").open("a") as f:
            f.write("line\n")
        self.git(cwd, "add", "-A")
        self.git(cwd, "commit", "-q", "-m", "change")

    def fake(self, name: str, body: str) -> None:
        path = self.shims / name
        path.write_text(f"#!/bin/sh\n{body}\n")
        path.chmod(0o755)

    def run(self, *args: str) -> subprocess.CompletedProcess[str]:
        # macOS launchd finds bash 3.2 here.
        return subprocess.run(
            ["/bin/bash", str(SCRIPT), *args], env=self.variables, capture_output=True, text=True
        )


@pytest.fixture
def box(tmp_path: Path) -> Sandbox:
    return Sandbox(tmp_path.resolve())


def test_removes_a_merged_worktree_and_keeps_the_branch(box: Sandbox) -> None:
    (box.tree / "node_modules").mkdir()
    (box.tree / "node_modules/x").write_text("x")
    result = box.run()
    assert result.returncode == 0, result.stderr
    assert not box.tree.exists()
    assert (box.repo / "file").exists()
    assert "topic" in box.git(box.repo, "branch")


def test_dry_run_removes_nothing(box: Sandbox) -> None:
    result = box.run("--dry-run")
    assert f"would remove {box.tree}" in result.stdout
    assert box.tree.exists()


def test_unknown_option_removes_nothing(box: Sandbox) -> None:
    assert box.run("--dryrun").returncode == 2
    assert box.tree.exists()


def edit_file(box: Sandbox) -> None:
    (box.tree / "file").write_text("edited\n")


def add_untracked(box: Sandbox) -> None:
    (box.tree / "new").write_text("new\n")


def add_ignored(box: Sandbox) -> None:
    (box.tree / "docs").mkdir()
    (box.tree / "docs/plan.md").write_text("plan\n")


def commit_after_merge(box: Sandbox) -> None:
    box.commit(box.tree)


def no_pull_request(box: Sandbox) -> None:
    box.fake("gh", "exit 0")


def github_down(box: Sandbox) -> None:
    box.fake("gh", "exit 1")


def lock(box: Sandbox) -> None:
    box.git(box.repo, "worktree", "lock", str(box.tree))


def detach(box: Sandbox) -> None:
    box.git(box.tree, "checkout", "-q", "--detach")


def open_inside(box: Sandbox) -> None:
    box.fake("lsof", f"echo n{box.tree}/sub")


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (edit_file, "uncommitted changes"),
        (add_untracked, "uncommitted changes"),
        (add_ignored, "ignored files: docs/"),
        (commit_after_merge, "no merged pull request ends at its last commit"),
        (no_pull_request, "no merged pull request ends at its last commit"),
        (github_down, "could not ask GitHub"),
        (lock, "locked"),
        (detach, "not on a branch"),
        (open_inside, "in use"),
    ],
)
def test_keeps_a_worktree(box: Sandbox, change: Callable[[Sandbox], None], reason: str) -> None:
    change(box)
    result = box.run()
    assert result.returncode == 0, result.stderr
    assert box.tree.exists()
    assert f"kept {box.tree}: {reason}" in result.stdout


def test_removes_nothing_when_folders_in_use_are_unknown(box: Sandbox) -> None:
    box.fake("lsof", "exit 1")
    assert box.run().returncode == 1
    assert box.tree.exists()
