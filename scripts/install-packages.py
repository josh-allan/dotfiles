#!/usr/bin/env python3
"""
Reads packages.json and installs packages for the current platform.
Usage: python3 install-packages.py [--platform macos|arch|fedora] [--dry-run] [--skip-personal] [--server]
"""
import json
import os
import shutil
import subprocess
import sys
import argparse


def detect_platform():
    if sys.platform == "darwin":
        return "macos"
    if os.path.exists("/etc/arch-release"):
        return "arch"
    if os.path.exists("/etc/os-release"):
        with open("/etc/os-release") as f:
            content = f.read()
        # Arch Linux ARM (Asahi, ALARM) uses ID=archarm / ID_LIKE=arch
        if any(tok in content for tok in ("ID=arch", "ID_LIKE=arch")):
            return "arch"
        if "ID=fedora" in content or "ID_LIKE=fedora" in content:
            return "fedora"
    return "unknown"


def run(cmd, dry_run=False, *, capture_on_fail=True):
    print("  + " + " ".join(cmd))
    if not dry_run:
        result = subprocess.run(cmd, capture_output=capture_on_fail, text=True)
        if result.returncode != 0:
            print(f"[ERROR] Command failed (exit {result.returncode})", file=sys.stderr)
            if result.stdout:
                print("[stdout]", file=sys.stderr)
                sys.stderr.write(result.stdout)
            if result.stderr:
                print("[stderr]", file=sys.stderr)
                sys.stderr.write(result.stderr)
            result.check_returncode()


def load_packages():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(script_dir, "..", "packages", "packages.json")
    with open(path) as f:
        return json.load(f)


def applies_to(entry, platform):
    return platform in entry.get("platforms", ["macos", "arch", "fedora"])


def install_macos(tools, apps, dry_run):
    if not shutil.which("brew"):
        print("[ERROR] brew not found -- run install-deps.sh to install Homebrew first")
        sys.exit(1)

    taps = {app["tap"] for app in apps if "tap" in app and applies_to(app, "macos")}
    for tap in sorted(taps):
        run(["brew", "tap", tap], dry_run)

    formulae = [
        t.get("brew", t["name"])
        for t in tools
        if applies_to(t, "macos")
    ]
    failed = []
    for pkg in formulae:
        print(f"\n[package] {pkg}")
        try:
            run(["brew", "install", pkg], dry_run)
        except subprocess.CalledProcessError:
            failed.append(pkg)
            print(f"[WARNING] Failed to install {pkg} -- continuing", file=sys.stderr)

    casks = [
        a.get("brew", a["name"])
        for a in apps
        if applies_to(a, "macos") and a.get("cask", False)
    ]
    for pkg in casks:
        print(f"\n[package] {pkg} (cask)")
        try:
            run(["brew", "install", "--cask", pkg], dry_run)
        except subprocess.CalledProcessError:
            failed.append(pkg)
            print(f"[WARNING] Failed to install {pkg} -- continuing", file=sys.stderr)

    regular_apps = [
        a.get("brew", a["name"])
        for a in apps
        if applies_to(a, "macos") and not a.get("cask", False)
    ]
    for pkg in regular_apps:
        print(f"\n[package] {pkg}")
        try:
            run(["brew", "install", pkg], dry_run)
        except subprocess.CalledProcessError:
            failed.append(pkg)
            print(f"[WARNING] Failed to install {pkg} -- continuing", file=sys.stderr)

    if failed:
        print(f"\n[WARNING] {len(failed)} package(s) failed: {', '.join(failed)}", file=sys.stderr)


def install_arch(tools, apps, dry_run):
    has_yay = bool(shutil.which("yay"))

    pacman_pkgs = []
    yay_pkgs = []

    for entry in tools + apps:
        if not applies_to(entry, "arch"):
            continue
        pkg = entry.get("pacman", entry["name"])
        if entry.get("aur", False):
            yay_pkgs.append(pkg)
        else:
            pacman_pkgs.append(pkg)

    failed = []
    for pkg in pacman_pkgs:
        print(f"\n[package] {pkg}")
        try:
            run(["sudo", "pacman", "-S", "--needed", "--noconfirm", pkg], dry_run)
        except subprocess.CalledProcessError:
            failed.append(pkg)
            print(f"[WARNING] pacman: {pkg} not found -- skipping", file=sys.stderr)

    if yay_pkgs and not has_yay:
        # Not an error: some Arch hosts deliberately run without an AUR helper.
        print(f"[WARNING] yay not found -- skipping AUR packages: {', '.join(yay_pkgs)}", file=sys.stderr)
        failed.extend(yay_pkgs)
    elif yay_pkgs:
        for pkg in yay_pkgs:
            print(f"\n[package] {pkg} (aur)")
            try:
                run(["yay", "-S", "--needed", "--noconfirm", pkg], dry_run)
            except subprocess.CalledProcessError:
                failed.append(pkg)
                print(f"[WARNING] yay: {pkg} failed -- skipping", file=sys.stderr)

    if failed:
        print(f"\n[WARNING] {len(failed)} package(s) skipped: {', '.join(failed)}", file=sys.stderr)


def install_fedora(tools, apps, dry_run):
    coprs = set()
    dnf_pkgs = []
    flatpaks = []

    for entry in tools + apps:
        if not applies_to(entry, "fedora"):
            continue
        # Flathub apps bypass dnf entirely.
        if entry.get("flatpak"):
            flatpaks.append(entry["flatpak"])
            continue
        if entry.get("copr"):
            coprs.add(entry["copr"])
        dnf_pkgs.append(entry.get("dnf", entry["name"]))

    # Enable each COPR once before installing anything from it.
    # A COPR that lacks a chroot for this release/arch fails to enable; warn and
    # let its packages fail individually at install time instead of aborting.
    failed = []
    for slug in sorted(coprs):
        try:
            run(["sudo", "dnf", "-y", "copr", "enable", slug], dry_run)
        except subprocess.CalledProcessError:
            failed.append(f"copr:{slug}")
            print(f"[WARNING] copr: {slug} could not be enabled -- skipping", file=sys.stderr)

    for pkg in dnf_pkgs:
        print(f"\n[package] {pkg}")
        try:
            run(["sudo", "dnf", "install", "-y", pkg], dry_run)
        except subprocess.CalledProcessError:
            failed.append(pkg)
            print(f"[WARNING] dnf: {pkg} failed -- skipping", file=sys.stderr)

    if flatpaks:
        if not shutil.which("flatpak"):
            print("[ERROR] flatpak not found -- run install-deps.sh to set up Flathub first")
            sys.exit(1)
        for app in flatpaks:
            print(f"\n[package] {app} (flatpak)")
            try:
                run(["flatpak", "install", "-y", "flathub", app], dry_run)
            except subprocess.CalledProcessError:
                failed.append(app)
                print(f"[WARNING] flatpak: {app} failed -- skipping", file=sys.stderr)

    if failed:
        print(f"\n[WARNING] {len(failed)} package(s) skipped: {', '.join(failed)}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--platform", choices=["macos", "arch", "fedora"])
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--skip-personal", action="store_true",
                        help="leave out entries marked personal (the work Mac)")
    parser.add_argument("--server", action="store_true",
                        help="add entries marked server: only, leave out server: skip")
    args = parser.parse_args()

    plat = args.platform or detect_platform()
    if plat == "unknown":
        print("[ERROR] Could not detect platform. Use --platform macos|arch")
        sys.exit(1)

    print(f"[packages] platform: {plat}" + (" (dry-run)" if args.dry_run else ""))

    data = load_packages()
    tools = data.get("tools", [])
    apps = data.get("apps", [])
    if args.skip_personal:
        tools = [t for t in tools if not t.get("personal", False)]
        apps = [a for a in apps if not a.get("personal", False)]
    left_out = "skip" if args.server else "only"
    tools = [t for t in tools if t.get("server") != left_out]
    apps = [a for a in apps if a.get("server") != left_out]

    if plat == "macos":
        install_macos(tools, apps, args.dry_run)
    elif plat == "arch":
        install_arch(tools, apps, args.dry_run)
    elif plat == "fedora":
        install_fedora(tools, apps, args.dry_run)


if __name__ == "__main__":
    main()
