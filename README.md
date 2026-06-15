# Dark Factory for OpenCode

A fully autonomous agent system for OpenCode that delegates work through specialized subagents. No manual intervention during the development loop.

## Quick Start

1. **Clone the repo** to a standalone directory (e.g., `~/dark-factory/`):
   ```bash
   git clone <repo-url> ~/dark-factory
   cd ~/dark-factory
   ```

2. **Install** the agents and commands:
   ```bash
   ./install.sh
   ```
   This copies `models.example` to `models` (if not present), populates the available model list, and deploys everything to `~/.config/opencode/`.

3. **In any project**, run the `/start` command to scaffold the Dark Factory structure:
   ```
   /start
   ```

4. **Talk to the agents**:
   - Select the **Spec Planner** or **Planner** directly to create specs and plans.
   - Switch to the **Orchestrator** to run the development loop.

## Updating Models

Edit the `models` file and run:
```bash
./set-models.sh
```

This preserves your assignments and updates the reference list of available `opencode-go` models.

## Architecture

### Agents

| Agent | Mode | Role |
|-------|------|------|
| **Orchestrator** | Primary | Conductor. Delegates all work. Never writes code or runs bash. |
| **Spec Planner** | All | Creates thorough specifications. Asks questions when user-invoked; executes when orchestrator-invoked. |
| **Planner** | All | Creates phased project plans. Same behavior as Spec Planner. |
| **Tasks Planner** | Subagent | Breaks one phase into a detailed task list (`docs/tasks/phase-XX.md`). |
| **Coder** | Subagent | Implements one task at a time. Runs tests, commits, checks off tasks. |
| **Reviewer** | Subagent | Strict read-only review. Reports findings by severity. |
| **Debugger** | Primary | User-selected debugger with full access for hard problems. |

### Workflow

1. **Setup**: `/start` scaffolds `docs/`, `AGENTS.md`, `SPEC.md`, `PLAN.md`.
2. **Spec/Plan**: User talks to Spec Planner or Planner directly to create specs and plans.
3. **Development Loop**: Orchestrator runs the loop:
   - Read next unchecked task → delegate to **Coder** → delegate to **Reviewer**.
   - If Critical issues: back to Coder.
   - If approved: next task.
4. **Phase Review**: After phase complete, Orchestrator gets a full review from Reviewer, writes it to `docs/reviews/phase-XX.md`, and presents a TLDR to the user.

### Project Docs Structure

```
docs/
├── SPEC.md           # Feature specification
├── PLAN.md           # Phased implementation plan
├── tasks/
│   ├── phase-01.md   # Detailed tasks for Phase 01
│   └── phase-02.md   # Detailed tasks for Phase 02
├── reviews/
│   └── phase-01.md   # Full review after Phase 01
└── sessions/
    └── 2024-01-15.md # Session summary
```

### Permissions Philosophy

- **Orchestrator**: Can only write to `docs/*`. No code edits, no bash.
- **Coder**: Can edit code, run tests, commit. No push, no dangerous bash.
- **Reviewer**: Read-only. No file edits, no writes.
- **Debugger**: Full access. User-selected, supervised.
- **No agent asks questions during the autonomous loop.**

## Files

- `agents/` — Agent definitions with `{{MODEL}}` placeholder.
- `commands/` — Custom commands (e.g., `/start`).
- `models.example` — Tracked template for model assignments.
- `models` — Gitignored, created by `install.sh`, updated by `set-models.sh`.
- `install.sh` — Initial deployment script.
- `set-models.sh` — Update models and redeploy agents.
