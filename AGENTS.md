# AGENTS.md - Dotfiles Repository Guide

Dotfiles managed by chezmoi in symlink mode. A gitignored `private/` checkout is a second
chezmoi source, applied after this one; its conventions live in `private/AGENTS.md`.

---

## Layout

| Path | Purpose |
|------|---------|
| `.chezmoiroot` | Points chezmoi at `home/`; everything else in the repo is not managed |
| `home/` | chezmoi source state: `dot_config/<tool>` → `~/.config/<tool>` |
| `home/.chezmoi.toml.tmpl` | Host prompt (asked once) and derived per-host data flags |
| `home/.chezmoiignore` | Gating by `.chezmoi.os` and host flags |
| `home/.chezmoiexternal.toml.tmpl` | git-repo externals (nvim config, go-git) |
| `home/.chezmoidata/theme.toml` | Single colour source (terminal, UI and syntax roles) for Ghostty, Rex, fish, bat/delta (`.chezmoitemplates/tmTheme.tmpl`) and Neovim; btop/fzf/lazygit/eza follow the terminal palette |
| `home/.chezmoiscripts/` | `run_` scripts: git hooks path, packages, system files, gpg import, 45: Zen profile links, 46: Vesktop links, `private/` pull and apply; 60–63: Rex settings, config reload, terminfo, skill setup (see `.chezmoitemplates/rex-bin.sh`); 64: loads the Rex done-chime launch agent; 66–67: load the weekly Podman cleanup and worktree purge agents (personal Macs) |
| `home/.linked/` | Directories linked whole via `symlink_` templates (chezmoi ignores dot-dirs in the source) (karabiner, zen) |
| `system/linux/`, `system/asahi/` | System files, deployed with `scripts/deploy-system-files.sh` |
| `packages/packages.json` + `packages/schema.json` | Platform packages and their field reference |
| `mise.toml` | `mise run` tasks and the CLI tools this repo needs |
| `home/dot_config/mise/config.toml` | Global mise config: CLI tools used in every directory |
| `private/` | Second chezmoi source (gitignored); see `private/AGENTS.md` |

---

## Host Data

`home/.chezmoi.toml.tmpl` prompts for `host` once (`promptStringOnce`) and derives flags.
Templates check flags, never host names:

| Flag | Meaning |
|------|---------|
| `work` / `opVault` | Work Mac; 1Password vault `Work` or `Personal` |
| `asahi`, `sunshine`, `hyprHost` | Linux host variants (hypr `host.*` selection, system files) |
| `server` | Arch server (`everythingcomputer`): group-writable umask, server package set. Its system files belong to the homelab repo (`mise run install-units` there) |
| `linger` | Enable `loginctl enable-linger` |
| `snapper` | Run `scripts/setup-snapper.sh`: snapper `root` and `home` configs, timers, package-transaction snapshots |
| `oled` | OLED display: Wayle bar overlays windows (`wayle-autohide` hides it, started from `hosts/josh-desktop.lua`) |
| `fetchSshKey` | Write `~/.ssh/id_ed25519` from 1Password if missing |
| `privatePkgs` | Packages the `private/` source applies on this host |
| `gitName`, `gitEmail`, `gitSigningKey` | Read from 1Password at init; kept or empty when op is not signed in (signing turns off with no key). Rerun `chezmoi init` to fill |

An unknown host gets the defaults: all flags false, `Personal` vault, default `privatePkgs`.
The OS always comes from `.chezmoi.os`. To add a machine-specific behaviour, add the host
name to the flag expressions in `.chezmoi.toml.tmpl`.

Fix a wrong value at its source: the template or `.chezmoi.toml.tmpl` (signing key, host
flags), never the rendered target file, which the next apply overwrites.

---

## Adding Files

1. Put the file under `home/` with chezmoi naming: `.foo` → `dot_foo`, a name starting
   with a chezmoi prefix (`private_`, `run_`, ...) → `literal_<name>`, a real `.tmpl` file →
   `<name>.tmpl.literal`. Or run `chezmoi add --follow <path>` and move it if needed.
2. OS- or host-specific? Add its target path to `home/.chezmoiignore` under the right gate.
3. Per-machine values? Make it a `.tmpl` and use host data. Secrets: `onepasswordRead`
   (pre-commit only allows `op://` in `home/**/*.tmpl`). Templates are copied, not linked.
4. App rewrites its config by replacing the file (breaks a symlink)? Put the directory in
   `home/.linked/<name>` and add `home/dot_config/symlink_<name>.tmpl`.
5. Belongs in `private/`? Follow `private/AGENTS.md`.
6. Check with `chezmoi diff` (agents: read-only commands only, subcommand first). The user runs `chezmoi apply`.

Agents may run only read-only chezmoi commands (CORE.md bans the writing ones): `status`,
`diff`, `verify`, `cat`, `execute-template`, `data`, `dump`, `managed`, `unmanaged`,
`ignored`, `source-path`, `target-path`, `doctor`, `cat-config`, `dump-config`,
`state dump|get|get-bucket|data`, `help`. Put the subcommand first
(`chezmoi diff --config …`); a command that starts with a flag is refused.

Executables in `home/` keep their git mode and are linked, so no `executable_` prefix.

---

## Scripts and Tasks

| Command | Purpose |
|---------|---------|
| `scripts/bootstrap.sh` | New machine via `curl \| bash`: git, HTTPS clone, mise, then `mise run bootstrap` |
| `mise run bootstrap` | install-tools → install-apps → `ensure-access.sh` (GitHub SSH required; warns if op is not signed in) → `chezmoi init --apply` |
| `mise run sync` / `diff` | `chezmoi apply` (user only) / `chezmoi diff` |
| `mise run store-gpg-key` | Upload the signing key to 1Password (`Git Signing Key (private)`) |
| `scripts/install-deps.sh` | Package-manager bootstrap (brew / yay / Fedora repos), git, jq, op, packages.json |
| `scripts/deploy-system-files.sh SRC TARGET` | sudo-copies git-tracked files only (never untracked snapshots like fstab) |

Run scripts use `bash`; anything handed to the user to type must be fish-compatible.
Python runs on mise's pinned interpreter (`mise exec -- python3`), never the system one.

---

## Packages

`packages/packages.json` holds `tools` and `apps`. Fields are documented in
`packages/schema.json` (`platforms`, `brew`, `pacman`, `dnf`, `aur`, `copr`,
`flatpak`, `cask`, `tap`, `arch`, `personal`, `server`). Entries marked `personal` are skipped on the
`work` host (`install-packages.py --skip-personal`). On the server (`--server`), `server: only`
entries are added and `server: skip` entries left out. A tool lives in a mise config **or** `packages.json`,
never both (`tests/test_mise.py`). Edits rerun the packages script on the next apply.

---

## Githooks

`core.hooksPath = .githooks`, set on every apply by `run_after_05-git-hooks`. Each hook ends with a managed beads block; leave it intact.

| Hook | Behavior |
|------|----------|
| pre-commit | Blocks `op://` outside `home/**/*.tmpl`, likely secrets, anything under `private/`; shellchecks staged `.sh` |
| pre-push | Pushes the `private/` repo first if it has unpushed commits |
| post-merge / post-rewrite | After `git pull` (merge or rebase), `pull-private` fast-forwards `private/`; a failure warns and never blocks the pull |
| post-checkout | Beads integration only; opencode regenerates in the private `run_after_40-opencode-bootstrap` |

---

## Tests

- `tests/test_mise.py`: `uvx pytest tests/test_mise.py` (needs Python 3.11+ for `tomllib`)
- `tests/test_keybindings.lua`: `lua tests/test_keybindings.lua .` (reads rex/hypr configs from `home/`)
- `tests/test_rex_scripts.py`: `uvx pytest tests/test_rex_scripts.py` (renders the Rex run scripts, runs them against fake `rex`/`defaults`/`pgrep`)
- `tests/test_rex_attention.lua`: `lua tests/test_rex_attention.lua .` (attention queue ordering in `home/dot_config/rex/attention.lua`)
- `tests/test_zen_profile.py`: `uvx pytest tests/test_zen_profile.py` (runs the Zen profile-link script against a fake profile tree)
- `tests/test_vesktop_links.py`: `uvx pytest tests/test_vesktop_links.py` (runs the Vesktop link script against a fake HOME)
- `tests/test_fish_prompt.py`: `uvx pytest tests/test_fish_prompt.py` (runs the fish prompt functions with `fish --no-config` against a fake HOME and throwaway repos, plus pty tests of the async diffstat and the vi mode caret)
- `tests/test_agent.py`: `uvx pytest tests/test_agent.py` (runs the `agent` fish function against fake `launchctl`/`systemctl`)
- `tests/test_apk.py`: `uvx pytest tests/test_apk.py` (runs the `apk` fish function against a fake `adb`)
- `tests/test_failed.py`: `uvx pytest tests/test_failed.py` (runs the `failed` fish function against fake `systemctl`/`journalctl`)
- `tests/test_bdmigrate.py`: `uvx pytest tests/test_bdmigrate.py` (runs the `bdmigrate` fish function against a fake `bd`)
- `tests/test_rnvim.py`: `uvx pytest tests/test_rnvim.py` (runs the `rnvim` fish function against a fake `ssh`)
- `tests/test_chezmoi_diff_pager.py`: `uvx pytest tests/test_chezmoi_diff_pager.py` (runs chezmoi's diff pager against fake `rex`/`delta`, with a stand-in chezmoi holding a prompt open)
- `tests/test_wayle_autohide.py`: `uvx pytest tests/test_wayle_autohide.py` (runs `wayle-autohide` against fake `hyprctl`/`nc`/`wayle`: top-edge hover, workspace peek, retry, exit on socket close)
- `tests/test_theme.py`: `uvx pytest tests/test_theme.py` (renders every template that reads theme.toml, loads the fish theme with `fish_config`, parses the TextMate theme, runs the btop modify script)
- `tests/test_worktree_purge.py`: `uvx pytest tests/test_worktree_purge.py` (runs `worktree-purge` on throwaway repos with fake `gh`/`lsof`)
- Shell: `shellcheck` every script; render `run_` templates with
  `chezmoi execute-template < file | shellcheck -s bash -`
