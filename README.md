# Mind & Hands for OpenCode

A two-agent setup for OpenCode: `mind` (the planning and review brain) orchestrates `hands` (the hands-on worker) through an implement → review-and-fix loop — one task at a time, fresh context every step.

## The idea

- **`mind`** — plans, architects, makes decisions, breaks work into tasks, and runs phase reviews. It never edits source code; its only writes are `docs/*`. It uses whatever model you select in opencode.
- **`hands`** — a subagent that does all the code work: implements one task, or reviews-and-fixes one change, runs the tests, and commits reviewed work. Fresh context per job, with its own (typically faster/cheaper) model.

## Quick Start

1. **Clone** the repo to a standalone directory:
   ```bash
   git clone <repo-url> ~/mind-hands
   cd ~/mind-hands
   ```

2. **Install**:
   ```bash
   ./install.sh
   ```
   Deploys agents and commands to `~/.config/opencode/`.

3. **In any project**, optionally run `/start` to scaffold the `docs/` structure and a `.tmp/` scratch dir.

4. **Talk to `mind`** (select it with Tab): "implement the next phase".

## How it works

### Division of labor

| | `mind` | `hands` |
|---|---|---|
| Mode | all (primary + invokable) | subagent only |
| Jobs | plan, architecture, decisions, orchestration, phase review | implement + review-and-fix per task |
| Writes | `docs/*` only | full codebase |
| Model | your selected opencode model | assigned via the model CLI |

### The development loop

Per task, run by `mind`:
1. **Implement** — spawn `hands` with exactly one task (no commit).
2. **Review-and-fix** — spawn a fresh `hands` to review that change, fix real problems directly, run the tests, and **commit** the task's work when solid.
3. **Fix / repeat** — more fix passes if the review finds real problems.
4. **Check off** — `mind` marks the task done in the task file and moves on.

Hard rules: one task per subagent, implement and review always separate, commits only at the review step. The task file is the ledger — every finished task is committed and checked off, so any run is resumable.

### Phase review

After all tasks in a phase are done, `mind` spawns a **fresh `mind`** (clean, uncontaminated context) to review the phase: it reads the diffs, runs the tests, judges spec compliance, correctness, quality, and safety — and **never fixes anything**. Its output is a new task file, `docs/tasks/phase-XX-fixes.md`, with fix tasks that then go through the normal per-task loop with `hands`. A clean phase produces "no fixes needed" and no file.

### Recursion

`hands` cannot spawn subagents (denied, plus opencode's `subagent_depth` default of 1). A spawned `mind` (phase reviewer) can't either. Hierarchy stays strictly two levels.

## Model CLI

```bash
./set-models.sh               # interactive picker
./set-models.sh hands flash   # substring search → applied if unique
./set-models.sh list          # assignments + available models
```

- Searches case-insensitively across **opencode-go**, **opencode free-tier**, and **z.ai** models (`zai`, `zai-coding-plan`).
- 1 match → applied; N matches → numbered menu; 0 matches → suggestions.
- `mind` always uses the model selected in opencode, so `./set-models.sh mind ...` is a no-op.
- Restart opencode after any change.

## Permissions & behavior

- **mind**: read/glob/grep; writes only under `docs/*`; bash limited to read-only git, test commands, and `date`; may spawn `hands`, fresh `mind`, `explore`, `general`.
- **hands**: full read/write/edit/bash with `git push*` denied; no task tool; no questions.
- Both: `external_directory: deny` (scratch files go to the in-repo `.tmp/`), `question` denied (clarifying questions are plain text), English by default, optional peak-hours pause via the project's `AGENTS.md` (`# Peak Hours` section; empty by default, `/start` offers to set it up).

## Optional docs structure

```
docs/
├── SPEC.md                    # Requirements / acceptance criteria
├── PLAN.md                    # Phased plan
├── tasks/
│   ├── phase-01.md            # Task checklist per phase
│   └── phase-01-fixes.md      # Fix tasks produced by a phase review
└── reviews/
    └── phase-01.md            # Review records
```

## Files

- `agents/mind.md`, `agents/hands.md` — agent definitions.
- `commands/start.md` — `/start` scaffolding command.
- `models.example` — tracked template for model assignments.
- `models` — gitignored, created by `install.sh`, updated by `set-models.sh`.
- `install.sh` — initial deployment.
- `set-models.sh` — model picker / CLI + deployer.

## Legacy

The previous single-agent (`loop`) and multi-agent ("Dark Factory") setups are preserved on the `dark-factory-roles` branch.
