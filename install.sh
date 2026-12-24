#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONF_FILE="${SCRIPT_DIR}/agents.conf"

if ! command -v python3 >/dev/null 2>&1; then
    echo "Error: python3 is required." >&2
    exit 1
fi

if [ ! -f "$CONF_FILE" ]; then
    echo "Creating agents.conf from agents.example..."
    cp "${SCRIPT_DIR}/agents.example" "$CONF_FILE"
fi

exec python3 "${SCRIPT_DIR}/agents.py" deploy "$@"
