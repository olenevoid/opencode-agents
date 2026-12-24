# Phase 2: the settings tool

Read first: `docs/SPEC.md` (section 4, decisions D3, D9, D11 to D13), `docs/v2-facts.md` (items 2, 3, 5 and 11), `docs/PLAN.md` (ground rules and names).

The worker is still named `hands` throughout this phase. The SPEC's examples show the final names.

All tests run against temporary directories and a recorded catalog sample. Nothing in this phase writes to the live `~/.config/opencode/`.

- [x] 2.1 `agents.py`: config file and model catalog
- [x] 2.2 `agents.py`: assign, enable, disable from the command line
- [x] 2.3 `agents.py deploy`: ownership rules, installer, retire `set-models.sh`
- [x] 2.4 Interactive UI

## 2.1 Config file and model catalog

Goal: the foundation without UI or deploy: read and write `agents.conf`, fetch and parse the live model catalog.

Files: `agents.py` (new), `agents.example` (new), `tests/` (new).

Do:

- **Agent discovery.** Every `agents/*.md`, named by its file. Assignable if it contains `{{MODEL}}`. Needs image input if the `model:` line carries `# needs: image`.
- **Config.** `agents.conf` with `<agent>=<provider/model[#variant]>` lines and one `disabled=a,b` line. Saving changes only the lines of keys the tool owns and leaves every other byte intact. Unknown agent keys stay in the file and are ignored with a notice. A missing file starts from `agents.example`.
- **`agents.example`.** Comments only: the format, and the fact that the tool manages the values. It lists no agents, because a missing key means not assigned.
- **Catalog.** `fetch_catalog()` runs `opencode api GET /api/model` and parses the `data` array into providers, models, each model's variants (`variants[].id`) and image input (`capabilities.input` contains `"image"`). Save a trimmed recording of that output in `tests/` as the fixture. The last good result is cached in `.tmp/catalog.json` with a timestamp. A failed fetch falls back to the cache and reports it as stale.
- **Finding opencode.** Use `opencode` from the PATH. If it is not there, fall back to `~/.opencode/bin/opencode`. If neither exists, every command that needs the catalog exits with a message that says so.
- **CLI.** `agents.py models [filter]` prints provider, model, variants and image tag. `agents.py list` prints each agent with state, model and effort. `--config-dir` is accepted everywhere.
- **Tests.** Config round-trip, byte-preserving save, discovery on a fixture directory, catalog parsing on the recorded sample, stale-cache fallback, the opencode lookup.

Done when:

- Tests pass.
- `./agents.py models` on this machine shows the same providers and model count as `opencode api GET /api/model`, with variants and the image tag.
- `./agents.py list` shows every file in `agents/`.

## 2.2 Assign, enable, disable from the command line

Goal: scripted changes with validation and no prompts.

Do:

- `set <agent> <provider/model[#variant]>` assigns model and effort. It refuses, with a clear message, when the agent is not assignable, the model is not in the catalog, or the variant is not one of the model's variants. For a `needs: image` agent it refuses a model known to lack image input and accepts an unknown one with a warning. With no catalog it refuses and says why.
- `enable <agent>` and `disable <agent>`.
- Each command prints the resulting state of the agent.
- No command prompts. If input is needed, exit with an error that names the missing argument.
- Tests cover every refusal and each successful change, with a fake catalog.

Done when: tests pass, and a `set` with a real model from the live catalog succeeds and survives a following `list`.

## 2.3 Deploy

Goal: deploy exactly this repo's agents and commands, and never touch anyone else's files.

Do:

- **Render.** An agent is deployed when it is enabled and, if assignable, has a model. It is written to `<config>/agents/<name>.md`. `{{MODEL}}` is replaced by plain text substitution, never by a sed program built from data. The `# needs:` comment is removed. A command is written to `<config>/commands/<name>.md`, only while the agent in its `agent:` frontmatter is deployed.
- **Ownership.** A deployed file is ours if it is in the manifest or its name matches a current source file. A file is removed only if it is in the manifest and no longer deployed. Nothing else is touched or removed.
- **Manifest.** `<config>/.opencode-agents.manifest`, a JSON list of deployed paths, rewritten on each deploy. Phase 1 confirmed opencode ignores it.
- **First run.** Without a manifest, with same-named files present: copy them to `.tmp/deploy-backup-<timestamp>/` before overwriting.
- **Output and apply.** One line per file (`<name> -> <model or off>`). Then, for the default config dir only, run `opencode reload` and print `Reloaded opencode configuration.`. If opencode is not found or the reload fails, print `Run: opencode reload` instead (`docs/v2-facts.md` item 5: the background service keeps old agent files until a reload). With `--config-dir`, nothing is reloaded. Unit-test this with the opencode call mocked, and never let a test call the real `opencode reload`. Never say "restart".
- **Installer.** `install.sh` creates `agents.conf` from `agents.example` if it is missing, checks for python3, and runs `agents.py deploy`.
- **Retire the old tool.** Remove `set-models.sh` and `models.example`. If the legacy local `models` file exists, report its `hands=` value to the user and then delete it; that model is assigned again in the UI at the end. In `.gitignore`, replace `models` with `agents.conf`.
- **Tests.** Rendering, each ownership rule (unmanaged file untouched, manifest entry removed, disabled agent removed, command follows its agent), first-run backup and manifest round-trip.

Done when:

- Tests pass.
- The scratch check passes: first reset the scratch project (delete its `.opencode/opencode.jsonc` and its trial agents, so the phase 1 experiments do not interfere), then deploy with `--config-dir .tmp/spike/.opencode` and run `opencode --standalone debug agents` from `.tmp/spike`. It lists `mind` and `hands`. The scratch copies merge with the globally deployed ones, so read only the appended block of their rules (`docs/v2-facts.md` item 12), and record which `model` the merged `hands` shows.
- The live config dir is unchanged.

## 2.4 Interactive UI

Goal: the two screens in SPEC section 4, "Interactive UI".

Do:

- **Main screen.** One row per agent with name, state, model and effort, then `r) refresh models` with the count, providers and fetch age, and `q) quit`.
- **Agent screen.** Current model and effort, then `1) change model`, `2) change effort`, `3) back`, `4) turn off everywhere`, `5) disable in one repo`.
- **Model picker.** Asks for a filter (Enter lists all). Numbered and grouped by provider. Marks the current model and image-capable models. For a `needs: image` agent, image-capable models come first and unknown ones are marked. More than 30 matches asks for a narrower filter.
- **Effort picker.** `provider default`, then exactly the chosen model's variants in catalog order. Marks the current one.
- Every change is saved and deployed at once, followed by "Applied." and the deploy summary.
- **Disable in one repo.** Asks for a repo path and shows the snippet. On confirmation it adds the name to the `Disabled:` line of that repo's `AGENTS.md` `# Subagents` section. It creates the section if missing, and the file only after asking. It then prints the hard per-repo snippet from SPEC section 4.
- Plain numbered menus with `input()` only. No curses, no packages. Ctrl-C and end of input exit cleanly.
- Tests for the pure helpers: row formatting, filtering, snippet text. The menus are checked by hand, with piped input.

Done when:

- Tests pass.
- A session recorded in `.tmp/ui-transcript.txt` shows: set a model, set an effort, disable and re-enable an agent, and disable in one repo against a scratch repo.
