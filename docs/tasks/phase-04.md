# Phase 4: READMEs

Read first: `docs/SPEC.md` (section 7), `docs/v2-facts.md`, `docs/PLAN.md` (ground rules).

- [x] 4.1 README in English (default) and Russian

## 4.1 README in English and Russian

Files: `README.md` (rewritten), `README.ru.md` (new).

Written last, from the real state of the repo. Run `./agents.py`, `./agents.py --help` and `./agents.py models`, and read the final agent files before writing.

Do:

- Title: "Mind & Craft for OpenCode", with one line for the whole set: mind plans, craft builds, vision sees, doubt questions.
- Same sections in the same order in both files. The first line of each links to the other: "English | Русский".
- Sections: the idea (one line per agent), quick start, the loop and the gate, the settings tool (screens and commands), disabling (global, per repo, hard per repo), adding your own agent (the two markers), upgrading from `set-models.sh`, files, the legacy branch.
- The upgrade note: the old worker was called `hands`. Delete `~/.config/opencode/agents/hands.md` once, because the new tool never removes a file it did not deploy.
- Replace "restart opencode after any change" with the reload step verified on v2.2.0: a running background service applies changed agent files after `opencode reload`, which the tool runs after each deploy. Standalone sessions read fresh. No restart is needed. The old README's depth claims also hold on this version, so they are not called false.
- Russian reads naturally. Agent names, commands, file names and config keys stay in English.

Done when:

- Every command and screen in both files matches the tool's real output.
- Both files have the same sections in the same order.
- The READMEs and `agents.example` name no provider or model. They point to `./agents.py models` instead.
