---
description: Update an existing AGENTS.md to the current template
agent: mind
---

Update the `# Workflow` block of the existing `AGENTS.md` in the current directory to the current template. This is not scaffolding: write no project code.

The `# Workflow` section of `AGENTS.md` becomes the block below, markers included:
   ```
     <!-- opencode-agents:workflow:start -->
     Discuss first. No code changes until I explicitly say to implement. A question, an idea or a bug report gets an answer and a plan, never a patch. A "yes" or "go ahead" to a change you just proposed counts as a go, for that change only.

     When `mind` is available, implementation starts only on an explicit go. `mind` works through the task files in `docs/tasks/` one task at a time, each task implemented and reviewed by separate `craft` workers, and each finished phase reviewed by `doubt`. Visual generation (images, renders, ComfyUI, Blender) goes to `vision` as a single job, under the same gate.

     Docs: `docs/SPEC.md` (the spec), `docs/PLAN.md` (phases and status), `docs/tasks/` (task files).
     <!-- opencode-agents:workflow:end -->
   ```

1. No `AGENTS.md` in the project root: say so, name `/start` as the command that creates it, and stop. Create nothing.
2. This command owns only the text between the two markers. `# Project Info`, `# Standards`, `# Peak Hours`, `# Subagents` and `# Language` belong to the project and stay exactly as they are.
3. Markers present: each marker must appear exactly once. If only one of the two is present, or either appears more than once, change nothing: show the marker lines you found with their line numbers and ask the user how to continue (for example: fix the markers by hand, or let this command replace the whole `# Workflow` section with the marked block after a yes). Otherwise replace the text between them with the text between the block's markers, keeping the two marker lines once. Everything outside the markers stays byte for byte.
4. No markers, but a `# Workflow` section: it was written by an older `/start`. Show its current text and the block above, and ask once "Replace it? [y/N]". Yes replaces the section body with the marked block. No changes nothing.
5. No `# Workflow` section: append it with the marked block, after the last section.
6. Writing follows the same rule as `/start`: write `AGENTS.md` yourself if your permissions allow; otherwise hand this one file write to one `craft` worker. For the markers replaced case, send only the current block (the text between the markers) and ask the worker to replace only the text between the two markers of the existing `AGENTS.md`, making the edit itself with its edit tool; do not compose or send the whole file. Tell the worker the two marker lines `<!-- opencode-agents:workflow:start -->` and `<!-- opencode-agents:workflow:end -->`, that the marker lines stay once, that everything outside them must stay byte for byte, and that it must report exactly what it changed. For the other two cases (old section replaced after a yes, section appended), send the full content of the file. Tell the worker the user ran `/update` and asked for this one write to `AGENTS.md`; it is not project code, and nothing is committed. Never report the file updated when it is not.
7. Report which of these cases applied, by name — `markers replaced`, `old section replaced` (after a yes), `section appended`, `damaged markers, nothing changed`, or `no AGENTS.md, nothing changed` — and the sections left untouched.
