---
description: Initialize a project for mind
agent: mind
---

Create the optional coordination structure in the current directory. This is scaffolding only: write no project code. Skip only a step whose condition is not met or a file that already exists.

1. Create `docs/` with `phases/` as its only subdirectory. If `docs/tasks/` exists and `docs/phases/` does not, create no `docs/phases/` and say `/update` can move the files when asked.
2. Create `docs/SPEC.md` with the header "# Specification" and a placeholder section.
3. Create `docs/PLAN.md` with the header "# Plan" and a placeholder section.
4. Create `AGENTS.md` in the project root with these sections:
   - `# Project Info` — Tech stack, Build command, Test command, Lint command.
   - `# Workflow`:
     ```
     <!-- opencode-agents:workflow:start -->
     Discuss first. No code changes until I explicitly say to implement. A question, an idea or a bug report gets an answer and a plan, never a patch. A "yes" or "go ahead" to a change you just proposed counts as a go, for that change only.

     When `mind` is available, implementation starts only on an explicit go. `mind` works through the phase file in `docs/phases/` one task at a time, each task implemented and reviewed by separate workers, and each finished phase reviewed by `insight`. Visual generation (images, renders, ComfyUI, Blender) goes to `vision` as a single job, under the same gate.

     Docs: `docs/SPEC.md` (the spec), `docs/PLAN.md` (phases and status), `docs/phases/` (phase files; `docs/tasks/` in projects that have not migrated; `phase-NN-fixes.md` holds fix tasks).
     <!-- opencode-agents:workflow:end -->
     ```
   - `# Standards` — placeholder for project-specific conventions.
5. Ensure `.gitignore` exists and contains a `.tmp/` entry (create `.gitignore` if missing; append the entry if absent). Create `.tmp/` at the project root yourself if you can; otherwise state that workers create it when they work.
6. Ask the user to fill in the project-specific details (tech stack, commands, standards).
7. Ask the user (in plain text) whether to pause dev-loop tasks during peak hours, the hours when their LLM provider charges more. Explain in plain words: peak hours are a window, in local time, when their LLM provider charges more, or applies tighter limits. With a window set, `mind` checks the clock before each task of the dev loop and starts no task inside the window: it stops cleanly, says how many tasks are done and left, and resumes after the window. Talking, planning and a single ad-hoc job are not paused. If yes, ask for the window (e.g. `18:00-22:00`) and add this section to `AGENTS.md`, with the user's window in place of `18:00-22:00`, the window's end in place of `HH:MM`, and the `23:00-02:00` example kept as written:
   ```
   # Peak Hours

   Peak window: 18:00-22:00 local time.
   Why: the LLM provider charges more inside this window.
   Before each task in the loop, run `date`. If the time is inside the window, do not start the task: stop cleanly and report "Paused for peak hours: X done, Y to go, resuming after HH:MM".
   A window that crosses midnight (e.g. `23:00-02:00`) has two parts: from its start to midnight, and from midnight to its end; a time inside either part is inside the window.
   ```
   If no, skip this section entirely — the loop then runs without time limits.
8. Ask the user once, in plain text, which language agents should reply in. English is the default. If the answer is English or there is no answer, add nothing. Otherwise add this section to `AGENTS.md` with that language:
   ```
   # Language

   Reply in <Language>. Code, code comments and commit messages stay in English.
   ```
9. Ask the user once, in plain text, whether any subagent should stay off in this project. If the answer names one, add this section to `AGENTS.md`:
   ```
   # Subagents

   Disabled: vision
   ```
   The line lists agent names separated by commas. `mind` never spawns an agent on it. If no, add nothing.

Write `AGENTS.md` and `.gitignore` yourself. Do not overwrite existing files: add a missing section without rewriting the rest. `/start` does not convert an unmarked `# Workflow` section in an existing `AGENTS.md`: leave it as it is and tell the user `/update` brings it up to date.

After scaffolding, explain the next steps:
- This `docs/` structure is optional — `mind` works fine without it for ad-hoc tasks.
- Talk to `mind` directly to spec, plan, or build. It runs each task through separate implement and review-and-fix workers, and passes each finished phase to `insight` for review.
- Run `/update` on an existing project to bring the `# Workflow` block of its `AGENTS.md` up to date.
- Turn agents off for this repo by adding them to the `Disabled:` line of the `# Subagents` section in `AGENTS.md`, or everywhere with `./agents.py`.
