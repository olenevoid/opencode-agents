# Phase 2 review: the settings tool

Range `918adb1..3c93b55`; code in `c65259c`, `26b83ae`, `edf58ff`, `287907f`, `3c93b55`. Reviewed by reading the diffs and the final files. The tests and opencode were not run (see the last section).

## Verdict

The tool does what SPEC section 4 and D3, D9, D11 to D13 ask. No Critical finding. Four fix tasks in `docs/tasks/phase-02-fixes.md`: one publish blocker in the docs, two warnings, one polish pass. None changes the deploy or ownership rules.

## Findings

**Critical.** None.

**Warning**
- **W1 Personal path in a tracked file.** `docs/v2-facts.md:40` quotes the live `/api/model` output with the home directory. Phase 1 wrote it; it blocks publishing. Fix F1.
- **W2 Hand edits reach the deployed agent unchecked.** Only `set` validates (`agents.py:747-835`). `_plan_deploy` (`agents.py:585-607`) renders any non-empty assignment into `model:`, and `list` (`agents.py:488-501`) prints it as valid. Fix F2.
- **W3 The interactive loop has no test.** `cmd_ui` (`agents.py:1302-1341`) is never called from `tests/test_agents.py`. The Ctrl-C and end-of-input rule rests on piped-input checks only, and that is where the 2.4 review found a bug. Fix F3.

**Suggestion**
- An enabled agent without a model prints `-> off` (`agents.py:609`); `install.sh:17` depends on the executable bit; `list` lacks the image marker that phase 3 task 3.1 expects. All three in fix F4.
- Code nits, no fix task: a triple blank line (`agents.py:513-515`); `split_model_spec` (`agents.py:250-258`) duplicates `parse_model_spec` (`agents.py:261-281`); `render_agent_screen` (`agents.py:953`) tests the display string `"(no model)"`; the image tag is built twice (`agents.py:475-479`, `1009-1013`); unknown-key notices repeat on every UI apply (`agents.py:525-527`); `_load_state` returns a four-tuple that every caller unpacks with two `_`.
- Edge cases, left as they are:
  - An inline comment after a value becomes part of it (`agents.py:179`): `craft=p/m # note` assigns `p/m # note`.
  - An agent file whose stem is not a valid key (`KEY_RE`, `agents.py:24`) can be set but is never read back.
  - Symlinks are followed: the containment check in `_target_path` (`agents.py:574-582`) is lexical, not `realpath`.
  - The output uses `·`, `—` and `–`; a non-UTF-8 stdout raises.

## Spec compliance, by area

- **Config file.** `save_config` (`agents.py:202-247`) rewrites owned lines only. Comments, blank lines, unknown keys, CRLF and a missing final newline survive (`tests/test_agents.py:116-173`). A missing file starts from `agents.example`, which is comments only.
- **Discovery and catalog.** Both markers are read from `model:` lines only (`agents.py:104-112`). The source is `opencode api GET /api/model`; the fixture is the trimmed public catalog with a placeholder directory. A model without variants offers `provider default` only. Unknown image input shows as `[image?]`: accepted with a warning for a `needs: image` agent.
- **`set`.** All five refusals of the SPEC are implemented and tested. `parse_model_spec` splits the provider at the first `/` and the variant at the first `#`; model ids with slashes work.
- **Ownership and deploy.** A removal needs both "in the manifest" and "no longer deployed" (`agents.py:717-722`). Writes and removals pass `_target_path`, which admits only `agents/<name>.md` and `commands/<name>.md` inside the config dir; a traversal test covers it. The first-run backup comes before the first write and only without a manifest. `{{MODEL}}` is replaced by `str.replace`.
- **Reload.** Only `cmd_deploy` calls it (`agents.py:729-730`), and only when `--config-dir` was not passed and the target equals the default (`agents.py:649-654`). `install.sh` passes its arguments through, so a scratch deploy through it is safe.
- **Stale cache.** A failed fetch (non-zero exit, bad JSON, timeout) falls back to `.tmp/catalog.json` and reports it with its time (`agents.py:397-417`). An empty `data` array counts as a success and replaces the cache, which is right: no provider is enabled.
- **Interactive UI.** Screens, pickers, the 30-match rule, apply-then-deploy and the per-repo edit match the SPEC. `add_disabled_to_agents_md` (`agents.py:1047-1103`) is idempotent by exact name match and keeps the file's newline. Ctrl-C and end of input leave through one guard (`agents.py:1339-1341`).
- **Old tool.** `set-models.sh` and `models.example` are gone. `.gitignore` names `agents.conf`, `.tmp/` and `__pycache__/`.

## Safety (D13)

- **In the code**, only a deploy or a UI run without `--config-dir` can touch the live config dir or run `opencode reload`. That is the user's path by design.
- **In the tests**, nothing reaches `opencode`. Every fetch and reload uses an injected runner or a mocked `find_opencode` (`tests/test_agents.py:224-289`, `921-936`, `1159-1223`). Every config dir is under a temp directory, and the default-dir tests patch `HOME`. The one test that runs the real script uses `list`, which needs no opencode.
- **By hand**, the reports in `.tmp/reports/` record `--config-dir` for every deploy and UI run. One `set` ran without it (task 2.3); it saves `agents.conf` only. The workers' metadata snapshots of the live dir are identical before and after and contain no manifest.

## Quality: D11

`agents.py` is 1,413 lines in five marked sections, about 65 short functions. I/O is injected (`out`, `err`, `fetch`, `runner`, `input_fn`), which is what makes it testable. **D11 holds: keep one file.** It runs as a script and is imported as a flat module by the tests, and phases 3 and 4 add nothing to it. Revisit only past about 2,000 lines or with a second interface. No dead code.

## Tests

70 tests by the per-task reports. They assert bytes, files and exit codes. Gaps: the interactive loop (W3) and the unreadable-manifest branch (`agents.py:688-692`).

## Consistency: what the build decided

Docs belong to the orchestrator; none of this is a fix task.
- **Sample text.** The tool prints `(no model)` and always `effort: …`. The SPEC sample (`docs/SPEC.md:131-134`) says `(no model yet)` and omits the effort on two rows. The agent screen is one option per line, and options 1 and 2 are hidden for a non-assignable agent.
- **Picker order.** For a `needs: image` agent it sorts by image rank, so providers repeat once per band (`agents.py:991-996`). This reconciles "grouped by provider" with "image-capable first".
- **Effort carry-over.** A new model keeps the current effort when it has the same variant, else `provider default` (`agents.py:1170-1174`).
- **No opencode, no cache.** The command exits with "opencode not found" (`agents.py:391-394`). This follows task 2.1, not the stale-cache sentence of the SPEC.
- **Streams.** Notices, warnings and the backup line go to stderr; result rows go to stdout.
- **Unreadable manifest.** The deploy stops with an error (`agents.py:688-692`).
- **`set`, `enable`, `disable` save only.** A `deploy` or a UI change is needed before opencode sees it. The README (phase 4) must say so.
- **Wording.** `agents.example:3-4` says "not by hand"; `docs/SPEC.md:75` says "Safe to edit by hand". Both are true; pick one.
- **Deploy summary.** It has a third value, `-> default`, for agents that use the model picked in opencode.
- **README.** `README.md:60-67` and `93-96` still document the removed tool. Expected until phase 4; nothing is pushed.
- **For phase 3.** After task 3.3 the user's local `agents.conf` has a `hands=` line. It becomes an unknown key with a notice on every screen until it is renamed or removed. The phase 3 TLDR should say so.

## Could not verify

- **Tests not run.** My shell allows `git status`, `git diff`, `git log`, `git show` and `date` only. The per-task reports say 70 tests pass at `3c93b55`.
- **opencode not run.** The 2.3 scratch check (`opencode --standalone debug agents` listing `mind` and `hands`) rests on its review report.
- **Python 3.8.** Checked by reading only; the machine has 3.14.
- **Two opencode behaviors.** Which service `opencode reload` reaches from another working directory, and what opencode does with an agent whose `model:` value it does not know (the basis of W2).
- **The manifest in the global config dir.** Phase 1 confirmed opencode ignores it in a project's `.opencode/` only.
- **The live config dir itself.** I compared the workers' snapshots in `.tmp/`; I could not list the directory.
- **Windows and non-UTF-8 terminals.**
