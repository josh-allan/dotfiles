#!/usr/bin/env bash
# Links ~/.config/vesktop/{settings.json,settings/settings.json,settings/quickCss.css}
# into the Vesktop roots that do not read ~/.config/vesktop: the macOS app and the Flatpak.
# The Flatpak sandbox cannot follow those links unless it can see ~/.config/vesktop and the
# chezmoi source directory they resolve to, so grant both with a user override.
set -euo pipefail

SRC_DIR="$HOME/.config/vesktop"
FLATPAK_APP=dev.vencord.Vesktop
FLATPAK_ROOT="$HOME/.var/app/$FLATPAK_APP/config/vesktop"
ROOTS=("$HOME/Library/Application Support/vesktop" "$FLATPAK_ROOT")
ENTRIES=(settings.json settings/settings.json settings/quickCss.css)

for name in "${ENTRIES[@]}"; do
    if [[ ! -e "$SRC_DIR/$name" ]]; then
        echo "vesktop-links: $SRC_DIR/$name not found"
        exit 1
    fi
done

link_entry() {
    local src="$SRC_DIR/$2" target="$1/$2"
    mkdir -p "$(dirname "$target")"
    if [[ -L "$target" ]]; then
        [[ "$(readlink "$target")" == "$src" ]] && return 0
        rm "$target"
    elif [[ -e "$target" ]]; then
        local backup
        backup="$target.bak.$(date +%Y%m%d%H%M%S)"
        echo "vesktop-links: backing up $target to $backup"
        mv "$target" "$backup"
    fi
    ln -s "$src" "$target"
    echo "vesktop-links: linked $target -> $src"
}

for root in "${ROOTS[@]}"; do
    [[ -d "$root" ]] || continue
    for name in "${ENTRIES[@]}"; do
        link_entry "$root" "$name"
    done
done

if [[ -d "$FLATPAK_ROOT" ]]; then
    real_dir="$(dirname "$(readlink -f "$SRC_DIR/settings.json")")"
    flatpak override --user --filesystem="$SRC_DIR" --filesystem="$real_dir" "$FLATPAK_APP"
fi
