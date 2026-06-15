---
description: Initialize a project for the Dark Factory
agent: orchestrator
---

Create the Dark Factory project structure in the current directory:

1. Create `docs/` directory with `tasks/`, `reviews/`, and `sessions/` subdirectories.
2. Create `docs/SPEC.md` with the header "# Specification" and a placeholder section.
3. Create `docs/PLAN.md` with the header "# Plan" and a placeholder section.
4. Create `AGENTS.md` in the project root with these exact sections:
   - `# Project Info` — subsections for Tech stack, Build command, Test command, Lint command.
   - `# Dark Factory Workflow` — describes the docs directory structure (SPEC.md, PLAN.md, tasks/, reviews/, sessions/).
   - `# Standards` — placeholder for project-specific conventions.
5. Ask the user to fill in the project-specific details (tech stack, commands, standards).

Do not overwrite existing files.

After scaffolding, explain the next steps:
- Talk to the Spec Planner or Planner directly to create specs and plans.
- Switch to the Orchestrator to run the development loop.
