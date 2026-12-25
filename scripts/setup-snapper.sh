#!/usr/bin/env bash
# Usage: setup-snapper.sh
# snapper root and home configs with timeline and cleanup timers, plus package-manager
# snapshots: snap-pac on Arch, the dnf5 actions plugin on Fedora. Safe to rerun.
# SNAPPER_ROOT prefixes every written path (tests only).
set -euo pipefail

root="${SNAPPER_ROOT:-}"
src="$(cd "$(dirname "${BASH_SOURCE[0]}")/../system/snapper" && pwd)"
# shellcheck disable=SC1091  # the os-release path only exists on the target host
distro="$(. "$root/etc/os-release" && echo "$ID")"

case "$distro" in
arch) sudo pacman -S --needed --noconfirm snapper snap-pac grub-btrfs inotify-tools ;;
fedora) sudo dnf install -y snapper libdnf5-plugin-actions ;;
*)
	echo "setup-snapper: unsupported distro $distro" >&2
	exit 1
	;;
esac

# Settings go through set-config, not a file copy, so snapperd's cached config stays in step
# and the .snapshots ACL syncs at once.
settings() {
	local key value
	while IFS='=' read -r key value; do
		[[ -z $key || $key == \#* || $key == SUBVOLUME || $key == FSTYPE ]] && continue
		value="${value#\"}"
		printf '%s=%s\n' "$key" "${value%\"}"
	done <"$1"
}

for pair in root:/ home:/home; do
	name="${pair%%:*}" path="${pair#*:}"
	if ! sudo snapper -c "$name" get-config >/dev/null 2>&1; then
		snapshots="${path%/}/.snapshots"
		if [[ -e "$root$snapshots" ]]; then
			echo "setup-snapper: $snapshots exists but no '$name' config is registered; register it by hand" >&2
			exit 1
		fi
		sudo snapper -c "$name" create-config "$path"
	fi
	mapfile -t args < <(settings "$src/configs/$name")
	sudo snapper -c "$name" set-config "${args[@]}"
done

units=(snapper-timeline.timer snapper-cleanup.timer)
case "$distro" in
arch) units+=(grub-btrfsd.service) ;;
fedora) sudo install -D -m 644 "$src/snapper.actions" "$root/etc/dnf/libdnf5-plugins/actions.d/snapper.actions" ;;
esac
sudo systemctl enable --now "${units[@]}"
