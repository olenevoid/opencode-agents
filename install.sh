#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_DIR="${HOME}/.config/opencode"
MODELS_FILE="${SCRIPT_DIR}/models"

echo "=== Mind & Hands Installer ==="

# Ensure models file exists
if [ ! -f "$MODELS_FILE" ]; then
    echo "Creating models file from models.example..."
    cp "${SCRIPT_DIR}/models.example" "$MODELS_FILE"
fi

# Refresh the model list and deploy (non-interactive)
"${SCRIPT_DIR}/set-models.sh" deploy

echo "=== Done ==="
echo "Run '/start' in any project to scaffold the docs structure."
