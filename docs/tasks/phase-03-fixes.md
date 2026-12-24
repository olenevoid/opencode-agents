# Phase 3 fixes

From the review in `docs/reviews/phase-03.md`. One task per `craft` spawn, implement then review-and-fix.

- [ ] **F1. `/start` cannot finish under `mind`.** The command creates `AGENTS.md`, `.gitignore` and `.tmp/` in the project root (`commands/start.md`, steps 4 and 5), but `mind` may edit `docs/**` only (`agents/mind.md`, lines 20-25), and it has no shell to make a directory. Under `mind`, those steps fail with a permission error or get silently skipped by "skip any step that doesn't apply". Files: `commands/start.md`. Expected: the command says what to do about the three paths outside `docs/`: write them when the running agent may, otherwise print their full content and ask the user to create them, and never report the step as done. Still no project code. A dry run under the real `mind` in the scratch project is recorded under `.tmp/reports/3.5-review.md`.
- [ ] **F2. `install.sh` can report the wrong launcher as verified.** `install.sh` lines 153-158 print "Verified: opencode-agents -> $found" for whatever a login shell finds first. An older `opencode-agents` earlier on the PATH (for example in `/usr/local/bin` while the new one went to `~/.local/bin`) is reported as success, and the user keeps running the old script. Files: `install.sh`, `tests/test_agents.py` (the launcher test near line 1900). Expected: when `$found` is not `$target`, print that `$found` comes first on the PATH and shadows the new launcher, and do not say "Verified". A test covers the shadowing case with a scratch `HOME`.
- [ ] **F3. Nothing tests the agent files and `/start`.** Phase 3 was checked by hand and by scratch runs only; a later edit to a prompt can break the contract with no test failing. Files: new `tests/test_prompt_files.py`. Expected, for the real files in `agents/` and `commands/`:
  - `mind` is `mode: primary`; `craft`, `vision`, `doubt` are `mode: subagent`.
  - `vision` and `doubt` start their permissions with `"*": deny`; `mind` and `craft` do not.
  - `mind`'s `subagent` allows are exactly `craft`, `doubt`, `vision`, `explore`, `general`; the other three have no `subagent` allow.
  - `craft.md` never mentions `vision`; no file under `agents/` or `commands/` mentions `hands`.
  - `commands/start.md` carries the gate sentence and `agent: mind`, and does not mention `docs/reviews`.
