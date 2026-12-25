# Phase 6 review: `insight` rebrand, phase files, consults, root edit rights

Scope: tasks 6.1 to 6.6. Commits `ad1272b..4d53624`, the eleven commits after the ledger commit `67940f0`. The working tree is clean at `4d53624`.

## Verdict

Not clean: no critical finding, four warnings, four suggestions. D22 to D27 are built as decided: the prompts, both commands and both READMEs say what the decisions say, and the tests pass (162). The warnings are outside the agent files. A project that answers "no" to the migration is pointed at `docs/phases/` by its own `AGENTS.md` (1). The migration has no way to fail (2). The SPEC (3) and the PLAN (4) still describe the state before phase 6, in five lines that name `doubt` as a current agent and in nine more that D23 to D27 made false.

Fixes: `docs/tasks/phase-06-fixes.md`.

## How this was reviewed

- Ran: `python3 -m unittest discover -s tests -t .` (162 tests, all pass), `git log --oneline -15`, `git status --short`, `git diff` and `git show` over the range. `git ls-files` and compound commands were denied. "Tracked" below means "not ignored by `.gitignore`".
- opencode and `agents.py` were not run. What I say about behavior at runtime comes from the workers' reports under `.tmp/reports/6.*` and from the scratch project `.tmp/6.3-start/`. Every model run there used `opencode/deepseek-v4.1-flash-free`, not the deployed model and effort.
- Read: the final `agents/*.md`, `commands/*.md`, both READMEs, `tests/test_prompt_files.py` (whole), `tests/test_agents.py` (by search), `agents.py` (config load and save, rows, the notice), `agents.example`, `agents.conf`, `.gitignore`, `.gitattributes`, `docs/SPEC.md`, `docs/PLAN.md`, `docs/v2-facts.md` (items 9 and 12), `docs/tasks/phase-06.md`, `docs/reviews/phase-05.md`.
- Task 6.6 has no implement or review report under `.tmp/reports/`; its commit `c7e0ae1` is one docs commit. Warnings 3 and 4 are in the files it wrote.

## Critical

None.

## Warning

1. **A project that declines the migration is pointed at `docs/phases/` by its own `AGENTS.md`.** The `# Workflow` block names one location (`commands/start.md:18-20`, `commands/update.md:13-15`): "`mind` works through the phase file in `docs/phases/`", "Docs: ... `docs/phases/`". `docs/tasks/phase-06.md:53` says the block "mentions both possible locations". `/update` replaces the block before it asks about the migration, and `/start` writes it in a project that has `docs/tasks/`. The scratch "no" run ended with only `AGENTS.md` changed and its block reading `docs/phases/` (`.tmp/reports/6.3-dry-run.md:22-29`). The deployed `mind` copes through its fallback line (`agents/mind.md:121`). `build`, `plan` and `insight` get the same block and no fallback, so in the default case of D24 they look for phase files where there are none. `docs/SPEC.md:334` ("on no it changes nothing") and `:336` ("(SPEC, PLAN, `tasks/`)") describe neither the block nor the "no" case.
2. **The migration cannot fail.** `commands/update.md:26`. It says to copy byte for byte, check with `git diff --no-index` and rewrite a copy that differs. It does not say what to do with a file that cannot be copied as bytes (binary, unreadable, CRLF on a Windows checkout) or with a copy that still differs after a rewrite, nor which files were skipped because `docs/phases/` already had one. The same message hands the user `git rm -r -q docs/tasks`, which drops the only good copy of an untracked file. The check is doing real work: the first review run produced a wrong copy (`.tmp/reports/6.3-review.md:7`), and in the last run two of three copies needed a rewrite while the check was given to `general` (`.tmp/reports/6.3-review-update-yes-run4.txt:13-18`). Separately, in one run the model reported an empty diff without running `git diff` (`.tmp/reports/6.3-review.md:9`); `commands/update.md:24` says "show", not "run".
3. **The SPEC is stale.** `docs/SPEC.md`.
   - `:39` (D15) "`doubt` uses a default-deny permission list" and `:40` (D16) "default-deny for `doubt` only": both describe the current state and should say `insight`.
   - `:11` "All five agents named after faculties of one person" and then four names: should say four.
   - `:57` the `mind` row "May change: `docs/**` only", and `:304` "planning and review brain ... writes only `docs/`": D25 added `AGENTS.md` and `.gitignore`, and `agents/mind.md:109` says "the orchestrator".
   - `:302-310` the `mind` outline "in this order" has no consults item; `agents/mind.md:143-146` has one, between Phase review and Vision (D23).
   - `:336` says the block describes "`tasks/`"; it describes `phases/`.
   - `:332` lists `.tmp/` among what `/start` creates. With this repo's `mind` it cannot: the scratch run says so (`.tmp/reports/6.3-dry-run.md:39`).
   - `:44` (D20) "touches nothing else" and `:348` "updates nothing else": not so when the migration is accepted.
   - `:364` "No README and not `agents.example` names a provider or model": D27 and `README.md:27` say otherwise.
   - `:208-211` the main-screen rows were edited by hand. `agents.py:736-752` pads every name to seven characters, so the rows are `craft    on`, `insight  on`, `mind     on`, `vision   on`; the SPEC has three, three, four and two spaces.
4. **The PLAN still describes the state before phase 6.** `docs/PLAN.md`. `:27` "The final set is `mind`, `craft`, `vision`, `doubt`". `:47` "`mind` and `doubt` allow `git diff *` ... (`agents/doubt.md` ...)". `:53` "assign models to `vision` and `doubt`". These three lines state the present and should say `insight` and `agents/insight.md`. Also `:3` "phases 1 to 5"; `:53` "`craft` already carries the model the old tool had", against `README.md:287`; `:55` "After phase 5: no new setting is required", with nothing on `set insight` and the stale `doubt=` key.

## Suggestion

1. `README.md:144`, `:157`, `README.ru.md:144`, `:157`: the `vision` rows have two spaces before `on`; `agents.py:736-752` gives three. The report of task 6.5 cites the `insight` row alone. No test derives the samples from the tool.
2. `tests/test_prompt_files.py`: the pins cover modes, permissions, the allowlist, the retired name, the gate, the block and the `/update` phrases. Nothing pins the handoff (`agents/insight.md:120`), the fixes-file rule (`:136`), "only when the user directly asks" and "in the same turn" (`agents/mind.md:144-146`), or the fallback line (`agents/mind.md:121`) that D24 relies on for team projects. `docs/tasks/phase-06.md:59` did not ask for them.
3. `README.md:289`, `README.ru.md:289`: the note says the old key "is ignored with a notice" and not how to end the notice. `agents.py:287-342` keeps unknown keys on every save, so only a hand edit removes the line.
4. `agents/insight.md:114`: "Talking to the user with no phase named: a plan". A hard question typed to `insight` in its own session is a plan by this rule, so the agent may write decisions into files where the user wanted an answer.

## D22 to D27 against the files

| Decision | Verdict | Where |
|---|---|---|
| D22 `insight` | Built. `mode: all`; its only `edit` allow is `docs/**` after `"*": deny`; no `subagent` allow; three jobs by launch; the handoff word for word; a stale SPEC is a finding. Body 27 lines. | `agents/insight.md:3`, `:6-41`, `:113-116`, `:120`, `:126` |
| D23 consults | Built. Only on a direct ask or a yes to the one-line offer. The brief has the five parts of the SPEC. `mind` waits, quotes, applies in the same turn and names what changed. `insight` answers first and writes nothing. | `agents/mind.md:143-146`, `agents/insight.md:129-130`, `:136` |
| D24 phase files | Built, with Warning 1 and Warning 2. `/start` scaffolds `docs/phases/` and leaves a `docs/tasks/` project alone. `/update` offers, defaults to no, copies byte for byte, never overwrites, never deletes, reports the cleanup command. `mind` has the fallback line. | `commands/start.md:8`, `commands/update.md:26`, `agents/mind.md:121` |
| D25 root edit rights | Built. `edit * deny`, then `docs/**`, `AGENTS.md`, `.gitignore`, pinned as an exact list. Writes only for `/start`, `/update` or an explicit request, then the diff. `craft` is out of both commands. | `agents/mind.md:38-49`, `:109`, `commands/start.md:50`, `commands/update.md:24`, `tests/test_prompt_files.py:240-255` |
| D26 de-slop | Built. `mind` is 51 body lines, `insight` 27. The gate phrases are pinned. "You are `mind` — the orchestrator" is a name line, not roleplay. | `tests/test_prompt_files.py:474-482`, `:499-516` |
| D27 READMEs | Built. The guidance, the dated setup, the disclaimer, the preferred flow, the upgrade note. The samples are edited by hand (Suggestion 1). | `README.md:20-29`, `:49-55`, `:289`; the same lines in `README.ru.md` |

## Consistency

- The consult brief: `agents/mind.md:145` names the question, what it blocks, the pointers, the decisions made and what `mind` could not verify. That is `docs/SPEC.md:47` and `:328`.
- "Phase file" in every current prompt and command. The word "task" is left only for one checkbox.
- The fallback: `agents/mind.md:121`, `commands/update.md:26`, `README.md:59`, `:108`.
- The `# Workflow` block is the same in both commands (`test_workflow_block_identical_in_start_and_update`, and by reading).
- Names: no `doubt` in `agents/`, `commands/`, the test sources or the READMEs. The test builds the old name at runtime (`tests/test_prompt_files.py:231`).

## Residue: every remaining `doubt`

| Where | Lines | Class |
|---|---|---|
| `docs/SPEC.md` | 39 (D15), 40 (D16) | Current state. Should say `insight`. Warning 3 |
| `docs/PLAN.md` | 27, 47, 53 | Current state. Should say `insight`, `agents/insight.md`. Warning 4 |
| `docs/SPEC.md` | 11, 28, 29, 46 | The rename, told as a record. Fine |
| `docs/PLAN.md` | 23 | What phase 6 does. Fine |
| `docs/v2-facts.md` | 443 (an agent list as printed then), 508 (a consequence written in phase 1) | Record. Fine |
| `docs/reviews/phase-03.md`, `phase-05.md` | 11, 12, 14, 31, 49; 32, 56, 68 | Records of past reviews. Fine |
| `docs/tasks/phase-01-fixes.md`, `phase-03.md`, `phase-03-fixes.md`, `phase-04.md`, `phase-05.md` | 25; 5, 8, 34, 38, 45, 50, 72, 79; 8-10; 15; 19, 34, 104, 170, 198, 210, 277, 285 | Records of finished phases. Fine |
| `docs/tasks/phase-06.md` | 7, 16, 20, 25, 29, 31, 59-61 | The old name, by design. Fine |

Five lines are current-state wording; the other 46 mentions are records. `docs/tasks/phase-06.md:68` ("No tracked file mentions `doubt` except this file and `docs/reviews/`") is not met as written: eight more files mention it. Six hold records only; the current-state lines are in the other two.

"Task file" wording: the commit message in the cleanup command (`commands/update.md:26`, `README.md:108`, `README.ru.md:108`, `tests/test_prompt_files.py:371`), by design. `docs/SPEC.md:336` ("`tasks/`") is stale (Warning 3). Everything else is a record, or a true path: `docs/tasks/` as the location a project may still have, and as this repo's own directory.

## Safety and the flow

- No prompt asks an agent to write outside its permissions. `/start` asks for `.tmp/` "if you can" and otherwise says that workers create it (`commands/start.md:24`). The migration writes under `docs/**` and runs `git diff --no-index`, both allowed to `mind`.
- The migration never deletes. The cleanup is a command for the user; `mind` has no `git rm`. The risk is Warning 2: a wrong copy followed by that command.
- Team projects: the default is no and Enter moves nothing; the scratch "no" run changed no file under `docs/`. `/update` still rewrites the `# Workflow` block, which is its purpose and is Warning 1.
- `mind` can now edit the gate text of a project's `AGENTS.md`. D25 accepts this; the prompt limits the writes to `/start`, `/update` or an explicit request. In one dry run `mind` gave the copy check to `general`, which can edit and is on the allowlist by D6.
- The flow the README serves (plan in a fresh `insight` session, `/new`, switch to `mind`, go; consults through `mind` only on ask, `README.md:49-55`) is what `agents/insight.md:120` and `agents/mind.md:143-146` say.

## Tests

162 pass at `4d53624`; I ran them. The last commit turned the `/update` SPEC-and-README test into `test_update_d25_writing_in_spec_and_readmes`, which pins the D25 sentence in three files. The pins for the new contract are adequate for the permissions, the block and the `/update` phrases, and they hold the fallback wording of that command. They do not hold the fallback in `agents/mind.md` or the three new rules of D22 and D23 (Suggestion 2), and nothing derives the samples from the tool (Suggestion 1).

## The user's notice

`Notice: ignoring unknown agent key 'doubt'` is the documented behavior (`docs/SPEC.md:96`, D27, `README.md:289`). It was printed while `agents.conf` still held the old `doubt=` key; the same line appears in the report of task 6.1. The current `agents.conf` has no such key, so it should no longer print. The settings described match that file and the row format of `README.md:141-144`. Not a defect; the README should say how to clear it (Suggestion 3).

## Not verified

- opencode at runtime. I did not run it, and no scratch run used the deployed model and effort.
- That `edit AGENTS.md` and `edit .gitignore` refuse a same-named file in a subdirectory. The resolved list was read; no such write was attempted. Writes to the two root files succeeded.
- How `docs/**` treats an absolute path. The one consult trial that reached the apply step was denied, and the worker blamed the path (`.tmp/reports/6.2-review.md:6`). No recorded run shows that step succeeding.
- That the TUI agent picker offers `insight` and that `/new` behaves as the README says. The phase 5 check is still open (`docs/PLAN.md:57`).
- The real `./agents.py list` output. The row widths are derived from `agents.py:736-752` by reading.
- That `git diff --no-index` reports a CRLF against LF difference under the user's git settings.
- The exact list of tracked files.
