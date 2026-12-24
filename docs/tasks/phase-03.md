# Phase 3: agents, prompts, `/start`

Read first: `docs/SPEC.md` (sections 3, 5 and 6, decisions D4 to D10 and D15), `docs/v2-facts.md`, `docs/PLAN.md` (ground rules and names).

Check every agent file by rendering it into the scratch project and running `opencode --standalone debug agents` from inside it. Nothing in this phase writes to the live `~/.config/opencode/`. The scratch `mind` merges with the globally deployed one: read only the appended block of its rules (`docs/v2-facts.md` item 12). `craft`, `vision` and `doubt` are not deployed globally, so their scratch copies are clean.

- [x] 3.1 Add the `vision` agent
- [ ] 3.2 Add the `doubt` agent
- [ ] 3.3 Rename `hands` to `craft` and rewrite it
- [ ] 3.4 Rewrite `mind`
- [ ] 3.5 Rework `/start` and the AGENTS.md template
- [ ] 3.6 Add the PATH launcher to `install.sh`

## 3.1 Add the `vision` agent

Goal: a read-only subagent that analyzes images needing strong visual and spatial reasoning.

File: `agents/vision.md` (new, native V2).

Do:

- `mode: subagent` and `model: {{MODEL}}  # needs: image`.
- Permissions (D15): default deny first, then allow `read`, `glob` and `grep`. It must not edit, run shell, spawn agents or read outside the project.
- `description` is one sentence, because the choosing model reads it: what it does, that it takes image paths and a question, that it only reports.
- Body, 25 lines or fewer. It calls itself `vision`. The job: read every image, then report (a) what is in it, (b) spatial facts such as position, alignment, overlap and proportion, (c) findings against the question, most severe first, each with its location, and (d) what it could not read or is unsure about. It never guesses small or blurry details. It asks no questions. English by default.

`mind` is wired to it in task 3.4. `craft` never mentions it (D10).

Done when:

- The scratch check shows `vision` with only `read`, `glob` and `grep` allowed and no `subagent` permission.
- `./agents.py list` reports `vision` as assignable and needing image input.

## 3.2 Add the `doubt` agent

Goal: a fresh-context reviewer for finished phases. It questions the work and writes fix tasks. It never fixes and never delegates.

File: `agents/doubt.md` (new, native V2).

Do:

- `mode: subagent` and `model: {{MODEL}}`.
- Permissions (D15): default deny first, then allow `read`, `glob`, `grep` and `skill`; `edit` only under `docs/**`; read-only git; the test commands `mind` has today; `webfetch` and `websearch`. No `subagent`. Nothing outside the project.
- `description` is one sentence.
- Body, 30 lines or fewer, per SPEC section 5. It calls itself `doubt`.

Done when:

- The scratch check shows the permissions and no `subagent`.
- `doubt` cannot be selected as a primary agent.

## 3.3 Rename `hands` to `craft` and rewrite it

Goal: the worker gets its new name and a lean prompt, with the same behavior.

Do:

- `git mv agents/hands.md agents/craft.md`.
- In `agents/mind.md`, rename only: the `subagent` allowlist entry, `subagent_type: "hands"`, and every mention in the prose. Nothing else changes there before task 3.4.
- Body of `craft`, 25 lines or fewer. It calls itself `craft`. Keep: language; the two job types with their steps (implement: no commit; review-and-fix: fix, test, commit, never push); scratch files go in `.tmp/` at the project root; no questions, make a reasonable call and note it; the report format, including non-obvious choices and the commit hash for review passes.
- No mention of `vision` or of any other agent.
- Remove: every sentence that restates a permission, generic engineering advice, and the duplicated "tests must pass".

Done when:

- `grep -rni hands agents commands` finds nothing.
- The line target is met, and every step of both job types is still present when checked against the old file.
- The scratch check lists `craft` with the permissions `hands` had, and shows `mind` allowed to spawn `craft`.

## 3.4 Rewrite `mind`

Goal: a lean orchestrator with the gate, wired to `doubt` and `vision`.

File: `agents/mind.md`.

Do:

- `mode: primary`. Nothing spawns `mind` anymore (D5).
- Permissions: keep default-allow with explicit denies (D15). Drop the test commands (`craft` and `doubt` run tests). Allow `subagent` for `craft`, `doubt`, `vision`, `explore` and `general` only. Keep `question` and `external_directory` denied.
- Body: 65 lines or fewer, with the content of SPEC section 5 in its order. Keep the dev loop and its hard rules. Add the tool rules: one worker at a time, never in the background; never resume an implementer's session for a review; never pass a model to a worker.
- Remove everything a permission already enforces, the specialist-mode section, the peak-hours section and the list of coordination artifacts. The loop names only where task files live.

Done when:

- The line target is met and no sentence restates a permission.
- The scratch check shows `mode: primary` and the allowlist.
- `./agents.py list` shows `mind` as toggleable and not assignable.

## 3.5 Rework `/start` and the AGENTS.md template

File: `commands/start.md`.

Do:

- `# Workflow` opens with the gate sentence, so it binds `build`, `plan` and `mind`: "Discuss first. No code changes until I explicitly say to implement. A question, an idea or a bug report gets an answer and a plan, never a patch." It then says how implementation runs when `mind` is available, and describes the docs structure (SPEC, PLAN, `tasks/`). No `docs/reviews/` (D14).
- `# Peak Hours` (same question as today) carries the full procedure from SPEC section 6.
- New optional `# Subagents` section with a `Disabled:` line. Ask once, in plain text, whether any subagent should stay off in this project, and add the section only if the answer names one.
- Keep "Do not overwrite existing files". Update the closing explanation to the new setup.

Done when:

- A dry run on a scratch directory creates the expected files, and the transcript is in the task notes.
- No step of the command writes code.

## 3.6 Add the PATH launcher to `install.sh`

Goal: an `opencode-agents` command on the PATH, so the settings UI opens from any terminal, including a terminal next to the Web UI.

Files: `install.sh`. The contract is SPEC section 4, "Launcher".

Do:

- After the deploy, and only when stdin is a real terminal (`[ -t 0 ]`), ask whether to add the command. With no terminal, add nothing and print one line that says so. An automated run must never hang or prompt.
- Default target `~/.local/bin/opencode-agents`: a small script that runs this clone's `agents.py` with all arguments, found relative to its own location as recorded at install time. No sudo.
- Opt-in alternative `/usr/local/bin`, for every user. Only this choice calls `sudo`, and only for the copy into that directory.
- If the target directory is not on the PATH, append one line to `~/.profile` that adds it, once, and tell the user a new terminal is needed.
- Never overwrite an existing `opencode-agents` that this installer did not write: mark the file with a comment line, and ask before replacing an unmarked one.
- Verify with `command -v` in a login shell (`bash -lc`), and report the result.

Done when:

- `bash -n install.sh` passes, and the no-terminal path (`install.sh --config-dir <dir> < /dev/null`) adds nothing and exits 0.
- A transcript under `.tmp/` shows the terminal path with the default target, run with `HOME` pointed at a scratch directory so nothing touches the real home.
- The sudo path is checked by reading the code only. Do not run sudo.
