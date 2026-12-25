# Plan

Status: phases 1 to 6 are implemented and reviewed. Phase 6 fixes are done (`docs/tasks/phase-06-fixes.md`). Nothing is pushed. The user deploys by hand, see "After the last task".

| Phase | Tasks | File | Done |
|---|---|---|---|
| 1. V2 facts and migration | 2 | `docs/tasks/phase-01.md` | [x] |
| 2. Settings tool | 4 | `docs/tasks/phase-02.md` | [x] |
| 3. Agents, prompts, `/start` | 6 | `docs/tasks/phase-03.md` | [x] |
| 4. READMEs | 1 | `docs/tasks/phase-04.md` | [x] |
| 5. `vision` as a worker, mode and model settings, `/update`, language | 5 (+ 11 fixes) | `docs/tasks/phase-05.md`, `docs/tasks/phase-05-fixes.md` | [x] |
| 6. `insight` rebrand, phase files, consults, root edit rights | 6 | `docs/tasks/phase-06.md` | [x] |

Spec: `docs/SPEC.md`. Verified facts: `docs/v2-facts.md`.

## Order and why

1. Phase 1 turns assumptions into evidence (`docs/v2-facts.md`) and makes both agent files valid V2. After it, the repo is correct even if we stop there.
2. Phase 2 replaces `set-models.sh` with `agents.py`.
3. Phase 3 adds the agents and rewrites the prompts against the finished tool.
4. Phase 4 documents the final state in English and Russian.
5. Phase 5 makes `vision` a worker and gives every agent a mode setting and a "use the model picked in opencode" switch in the tool (5.1, 5.2). The prompts follow (5.3), then `/start` learns markers, a clearer peak-hours question and the language question, and `/update` arrives (5.4). The spec and both READMEs are written last, from the real output (5.5). Its decisions and design are at the top of `docs/tasks/phase-05.md`.
6. Phase 6 turns `doubt` into `insight` (plan, review, consult), renames task files to phase files under `docs/phases/` with an `/update` migration, gives `mind` two root files to edit, moves consults into the spawn prompt, and de-slops the prompts. Design and decisions are at the top of `docs/tasks/phase-06.md`.

## Names

The final set is `mind`, `craft`, `vision`, `insight`. During the run, the worker kept its old name `hands` through phases 1 and 2, because that was the name of the deployed agent and of `agents/hands.md`. It was renamed in task 3.3; `doubt` was renamed to `insight` in task 6.1.

## Ground rules of the run

These rules bound every worker during the upgrade. They are kept as a record.

- **Never write to the live `~/.config/opencode/`** (D13). Experiments and checks run in a scratch project under `.tmp/`; opencode reads that project's `.opencode/` (it has no `--config-dir` flag).
- **Run opencode against the scratch project with `opencode --standalone ...` from inside it.** Without `--standalone`, commands attach to the background service, which is pinned to the home directory and keeps its loaded agent files until `opencode reload`, so scratch changes need `--standalone` to be seen at once.
- **`opencode` may not be on the PATH.** Then use `$HOME/.opencode/bin/opencode`.
- **Never print or store the user's opencode configuration.** It may contain credentials. Inspect agents through `opencode debug agents`, and only look for the keys a task names.
- Scratch files go in `.tmp/`. Leave the scratch project in place between tasks: later tasks reuse it.
- Read `docs/SPEC.md`, `docs/v2-facts.md` and your own task before starting.
- V2 docs are at https://opencode.ai/v2/docs/agents, `/models`, `/migrate-v1`, `/config`, `/permissions`. Where they disagree with `docs/v2-facts.md`, the recorded behavior of v2.2.0 wins.
- **A scratch agent merges with a same-named global one** (`docs/v2-facts.md` item 12): its rules are appended after the global rules. A scratch check compares only the appended block, or uses an agent name that is not deployed globally. During the run, `mind` and `hands` were deployed globally.
- Tests, from phase 2 on: `python3 -m unittest discover -s tests -t .`

## Open decisions, for the user

- **The `.env` prompt.** Decided: `read` and `grep` on `*.env` and `*.env.*` were denied for every agent in F9, keeping `*.env.example` allowed. This closed the open question described in `docs/v2-facts.md` item 12 (an agent's own `read * allow` had overridden opencode's built-in ask).
- **License.** The repo will be public and has no license file. Waiting for the user's choice.
- **Git through the shell can write.** `mind` and `insight` allow `git diff *`, `git log *` and `git show *` as "read-only git". Those patterns also admit git's `--output=<file>` option, so a shell write is possible through them (`agents/insight.md`, found in the review of task 3.2). No pattern can separate the two. Options: accept it, or allow only the bare commands without arguments and have reviewers ask for diffs another way. Mind recommends accepting it and saying so in the README.

## After the last task

The user deploys for real:

1. Run `./agents.py`, assign models to `craft`, `vision`, `insight` (the strong model, high or max effort) and `mind` (the cheap model), and check the screens. Remove any stale `doubt=` line in `agents.conf`; it is an ignored unknown key until then. Each deploy reloads opencode, so a new session sees the new agents after the reload; an open session was not tested and should be reopened.
2. Delete `~/.config/opencode/agents/hands.md`. The old tool deployed it, so the new tool never removes it. It was still present on 2026-12-25, during phase 5.
3. After phase 5: no new setting is required. The defaults keep today's behavior, with three changes that apply on the next deploy: `vision` is a worker with `craft`'s permissions and mode `all`; `/update` is deployed next to `/start`; the agents follow the `# Language` section of a project's `AGENTS.md` and write English without it.
4. Existing projects get the marked `# Workflow` block by running `/update` once.
5. Open checks from the phase 5 review (`docs/reviews/phase-05.md`): whether the TUI agent picker lists a `subagent`-only `mind`; whether a subagent without a model line inherits its parent's model or the session default (the SPEC and READMEs state the former); the "yes" path for peak hours and a non-English language answer, as produced by a model.
6. After phase 6: `insight` takes a model (`./agents.py set insight <model>#high`), `mind` a cheap one; `/update` in existing projects asks whether to move files from `docs/tasks/` to `docs/phases/` (default no); the old `doubt=` key is ignored and can be deleted. Phase 6's open fixes are listed in `docs/tasks/phase-06-fixes.md`.
