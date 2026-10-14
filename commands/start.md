---
description: Initialize a project for loop
agent: loop
---

Create the optional coordination structure in the current directory (skip any step that doesn't apply):

1. Create `docs/` with `tasks/`, `reviews/`, and `sessions/` subdirectories.
2. Create `docs/SPEC.md` with the header "# Specification" and a placeholder section.
3. Create `docs/PLAN.md` with the header "# Plan" and a placeholder section.
4. Create `AGENTS.md` in the project root with these sections:
   - `# Project Info` — Tech stack, Build command, Test command, Lint command.
   - `# Workflow` — describes the optional docs structure (SPEC.md, PLAN.md, tasks/, reviews/, sessions/).
   - `# Standards` — placeholder for project-specific conventions.
5. Create a `.tmp/` directory at the project root for scratch files. Ensure `.gitignore` exists and contains a `.tmp/` entry (create `.gitignore` if missing; append the entry if absent).
6. Ask the user to fill in the project-specific details (tech stack, commands, standards).

Do not overwrite existing files.

After scaffolding, explain the next steps:
- This `docs/` structure is optional — `loop` works fine without it for ad-hoc tasks.
- Talk to `loop` directly to spec, plan, or build. It runs the implement → review loop by spawning fresh-context instances of itself.
