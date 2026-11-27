---
description: Initialize a project for mind
agent: mind
---

Create the optional coordination structure in the current directory (skip any step that doesn't apply):

1. Create `docs/` with `tasks/` and `reviews/` subdirectories.
2. Create `docs/SPEC.md` with the header "# Specification" and a placeholder section.
3. Create `docs/PLAN.md` with the header "# Plan" and a placeholder section.
4. Create `AGENTS.md` in the project root with these sections:
   - `# Project Info` — Tech stack, Build command, Test command, Lint command.
   - `# Workflow` — describes the optional docs structure (SPEC.md, PLAN.md, tasks/, reviews/).
   - `# Standards` — placeholder for project-specific conventions.
5. Create a `.tmp/` directory at the project root for scratch files. Ensure `.gitignore` exists and contains a `.tmp/` entry (create `.gitignore` if missing; append the entry if absent).
6. Ask the user to fill in the project-specific details (tech stack, commands, standards).
7. Ask the user (in plain text) whether they want to limit dev-loop runs to off-peak hours — useful when their LLM provider charges more at certain hours. If yes, ask for the window (e.g. `18:00-22:00`) and add this section to `AGENTS.md` (adjusting the times):
   ```
   # Peak Hours

   Peak window: 18:00-22:00 local time.
   The dev loop pauses at task boundaries during this window and resumes after it ends.
   ```
   If no, skip this section entirely — the loop then runs without time limits.

Do not overwrite existing files.

After scaffolding, explain the next steps:
- This `docs/` structure is optional — `mind` works fine without it for ad-hoc tasks.
- Talk to `mind` directly to spec, plan, or build. It orchestrates `hands` through the per-task implement → review-and-fix loop and runs phase reviews itself.
