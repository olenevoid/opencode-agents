# Phase 2 fixes

From the phase review of `918adb1..3c93b55`. Read first: `docs/SPEC.md` (section 4, D9, D11 to D13), `docs/PLAN.md` (ground rules), `docs/reviews/phase-02.md`.

The tool meets SPEC section 4, the ownership rules and D13. No Critical finding. F1 must land before the repo is published; F2 and F3 close warnings; F4 is polish.

- [x] F1 Remove the personal path from the tracked facts
- [x] F2 Report assignments that were never validated
- [x] F3 Test the interactive loop
- [ ] F4 Polish: installer call, deploy wording, image marker in `list`

## F1 Remove the personal path from the tracked facts

**Problem.** `docs/v2-facts.md` line 40 quotes the live `opencode api GET /api/model` output with the home directory in it. Phase 1 wrote it. The repo will be public (SPEC section 1), so it blocks publishing. It is the only personal path in a tracked file; the phase 2 code, tests and fixture are clean (`tests/catalog_sample.json` says `/home/example`).

**Files.** `docs/v2-facts.md`.

**Expected outcome.**
- Line 40 carries a placeholder directory, nothing else changes.
- A search of every tracked file for `/home/`, `/mnt/`, `/Users/` and the user name finds nothing.

## F2 Report assignments that were never validated

**Problem.** The SPEC calls `agents.conf` safe to edit by hand, but only `set` validates. A hand-edited value is deployed as it is: `_plan_deploy` (`agents.py:585-607`) renders any non-empty assignment into `model:`, and `list` (`agents.py:488-501`) prints it like a valid one. A typo in the model or the variant (D2: an unknown variant is an error) reaches the deployed agent, and the tool says nothing while it holds the catalog.

**Files.** `agents.py` (`format_agent_row`, `cmd_deploy`, the UI screens), `tests/test_agents.py`.

**Expected outcome.**
- An assignment that is not `provider/model[#variant]` is reported on every path that shows or deploys it: `list`, `deploy`, both UI screens. One line on stderr, for example `Warning: hands: 'x/y#hgh' is not a valid model assignment.`
- When a catalog is in hand (live in `set` and the pickers, the cache in `list` and `deploy`), a model or variant it does not know is reported the same way. The message names the cache when that is the source.
- `deploy` still writes the file: a provider can be away. `list` and `deploy` do not start fetching the catalog for this check.
- Tests: invalid syntax, unknown model against a cached catalog, and a valid assignment with no warning.

## F3 Test the interactive loop

**Problem.** No test calls `cmd_ui` (`agents.py:1302-1341`); task 2.4 left the menus to piped-input checks. Two SPEC rules rest on that code alone: Ctrl-C and end of input exit cleanly, where the 2.4 review found a real bug, and nothing is reloaded when a change is applied from a UI started with `--config-dir`.

**Files.** `tests/test_agents.py`.

**Expected outcome.** The tests drive `cmd_ui` through its `input_fn`, `fetch`, `out` and `err` arguments, with a temp root and an explicit config dir.
- End of input at the first prompt, and `KeyboardInterrupt` at a later one: exit 0, no traceback.
- A scripted session picks a model, picks an effort, turns an agent off and on. Each change ends with `Applied.` and the deploy summary, and changes `agents.conf` and the deployed file as `.tmp/ui-transcript.txt` shows.
- Nothing reaches `opencode`: `subprocess.run` is patched to raise, and the session runs with `--config-dir`, so no reload is attempted.

## F4 Polish: installer call, deploy wording, image marker in `list`

**Problem.** Three small mismatches.
1. `install.sh` line 17 runs `exec agents.py`, which needs the executable bit. Git has it (`100755`), but a checkout that drops it (a zip download, some Windows mounts) fails with "Permission denied". The python3 check above it then guards nothing.
2. An agent that is on but has no model prints `name -> off` in the deploy summary (`agents.py:609`). On a first install that reads as "disabled", while `list` says `on  (no model)`.
3. `docs/tasks/phase-03.md`, task 3.1, expects `./agents.py list` to report that `vision` needs image input. `list` prints no such marker (`agents.py:488-512`).

**Files.** `install.sh`, `agents.py`, `tests/test_agents.py`, `docs/SPEC.md` (the CLI table).

**Expected outcome.**
- `install.sh` runs `python3 "${SCRIPT_DIR}/agents.py" deploy "$@"`.
- The summary prints `name -> (no model)` for an enabled agent without one. `off` stays for a disabled agent and for a command whose agent is off. The test that asserts `vision -> off` (`tests/test_agents.py:1040`) is updated with it.
- `list` marks an assignable agent whose `model:` line has `# needs: image`, with a suffix such as `needs image`, and the SPEC's `list` row says so. UI rows stay as in the SPEC sample.
