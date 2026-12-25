# Specification: opencode-agents v2 upgrade

Status: the upgrade is implemented. The user deploys it by hand with `./agents.py`. Open decisions are listed in `docs/PLAN.md`.

## 1. Purpose

Bring the repo up to OpenCode V2 and make it safe to publish:

- Agent files in native V2 syntax (the current ones use deprecated V1 frontmatter).
- One settings tool for every custom agent in this repo: mode, model, effort, on/off, and whether it uses the model picked in opencode.
- All four agents named after faculties of one person: `mind`, `craft`, `vision`, `insight`. `hands` became `craft`, `doubt` became `insight`.
- `vision` as a visual worker (look and make jobs) and `insight` for planning, phase reviews and consults.
- Disabling per repo and globally.
- Lean prompts, and a strict "no code without an explicit go" rule.
- `/update` refreshes the `# Workflow` block of an existing `AGENTS.md`; `/start` marks that block and asks the peak-hours, subagent and language questions once.
- The reply language comes from the project's `# Language` section in `AGENTS.md`.
- An English README (default) and a Russian one.

The facts from phase 1 are recorded in `docs/v2-facts.md` (OpenCode v2.2.0); items 13 to 15 were checked on v2.4.6.

## 2. Decisions

| # | Decision | Why |
|---|----------|-----|
| D1 | Migrate to V2 first, before anything else. | V1 frontmatter is deprecated, `temperature` is already ignored, and a file that mixes both formats has its V1 keys dropped. |
| D2 | Effort is opencode's "variant": `provider/model#variant`, defined per model. Effort menus are built from the chosen model, and "provider default" is always offered. | Variants differ per model: the live catalog on this machine has 15 different variant sets across 46 models, and nine models have none. An unknown variant is an error. |
| D3 | The model list comes from the running opencode (`opencode api GET /api/model`), not from the cached catalog file. | The live list is what the user's setup enables: 46 models across 3 providers here. The raw cache holds 9,139 models across 236 providers, and the old script's hand-filtered list had 114 entries, much of it unavailable. `opencode models` prints ids only: no variants, no JSON. |
| D4 | The agent set is `mind`, `craft`, `vision`, `insight`. `hands` was renamed to `craft`, `doubt` to `insight`. | mind orchestrates, craft builds, vision sees and makes, insight thinks. Faculties of the same worker. |
| D5 | `insight` (born as `doubt`) replaces "a fresh `mind`" as the phase reviewer. `mind` is primary by default. | The reviewer gets its own model and effort in the UI and a lean prompt, and its permissions enforce "never fixes, never delegates". On v2.2.0 the depth limit is already 1, so this is a role decision, not a recursion fix. |
| D6 | `general` stays on `mind`'s allowlist. | User's call. It can edit files, so the gate names it. It cannot spawn: built-in `general` has `subagent` denied on v2.2.0. |
| D7 | Disabling has two scopes: global (tool toggle, the agent is not deployed) and per repo (a line in that repo's `AGENTS.md`). | An `AGENTS.md` line is an instruction, so it is soft. The tool toggle is hard. A hard per-repo switch also works, verified in phase 1: `agents.<id>.disabled: true` in a project's `.opencode/opencode.jsonc` removes a globally deployed agent there. |
| D8 | Every agent can be turned off, including `mind`. A command with `agent: X` in its frontmatter deploys only while `X` is deployed. | Consistent UI. With `mind` off, the user runs `build` and `plan`. |
| D9 | The tool manages only files that come from this repo (`agents/*.md`, `commands/*.md`). It never removes anything else and backs up before the first overwrite of a same-named file. | The repo will be public, and the tool should govern all of the user's custom agents. One consequence: the old tool's `hands.md` stays in the config dir until the user deletes it once. |
| D10 | `craft` does not mention `vision`. Only `mind` refers to it. | `craft` cannot spawn it anyway. `vision` gets its own, self-contained jobs. |
| D11 | The tool is one Python file, `agents.py`, standard library only. | Bash already needs python3 for JSON. Per-model variants, capability tags, safe deploy and tests are clumsy in bash. |
| D12 | Settings live in `agents.conf` (gitignored), with `agents.example` as the template. | Replaces `models`, `models.example` and `set-models.sh`. |
| D13 | No task writes to the live `~/.config/opencode/`. | A bad deploy would break the very agents that are running the work. Tests and opencode checks use a scratch project under `.tmp/`. The user deploys at the end. |
| D14 | `docs/reviews/` is dropped from the `/start` scaffold. | Nothing ever wrote to it. |
| D15 | `insight` (born as `doubt`) uses a default-deny permission list (`"*": deny` first, then allows). `mind`, `craft` and `vision` keep default-allow with explicit denies. | Verified in phase 1: default-deny is safe for a read, glob, grep and skill agent, and it removes Code Mode. `vision` now has `craft`'s permissions (D16), so only the narrow `insight` keeps it; `mind` and `craft` keep default-allow. |
| D16 | `vision` is a visual worker with two kinds of jobs: *look* (today's analysis) and *make* (ComfyUI, Blender, image scripts). It gets `craft`'s permissions and the file mode `all`. | The user wants it to do vision-heavy generation and, sometimes, to be the main agent. It is no longer read-only, so D15 keeps default-deny for `insight` only. |
| D17 | Mode is a setting of every agent: `primary` (main agent only), `subagent` (subagent only), `all` (both). A missing setting means the `mode:` line of the agent's file. | One setting for all agents, for a consistent tool. |
| D18 | "Use the model picked in opencode" is a switch of every agent. | Today it is a property of `mind`'s file alone. |
| D19 | The reply language is a `# Language` section in the project's `AGENTS.md`. `/start` asks for it once. Agents write English when the section is missing. | Per project, and the built-in `build` and `plan` follow it there too. It is not a tool setting: `AGENTS.md` is where a project's rules live. |
| D20 | `/update` brings the `# Workflow` block of an existing `AGENTS.md` up to date and touches nothing else besides the opt-in migration of D24. `/start` keeps its steps and writes markers around that block. | `/start` scaffolds a whole project. Refreshing one file should not. |
| D21 | `/start` explains peak hours in plain words when it asks. | The user found the current wording unclear. |
| D22 | `doubt` becomes `insight`: the strong model, high or max effort, `mode: all`, three jobs — plan with the user, review a finished phase, consult when the user directly asks. It writes only `docs/**`, never edits code, never spawns workers. On a go it hands off: `/new`, switch to `mind`, say go, name the phase file. A wrong or stale SPEC is a review finding. | One smart agent for the rare, important, token-light thinking: planning, reviewing, hard questions. It must not run the loop (stalls and quota), so it gets no workers. |
| D23 | `mind` consults `insight` only when the user directly asks (or accepts its one-line offer). The brief travels in the spawn prompt: the question, what it blocks, pointers, decided items, what `mind` could not verify. The answer comes back in the report, and `mind` applies its consequences to SPEC, PLAN or the phase file in the same turn. | No `docs/consults/`: too many docs. A consult is a conversation; the decisions land in the files that already exist. No automatic triggers: a cheap model is a poor judge of its own depth. |
| D24 | **Phase files.** The file is the phase file (`docs/phases/phase-NN.md`, `phase-NN-fixes.md`); a task is one checkbox in it. `/start` scaffolds `docs/phases/`. `/update` offers the migration to existing projects, **default no**: on yes it copies `docs/tasks/` files to the same paths in `docs/phases/` (never overwrite, never delete, report the cleanup command); on no the project stays on `docs/tasks/`, which the deployed `mind` still reads via a fallback line. Handoffs name the phase file and the task id. | Team projects have existing task structures: migration is opt-in, copy-only, and both locations keep working. |
| D25 | `mind` may edit two root files as exact literals next to `edit docs/** allow`: `AGENTS.md` and `.gitignore`, first `edit * deny`. It writes them only for `/start`, `/update` or an explicit request, and shows the diff after. The `craft` handoff for scaffolding is removed. | The user: "mind keeps its permissions and can edit at least md files in the root" — it owns `/start` and `/update`. Literals, not `*.md`: `*` crosses `/`, so `*.md` would let `mind` edit its own rules in `.opencode/agents/`. |
| D26 | Prompts state what to do, what to avoid, and the default flow. No roleplay, no restated permissions. Load-bearing text that survives: the gate phrases (test-pinned), severity names, the fixes path and checkbox format, the honesty rule, the self-contained worker prompt, the `Disabled:` rule. | The user: "modern models do not need this roleplaying". |
| D27 | The READMEs describe the preferred flow end to end and give per-agent model guidance in the user's words, with the author's setup (December 2026, model names) as a dated example under the author's own name, and the disclaimer: "don't use smart models on opencode go, they will annihilate your limits". | The user asked for the flow and the guidance in the README; the example is theirs to publish. |

## 3. Agents

| Agent | Mode | Model | Spawned by | May change |
|---|---|---|---|---|
| `mind` | primary | the model picked in opencode by default | the user | `docs/**`; `AGENTS.md` and `.gitignore` for `/start`, `/update` or an explicit request |
| `craft` | subagent | assigned | `mind`, and built-in agents on request | the whole repo; commits, never pushes |
| `vision` | all | assigned, must accept image input | `mind` | the whole repo in make jobs |
| `insight` | all | assigned | the user and `mind` | `docs/**` only |

The `Mode` column is the default in each file; `<agent>.mode` in `agents.conf` overrides it for every agent (D17). On OpenCode v2.4.6 a `subagent` agent can still be run as the main agent, while a `primary` agent is refused as a subagent (`docs/v2-facts.md` item 13).

Rules for all four files:

- Native V2 frontmatter only: `description`, `mode`, `model`, `permissions` as an ordered list. No `temperature`.
- `external_directory` is denied for all four. V2 allows it by default.
- `question` is denied for all four. V2 has the tool. Agents ask in plain text or not at all.
- `craft` denies `subagent`. `vision` and `insight` have `mode: all` and no `subagent` allow.
- `read` and `grep` on `*.env` and `*.env.*` are denied on every agent; `*.env.example` is still allowed.
- Permission style per D15: default-deny for `insight` only; `mind`, `craft` and `vision` keep default-allow with explicit denies. `vision`'s permissions equal `craft`'s. Every agent denies `read` and `grep` on `*.env` and `*.env.*` after its `read`/`grep` allows; `*.env.example` stays allowed.
- `mind`'s `subagent` allowlist holds this repo's subagents plus built-in `explore` and `general`.
- Built-in agents (`build`, `plan`, `general`) are outside this repo's control. They can spawn any subagent if the user asks. Known and accepted.

## 4. Settings tool: `agents.py`

Python 3.8+, standard library only. It needs opencode: taken from the PATH, with `~/.opencode/bin/opencode` as the fallback.

### Config file

`agents.conf` at the repo root, gitignored. One `key=value` per line:

```
craft=provider/model#low
craft.mode=subagent
mind.use_selected_model=true
disabled=
```

- `<agent>=<provider/model[#variant]>`: the assignment. Empty or missing means not assigned.
- `<agent>.mode=primary|subagent|all`: written only when the user sets it. Missing means the `mode:` line of `agents/<agent>.md`.
- `<agent>.use_selected_model=true|false`: written only when the user sets it. Missing means the file's default: on for an agent without a `model:` line, off for the others. A fixed-model agent never uses the model picked in opencode.
- An agent with the switch on keeps its assignment, unused. Turning the switch off brings that model back.
- `disabled=` is a comma-separated list of names. Missing means none.
- Safe to edit by hand: the tool rewrites only the lines of keys it owns and leaves every other byte intact.
- Keys for unknown agents stay in the file and are ignored with a notice.
- If the file is missing, the tool starts from `agents.example`.
- `agents.example` is comments only: the format, the two new per-agent keys and the fact that the tool manages the values. It lists no agents, because a missing key means not assigned.

Agent discovery: every `agents/*.md`, named by its file. Each file's frontmatter gives:

- The `mode:` line is the default mode. It may be missing.
- The `model:` line has one of three shapes:
  - `model: {{MODEL}}`, with or without `# needs: image`: the agent starts with an assigned model (`craft`, `insight`, `vision`).
  - No `model:` line: the agent starts on the model picked in opencode (`mind`).
  - A fixed `model: provider/model`: the tool leaves the line alone.
- `# needs: image` on the `model:` line: the model must accept image input.
- Agent files are read as UTF-8; a leading UTF-8 BOM is accepted and is not written to the deployed file.

A fixed-model agent is not assignable: `set` refuses it. An agent without a `model:` line can be assigned; with its switch off and an assignment present, the deploy inserts `model: <assignment>`.

On OpenCode v2.4.6, a main agent with no `model:` line runs on the session's selected model, and a subagent with none inherits its parent's model (`docs/v2-facts.md` item 14).

### Catalog

- Source: `opencode api GET /api/model`. It returns `{location, data}`. Each model in `data` has `providerID`, `id`, `variants[].id`, and `capabilities.input`, which contains `"image"` when the model accepts images.
- It is the catalog of the background service's current location, which reflects the global setup.
- The last successful result is cached in `.tmp/catalog.json` with a timestamp. If a fetch fails, the cache is used and reported as stale.
- If opencode is neither on the PATH nor at the fallback, a command that needs the catalog exits with "opencode not found".

### Settings rules

- **Effective mode:** the `<agent>.mode` setting when it is a valid mode, else the `mode:` line of `agents/<agent>.md`.
- **Uses the selected model:** the `<agent>.use_selected_model` setting when it is `true` or `false`, else the file's default: on for an agent without a `model:` line, off for the others. A fixed-model agent never does.
- An invalid setting is not used. The tool warns and uses the default. An assignment that is not in use, because the switch is on, is not checked and warns about nothing.
- A key with an unknown agent name (`ghost.mode=...`) is an unknown key, as today.

Warnings go to stderr, where invalid assignments are warned today:

- `Warning: <agent>.mode: '<value>' is not a mode (primary, subagent, all); using the mode in agents/<agent>.md.`
- `Warning: <agent>.use_selected_model: '<value>' is not true or false; using the default.`
- Setting an agent to `primary` saves, and prints: `Warning: <agent> is main-agent only: other agents can no longer spawn it.` (`docs/v2-facts.md` item 13: a `primary` agent is refused as a subagent.)
- Setting `mind` to `subagent` saves, and prints: `Warning: mind is subagent only. /start and /update switch the session to mind; check that this still works in your opencode.` On v2.4.6 a `subagent` agent can still be run as the main agent (`docs/v2-facts.md` item 13). The TUI agent picker was not checked.
- Turning the switch on for a `needs: image` agent saves, and prints: `Warning: <agent> needs image input; the model picked in opencode is not checked.`

### CLI

Every command works without a terminal and never prompts.

| Command | Effect |
|---|---|
| `agents.py` | interactive UI |
| `agents.py list` | agents with state, mode, model and effort; a `needs image` suffix marks an agent whose model must accept images while the switch is off |
| `agents.py models [filter]` | live catalog: provider, model, variants, image tag |
| `agents.py set <agent> <provider/model[#variant]>` | assign model and effort, validated against the catalog; turns the switch off |
| `agents.py mode <agent> <primary\|subagent\|all>` | save the mode; an unknown agent or value is an error |
| `agents.py use-selected <agent> <on\|off\|true\|false>` | save the switch as `true` or `false`; an error for a fixed-model agent |
| `agents.py enable <agent>` and `disable <agent>` | toggle |
| `agents.py deploy` | write enabled agents and commands to the opencode config dir |

`--config-dir <dir>` works with any command. Tests and scratch checks use it; the default is `~/.config/opencode`.

- `set`, `mode`, `use-selected`, `enable` and `disable` only save: a `deploy`, or a change in the UI, is needed before opencode sees it.
- `list` and the main screen rows read `<name>  <on|off>  <mode>  <model>  effort: <effort>`. `<model>` is `provider/model`, `(no model)` or `uses the model picked in opencode`; `<effort>` is the variant, `default` or `-`; `  needs image` is appended only for a `needs: image` agent while the switch is off. `set`, `mode` and `use-selected` print the agent's row.
- The deploy summary has four agent values: `-> <model>` for an assigned or fixed model, `-> default` for an agent using the model picked in opencode (its deployed file has no `model:` line), `-> (no model)` for an enabled agent without one, and `-> off` for a disabled agent or a command whose agent is off. A deployed command row prints its agent's name.
- Result rows go to stdout; notices, warnings and the backup line go to stderr.
- In the picker of a `needs: image` agent, models are ordered by image rank, so a provider can appear once per band.
- A new model keeps the current effort when it offers the same variant, else the effort becomes the provider default.

Validation for `set`:

- The agent does not have a fixed `model:` line; `set` refuses a fixed-model agent.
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

An agent is deployed when it is enabled and either its switch is on, it has a fixed model, or it has an assignment. An enabled agent is written under one of these rows:

| Agent | Written when | `model:` line in the written file | Summary |
|---|---|---|---|
| Fixed model | always | the file's line, untouched | `-> <provider/model>` |
| Managed, switch on | always | removed | `-> default` |
| Managed, switch off | it has an assignment | `model: <assignment>` | `-> <model>` |
| Managed, switch off, no assignment | never | none | `-> (no model)` |

- The `mode:` line of every written file carries the effective mode. An existing top-level `mode:` line in the frontmatter gets the new value. A file without one gets `mode: <value>` directly after the opening `---`.
- An agent without a `model:` line that needs one (switch off, assignment present) gets `model: <assignment>` in the same place, after a `mode:` line when both are inserted.
- It is rendered to `<config>/agents/<name>.md`. `{{MODEL}}` is replaced by plain text substitution, never by a sed program built from data. The `# needs:` comment is removed. The prompt body is never changed.
- When a rendered agent file still holds `{{MODEL}}` (the tool could not read its frontmatter), deploy writes it anyway and prints to stderr: `Warning: <agent>: agents/<agent>.md has no frontmatter the tool can read; deployed as written, {{MODEL}} not replaced.` The summary row is unchanged.
- A command is deployed to `<config>/commands/<name>.md`, only while the agent named in its `agent:` frontmatter is deployed.
- Ownership: a deployed file is ours if it is in the manifest, or its name matches a current source file. A file is removed only if it is in the manifest and no longer deployed. Nothing else is touched or removed.
- Manifest: `<config>/.opencode-agents.manifest`, a JSON list of deployed paths, rewritten on every deploy. Phase 1 confirmed opencode ignores it.
- First run without a manifest, with same-named files present: they are copied to `.tmp/deploy-backup-<timestamp>/` before being overwritten.
- Output: one line per agent and command, then the apply step. On v2.2.0 a running background service keeps the old agent files until `opencode reload`; standalone sessions read fresh. So a deploy to the default config dir runs `opencode reload` itself and prints `Reloaded opencode configuration.`. If opencode is not found or the reload fails, it prints `Run: opencode reload` instead. With `--config-dir`, nothing is reloaded. Never say "restart".

### Interactive UI

Plain numbered menus with `input()` only. No curses, no packages. Ctrl-C and end of input exit cleanly.

Main screen, one row per agent:

```
OpenCode agents — agent settings

  1) craft     on   subagent  provider/model  effort: default
  2) insight   on   all       (no model)  effort: -
  3) mind      on   primary   uses the model picked in opencode  effort: -
  4) vision    on   all       (no model)  effort: -  needs image

  r) refresh models   46 models · 3 providers · fetched just now
  q) quit
```

Agent screen, here for `vision`:

```
vision — on
  mode     all
  model    (no model)
  effort   -

  1) change mode
  2) change model
  3) change effort
  4) use the model picked in opencode: off
  5) turn off everywhere
  6) disable in one repo
  0) back
```

`1)` opens the mode picker:

```
  1) main agent only    primary
  2) subagent only      subagent
  3) both               all   [current]
  0) back
```

- Main screen: one row per agent with state, mode, model and effort. `needs image` is appended only for a `needs: image` agent while the switch is off. `r` forces a catalog refresh; the picker otherwise fetches when it opens.
- `model` reads "uses the model picked in opencode" while the switch is on. `effort` reads `-` unless an assigned model is in use.
- A fixed-model agent shows its model and only `1)`, `5)`, `6)` and `0)`.
- `2)` is the model picker as today. Choosing a model turns the switch off.
- `3)` is the effort picker as today. While the switch is on it says: `Turn off "use the model picked in opencode" and assign a model first.` With the switch off and no model assigned it says: `Assign a model first.`
- `4)` flips the switch.
- `5)`, `6)` and `0)` are today's toggle, per-repo disable and back. Enter also goes back.
- Model picker: asks for a filter (Enter lists all), numbered and grouped by provider. It marks the current model and image-capable models. For a `needs: image` agent, image-capable models come first and unknown ones are marked. More than 30 matches asks for a narrower filter.
- Effort picker: `provider default`, then exactly the chosen model's variants in catalog order. Marks the current one.
- Every change is saved and deployed at once, followed by "Applied." and the deploy summary. If the deploy fails, it prints "Saved, but not deployed." instead.
- `0) back` is the last line of every screen and picker.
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
- Write in the language the project's `AGENTS.md` names under `# Language`; English when it names none. If the user asks for another language, use it and never switch mid-job. The same sentence is in all four files.
- Line budgets are targets, not caps.

| Prompt | Target |
|---|---|
| `mind` | 65 or fewer |
| `craft` | 25 or fewer |
| `vision` | 40 or fewer |
| `insight` | 45 or fewer |

### The gate

In `mind`, and as one sentence in every `AGENTS.md` that `/start` writes:

> Code changes start only when the user explicitly says to implement: "implement", "go ahead", "do it", "start the loop", "next task", "next phase".
> - A question, an idea, a bug report, a review request, or a "can we / should we / how would we" is not a go. Answer in text. If it implies work, propose it (a plan or phase files) and stop.
> - Normal flow: discuss, write phase files, wait, explicit go, run the loop.
> - A small fix or small feature may skip the phase file, never the go: say what you would change, ask, and stop.
> - Not sure it was a go? It wasn't.
> - A "yes" or "go ahead" in reply to a change you just proposed is a go, for that change only.
> - This binds every subagent that can change files (`craft`, `vision`, `general`), not only the loop.

### `mind`, in this order

1. Role: the orchestrator. All code work goes through workers. It writes under `docs/` and edits `AGENTS.md` and `.gitignore` only for `/start`, `/update` or an explicit user request, then shows their `git diff`.
2. The gate.
3. The dev loop as today, plus: one worker at a time, never in the background; never resume an implementer's session for a review; never pass a model to a worker.
4. Phase review: spawn `insight`. If `insight` is unavailable, skip the review and say so in the TLDR.
5. Consults: spawn `insight` only when the user directly asks, or accepts its one-line offer when out of its depth. The spawn prompt holds the brief; `mind` waits for the answer, quotes it, applies its consequences to SPEC, PLAN or the phase file in the same turn, and names what changed.
6. Vision: never judge an image when `vision` is available. For UI, layout and 3D work, add "screenshots in `.tmp/`" to the task's criteria and send them to `vision` before checking the task off. Its findings become tasks. A look job states the image paths, the question, and what "correct" means. Visual generation (images, renders, ComfyUI, Blender) goes to `vision` as one worker job, not as a task of the `craft` loop, under the same gate; a make job states what to make, the output paths, and how the result is checked.
7. Subagents: only what the `subagent` tool lists, minus `Disabled` in `AGENTS.md`.
8. Questions and output.

Moved out of `mind`: peak hours and the docs structure (both into `AGENTS.md`), specialist mode (now `insight`). `mind` loses its test commands; `craft` and `insight` run tests.

### `vision`

A visual worker with two job types:

- **Look:** read every image it is given, all of them, before writing anything. Never guess small or blurry details; say when something is unreadable. Report (a) what is in each image, (b) spatial facts: position, alignment, overlap, proportion, (c) findings against the question, most severe first, each with its location, and (d) limits: what it could not read or is unsure about, and why.
- **Make:** produce what the job asks for — an image, a render, a ComfyUI workflow, a Blender scene — with what the machine has: ComfyUI's API, Blender's Python, or a script. Scripts and outputs go under `.tmp/` at the project root unless the job names a path. Look at every image it made before reporting it done, and report what it sees, not what it intended. Never commit on its own; talking to the user, commit only if asked. Spawned by another agent, ask nothing and state what the job or the machine is missing; talking to the user, it may ask in plain text.
- The report: what it did, the path of every file it made, what it saw in them, and what is missing.

### `insight`

The strong model of the set, with three jobs told apart by how it is launched. It writes only `docs/**`, never changes code, and never spawns workers. English by default, another language when asked; it states what it could not verify instead of guessing, and asks no questions.

- **Direct question** (the user talks to it and asks a question rather than a plan): answer as a consult and write nothing.
- **Plan** (the user talks to it to plan): ask, propose, settle. Each decision lands in `docs/SPEC.md`, `docs/PLAN.md` or the phase file as it is agreed, with a one-line why. It never implements: a small fix becomes a one-task phase file. When the phase file is ready it ends with the handoff: "Phase file: `docs/phases/<name>.md`. Next: `/new`, switch to `mind`, say go and name the file."
- **Review** (spawned by `mind` with a phase, tasks and a commit range): input is the phase name, the completed tasks, the commit range, and pointers to SPEC and PLAN. It reads the diffs and the code, runs the tests, and judges spec compliance, correctness and edge cases, quality, safety, and test adequacy. A wrong or stale SPEC is a finding of its own. It writes `docs/phases/<phase>-fixes.md` with unchecked tasks (problem, files, expected outcome), or reports "no fixes needed" and writes nothing. The fixes file is the only file a review writes.
- **Consult** (spawned by `mind` with a question, on the user's direct ask): the spawn prompt holds the brief — the question in one sentence, what it blocks, pointers (files, task ids, SPEC sections), what is already decided, what `mind` could not verify. It answers first in the report: verdict, reasons, what to change (file and line), what it could not verify. It asks nothing and writes nothing; `mind` applies the consequences to the files.

## 6. `/start` and the AGENTS.md template

`/start` scaffolds a project: `docs/` with `docs/phases/`, `docs/SPEC.md`, `docs/PLAN.md`, `AGENTS.md`, and `.gitignore` with a `.tmp/` entry. `mind` writes `AGENTS.md` and `.gitignore` itself (D25); the `craft` handoff for scaffolding is removed. `mind` has no shell, so it does not create `.tmp/` itself; it says workers create it when they work. It never overwrites existing files; it adds a missing section without rewriting the rest. An existing `AGENTS.md` keeps its sections.

`/update` offers the migration to existing projects, default no: on an explicit yes it copies every file from `docs/tasks/` to the same relative path in `docs/phases/`, verifies each copy with `git diff --no-index`, never overwrites, never deletes, and reports the cleanup command `git rm -r -q docs/tasks && git commit -m "chore: move task files to docs/phases"`. A file that cannot be copied as bytes, or still differs after one rewrite, is left in place and named; the report then says the migration is not complete and the cleanup command must not run until those files are copied by hand; files skipped because `docs/phases/` already has one are named too. On no only the migration is skipped: the `# Workflow` block is still brought up to date on every run that reaches it, and `mind` reads the current phase file under `docs/phases/`, or under `docs/tasks/` in projects that have not migrated.

- `# Workflow` is wrapped in markers, from `<!-- opencode-agents:workflow:start -->` to `<!-- opencode-agents:workflow:end -->`. The block opens with the gate sentence, so it binds every primary agent: `build`, `plan` and `mind`. It then says how implementation runs when `mind` is available, says that visual generation (images, renders, ComfyUI, Blender) goes to `vision` as a single job under the same gate, and describes the docs structure: SPEC, PLAN, `docs/phases/` (or `docs/tasks/` in projects that have not migrated; `phase-NN-fixes.md` holds fix tasks). No `docs/reviews/`. Comment markers give no warning in `opencode debug config`, and the model receives the text around them (`docs/v2-facts.md` item 15).
- **Peak hours.** `/start` asks in plain text whether to pause dev-loop tasks during peak hours, the hours when the LLM provider charges more, or applies tighter limits. It explains in plain words: peak hours are a window, in local time, when the LLM provider charges more, or applies tighter limits. With a window set, `mind` checks the clock before each task of the dev loop and starts no task inside the window: it stops cleanly, says how many tasks are done and left, and resumes after the window. Talking, planning and a single ad-hoc job are not paused. If yes, `/start` asks for the window (e.g. `18:00-22:00`) and adds `# Peak Hours` with the window, directly followed by the line `"Why: the LLM provider charges more inside this window."`, then the procedure (before each task in the loop, run `date`; inside the window, stop cleanly and report "Paused for peak hours: X done, Y to go, resuming after HH:MM"), and the midnight case: a window that crosses midnight (e.g. `23:00-02:00`) has two parts, from its start to midnight and from midnight to its end, and a time inside either part is inside the window. If no, nothing is added and the loop runs without time limits.
- **Language.** `/start` asks once, in plain text, which language agents should reply in, and says English is the default. English or no answer: nothing is added. Another language adds:
  ```markdown
  # Language

  Reply in <Language>. Code, code comments and commit messages stay in English.
  ```
  Agents follow that section with the rule in section 5; when it is missing, they write English.
- New optional `# Subagents` section with a `Disabled:` line. `/start` asks once, in plain text, whether any subagent should stay off in this project, and adds the section only if the answer names one. The line lists agent names separated by commas; `mind` never spawns an agent on it.
- `/start` does not convert an unmarked `# Workflow` section in an existing `AGENTS.md`: it leaves it and tells the user `/update` brings it up to date. The closing explanation names `/update`.

`/update` (`description: Update an existing AGENTS.md to the current template`, `agent: mind`) carries the same marked block byte for byte and changes nothing else besides the opt-in migration of D24. Its five cases:

- **Markers replaced:** markers present; each marker must appear exactly once. Replace only the text between them with the current block, keeping the marker lines once. Everything outside the markers stays byte for byte. `# Project Info`, `# Standards`, `# Peak Hours`, `# Subagents` and `# Language` belong to the project and stay as they are.
- **Old section replaced:** no markers, but a `# Workflow` section. It was written by an older `/start`. Show its current text and the current block, and ask once "Replace it? [y/N]". A yes replaces the section body with the marked block; no changes nothing.
- **Section appended:** no `# Workflow` section. Append it with the marked block, after the last section.
- **Damaged markers, nothing changed:** if only one of the two is present, or either appears more than once, `/update` changes nothing: it shows the marker lines it found with their line numbers and asks the user how to continue (for example: fix the markers by hand, or let it replace the whole `# Workflow` section with the marked block after a yes).
- **No AGENTS.md, nothing changed:** no `AGENTS.md` in the project root. Say so, name `/start`, and stop. Create nothing.

Writing follows D25: `mind` writes `AGENTS.md` itself and shows the `git diff` afterwards. For the markers-replaced case, only the block (the text between the markers) is rewritten, so the whole file is not sent. Never report the file updated when it is not. Report the case that applied, by name, and the sections left untouched.

## 7. README

- Title: "OpenCode agents", with one line for the whole set: mind orchestrates, craft builds, vision sees and makes, insight thinks.
- `README.md` is English and the default. `README.ru.md` is Russian. Each opens with a link to the other.
- Same sections in the same order. Written last, from the real output of the tool.
- Sections: the idea (one line per agent, with known limits), quick start, the preferred flow, per-agent model guidance (the author's dated setup as the example, per D27), the loop and the gate, `/start` and `/update`, the settings tool, disabling, adding your own agent, upgrading from `set-models.sh`, files, the legacy branch.
- Outside the author's dated setup (D27), no README and not `agents.example` names a provider or model; samples use `provider/model`.
- The upgrade note: the old worker was called `hands`. Delete `~/.config/opencode/agents/hands.md` once, because the new tool never removes a file it did not deploy.
- Replaces "restart opencode after any change" with the reload step verified on v2.2.0: a running background service applies changed agent files after `opencode reload`, which the tool runs after each deploy. Standalone sessions read fresh. No restart is needed.
- Russian keeps agent names, commands, file names and config keys in English.

## 8. Out of scope

- Built-in agents.
- Other repos' opencode config. The tool appends to an `AGENTS.md` only when asked.

A primary agent's model is no longer out of scope: turning its `use_selected_model` switch off and assigning a model gives it one (`mind` uses the model picked in opencode by default).

## 9. Verification

- Tests: `python3 -m unittest discover -s tests -t .`, standard library only.
- opencode behavior is checked in a scratch project under `.tmp/` with `opencode --standalone`, never against the live config dir.
- Resolved permissions are compared through `opencode debug agents`.
