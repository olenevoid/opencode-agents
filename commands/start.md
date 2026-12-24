---
description: Initialize a project for mind
agent: mind
---

Create the optional coordination structure in the current directory. This is scaffolding only: write no project code. Skip only a step whose condition is not met or a file that already exists.

1. Create `docs/` with `tasks/` as its only subdirectory.
2. Create `docs/SPEC.md` with the header "# Specification" and a placeholder section.
3. Create `docs/PLAN.md` with the header "# Plan" and a placeholder section.
4. Create `AGENTS.md` in the project root with these sections:
   - `# Project Info` — Tech stack, Build command, Test command, Lint command.
   - `# Workflow`:
     ```
     Discuss first. No code changes until I explicitly say to implement. A question, an idea or a bug report gets an answer and a plan, never a patch. A "yes" or "go ahead" to a change you just proposed counts as a go, for that change only.

     When `mind` is available, implementation starts only on an explicit go. `mind` works through the task files in `docs/tasks/` one task at a time, each task implemented and reviewed by separate `craft` workers, and each finished phase reviewed by `doubt`.

     Docs: `docs/SPEC.md` (the spec), `docs/PLAN.md` (phases and status), `docs/tasks/` (task files).
     ```
   - `# Standards` — placeholder for project-specific conventions.
5. Create a `.tmp/` directory at the project root for scratch files. Ensure `.gitignore` exists and contains a `.tmp/` entry (create `.gitignore` if missing; append the entry if absent).
6. Ask the user to fill in the project-specific details (tech stack, commands, standards).
7. Ask the user (in plain text) whether they want to limit dev-loop runs to off-peak hours — useful when their LLM provider charges more at certain hours. If yes, ask for the window (e.g. `18:00-22:00`) and add this section to `AGENTS.md` (adjusting the times):
   ```
   # Peak Hours

   Peak window: 18:00-22:00 local time.
   Before each task in the loop, run `date`. If the time is inside the window, do not start the task: stop cleanly and report "Paused for peak hours: X done, Y to go, resuming after HH:MM".
   ```
   If no, skip this section entirely — the loop then runs without time limits.
8. Ask the user once, in plain text, whether any subagent should stay off in this project. If the answer names one, add this section to `AGENTS.md`:
   ```
   # Subagents

   Disabled: vision
   ```
   The line lists agent names separated by commas. `mind` never spawns an agent on it. If no, add nothing.

Steps 4 and 5, and any later edit to `AGENTS.md`, write outside `docs/`. Write them yourself if your permissions allow. Otherwise hand all pending root writes to one `craft` worker in a single job, with the full content of every file to create or edit in the prompt; tell it this is scaffolding only, no project code. Never report such a step as done when the file is not there: say which files are missing.

Do not overwrite existing files: add a missing section without rewriting the rest.

After scaffolding, explain the next steps:
- This `docs/` structure is optional — `mind` works fine without it for ad-hoc tasks.
- Talk to `mind` directly to spec, plan, or build. It runs each task through separate `craft` implement and review-and-fix workers, and passes each finished phase to `doubt` for review.
- Turn agents off for this repo by adding them to the `Disabled:` line of the `# Subagents` section in `AGENTS.md`, or everywhere with `./agents.py`.
