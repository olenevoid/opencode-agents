# Phase 3 review: agents, prompts, `/start`

Range: `c68229b..31c4b84`. Verdict: **compliant, with three fixes** (`docs/tasks/phase-03-fixes.md`). Nothing critical.

## What was checked, and how

Read only. My shell was denied, so I could not run `git log`, `git diff`, the tests or opencode. I read the final state of the six files and compared it with SPEC sections 3, 5, 6, D4 to D10, D15 and `docs/tasks/phase-03.md`. The per-task reports in `.tmp/reports/` were not there to read, so the scratch checks, the `/start` dry run and the launcher transcript rest on nothing I could see.

## Spec compliance

- Frontmatter and permissions: all four files match section 3 and D15. `vision` and `doubt` are default-deny with only the listed allows; `mind` and `craft` keep default-allow with explicit denies. `question`, `external_directory` and `subagent` are denied where required (`craft.md` 30-38; covered by `"*": deny` in the other two).
- `mind` body (`agents/mind.md` 85-128): 44 lines, seven parts in the order of section 5. Test commands are gone; the `subagent` allowlist is `craft`, `doubt`, `vision`, `explore`, `general` (59-76). A missing `doubt` and a missing `vision` are both handled (116, 119, 123).
- `craft` (41-64): 24 lines, both job types with their steps, no `vision`, no other agent (D10).
- `vision` (20-34): 15 lines, the four report parts. `doubt` (92-109): 18 lines, input, job and output per section 5.
- `/start` (`commands/start.md`): `# Workflow` opens with the gate sentence, the peak-hours text matches section 6, `# Subagents` is asked once and added only when named, no `docs/reviews/`. No step writes project code.

## Findings

**Critical**: none.

**Warning**

1. `/start` writes outside `docs/` (`commands/start.md` 22, 11), which `mind` cannot (`agents/mind.md` 20-25). Fix F1.
2. `install.sh` 153-158: "Verified" may point at a shadowing launcher. Fix F2.
3. No test covers the prompt files (F3). The launcher does have a no-terminal test (`tests/test_agents.py`, near 1900-1914).
4. The 3.5 dry-run transcript and the 3.6 terminal-path transcript that the task asked for are not in the task file or in `.tmp/reports/`.

**Suggestion**

- **The gate and a plain "yes".** The listed words are caught, and a question is excluded even when it contains "do it". What is left open: after `mind` proposes a small fix and stops, the user answers "yes" or "ok". "Not sure it was a go? It wasn't" makes that not a go, so `mind` asks once more. Safe but noisy. One added sentence would settle it: a "yes" to a proposal you just made is a go. This changes the user's spec text, so it is their call.
- `agents/doubt.md` 104 "Ask no questions" restates the `question` deny; "never push" in `craft.md` 57 and `mind.md` 98 restates `git push*`. All three are in the SPEC or the task, so they stay unless the SPEC changes.
- `commands/start.md` 40 says "Do not overwrite existing files" while steps 7 and 8 add sections to a possibly existing `AGENTS.md`. Say "add the section if missing; never rewrite the file".
- `install.sh` 92 appends to `~/.profile`. zsh login shells (the macOS default) do not read it; a user on zsh would be told a new terminal is enough when it is not.
- `tests/test_agents.py` 928-1885 still uses `hands` as a made-up agent name in its fixtures. Harmless, but rename to `craft` when that file is next touched.
- `README.md` still describes `hands` and `set-models.sh`; that is phase 4.

## Safety of `install.sh`

- Nothing hangs: every `read` is behind `[ -t 0 ]` (`install.sh` 111), and a failed `read` is treated as "no".
- `sudo` appears once, in the opt-in `/usr/local/bin` branch (79).
- An unmarked launcher is asked about before replacement (27-40); a marked one is replaced. Replacement goes through a temp file and `mv -f`, so there is no half-written launcher.
- The no-terminal path prints one line and returns 0.
- Open, by design: the replace check and the `mv` are not atomic (54-59). Only two installers racing in the same directory could hit it.

## Consistency

- `hands` is gone from `agents/`, `commands/`, `agents.py` and `agents.example`. It remains in `README.md` (phase 4), in the phase 1 and 2 records (history), in `docs/v2-facts.md` (the baseline), and as a fixture name in the tests.
- SPEC, PLAN and the task file match what was built. The SPEC left nothing open that the build had to decide, apart from the "yes" case above.
- The PLAN still lists the `.env` prompt and the git `--output` question as the user's decisions. Both still apply to the new files: `doubt` has `git diff *`, `git log *`, `git show *` (`agents/doubt.md` 36-53).

## Not verified

- Tests: not run. opencode: not run. The resolved permissions and `mode` of the four agents come from reading the frontmatter.
- That opencode loads a project's `AGENTS.md` into every primary agent. The gate for `build` and `plan` rests on it.
- That `/start` is unavailable or harmless when `mind` is off.
- The launcher in a real terminal, and the `sudo` path (by reading only).
