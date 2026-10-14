# Loop for OpenCode

A single self-delegating agent for OpenCode that runs the development loop by spawning fresh-context instances of itself — implement, review, repeat.

## The idea

Instead of a roster of role-specific agents (coder, reviewer, planner, …), there is one generalist agent called `loop`. At the top level it orchestrates work; for each task it spawns a fresh instance of itself to implement, another to review, and loops until the task is solid. Roles become the prompts it sends to each worker — not separate agent files.

## Quick Start

1. **Clone** the repo to a standalone directory:
   ```bash
   git clone <repo-url> ~/loop-agent
   cd ~/loop-agent
   ```

2. **Install** the agents and commands:
   ```bash
   ./install.sh
   ```
   This populates the available model list and deploys everything to `~/.config/opencode/`.

3. **In any project**, optionally run `/start` to scaffold the `docs/` structure and a `.tmp/` scratch dir:
   ```
   /start
   ```

4. **Talk to `loop`**: select it (Tab) and ask for work. Say "implement the next phase" and it runs the per-task loop.

## How it works

`loop` is `mode: all` — usable both as a primary agent and as a subagent. It declares **no `task` permission rule**, which gives a hard-bounded two-level hierarchy automatically:

- **As the primary agent** (you, via Tab): the `task` tool is enabled by default, so `loop` can spawn subagents.
- **As a spawned subagent**: OpenCode auto-injects `task: deny` into every child session, so a worker cannot spawn further subagents.

The orchestrator delegates; the workers just execute the one job they're handed and report back. Recursion is structurally bounded — no extra config needed.

### The development loop

The loop is **one task at a time, one fresh subagent per step**:

1. **Implement** — spawn a fresh instance of `loop` with a detailed prompt for exactly one task.
2. **Review** — spawn another fresh instance to check that task's change (it may fix issues directly).
3. **Fix / repeat** — fix and review again until the task is solid.
4. **Check off** the task and commit, then move to the next one.

Each step runs in its own subagent so it starts from a clean context — the whole point of the loop. A run covers all remaining unchecked tasks in the current task file.

### Companion subagents (optional)

Two thinner subagents with the same behavior but cheaper models ship **disabled by default**:

| Agent | Model |
|-------|-------|
| `loop-cheap` | `opencode-go/deepseek-v4-flash` (paid) |
| `loop-free` | `opencode/deepseek-v4-flash-free` (free) |

To enable one, uncomment its line in `models`, run `./set-models.sh`, then **restart opencode** (agents load at startup):

```
loop-cheap=opencode-go/deepseek-v4-flash
```

When disabled, the agent is removed from the Task tool, so `loop` can't invoke it. The built-in `explore` and `general` agents stay available for read-only research.

## Updating models

`loop` always inherits the global/session model. The `models` file maps agent names to models; run:
```bash
./set-models.sh
```
to redeploy. Restart opencode for changes to take effect.

## Permissions & behavior

- Full read/write/edit/bash access in every mode.
- `git push*` is denied — you push yourself.
- `external_directory: deny` — the agent cannot touch anything outside the repository; use the in-repo `.tmp/` for scratch.
- `question` is denied — the agent asks clarifying questions as **plain text**, not via a tool.
- Language is **English by default** (tell it to switch if you want another).
- **Peak-hours pause (optional)** — if the project's `AGENTS.md` has a `# Peak Hours` section (e.g. `Peak window: 18:00-22:00 local time`), the loop checks the clock before each task and pauses cleanly at a task boundary during the window. Empty by default; `/start` offers to set it up.
- No `task` rule → bounded two-level recursion (see above).

## Optional docs structure

`/start` scaffolds a lightweight coordination structure plus a gitignored `.tmp/`. Use it for multi-step work; ignore it for ad-hoc tasks.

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

- `agents/` — agent definitions (`loop.md`; `loop-cheap.md`, `loop-free.md` disabled by default).
- `commands/` — custom commands (`/start`).
- `models.example` — tracked template for model assignments.
- `models` — gitignored, created by `install.sh`, updated by `set-models.sh`.
- `install.sh` — initial deployment script.
- `set-models.sh` — update models and redeploy agents/commands.

## Legacy

The previous multi-agent "Dark Factory" (orchestrator + spec-planner/planner/tasks-planner + coder + reviewer + debugger) is preserved on the `dark-factory-roles` branch.
