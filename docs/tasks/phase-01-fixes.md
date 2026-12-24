# Phase 1 fixes

From the phase review of `573b3e4..40f8944`. Read first: `docs/v2-facts.md`, `docs/SPEC.md` (D2, D3, D5, D15), `docs/PLAN.md` (ground rules).

The migration is correct. `agents/hands.md` and `agents/mind.md` are not touched by these fixes.

- [x] F1 Rewrite "Consequences for the plan" against the SPEC as committed
- [x] F2 Record two permission facts that phase 3 depends on
- [x] F3 Correct two claims in `docs/PLAN.md` about reload

## F1 Consequences vs. SPEC

**Problem.** `docs/v2-facts.md` lines 317-322 argue with a SPEC that no longer exists. The SPEC committed in the same range already carries the verified values: D2 says 46 models, 15 variant sets and nine models without variants; D3 says 9,139 models over 236 providers; D5 says the depth limit is 1; task 1.2 keeps `question` denied. The phrases "SPEC says 27 models / 13 sets", "SPEC says 114 entries", "Update those numbers", "D3 wording", "Task 1.2's condition" and "contradicts SPEC D5's premise" send the next worker after numbers and wording that are already right.

**Files.** `docs/v2-facts.md`, section "Consequences for the plan".

**Expected outcome.**
- Each bullet says what the SPEC says now, or drops the stale quotation.
- No value changes, neither in the SPEC nor in the facts. (114 is the length of the old script's list in the local `models` file, which is where D3 puts it now.)

## F2 Two permission facts are missing

**Problem.** Phase 3 builds the final permission lists on `docs/v2-facts.md`. Two behaviors that the file's own data shows are not in it.

1. **The `.env` prompt is overridden.** In both resolved lists (lines 89-93 and 112-116) the agent's own `read * -> allow` comes after the base `read *.env -> ask` and `read *.env.* -> ask`. By the last-match-wins rule that items 7 and 9 record, the prompt never fires: `hands` and `mind` read `.env` files unasked. V1 behaved the same, so this is not a migration defect. It will carry into `vision` and `doubt`, whose lists are "default deny, then allow `read`" (`docs/tasks/phase-03.md`, tasks 3.1 and 3.2). It was never tested.
2. **A scratch agent merges with a same-named global one.** A project agent does not replace the globally deployed agent of the same name. Its permission list is appended after the global one's. `.tmp/agents-1.2.json` shows it for `hands`: base rules, then the global V1 block (lines 293-350, `edit * allow` twice), then the project V2 block (lines 353-405, `edit * allow` once), then the base denies. Nothing records it, so the scratch checks in tasks 2.3 and 3.4 will show the old global `mind` rules next to the new ones.

**Files.** `docs/v2-facts.md`: a new item 12, and one line per fact in "Consequences for the plan".

**Expected outcome.**
- Fact 1 carries a command and its output. Trial in `.tmp/spike` with `opencode --standalone run` and a `--model`, as items 6 to 9 did. The dummy `.env` holds a marker value and nothing real. Run the same prompt for a scratch agent that has `read * allow` and for a control scratch agent with no `read` rule of its own. Check on the control first that an `ask` is visible at all under the flags used. Record what each did. If the result differs from what the rule order predicts, record what happened instead. Delete the trial agents and the dummy file afterwards.
- The consequence for fact 1 names, per agent, the rule phase 3 must add or drop so that `.env` files prompt again. The decision stays with the user.
- Fact 2 quotes the two `hands` blocks with their line numbers. Its consequence: a scratch check compares the last block only, or uses a name that is not deployed globally.
- `agents/hands.md` and `agents/mind.md` stay as they are until phase 3.

## F3 Two claims in PLAN

**Problem.** `docs/PLAN.md` line 40 says each deploy's reload makes "a running session pick up the new agents at its next step". Item 5 of the facts (lines 163-180) tested new `opencode run` sessions only. An already-open session is untested, and it is the one the user is in after deploying. Line 28 says the background service "ignores the scratch project"; item 5 shows it loading the scratch agents after a reload.

**Files.** `docs/PLAN.md`, lines 28 and 40.

**Expected outcome.**
- Line 40: a new session sees the new agents after the reload; an open session was not tested and should be reopened.
- Line 28: the service keeps its agent files until `opencode reload`.
- `docs/SPEC.md` needs no change: sections 4 and 7 already speak of the service, not of a session.
