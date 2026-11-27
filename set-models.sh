#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_DIR="${HOME}/.config/opencode"
AGENTS_DIR="${CONFIG_DIR}/agents"
COMMANDS_DIR="${CONFIG_DIR}/commands"
MODELS_FILE="${SCRIPT_DIR}/models"
AGENTS_SOURCE="${SCRIPT_DIR}/agents"
COMMANDS_SOURCE="${SCRIPT_DIR}/commands"

# The only agent with an assignable model. `mind` always uses the model
# selected in opencode, so there is nothing to assign for it.
ASSIGNABLE="hands"

if [ ! -f "$MODELS_FILE" ]; then
    echo "Error: models file not found. Run ./install.sh first."
    exit 1
fi

# --- Available models: opencode-go subscription, opencode free tier, z.ai plans ---
MODELS_JSON="${HOME}/.cache/opencode/models.json"
AVAILABLE=$(python3 - "$MODELS_JSON" <<'PYEOF'
import json, sys
try:
    with open(sys.argv[1]) as f:
        data = json.load(f)
except Exception:
    sys.exit(0)
out = []
go = data.get('opencode-go', {}).get('models', {})
out += ['opencode-go/%s' % k for k in sorted(go)]
op = data.get('opencode', {}).get('models', {})
out += ['opencode/%s' % k for k in sorted(op) if k.endswith('-free')]
for prov in sorted(data):
    if prov.startswith('zai'):
        out += ['%s/%s' % (prov, k) for k in sorted(data[prov].get('models', {}))]
print('\n'.join(out))
PYEOF
)
if [ -z "$AVAILABLE" ]; then
    echo "Warning: could not load models.json — using the reference list from the models file."
    AVAILABLE=$(sed -n '/^# ===/,$p' "$MODELS_FILE" | grep -E '^(opencode|zai)' || true)
fi
if [ -z "$AVAILABLE" ]; then
    echo "Error: no available models found. Run 'opencode models --refresh' and retry."
    exit 1
fi

header_and_assignments() {
    HEADER=$(awk '{ if ($0 !~ /^#/ && $0 !~ /^[[:space:]]*$/) exit; print }' "$MODELS_FILE")
    ASSIGNMENTS=$(grep -E '^[a-zA-Z][a-zA-Z0-9_-]+=' "$MODELS_FILE" || true)
}

current_model() {
    grep "^${ASSIGNABLE}=" "$MODELS_FILE" | cut -d'=' -f2- || true
}

numbered() {  # $1 = list
    printf '%s\n' "$1" | awk '{printf "  %d) %s\n", NR, $0}'
}

write_models() {  # $1 = assignments block
    {
        echo "$HEADER"
        echo ""
        echo "$1"
        echo ""
        echo "# =============================================================================="
        echo "# Available models (auto-updated; reference only)"
        echo "# =============================================================================="
        echo "$AVAILABLE"
    } > "$MODELS_FILE"
}

set_model() {  # $1 = full model id
    local model="$1" rest
    rest=$(printf '%s\n' "$ASSIGNMENTS" | grep -v "^${ASSIGNABLE}=" || true)
    if [ -n "$rest" ]; then
        ASSIGNMENTS="${rest}
${ASSIGNABLE}=${model}"
    else
        ASSIGNMENTS="${ASSIGNABLE}=${model}"
    fi
    write_models "$ASSIGNMENTS"
}

deploy() {
    echo ""
    echo "=== Deploying ==="
    mkdir -p "$AGENTS_DIR" "$COMMANDS_DIR"
    rm -f "${AGENTS_DIR}"/*.md
    local agent_file name model
    for agent_file in "${AGENTS_SOURCE}"/*.md; do
        name=$(basename "$agent_file" .md)
        if grep -q '{{MODEL}}' "$agent_file"; then
            model=$(grep "^${name}=" "$MODELS_FILE" | cut -d'=' -f2- || true)
            if [ -n "$model" ]; then
                sed "s|{{MODEL}}|${model}|g" "$agent_file" > "${AGENTS_DIR}/${name}.md"
                echo "  ${name} → ${model}"
            else
                echo "  ${name} → SKIPPED (assign a model first: ./set-models.sh ${name} <model>)"
            fi
        else
            cp "$agent_file" "${AGENTS_DIR}/${name}.md"
            echo "  ${name} → (uses the model selected in opencode)"
        fi
    done
    rm -f "${COMMANDS_DIR}"/*.md
    cp "${COMMANDS_SOURCE}"/*.md "${COMMANDS_DIR}/"
    echo "  commands deployed"
    echo ""
    echo "Done. Restart opencode to apply."
}

pick() {  # $1 = list → echoes selection; returns 1 on cancel
    local count num
    count=$(printf '%s\n' "$1" | grep -c .)
    numbered "$1"
    printf "Pick 1-%s (Enter to cancel): " "$count"
    read -r num
    [ -z "$num" ] && return 1
    case "$num" in *[!0-9]*) echo "Not a number."; return 1 ;; esac
    if [ "$num" -lt 1 ] || [ "$num" -gt "$count" ]; then
        echo "Out of range."
        return 1
    fi
    printf '%s\n' "$1" | sed -n "${num}p"
}

resolve() {  # $1 = search substring
    local matches count choice
    matches=$(printf '%s\n' "$AVAILABLE" | grep -iF -- "$1" || true)
    count=$(printf '%s\n' "$matches" | grep -c . || true)
    if [ "$count" -eq 0 ]; then
        echo "No model matches \"$1\". Some available models:"
        printf '%s\n' "$AVAILABLE" | head -10 | sed 's/^/  /'
        echo "Run 'opencode models --refresh' if the list seems stale."
        return 1
    fi
    if [ "$count" -eq 1 ]; then
        choice="$matches"
    else
        echo "Multiple matches for \"$1\":"
        choice=$(pick "$matches") || return 1
        [ -z "$choice" ] && return 1
    fi
    echo "Selected: $choice"
    set_model "$choice"
    deploy
}

interactive() {
    local current input choice count
    current=$(current_model)
    echo "=== Model picker ==="
    echo "Current ${ASSIGNABLE} model: ${current:-(none — required)}"
    echo "Type a number to pick from the full list, a search substring to filter,"
    echo "or press Enter to keep the current model."
    read -r input
    [ -z "$input" ] && echo "Kept: ${current:-(none)}" && return 0
    case "$input" in
        *[!0-9]*)
            resolve "$input"
            ;;
        *)
            count=$(printf '%s\n' "$AVAILABLE" | grep -c .)
            if [ "$input" -ge 1 ] && [ "$input" -le "$count" ]; then
                choice=$(printf '%s\n' "$AVAILABLE" | sed -n "${input}p")
                echo "Selected: $choice"
                set_model "$choice"
                deploy
            else
                echo "Out of range."
                return 1
            fi
            ;;
    esac
}

header_and_assignments
case "${1:-}" in
    list)
        echo "Assignments:"
        grep -E '^[a-zA-Z][a-zA-Z0-9_-]+=' "$MODELS_FILE" | sed 's/^/  /' || true
        echo "  (mind always uses the model selected in opencode)"
        echo ""
        echo "Available models:"
        numbered "$AVAILABLE"
        ;;
    mind)
        echo "mind always uses the model selected in opencode — nothing to assign."
        ;;
    deploy)
        deploy
        ;;
    hands)
        if [ -n "${2:-}" ]; then resolve "$2"; else interactive; fi
        ;;
    '')
        interactive
        ;;
    *)
        echo "note: '$1' is not an agent with an assignable model — treating it as a model search for ${ASSIGNABLE}."
        resolve "$1"
        ;;
esac
