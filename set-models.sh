#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_DIR="${HOME}/.config/opencode"
AGENTS_DIR="${CONFIG_DIR}/agents"
COMMANDS_DIR="${CONFIG_DIR}/commands"
MODELS_FILE="${SCRIPT_DIR}/models"

echo "=== Dark Factory Model Updater ==="

if [ ! -f "$MODELS_FILE" ]; then
    echo "Error: models file not found."
    echo "Run ./install.sh first to create it from models.example."
    exit 1
fi

# Extract agent assignments (everything before the separator)
ASSIGNMENTS=$(sed -n '/^# ===/,$p' "$MODELS_FILE" | sed -n '1p')
if [ -z "$ASSIGNMENTS" ]; then
    # No separator found, use the whole file as assignments
    ASSIGNMENTS=$(cat "$MODELS_FILE")
    MODEL_LIST=""
else
    # Extract assignments (lines before the separator)
    ASSIGNMENTS=$(sed -n '1,/^# ===/p' "$MODELS_FILE" | sed '$d')
    MODEL_LIST=$(sed -n '/^# ===/,$p' "$MODELS_FILE")
fi

# Parse available models from cache
MODELS_JSON="${HOME}/.cache/opencode/models.json"
if [ -f "$MODELS_JSON" ]; then
    echo "Fetching available models..."
    AVAILABLE=$(python3 -c "
import json
try:
    with open('$MODELS_JSON') as f:
        data = json.load(f)

    # All opencode-go models
    go_models = data.get('opencode-go', {}).get('models', {})
    for k in sorted(go_models.keys()):
        print(f'opencode-go/{k}')

    # Free models from opencode provider
    opencode_models = data.get('opencode', {}).get('models', {})
    free_models = [k for k in opencode_models if k.endswith('-free')]
    for k in sorted(free_models):
        print(f'opencode/{k}')
except Exception as e:
    print(f'Error: {e}')
" 2>/dev/null || echo "")
    
    if [ -n "$AVAILABLE" ]; then
        echo "Found $(echo "$AVAILABLE" | wc -l) models."
    else
        echo "Warning: Could not parse models.json. Keeping existing list."
        AVAILABLE=$(echo "$MODEL_LIST" | grep "^opencode" || true)
    fi
else
    echo "Warning: models.json not found at ~/.cache/opencode/models.json"
    echo "Keeping existing model list."
    AVAILABLE=$(echo "$MODEL_LIST" | grep "^opencode" || true)
fi

# Rebuild the models file
{
    echo "$ASSIGNMENTS"
    echo ""
    echo "# =============================================================================="
    echo "# Available models (auto-updated by set-models.sh)"
    echo "# These are for reference only. Copy a line above to change an agent."
    echo "# =============================================================================="
    echo "$AVAILABLE"
} > "$MODELS_FILE"

echo ""
echo "=== Current Agent Assignments ==="
grep "^[^#]\+=" "$MODELS_FILE" | head -20

echo ""
echo "=== Deploying Agents ==="

# Create directories
mkdir -p "$AGENTS_DIR" "$COMMANDS_DIR"

# Clean old agents
rm -f "${AGENTS_DIR}"/*.md

# Deploy agents with model substitution
for agent_file in "${SCRIPT_DIR}/agents"/*.md; do
    agent_name=$(basename "$agent_file" .md)
    model=$(grep "^${agent_name}=" "$MODELS_FILE" | cut -d'=' -f2 | tr -d ' ')
    
    if [ -n "$model" ]; then
        sed "s|{{MODEL}}|${model}|g" "$agent_file" > "${AGENTS_DIR}/${agent_name}.md"
        echo "  ${agent_name} → ${model}"
    else
        cp "$agent_file" "${AGENTS_DIR}/${agent_name}.md"
        echo "  ${agent_name} → (no model assigned, copied as-is)"
    fi
done

# Deploy commands
cp "${SCRIPT_DIR}/commands"/*.md "${COMMANDS_DIR}/"
echo "  commands deployed"

echo ""
echo "=== Done ==="
echo "Agents installed to ${AGENTS_DIR}"
echo "Commands installed to ${COMMANDS_DIR}"
