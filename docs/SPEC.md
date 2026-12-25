# Specification: opencode-agents v2 upgrade

Status: the upgrade is implemented. The user deploys it by hand with `./agents.py`. Open decisions are listed in `docs/PLAN.md`.

## 1. Purpose

Bring the repo up to OpenCode V2 and make it safe to publish:

- Agent files in native V2 syntax (the current ones use deprecated V1 frontmatter).
- One settings tool for every custom agent in this repo: model, effort, on/off.
- All four agents named after faculties of one person: `mind`, `craft`, `vision`, `doubt`. `hands` becomes `craft`.
- Two new subagents: `vision` for visual and spatial analysis, `doubt` for phase reviews.
- Disabling per repo and globally.
- Lean prompts, and a strict "no code without an explicit go" rule.
- An English README (default) and a Russian one.

The facts from phase 1 are recorded in `docs/v2-facts.md` (OpenCode v2.2.0).

## 2. Decisions

| # | Decision | Why |
|---|----------|-----|
| D1 | Migrate to V2 first, before anything else. | V1 frontmatter is deprecated, `temperature` is already ignored, and a file that mixes both formats has its V1 keys dropped. |
| D2 | Effort is opencode's "variant": `provider/model#variant`, defined per model. Effort menus are built from the chosen model, and "provider default" is always offered. | Variants differ per model: the live catalog on this machine has 15 different variant sets across 46 models, and nine models have none. An unknown variant is an error. |
| D3 | The model list comes from the running opencode (`opencode api GET /api/model`), not from the cached catalog file. | The live list is what the user's setup enables: 46 models across 3 providers here. The raw cache holds 9,139 models across 236 providers, and the old script's hand-filtered list had 114 entries, much of it unavailable. `opencode models` prints ids only: no variants, no JSON. |
| D4 | The agent set is `mind`, `craft`, `vision`, `doubt`. `hands` is renamed to `craft`. | mind plans, craft builds, vision sees, doubt questions. A critic, an apprentice or any other person breaks the set: these are faculties of the same worker. |
| D5 | `doubt` replaces "a fresh `mind`" as the phase reviewer. `mind` becomes primary-only. | The reviewer gets its own model and effort in the UI and a lean prompt, and its permissions enforce "never fixes, never delegates". On v2.2.0 the depth limit is already 1, so this is a role decision, not a recursion fix. |
| D6 | `general` stays on `mind`'s allowlist. | User's call. It can edit files, so the gate names it. It cannot spawn: built-in `general` has `subagent` denied on v2.2.0. |
| D7 | Disabling has two scopes: global (tool toggle, the agent is not deployed) and per repo (a line in that repo's `AGENTS.md`). | An `AGENTS.md` line is an instruction, so it is soft. The tool toggle is hard. A hard per-repo switch also works, verified in phase 1: `agents.<id>.disabled: true` in a project's `.opencode/opencode.jsonc` removes a globally deployed agent there. |
| D8 | Every agent can be turned off, including `mind`. A command with `agent: X` in its frontmatter deploys only while `X` is deployed. | Consistent UI. With `mind` off, the user runs `build` and `plan`. |
| D9 | The tool manages only files that come from this repo (`agents/*.md`, `commands/*.md`). It never removes anything else and backs up before the first overwrite of a same-named file. | The repo will be public, and the tool should govern all of the user's custom agents. One consequence: the old tool's `hands.md` stays in the config dir until the user deletes it once. |
| D10 | `craft` does not mention `vision`. Only `mind` refers to it. | `craft` cannot spawn it anyway. `vision` gets its own, self-contained jobs. |
| D11 | The tool is one Python file, `agents.py`, standard library only. | Bash already needs python3 for JSON. Per-model variants, capability tags, safe deploy and tests are clumsy in bash. |
| D12 | Settings live in `agents.conf` (gitignored), with `agents.example` as the template. | Replaces `models`, `models.example` and `set-models.sh`. |
| D13 | No task writes to the live `~/.config/opencode/`. | A bad deploy would break the very agents that are running the work. Tests and opencode checks use a scratch project under `.tmp/`. The user deploys at the end. |
| D14 | `docs/reviews/` is dropped from the `/start` scaffold. | Nothing ever wrote to it. |
| D15 | `vision` and `doubt` use a default-deny permission list (`"*": deny` first, then allows). `mind` and `craft` keep default-allow with explicit denies. | Verified in phase 1: default-deny is safe for a read, glob, grep and skill agent, and it removes Code Mode. The two narrow agents don't need it. `mind` and `craft` keep it. |

## 3. Agents

| Agent | Mode | Model | Spawned by | May change |
|---|---|---|---|---|
| `mind` | primary | the model picked in opencode | the user | `docs/**` only |
| `craft` | subagent | assigned | `mind`, and built-in agents on request | the whole repo; commits, never pushes |
| `vision` | subagent | assigned, must accept image input | `mind` | nothing |
| `doubt` | subagent | assigned | `mind` | `docs/**` only |

Rules for all four files:

- Native V2 frontmatter only: `description`, `mode`, `model`, `permissions` as an ordered list. No `temperature`.
- `external_directory` is denied for all four. V2 allows it by default.
- `question` is denied for all four. V2 has the tool. Agents ask in plain text or not at all.
- `craft`, `vision` and `doubt` deny `subagent`.
- `read` and `grep` on `*.env` and `*.env.*` are denied on every agent; `*.env.example` is still allowed.
- Permission style per D15.
- `mind`'s `subagent` allowlist holds this repo's subagents plus built-in `explore` and `general`.
- Built-in agents (`build`, `plan`, `general`) are outside this repo's control. They can spawn any subagent if the user asks. Known and accepted.

## 4. Settings tool: `agents.py`

Python 3.8+, standard library only. It needs opencode: taken from the PATH, with `~/.opencode/bin/opencode` as the fallback.

### Config file

`agents.conf` at the repo root, gitignored. One `key=value` per line:

```
craft=opencode-go/deepseek-v4.1-flash#low
vision=zai-coding-plan/glm-5.4#high
doubt=
disabled=mind
```

- `<agent>=...` is the assignment. Empty or missing means not assigned.
- `disabled=` is a comma-separated list of names. Missing means none.
- Safe to edit by hand: the tool rewrites only the lines of keys it owns and leaves every other byte intact.
- Keys for unknown agents stay in the file and are ignored with a notice.
- If the file is missing, the tool starts from `agents.example`.
- `agents.example` is comments only: the format, and the fact that the tool manages the values. It lists no agents, because a missing key means not assigned.

Agent discovery: every `agents/*.md`, named by its file. Two markers in a template:

- `{{MODEL}}` on the `model:` line: the agent is assignable.
- `# needs: image` on the same line: the model must accept image input.

### Catalog

- Source: `opencode api GET /api/model`. It returns `{location, data}`. Each model in `data` has `providerID`, `id`, `variants[].id`, and `capabilities.input`, which contains `"image"` when the model accepts images.
- It is the catalog of the background service's current location, which reflects the global setup.
- The last successful result is cached in `.tmp/catalog.json` with a timestamp. If a fetch fails, the cache is used and reported as stale.
- If opencode is neither on the PATH nor at the fallback, a command that needs the catalog exits with "opencode not found".

### CLI

Every command works without a terminal and never prompts.

| Command | Effect |
|---|---|
| `agents.py` | interactive UI |
| `agents.py list` | agents with state, model and effort; a `needs image` suffix marks an agent whose model must accept images |
| `agents.py models [filter]` | live catalog: provider, model, variants, image tag |
| `agents.py set <agent> <provider/model[#variant]>` | assign model and effort, validated against the catalog |
| `agents.py enable <agent>` and `disable <agent>` | toggle |
| `agents.py deploy` | write enabled agents and commands to the opencode config dir |

`--config-dir <dir>` works with any command. Tests and scratch checks use it; the default is `~/.config/opencode`.
- `set`, `enable` and `disable` only save: a `deploy`, or a change in the UI, is needed before opencode sees it.
- The deploy summary has three values: `-> <model>`, `-> (no model)` for an enabled agent without one, and `-> off` for a disabled agent or a command whose agent is off.
- Result rows go to stdout; notices, warnings and the backup line go to stderr.
- In the picker of a `needs: image` agent, models are ordered by image rank, so a provider can appear once per band.
- A new model keeps the current effort when it offers the same variant, else the effort becomes the provider default.

Validation for `set`:

- The agent is assignable.
- The model is in the catalog.
- The variant is one of the model's variants, or omitted.
- For a `needs: image` agent, a model known to lack image input is refused. An unknown one is accepted with a warning.
- If no catalog is available, `set` refuses and says why.

### Launcher

`install.sh` can put a `opencode-agents` command on the PATH, so the UI opens from any project.

- It asks only when run from a real terminal. With no terminal, it adds nothing and says so.
- Default target: `~/.local/bin/opencode-agents`, a one-line script that calls this clone's `agents.py` with all arguments. No sudo.
- Opt-in alternative: `/usr/local/bin`, for every user. Only this choice uses `sudo` and asks for a password.
- If the target directory is not on the PATH, it appends one line to `~/.profile` and tells the user to open a new terminal.
- It verifies with `command -v` and reports the result. The launcher points at this clone: rerun `install.sh` after moving it.

### Deploy

- An agent is deployed when it is enabled and, if assignable, has a model.
- It is rendered to `<config>/agents/<name>.md`. `{{MODEL}}` is replaced by plain text substitution, never by a sed program built from data. The `# needs:` comment is removed.
- A command is deployed to `<config>/commands/<name>.md`, only while the agent named in its `agent:` frontmatter is deployed.
- Ownership: a deployed file is ours if it is in the manifest, or its name matches a current source file. A file is removed only if it is in the manifest and no longer deployed. Nothing else is touched or removed.
- Manifest: `<config>/.opencode-agents.manifest`, a JSON list of deployed paths, rewritten on every deploy. Phase 1 confirmed opencode ignores it.
- First run without a manifest, with same-named files present: they are copied to `.tmp/deploy-backup-<timestamp>/` before being overwritten.
- Output: one line per file, then the apply step. On v2.2.0 a running background service keeps the old agent files until `opencode reload`; standalone sessions read fresh. So a deploy to the default config dir runs `opencode reload` itself and prints `Reloaded opencode configuration.`. If opencode is not found or the reload fails, it prints `Run: opencode reload` instead. With `--config-dir`, nothing is reloaded. Never say "restart".

### Interactive UI

Plain numbered menus with `input()` only. No curses, no packages. Ctrl-C and end of input exit cleanly.

```
Mind & Craft — agent settings

  1) craft    on   opencode-go/deepseek-v4.1-flash   effort: default
  2) vision   on   (no model yet)
  3) doubt    off  opencode-go/kimi-k3.1-pro        effort: high
  4) mind     on   uses the model picked in opencode

  r) refresh models   46 models · 3 providers · fetched 2 min ago
  q) quit
```

```
vision — on
  model    (no model)
  effort   -

  1) change model
  2) change effort
  3) back
  4) turn off everywhere
  5) disable in one repo
```

- Main screen: one row per agent with its state. `r` forces a catalog refresh; the picker otherwise fetches when it opens.
- Model picker: asks for a filter (Enter lists all), numbered and grouped by provider. It marks the current model and image-capable models. For a `needs: image` agent, image-capable models come first and unknown ones are marked. More than 30 matches asks for a narrower filter.
- Effort picker: `provider default`, then exactly the chosen model's variants in catalog order. Marks the current one.
- Every change is saved and deployed at once, followed by "Applied." and the deploy summary.
- Turn off everywhere: the global toggle.
- Disable in one repo: asks for a repo path and shows the snippet. On confirmation it adds the name to the `Disabled:` line of that repo's `AGENTS.md` `# Subagents` section. It creates the section if missing, and the file only after asking. It then prints the hard per-repo snippet below.

### Per-repo disable

Soft, written by the tool into that repo's `AGENTS.md`:

```markdown
# Subagents

Disabled: vision
```

`mind` never spawns an agent on that line. It does without and says so.

Hard, printed by the tool for the user to merge into that repo's `.opencode/opencode.jsonc`:

```jsonc
{ "agents": { "vision": { "disabled": true } } }
```

## 5. Prompts

Rules for every agent prompt:

- Say only what the model must choose. Delete every sentence that restates a permission.
- English by default, another language when asked, never switch mid-job.
- Line budgets are targets, not caps.

| Prompt | Today | Target |
|---|---|---|
| `mind` | 85 | 65 or fewer |
| `craft` | 40 | 25 or fewer |
| `vision` | new | 25 or fewer |
| `doubt` | new | 30 or fewer |

### The gate

In `mind`, and as one sentence in every `AGENTS.md` that `/start` writes:

> Code changes start only when the user explicitly says to implement: "implement", "go ahead", "do it", "start the loop", "next task", "next phase".
> - A question, an idea, a bug report, a review request, or a "can we / should we / how would we" is not a go. Answer in text. If it implies work, propose it (a plan or task files) and stop.
> - Normal flow: discuss, write task files, wait, explicit go, run the loop.
> - A small fix or small feature may skip the task file, never the go: say what you would change, ask, and stop.
> - Not sure it was a go? It wasn't.
> - A "yes" or "go ahead" in reply to a change you just proposed is a go, for that change only.
> - This binds every subagent that can change files (`craft`, `general`), not only the loop.

### `mind`, in this order

1. Role: planning and review brain. All code work goes through workers. It writes only `docs/`.
2. The gate.
3. The dev loop as today, plus: one worker at a time, never in the background; never resume an implementer's session for a review; never pass a model to a worker.
4. Phase review: spawn `doubt`. If `doubt` is unavailable, skip the review and say so in the TLDR.
5. Vision: never judge an image when `vision` is available. For UI, layout and 3D work, add "screenshots in `.tmp/`" to the task's criteria and send them to `vision` before checking the task off. Its findings become tasks. A `vision` job states the image paths, the question, and what "correct" means.
6. Subagents: only what the `subagent` tool lists, minus `Disabled` in `AGENTS.md`.
7. Questions and output.

Moved out of `mind`: peak hours and the docs structure (both into `AGENTS.md`), specialist mode (now `doubt`). `mind` loses its test commands; `craft` and `doubt` run tests.

### `vision`

Reports (a) what is in the image, (b) spatial facts: position, alignment, overlap, proportion, (c) findings against the question, most severe first, each with its location, and (d) what it could not read or is unsure about. It never guesses small or blurry details.

### `doubt`

Input: phase name, completed tasks, commit range, pointers to SPEC and PLAN. It reads the diffs and the code, runs the tests, and judges spec compliance, correctness and edge cases, quality, safety, and test adequacy. It writes `docs/tasks/<phase>-fixes.md` with unchecked tasks (problem, files, expected outcome), or reports "no fixes needed" and writes nothing. Findings are reported by severity with file and line references.

## 6. `/start` and the AGENTS.md template

- `# Workflow` opens with the gate sentence, so it binds every primary agent: `build`, `plan` and `mind`. It then says how implementation runs when `mind` is available, and describes the docs structure (SPEC, PLAN, `tasks/`). No `docs/reviews/`.
- `# Peak Hours` (same question as today) carries the full procedure: before each task in the loop, run `date`. Inside the window, stop cleanly and report "Paused for peak hours: X done, Y to go, resuming after HH:MM".
- New optional `# Subagents` section with a `Disabled:` line. `/start` asks once, in plain text, whether any subagent should stay off in this project, and adds the section only if the answer names one.
- Still never overwrites existing files.

## 7. README

- Title: "Mind & Craft for OpenCode", with one line for the whole set: mind plans, craft builds, vision sees, doubt questions.
- `README.md` is English and the default. `README.ru.md` is Russian. Each opens with a link to the other.
- Same sections in the same order. Written last, from the real output of the tool.
- Sections: the idea (one line per agent), quick start, the loop and the gate, the settings tool, disabling, adding your own agent, upgrading from `set-models.sh`, files, the legacy branch.
- The upgrade note: the old worker was called `hands`. Delete `~/.config/opencode/agents/hands.md` once, because the new tool never removes a file it did not deploy.
- Replaces "restart opencode after any change" with the reload step verified on v2.2.0: a running background service applies changed agent files after `opencode reload`, which the tool runs after each deploy. Standalone sessions read fresh. No restart is needed.
- Russian keeps agent names, commands, file names and config keys in English.

## 8. Out of scope

- The model and effort of the main agent. Opencode's `/models` handles that.
- Built-in agents.
- Other repos' opencode config. The tool appends to an `AGENTS.md` only when asked.

## 9. Verification

- Tests: `python3 -m unittest discover -s tests -t .`, standard library only.
- opencode behavior is checked in a scratch project under `.tmp/` with `opencode --standalone`, never against the live config dir.
- Resolved permissions are compared through `opencode debug agents`.
