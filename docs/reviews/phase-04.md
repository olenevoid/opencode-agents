# Phase 4 review: READMEs

Scope: task 4.1. Commits `37cc49e..a6c8092` (`a6c8092` is the README commit).

## Verdict

Not clean: five warnings, six suggestions. The READMEs are accurate on every command, screen and path I could check, the two files agree, and the hygiene of `README.md`, `README.ru.md` and `agents.example` is clean. The problems are one claim that is false in this clone (the legacy branch), and facts a new user needs that are missing.

Fixes: `docs/tasks/phase-04-fixes.md`.

## How this was reviewed

My shell was denied. I did not run `git log`, `git show`, the tests or opencode. I read the final state of `README.md`, `README.ru.md`, `agents.example`, `agents.py`, `install.sh`, the four `agents/*.md`, `commands/start.md`, `tests/test_prompt_files.py`, `docs/` and `.gitignore`. For the branch claim I read `.git/refs/heads` and `.git/packed-refs`. The help text was compared with `.tmp/readme-help.txt`, and the OpenCode docs at https://opencode.ai/v2/docs/agents were read for agent selection.

## Warning

1. **The legacy branch is not in this clone.** `README.md:186`, `README.ru.md:186` name `dark-factory-roles`. The refs hold `main` and `origin/main` only. The branch may exist on the remote unfetched; I could not check.
2. **No way given to make `mind` the active agent.** `README.md:35`, `README.ru.md:35`. OpenCode starts a session on `build`; `mind` is selected per session, or by `default_agent`. How the TUI switches, and whether `/start` selects `mind`, is not recorded in `docs/v2-facts.md`.
3. **"Adding your own agent" is incomplete.** `README.md:163-166`. A new agent is not on `mind`'s `subagent` allowlist (`agents/mind.md:59-76`), so `mind` will not spawn it, and `tests/test_prompt_files.py:134-144` fails when the allowlist changes. `test_frontmatter_has_no_v1_or_temperature_keys` (`:190-203`) also runs over every file a user adds under `agents/` and `commands/`. None of this is in the README. The second marker is defined by itself.
4. **`disable` from the command line needs a `deploy`.** `README.md:144`. True per `agents.py:901-920`. The caveat exists at `README.md:127`, far from the command. `/start` going with `mind` (SPEC D8) is not said anywhere.
5. **`docs/` is not ready for publishing.** `docs/SPEC.md:3` and `docs/PLAN.md:3` say "Status: in progress". `docs/PLAN.md:34` ("Today `mind` and `hands` are deployed globally") and `:43-48` are notes to the maintainer in the present tense.

## Suggestion

1. `README.md:87`, `:98` and the same lines in `README.ru.md`: the `vision` row has two spaces before `on`, `craft` has three. Both names are five characters; `agents.py:554-562` gives both three.
2. `README.md:129-138`: `mind -> default` appears in the example and is not explained. `README.md:100`: "46 models · 3 providers" is the count on one machine.
3. `README.md:170`: the backup of same-named files on the first deploy (`agents.py:752-762`) is not mentioned. An upgrader's old `mind.md` and `start.md` go through it.
4. `agents.example:4`: "warns about a value it cannot validate". Without any catalog nothing is checked (`agents.py:319-320`).
5. Russian: "условие старта" against "разрешение" for the gate (`README.ru.md:37`, `:49`, `:53`); "живой каталог" (`:122`); "модель с изображениями" (`:121`); "поговорите с `mind`" (`:35`); "Ветка legacy" (`:184`). The rest reads naturally, and agent names, commands, file names and config keys stay in English.
6. `docs/SPEC.md:67-68`, `:147`, `:149`, `docs/v2-facts.md` and `tests/` name the maintainer's providers and models. They are evidence, not secrets, so this is the user's call. `docs/tasks/phase-03-fixes.md:5` and `docs/reviews/phase-02.md:42`, `phase-03.md:7`, `:26` point into `.tmp/reports/`, which is gitignored.

## Checked and correct

- `--help` text, the `list` rows apart from the spacing in Suggestion 1, the main screen and the `vision` agent screen (`agents.py:538-562`, `:996-1041`).
- The deploy summary and its three values (`agents.py:635-675`), `Applied.` (`:1201`), and the reload step: run only for the default config dir (`:784-785`, `:701-706`). This agrees with `docs/v2-facts.md` item 5. No "restart" is promised.
- Depth limit 1 and `general` denying `subagent`: item 6. The hard per-repo switch: item 7. The `.env` limit: item 12.
- `install.sh` prompts, the default `~/.local/bin`, the opt-in sudo path and the `~/.profile` line (`install.sh:44-157`). The first deploy is `mind` and `/start`.
- The three ways to disable, the two markers, and the upgrade note. `hands` and `set-models.sh` appear in the upgrade section only.
- Twelve headings in the same order in both files, with the same numbers and facts. The first lines link to each other.
- Hygiene: no provider or model names, personal paths, credentials or `.tmp/reports` references in the two READMEs or `agents.example`. No credential in any file I read.

## Not verified

- The commit range and the diffs. I read the final files.
- The test suite. The task report says 95 tests pass at `a6c8092`.
- That the `dark-factory-roles` branch exists anywhere.
- How a session selects `mind` in the TUI, and whether `/start` does it.
- Which files under `docs/` are tracked. A commit in the task report touched `docs/`, so at least the task files are.
- The license. The repo has none; it is the user's open decision, as is the `.env` prompt.
