---
description: Update an existing AGENTS.md to the current template
agent: mind
---

Update the `# Workflow` block of the existing `AGENTS.md` in the current directory to the current template. This is not scaffolding: write no project code.

The `# Workflow` section of `AGENTS.md` becomes the block below, markers included:
   ```
     <!-- opencode-agents:workflow:start -->
     Discuss first. No code changes until I explicitly say to implement. A question, an idea or a bug report gets an answer and a plan, never a patch. A "yes" or "go ahead" to a change you just proposed counts as a go, for that change only.

     When `mind` is available, implementation starts only on an explicit go. `mind` works through the phase file in `docs/phases/` one task at a time, each task implemented and reviewed by separate workers, and each finished phase reviewed by `insight`. Visual generation (images, renders, ComfyUI, Blender) goes to `vision` as a single job, under the same gate.

     Docs: `docs/SPEC.md` (the spec), `docs/PLAN.md` (phases and status), `docs/phases/` (phase files; `docs/tasks/` in projects that have not migrated; `phase-NN-fixes.md` holds fix tasks).
     <!-- opencode-agents:workflow:end -->
   ```

1. No `AGENTS.md` in the project root: say so, name `/start` as the command that creates it, and stop. Create nothing.
2. This command owns only the text between the two markers. `# Project Info`, `# Standards`, `# Peak Hours`, `# Subagents` and `# Language` belong to the project and stay exactly as they are.
3. Markers present: each marker must appear exactly once. If only one of the two is present, or either appears more than once, change nothing: show the marker lines you found with their line numbers and ask the user how to continue (for example: fix the markers by hand, or let this command replace the whole `# Workflow` section with the marked block after a yes). Otherwise replace the text between them with the text between the block's markers, keeping the two marker lines once. Everything outside the markers stays byte for byte.
4. No markers, but a `# Workflow` section: it was written by an older `/start`. Show its current text and the block above, and ask once "Replace it? [y/N]". Yes replaces the section body with the marked block. No changes nothing.
5. No `# Workflow` section: append it with the marked block, after the last section.
6. Write `AGENTS.md` yourself, then run `git diff` and show its output; never describe a diff you did not run. It is not project code, and nothing is committed. Never report the file updated when it is not.
7. Report which of these cases applied, by name — `markers replaced`, `old section replaced` (after a yes), `section appended`, `damaged markers, nothing changed`, or `no AGENTS.md, nothing changed` — and the sections left untouched.
8. Migration (offered, not forced; default no): ask in plain text whether to move the phase files from `docs/tasks/` to `docs/phases/`. On an explicit yes: for each file in `docs/tasks/`, write the same relative path under `docs/phases/` byte for byte when missing (same bytes, including a missing trailing newline); never overwrite a file already in `docs/phases/` — name those skipped files in the report; never delete `docs/tasks/`; check each copied file against its source with `git diff --no-index` yourself and show the output; rewrite the copy if it differs. Never hand the diff to another agent, and never describe a diff you did not run. A file that cannot be copied as bytes (binary, unreadable, CRLF on a Windows checkout), or a copy that still differs after one rewrite, is left in place and named; the report then says the migration is not complete and the cleanup command `git rm -r -q docs/tasks && git commit -m "chore: move task files to docs/phases"` must not run until those files are copied by hand. When every copy matches, report that cleanup command. On no or on Enter: change nothing. Either way, say that `mind` reads the current phase file under `docs/phases/`, or under `docs/tasks/` in projects that have not migrated. No `docs/tasks/` at all: say "already on `docs/phases/`" if `docs/phases/` exists, or "no docs structure; `/start` creates one"; ask nothing.
