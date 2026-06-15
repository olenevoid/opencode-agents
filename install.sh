#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_DIR="${HOME}/.config/opencode"
AGENTS_DIR="${CONFIG_DIR}/agents"
COMMANDS_DIR="${CONFIG_DIR}/commands"
MODELS_FILE="${SCRIPT_DIR}/models"

echo "=== Dark Factory Installer ==="

# Ensure models file exists
if [ ! -f "$MODELS_FILE" ]; then
    echo "Creating models file from models.example..."
    cp "${SCRIPT_DIR}/models.example" "$MODELS_FILE"
fi

# Run set-models.sh to populate model list and deploy
"${SCRIPT_DIR}/set-models.sh"

echo "=== Done ==="
echo "Run '/start' in any project to scaffold the Dark Factory."
