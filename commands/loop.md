---
description: Run the development loop on the latest task file
agent: loop
---

Run the development loop on the most recent task file (resolved automatically):

!`ls -td docs/tasks/*.md 2>/dev/null | head -1`

Arguments: $ARGUMENTS

Parse these optional flags (valid agents: `loop`, `loop-cheap`, `loop-free`):
- `--subs=<agent>`      — use this agent for ALL tasks (both implement and review).
                          Takes precedence: when given, ignore `--coder` and `--reviewer`.
- `--coder=<agent>`     — agent for the implement step. Default `loop`. Ignored if `--subs` set.
- `--reviewer=<agent>`  — agent for the review step (fresh context). Default `loop`. Ignored if `--subs` set.
- `--tasks=<n>`         — do the next `n` unchecked tasks then stop; all when omitted.

Behavior:
1. Read the resolved task file; find the next unchecked `- [ ]` items.
2. Resolve the active agents:
   - if `--subs` is set → implementer and reviewer both = `--subs`;
   - else → implementer = `--coder` (default `loop`), reviewer = `--reviewer` (default `loop`).
3. For each task: spawn the implementer → spawn the reviewer (fresh context) →
   on real problems, one fix pass, then re-review until solid.
4. Stop when `--tasks` is reached or no unchecked tasks remain.
5. Report one-line status per task, then a short summary.

When you spawn subagents, each spawned subagent starts with a clean context and will not delegate
further, so it MUST receive everything it needs in that single prompt. Always include:
- the exact job (implement this task / review this change),
- the files to read and the files to create/modify,
- the acceptance criteria or the review checklist,
- the relevant task/spec context or a pointer to where it lives,
- and exactly what to report back (diff summary, test results, findings by severity).
Do not assume the subagent can recover context on its own — put it in the prompt.