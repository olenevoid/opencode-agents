#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONF_FILE="${SCRIPT_DIR}/agents.conf"
LAUNCHER_MARK="# installed by opencode-agents"

if [ "${BASH_SOURCE[0]}" = "$0" ]; then
    if ! command -v python3 >/dev/null 2>&1; then
        echo "Error: python3 is required." >&2
        exit 1
    fi

    if [ ! -f "$CONF_FILE" ]; then
        echo "Creating agents.conf from agents.example..."
        cp "${SCRIPT_DIR}/agents.example" "$CONF_FILE"
    fi

    python3 "${SCRIPT_DIR}/agents.py" deploy "$@"
fi

launcher_content() {
    local agents_py quoted
    agents_py="${SCRIPT_DIR}/agents.py"
    quoted="$(printf '%q' "$agents_py")"
    printf '%s\n' '#!/bin/bash' "$LAUNCHER_MARK" "exec python3 ${quoted} \"\$@\""
}

can_write_launcher() {
    local target="$1" answer
    if [ ! -e "$target" ]; then
        return 0
    fi
    if grep -qF "$LAUNCHER_MARK" "$target" 2>/dev/null; then
        return 0
    fi
    read -r -p "$target exists and was not installed by opencode-agents. Replace it? [y/N] " answer || return 1
    case "$answer" in
        y|Y|yes|YES) return 0 ;;
        *) return 1 ;;
    esac
}

install_local_launcher() {
    local dir="$HOME/.local/bin"
    local target="$dir/opencode-agents"
    local tmp
    if ! mkdir -p "$dir"; then
        echo "Error: could not create $dir." >&2
        return 1
    fi
    if ! tmp="$(mktemp "${dir}/.opencode-agents.XXXXXX")"; then
        echo "Error: could not create a temporary file in $dir." >&2
        return 1
    fi
    if [ -d "$target" ]; then
        rm -f "$tmp"
        echo "Error: $target is a directory." >&2
        return 1
    fi
    if ! launcher_content > "$tmp" || ! chmod +x "$tmp" || ! mv -f "$tmp" "$target"; then
        rm -f "$tmp"
        echo "Error: could not install $target." >&2
        return 1
    fi
    echo "Installed $target"
}

install_system_launcher() {
    local target="/usr/local/bin/opencode-agents"
    local tmp
    if ! tmp="$(mktemp)"; then
        echo "Error: could not create a temporary file." >&2
        return 1
    fi
    if ! launcher_content > "$tmp"; then
        rm -f "$tmp"
        echo "Error: could not write the launcher." >&2
        return 1
    fi
    if sudo install -m 0755 "$tmp" "$target"; then
        rm -f "$tmp"
        echo "Installed $target"
    else
        rm -f "$tmp"
        echo "Error: could not install $target." >&2
        return 1
    fi
}

ensure_path() {
    local dir="$1"
    local line="export PATH=\"${dir}:\$PATH\""
    local profile="${HOME}/.profile"
    case ":${PATH}:" in
        *":${dir}:"*) return 0 ;;
    esac
    if [ -f "$profile" ] && grep -qF "$line" "$profile"; then
        echo "$dir is already added to PATH in $profile. Open a new terminal to use opencode-agents."
        return 0
    fi
    if [ -s "$profile" ] && [ -n "$(tail -c 1 "$profile")" ]; then
        printf '\n' >> "$profile"
    fi
    if ! printf '%s\n' "$line" >> "$profile"; then
        echo "Error: could not add $dir to PATH in $profile." >&2
        return 1
    fi
    echo "Added $dir to PATH in $profile. Open a new terminal to use opencode-agents."
}

add_launcher() {
    if [ ! -t 0 ]; then
        echo "No terminal: skipped adding the opencode-agents launcher."
        return 0
    fi

    local answer system=0 dir target
    if ! read -r -p "Add the opencode-agents command to your PATH? [y/N] " answer; then
        answer=""
    fi
    case "$answer" in
        y|Y|yes|YES) ;;
        *) echo "Skipped the opencode-agents launcher."; return 0 ;;
    esac

    if ! read -r -p "Install for every user in /usr/local/bin (uses sudo)? [y/N] " answer; then
        echo "Skipped the opencode-agents launcher."
        return 0
    fi
    case "$answer" in
        y|Y|yes|YES) system=1 ;;
    esac

    if [ "$system" -eq 1 ]; then
        dir="/usr/local/bin"
    else
        dir="$HOME/.local/bin"
    fi
    target="$dir/opencode-agents"

    if ! can_write_launcher "$target"; then
        echo "Left the existing $target untouched."
        return 0
    fi

    if [ "$system" -eq 1 ]; then
        install_system_launcher || return 1
    else
        install_local_launcher || return 1
    fi

    ensure_path "$dir" || return 1

    verify_launcher "$target"
    echo "The launcher points at this clone: rerun install.sh after moving it."
}

real_path() {
    python3 -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$1"
}

verify_launcher() {
    local target="$1" found found_real target_real target_dir
    found="$(bash -lc 'command -v opencode-agents' 2>/dev/null || true)"
    if [ -z "$found" ]; then
        echo "Could not find opencode-agents in a login shell yet."
        return 0
    fi
    found_real="$(real_path "$found")"
    target_real="$(real_path "$target")"
    if [ "$found_real" = "$target_real" ]; then
        echo "Verified: opencode-agents -> $found"
        return 0
    fi
    target_dir="${target%/*}"
    echo "Warning: installed $target, but $found comes first on the PATH and shadows the new launcher." >&2
    echo "Remove or rename $found, or put $target_dir first in the PATH." >&2
}

if [ "${BASH_SOURCE[0]}" = "$0" ]; then
    add_launcher
fi
