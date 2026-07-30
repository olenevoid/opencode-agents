# Loop for OpenCode

A single self-delegating agent for OpenCode that runs the development loop by spawning fresh-context instances of itself — implement, review, repeat.

## The idea

Instead of a roster of role-specific agents (coder, reviewer, planner, …), there is one generalist agent called `loop`. At the top level it orchestrates work; for each unit of work it spawns a fresh instance of itself to implement, another to review, and loops until the work is solid. Roles become the prompts it sends to each worker — not separate agent files.

## Quick Start

1. **Clone** the repo to a standalone directory:
   ```bash
   git clone <repo-url> ~/loop-agent
   cd ~/loop-agent
   ```

2. **Install** the agent and commands:
   ```bash
   ./install.sh
   ```
   This populates the available model list and deploys everything to `~/.config/opencode/`.

3. **In any project**, optionally run `/start` to scaffold the `docs/` structure:
   ```
   /start
   ```

4. **Talk to `loop`**: select it (Tab) and ask for work. It spawns fresh-context instances of itself to implement and review.

## How it works

`loop` is `mode: all` — usable both as a primary agent and as a subagent. It declares **no `task` permission rule**, which gives a hard-bounded two-level hierarchy automatically:

- **As the primary agent** (you, via Tab): the `task` tool is enabled by default, so `loop` can spawn subagents.
- **As a spawned subagent**: OpenCode auto-injects `task: deny` into every child session, so a worker cannot spawn further subagents.

The orchestrator delegates; the workers just execute the one job they're handed and report back. Recursion is structurally bounded — no extra config needed.

### The development loop

For each unit of work:
1. **Implement** — spawn a fresh instance of `loop` with a detailed prompt.
2. **Review** — spawn another fresh instance to check the work (it may fix issues directly).
3. **Loop** — fix and review again until solid, then move on.

Each step runs in its own subagent so it starts from a clean context — the whole point of the loop.

### Companion subagents

Two thinner subagents with the same behavior but cheaper models are available for lighter work:

| Agent | Model | Use case |
|-------|-------|----------|
| `loop-cheap` | `opencode-go/deepseek-v4-flash` (paid) | Reviews, drafts, simple tasks |
| `loop-free` | `opencode/deepseek-v4-flash-free` (free) | Fast throwaway checks |

They are `mode: subagent` only (not selectable via Tab), but `loop` can invoke them via the Task tool. The orchestrator will pick the right one based on the task.

## Updating models

`loop` inherits the global/session model by default (it has no `model` field). To pin a specific model, edit the `models` file and run:
```bash
./set-models.sh
```

## Permissions

- Full read/write/edit/bash access in every mode.
- `git push*` is denied — you push yourself.
- No `task` rule → bounded two-level recursion (see above).

## Optional docs structure

`/start` scaffolds a lightweight coordination structure. Use it for multi-step work; ignore it for ad-hoc tasks.

```
docs/
├── SPEC.md            # Requirements / acceptance criteria
├── PLAN.md            # Phased plan
├── tasks/
│   └── phase-01.md    # Task checklist per phase
├── reviews/
│   └── phase-01.md    # Review records
└── sessions/
    └── 2024-01-15.md  # Session summaries
```

## Files

- `agents/` — agent definitions (`loop.md`, `loop-cheap.md`, `loop-free.md`).
- `commands/` — custom commands (`/start`).
- `models.example` — tracked template for model assignments.
- `models` — gitignored, created by `install.sh`, updated by `set-models.sh`.
- `install.sh` — initial deployment script.
- `set-models.sh` — update models and redeploy agents.

## Legacy

The previous multi-agent "Dark Factory" (orchestrator + spec-planner/planner/tasks-planner + coder + reviewer + debugger) is preserved on the `dark-factory-roles` branch.
