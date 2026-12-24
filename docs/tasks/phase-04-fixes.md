# Phase 4 fixes

From the review in `docs/reviews/phase-04.md`. One task per `craft` spawn, implement then review-and-fix. Change `README.md` and `README.ru.md` together, unless a task names one file.

- [x] **F1. The legacy branch does not exist in this clone.** `README.md:186` and `README.ru.md:186` say the old setups are preserved on `dark-factory-roles`. This clone has only `main` locally and `origin/main` as a remote ref (`.git/refs/heads`, `.git/packed-refs`). Files: both READMEs; `docs/SPEC.md:252` if the section goes. Expected: the user confirms the branch exists where the repo will be published. If it does, no change. If not, drop the "Legacy branch" section from both READMEs and from SPEC section 7, or the user creates the branch first.
- [x] **F2. Quick start never says how to make `mind` the active agent.** `README.md:35` and `README.ru.md:35` end with "talk to `mind`". A new session runs `build`; the README does not say that `mind` must be selected, or how. Files: both READMEs. Expected: one step that says how a session switches to `mind`, written only from behavior verified in the scratch project with `opencode --standalone` (the TUI's agent switch, and whether running `/start` selects `mind`). Mention the documented alternative `"default_agent": "mind"` in the user's `opencode.jsonc`, and that opencode falls back to `build` when `mind` is disabled. Record what was verified in the task file.
- [x] **F3. "Adding your own agent" is circular and incomplete.** `README.md:163-166`, `README.ru.md:163-166`. The second marker is explained by itself, "a template" is never said to be an agent file, and three facts a user needs are missing. Files: both READMEs. Expected:
  - Both markers explained in plain words: the `{{MODEL}}` placeholder on the `model:` line, and the `# needs: image` comment on that line.
  - A file without `{{MODEL}}` is not assignable: it is deployed when enabled and uses the session's model, like `mind`.
  - `mind` spawns only the names on its `subagent` allowlist (`agents/mind.md:59-76`). A new agent is not spawned by `mind` until its name is allowed there, and `tests/test_prompt_files.py` (`test_subagent_allowlist`, `test_frontmatter_has_no_v1_or_temperature_keys`) pins that list and the allowed frontmatter keys, so the tests need the same edit.
  - A command is a `commands/<name>.md` with `agent: <name>` in its frontmatter; it deploys while that agent is deployed.
- [x] **F4. Disabling from the command line stops at "save".** `README.md:144` and `README.ru.md:144` give `./agents.py disable <agent>` with no `deploy`. Nothing says that `/start` goes with `mind`, and that the user then runs `build` or `plan` (SPEC D8). Files: both READMEs. Expected: the "Everywhere" bullet says to run `./agents.py deploy` after `disable` or `enable`, and that the UI deploys by itself. One sentence on turning `mind` off.
- [x] **F5. The status lines are stale for the day of publishing.** Done by `mind`, since these are its own planning documents. `docs/SPEC.md:3` and `docs/PLAN.md:3` say "Status: in progress". `docs/PLAN.md:34` says "Today `mind` and `hands` are deployed globally", and `docs/PLAN.md:43-48` is a to-do for the maintainer. Files: `docs/SPEC.md`, `docs/PLAN.md`. Expected: both statuses read as finished; the two PLAN passages are in the past tense or marked as done, with the `hands.md` deletion kept as a note only until the user confirms it.
- [ ] **F6. Small accuracy fixes in both READMEs.**
  - `README.md:87`, `:98` and the same lines in `README.ru.md`: the `vision` row has two spaces before `on`. `craft` and `vision` are both five characters, so the real output (`agents.py:554-562`, name width 6) gives both three. Compare with the real `./agents.py list` output and fix.
  - `README.md:129-138` and its Russian twin: the example shows `mind -> default`, which the sentence above does not explain. Add it: a non-assignable agent, deployed.
  - `README.md:100`: "46 models · 3 providers" is one machine's count. Say that the numbers are the user's own.
  - `README.md:170`: say that the first deploy backs up same-named files to `.tmp/deploy-backup-<timestamp>/` before overwriting them, which is what happens to an old `mind.md` and `start.md`.
  - `README.md:53`: "applies in every project through `/start`" reads badly; "in every project set up with `/start`".
  - `agents.example:4`: "warns about a value it cannot validate" is not exact. With no catalog at all, nothing is checked (`agents.py:319-320`). Reword: the tool checks the values against the model catalog when it has one.
  - `README.md:186` and `README.ru.md:186`: the legacy branch `dark-factory-roles` holds only the old multi-agent ("Dark Factory") setup, at commit `d41991c`. The earlier single-agent `loop` setup is not on it; it survives only in the history of `main`. Say only what is true.
- [ ] **F7. Russian wording.** `README.ru.md` only. Expected:
  - `:37`, `:49`, `:53`: the heading says "условие старта", the body says "разрешение". Use one term for the gate.
  - `:121`: "модель с изображениями" becomes "модель с поддержкой изображений".
  - `:122`: "живой каталог" becomes "актуальный каталог".
  - `:35`: "поговорите с `mind`" becomes "общайтесь с `mind`".
  - `:184`: "Ветка legacy" becomes a Russian phrase.
