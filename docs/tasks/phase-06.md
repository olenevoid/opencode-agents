# Phase 6: `insight`, phase files, consults

Read first: the "Design" section of this file, `docs/SPEC.md`, `docs/v2-facts.md`, and the ground rules in `docs/PLAN.md`.

Nothing in this phase writes to the live `~/.config/opencode/`. opencode behavior is checked in a scratch project under `.tmp/` with `opencode --standalone`. The user deploys at the end, by hand. Tests: `python3 -m unittest discover -s tests -t .`. The READMEs change only in task 6.5.

- [x] 6.1 `insight`: rename and rewrite `doubt.md`
- [ ] 6.2 `mind`: root edit rights, consults, phase-file wording
- [ ] 6.3 Commands: `/update` migration, `/start` on `docs/phases/`, de-slop
- [ ] 6.4 Tests and tool: allowlists, names, migration checks
- [ ] 6.5 READMEs: the preferred flow and per-agent model guidance
- [ ] 6.6 SPEC and PLAN: record the decisions

## Decisions

Agreed with the user across three consults with `doubt`. D22 to D27 are new; D16 to D21 stand.

| # | Decision | Why |
|---|---|---|
| D22 | `doubt` becomes `insight`: the strong model, high or max effort, `mode: all`, three jobs — plan with the user, review a finished phase (today's job), consult when the user directly asks. It writes only `docs/**`, never edits code, never spawns workers. On a go it makes sure the phase file exists and hands off: `/new`, switch to `mind`, say go, name the file. A wrong or stale SPEC is a review finding. | The user: "insight will be 'all' agent"; the smart model must not run the loop (stalls and quota), so it gets no workers; "it writes docs and it tells what's wrong to the orchestrator". |
| D23 | `mind` stays primary-only, cheap model and low effort **set by the user in the tool** (no hardcoding; the picker stays free), runs the loop, and consults `insight` only when the user directly asks ("consult with insight", or a yes to `mind`'s one-line offer). The brief travels in the spawn prompt: the question, what it blocks, pointers (files, task ids, SPEC sections), decisions already made, what `mind` could not verify. The answer comes back in the report, and `mind` applies its consequences to SPEC, PLAN or the phase file in the same turn. | The user's point 5 and "why keep consults in docs? too many docs". A consult is a conversation, not a record; the decisions land in the files that already exist. No automatic triggers: a cheap model is a poor judge of its own depth. |
| D24 | Phase files. The file is the **phase file** (`docs/phases/phase-NN.md`, `phase-NN-fixes.md`); a **task** is one checkbox in it, named by its id. `/start` scaffolds `docs/phases/` in new projects. For existing projects, `/update` **asks** whether to migrate: the default answer is **no** (Enter keeps `docs/tasks/` untouched — team projects keep their existing structure and references). On an explicit yes it copies every file from `docs/tasks/` to the same relative path in `docs/phases/` (never overwriting, never deleting `docs/tasks/`, reporting the cleanup command) and switches the markers and `# Workflow` wording. On no it leaves the project untouched. The written `mind.md` handles both states with one fallback line: read the current phase file under `docs/phases/`, or under `docs/tasks/` in projects that have not migrated. Handoffs name the phase file and the task id (`docs/phases/phase-06.md`, from 6.3); `path#heading` is dropped (fix files have no per-task headings). | The user's point 2: "it is more like a phase that has tasks inside. So we may want to rename it for consistency", later revised: "we may want to not rename both tasks and its directory, let's ask the user when upgrade for this". Copy instead of rename: `mind` has no shell, so it cannot `git mv`. Asking instead of forcing: an old project may prefer to stay on `docs/tasks/`. |
| D25 | `mind` may edit two root files: `AGENTS.md` and `.gitignore`, as exact literals next to `edit docs/** allow`, with `edit * deny` still first. It writes them only for `/start`, `/update` or an explicit user request, and shows `git diff` after. The `craft` handoff for scaffolding is removed: `mind` writes these itself. `.gitignore`'s `.tmp/` step stays (workers create and use `.tmp/`). | The user's point 3 and "mind keeps its permissions and it can edit at least md files in the root". Literals, not `*.md`: `*` crosses `/` (v2-facts item 9), so `*.md` would let `mind` edit `.opencode/agents/*.md` — its own rules. |
| D26 | De-slopped prompts are the standard: no roleplay ("you are the reviewer"), no restated permissions. A prompt states: what to do, what to avoid, the default flow. Load-bearing text that survives: the gate phrases (pinned by tests), the severity names, the fixes path and checkbox format, "state what you could not verify instead of guessing", the self-contained worker prompt, and the `Disabled:` rule. | The user's point 2: "modern models do not need this roleplaying". |
| D27 | The READMEs describe the preferred flow and give per-agent model guidance in the user's words, with the author's setup as a dated example (model names allowed there, under the author's own name). The disclaimer stays: "don't use smart models on opencode go, they will annihilate your limits". The upgrade note gains: `./agents.py set insight <model>#high` and a cheap model for `mind` (the `doubt=` key in an old `agents.conf` becomes an ignored unknown key). | The user's "What you also need to do" list. The user publishes under their own name, so the example is theirs to give. |

## Design

### `insight` (from `doubt.md`, body 45 lines or fewer)

Frontmatter: `description: Plans with the user, reviews a finished phase and answers consults; writes only under docs/.` — `mode: all` — `model: {{MODEL}}` — permissions unchanged from `doubt` (default deny, then read, glob, grep, skill, edit `docs/**`, date and read-only git, test commands, webfetch, websearch).

Body outline:

1. The strong model of the set; three jobs; writes only `docs/**`; never changes code, never spawns. Language sentence. No roleplay.
2. The job follows the launch: talking to the user with no phase named is a plan; spawned by `mind` with a phase, tasks and a commit range is a review; spawned by `mind` with a question is a consult.
3. Plan: ask, propose, settle; write each decision into SPEC, PLAN or the phase file as it is agreed, with a one-line why. Never implement: a small fix becomes a one-task phase file. End with the handoff, word for word: "Phase file: `docs/phases/<name>.md`. Next: `/new`, switch to `mind`, say go and name the file."
4. Review: today's job steps unchanged. A wrong or stale SPEC is a finding of its own: name the line and what it should say.
5. Consult: answer first, in a few lines — verdict, reasons, what to change (file and line), what you could not verify. Ask nothing.
6. Output: findings by severity with file and line, then `docs/phases/<phase>-fixes.md` or "no fixes needed". Spawned for a consult or a review, the fixes file is the only file you write; a consult answer names the changes for `mind` to apply.

### `mind` (changes only)

- Frontmatter: `subagent` allows `craft`, `insight`, `vision`, `explore`, `general`; `edit` order becomes `"*"` deny, then `docs/**`, `AGENTS.md`, `.gitignore` allow; no `model:` line still.
- Role: the orchestrator; writes under `docs/`; edits `AGENTS.md` and `.gitignore` only for `/start`, `/update` or an explicit request, then shows their `git diff`.
- Gate and loop text say "phase file" where they said "task file"; the loop reads "the current phase file under `docs/phases/`".
- Phase review: spawn `insight`; else unchanged (skip and say so).
- Consult: only on a direct ask; out of its depth, say so and offer the consult in one line. The spawn prompt holds the brief: the problem or decision, the files and lines, what `mind` thinks, what to answer. Subagents run in the background, so `mind` waits for the answer, quotes it, applies its changes to SPEC, PLAN or the phase file before reporting, and names what changed.
- Body stays within 65 lines.

### Commands

- `/update`: after the `AGENTS.md` work, the migration is **offered, not forced**, and the default answer is **no**: Enter keeps `docs/tasks/` untouched. On an explicit yes: for each file in `docs/tasks/`, write `docs/phases/<same name>` byte for byte when missing; never overwrite a file already in `docs/phases/`; never delete `docs/tasks/`; report the cleanup command: `git rm -r -q docs/tasks && git commit -m "chore: move task files to docs/phases"`. On no: change nothing. Either way, the deployed `mind.md` reads the current phase file under `docs/phases/`, or under `docs/tasks/` in projects that have not migrated (one fallback line in its prompt). The `AGENTS.md` markers and `# Workflow` block keep their wording, which mentions both possible locations.
- `/start`: creates `docs/` with `phases/` as the only subdirectory. If `docs/tasks/` exists and `docs/phases/` does not, it creates nothing there and says `/update` can move the files when asked. `mind` writes `AGENTS.md` and `.gitignore` itself; the `craft` handoff paragraphs go.
- De-slop: the long paragraphs in both commands shrink to focused steps.

### Tool and tests

- `tests/test_prompt_files.py`: the allowlist pins `craft`, `insight`, `vision`, `explore`, `general`; no file under `agents/` or `commands/` mentions `doubt`; `mind`'s edit allows are the three, in order (`docs/**`, `AGENTS.md`, `.gitignore`); the gate and the `# Workflow` expectations say `docs/phases/` and `insight`; line targets: `insight` 45, `mind` 65.
- `agents.py` has no fixed `doubt` name to change (deploy is generic); `grep -n doubt agents.py` confirms. `agents.example` stays generic.
- After deploy, `insight` has no model until the user runs `./agents.py set insight <model>#high`; the old `doubt=` key in `agents.conf` becomes an ignored unknown key. The READMEs' upgrade note says so.

### Done when (whole phase)

- In the scratch project, `mind` itself runs `/update` and then `/start` to the end. The migration question is asked and answered with "no" once (nothing moves, the fallback works) and with "yes" once (files land in `docs/phases/`, the cleanup command is reported). `AGENTS.md`, `.gitignore`, `docs/SPEC.md`, `docs/PLAN.md` and `docs/phases/` exist with the new wording.
- `edit` on `AGENTS.md` and `.gitignore` matches only the root files (`docs/v2-facts.md` item 9: `*` crosses `/`), pinned by a test.
- `insight` with `mode: all` is offered to `mind`'s `subagent` tool in the scratch project.
- No tracked file mentions `doubt` except this file and `docs/reviews/`.
- Tests pass; READMEs match the real output.
