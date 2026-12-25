English | [Русский](README.ru.md)

# OpenCode agents

mind orchestrates, craft builds, vision sees and makes, insight plans, reviews and consults.

## The idea

- **`mind`** — the orchestrator: plans, decides, writes phase files and runs the loop through workers. It writes under `docs/` and, only for `/start`, `/update` or an explicit request, edits `AGENTS.md` and `.gitignore` (then shows their `git diff`); it uses the model picked in opencode by default.
- **`craft`** — the engineering worker: implements one task, or reviews-and-fixes one change in a fresh context, runs the tests, and commits reviewed work. It never pushes.
- **`vision`** — the visual worker: looks at images and reports what is in them, their spatial facts, findings and limits; makes visuals — images, renders, ComfyUI workflows, Blender scenes — with ComfyUI, Blender or scripts, checking every result by looking at it.
- **`insight`** — the strong model on high or max effort, with `mode: all`; three jobs: plan with the user, review a finished phase, consult when asked. It writes only under `docs/`, never edits code and never spawns workers. A review writes fix tasks to `docs/phases/<phase>-fixes.md` and never fixes the work itself; on a go it hands off: `/new`, switch to `mind`, say go, name the phase file.

### Known limits

- `.env` and `.env.*` files are blocked for `read` and `grep` on every agent; `*.env.example` stays readable. `craft` and `vision` may run any shell command, so they can still reach a blocked file that way.
- The "read-only git" shell patterns in `mind` and `insight` also admit git's `--output` option, so a shell write is possible through them.
- The git limit is an open decision for the maintainer.

## Model guidance

- **`mind`** — your cheapest available model; it is just the orchestrator.
- **`insight`** — your smartest model, or one of the smartest, on high or max effort; weigh the limits yourself, it is your money.
- **`vision`** — the model with the best vision and spatial recognition; it may be the same model you use for `insight`.
- **`craft`** — one of the cheapest models that are capable at coding.

The author's setup, December 2026: mind deepseek flash from the opencode go subscription on high (the subscription is very generous for this model; no reason to use less effort); insight glm-5.4 on high; vision kimi k3.1 pro on low (enough for vision-only tasks); craft deepseek flash or glm-5.3 flash on high.

A warning from the author: don't use smart models on opencode go, they will annihilate your limits.

## Quick start

Needs OpenCode V2 and Python 3.8+. The tool finds `opencode` on the PATH or at `~/.opencode/bin/opencode`.

1. Clone the repo:
   ```bash
   git clone <repo-url> opencode-agents
   cd opencode-agents
   ```
2. Run `./install.sh`. It creates `agents.conf` from `agents.example`, runs the first deploy (initially `mind`, `/start` and `/update`), and offers the `opencode-agents` launcher. It asks:
   - `Add the opencode-agents command to your PATH? [y/N]`
   - `Install for every user in /usr/local/bin (uses sudo)? [y/N]`

   The default is `~/.local/bin`, no sudo. `/usr/local/bin` is opt-in and uses sudo. If the target directory is not on the PATH, the installer adds a line to `~/.profile`; open a new terminal to use the command.
3. Run `./agents.py` and assign models (and effort) to `craft`, `vision` and `insight`, and a cheap model to `mind` (see [Model guidance](#model-guidance)); `vision` needs a model that accepts images. Each agent's **mode** setting picks where it can run — `primary` (main agent only), `subagent` (spawned only) or `all` (both) — and defaults to the `mode:` line of its file. Each agent also has a **"use the model picked in opencode"** switch: it is on for `mind` and off for the others, and turning it off with a model assigned gives a primary agent its own model.
4. In any project, run `/start` in opencode to scaffold `docs/` and `AGENTS.md`, then talk to `mind`.
5. Select `mind` as the session's agent in the agent picker (in the TUI, type `/agents`, or press **Ctrl+X** then **A**). A new session starts on `build`, and running `/start` or `/update` also switches the session to `mind`. To start new sessions on `mind`, set `"default_agent": "mind"` in your `opencode.jsonc`. `/start` and `/update` belong to `mind`: with `mind` turned off they are not deployed, a leftover copy fails with `Agent not found: mind`, and new sessions start on `build` — so run `build` or `plan` instead.

## The preferred flow

1. **Plan** — in a fresh session, select `insight` in the agent picker and talk to it. Each decision lands in `docs/SPEC.md`, `docs/PLAN.md` or the phase file as it is agreed, with a one-line why.
2. **Hand off** — run `/new`, select `mind` in the agent picker, say "go" and name the phase file (for example `docs/phases/phase-02.md`).
3. **Run the loop** — `mind` runs it: a `craft` worker implements one task, a second `craft` reviews the change and commits it, and when every task is done `insight` reviews the phase.
4. **Consult** — `insight` only on a direct ask ("consult with insight") or a yes to `mind`'s one-line offer, through `mind`; `mind` applies the answer to the files and names what changed.
5. **Next phase** — back to step 1 in a fresh `insight` session.

## The loop and the gate

`mind` works through the phase files in `docs/phases/` (or `docs/tasks/` in projects that have not migrated), one task at a time:
1. **Implement** — spawn `craft` with exactly one task; it implements and does not commit.
2. **Review-and-fix** — spawn a fresh `craft` to review the change, fix real problems, run the tests, and commit the task's work (conventional message, never push).
3. **Fix / repeat** — more passes if problems remain; implement and review are always separate workers.
4. **Check off** — mark the task done in the phase file and move to the next unchecked task.

When every task in a phase is done, `mind` spawns `insight` for a phase review. A clean phase gets "no fixes needed" and no file; otherwise the fix tasks in `docs/phases/<phase>-fixes.md` go through the same loop. Make jobs go to `vision` as one worker job, not as a task of the `craft` loop, under the same gate; a make job states what to make, the output paths and how the result is checked. For UI, layout and 3D work, `mind` sends screenshots to `vision` before checking a task off; a look job states the image paths, the question and what "correct" means. Its findings become tasks.

Agents can be spawned only in `subagent` or `all` mode (`vision` and `insight` are `all` by default). On OpenCode v2.2.0 a subagent cannot spawn another (limit 1), and built-in `general` has `subagent` denied, so the hierarchy stays two levels deep.

### Consults

Consults go to `insight` only on a direct ask ("consult with insight") or a yes to `mind`'s one-line offer, through `mind`; `mind` says when it is out of its depth and offers the consult in one line. The brief travels in the spawn prompt — the question, what it blocks, pointers (files, task ids, SPEC sections), decisions already made and what `mind` could not verify. `mind` quotes the answer, applies its consequences to `docs/SPEC.md`, `docs/PLAN.md` or the phase file in the same turn, and names what changed.

### The gate

No code changes start without an explicit go: "implement", "go ahead", "do it", "start the loop", "next task", "next phase". A question, an idea, a bug report or a review request is not a go; `mind` answers in text or proposes a plan or phase files and stops. A small fix may skip the phase file, never the go. Not sure it was a go? It wasn't. A "yes" or "go ahead" to a change just proposed is a go for that change only. This binds every subagent that can change files (`craft`, `vision`, `general`), not only the loop.

`/start` writes this gate into the project's `AGENTS.md` under `# Workflow`, wrapped in markers, so it applies in every project set up with `/start`; `/update` refreshes that block in an existing `AGENTS.md`.

## `/start` and `/update`

`/start` (owned by `mind`) scaffolds a project: it creates `docs/` with `docs/phases/` (phase files; `docs/tasks/` in projects that have not migrated; `phase-NN-fixes.md` holds fix tasks), `docs/SPEC.md`, `docs/PLAN.md` and `AGENTS.md`, and adds a `.tmp/` entry to `.gitignore`. It writes `AGENTS.md` and `.gitignore` itself; `mind` has no shell, so it does not create `.tmp/` itself and says that workers create the directory when they work. If `docs/tasks/` exists and `docs/phases/` does not, it creates nothing there and says `/update` can move the files when asked. It writes the `# Workflow` block between two comment markers and asks three things in plain text:

- **Peak hours** — whether to pause dev-loop tasks during peak hours, a window in local time when the LLM provider charges more or applies tighter limits. If yes, `/start` asks for the window (e.g. `18:00-22:00`) and adds `# Peak Hours`: with a window set, `mind` checks the clock before each task of the dev loop and starts no task inside it, stopping cleanly, saying how many tasks are done and left, and resuming after the window. Talking, planning and a single ad-hoc job are not paused. The window may cross midnight (e.g. `23:00-02:00`); for that case the section has two parts — from its start to midnight, and from midnight to its end — and carries the line `Why: the LLM provider charges more inside this window.` If the answer is no, nothing is added and the loop runs without time limits.
- **Subagents** — whether any subagent should stay off in this project. If the answer names one, it adds `# Subagents` with `Disabled: <name>`; `mind` never spawns an agent on that line.
- **Language** — which language agents should reply in; English is the default. English or no answer adds nothing; another language adds:
  ```markdown
  # Language

  Reply in <Language>. Code, code comments and commit messages stay in English.
  ```

  Agents follow it with the rule: "Write in the language the project's `AGENTS.md` names under `# Language`; English when it names none. If the user asks for another language, use it and never switch mid-job."

`/start` never overwrites existing files; it adds a missing section without rewriting the rest. It does not convert an unmarked `# Workflow` section; `/update` does.

`/update` refreshes an existing `AGENTS.md` and offers the phase-file migration below. It owns only the text between the `<!-- opencode-agents:workflow:start -->` and `<!-- opencode-agents:workflow:end -->` markers, while `# Project Info`, `# Standards`, `# Peak Hours`, `# Subagents` and `# Language` stay as they are. Its five `AGENTS.md` cases:

- **Markers replaced** — markers present: replace the text between them with the current block; everything outside stays byte for byte.
- **Old section replaced** — no markers, but a `# Workflow` section (from an older `/start`): it shows the current text and the current block, asks once "Replace it? [y/N]", and replaces the section body only on yes.
- **Section appended** — no `# Workflow` section: it appends the marked block after the last section.
- **Damaged markers, nothing changed** — if the markers are damaged, `/update` changes nothing. Each marker must appear exactly once. When only one of the two is present, or either appears more than once, it shows the marker lines it found with their line numbers and asks the user how to continue — for example, to fix the markers by hand, or to let it replace the whole `# Workflow` section with the marked block after a yes.
- **No AGENTS.md, nothing changed** — with no `AGENTS.md` in the project root, it says so, names `/start` and creates nothing.

`mind` writes `AGENTS.md` itself and shows its `git diff`. Comment markers in `AGENTS.md` give no warning in `opencode debug config`, and the model receives the text around them (OpenCode v2.4.6).

### Phase files and migration

Phase files live in `docs/phases/`; a fix file is `phase-NN-fixes.md` and holds the fix tasks. New projects get `docs/phases/` from `/start`. Existing projects are offered the migration by `/update`: the default is no, and Enter keeps `docs/tasks/` untouched. On an explicit yes the files are copied to `docs/phases/` byte for byte — nothing is overwritten, nothing is deleted, `docs/tasks/` is kept — and `/update` reports the cleanup command `git rm -r -q docs/tasks && git commit -m "chore: move task files to docs/phases"`. With no `docs/tasks/` it asks nothing: the project is already on `docs/phases/`, or there is no docs structure and `/start` creates one. The `# Workflow` block names both locations and the deployed `mind` reads both, so declining is safe for team projects.

## The settings tool

`./agents.py --help`:

```
usage: agents.py [-h] [--config-dir CONFIG_DIR]
                 {models,list,set,mode,use-selected,enable,disable,deploy} ...

Configure mode, model and effort for this repo's OpenCode agents.

positional arguments:
  {models,list,set,mode,use-selected,enable,disable,deploy}
    models              show the live model catalog
    list                show agents with state, mode, model and effort
    set                 assign a model and effort to an agent
    mode                set an agent's mode
    use-selected        use the model picked in opencode (on|off|true|false)
    enable              enable an agent
    disable             disable an agent
    deploy              write agents and commands to the opencode config dir

options:
  -h, --help            show this help message and exit
  --config-dir CONFIG_DIR
                        opencode config directory (default:
                        ~/.config/opencode)
```

`./agents.py list` (models shown as `provider/model` in this README):

```
craft    on   subagent  provider/model  effort: default
insight  on   all       (no model)  effort: -
mind     on   primary   uses the model picked in opencode  effort: -
vision   on   all       (no model)  effort: -  needs image
```

`list` shows `  needs image` only while the switch is off. `<model>` is `provider/model`, `(no model)` or `uses the model picked in opencode`; `<effort>` is the variant, `default` or `-`.

Main screen:

```
OpenCode agents — agent settings

  1) craft    on   subagent  provider/model  effort: default
  2) insight  on   all       (no model)  effort: -
  3) mind     on   primary   uses the model picked in opencode  effort: -
  4) vision   on   all       (no model)  effort: -  needs image

  r) refresh models   46 models · 3 providers · fetched just now
  q) quit
```

The model and provider counts are your own; the sample's numbers come from one machine.

One agent screen (`vision`):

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

Mode picker:

```
  1) main agent only    primary
  2) subagent only      subagent
  3) both               all   [current]
  0) back
```

| Command | Effect |
|---|---|
| `./agents.py` | interactive UI |
| `./agents.py list` | agents with state, mode, model and effort; `needs image` marks an agent that needs an image-capable model while the switch is off |
| `./agents.py models [filter]` | live catalog: provider, model, variants, image tag |
| `./agents.py set <agent> <provider/model[#variant]>` | assign model and effort, validated against the catalog; turns the switch off |
| `./agents.py mode <agent> <primary\|subagent\|all>` | set the agent's mode |
| `./agents.py use-selected <agent> <on\|off\|true\|false>` | set the "use the model picked in opencode" switch |
| `./agents.py enable <agent>` / `disable <agent>` | turn on or off everywhere |
| `./agents.py deploy` | write enabled agents and commands to the opencode config dir |

`--config-dir <dir>` works with any command (default `~/.config/opencode`). `set`, `mode`, `use-selected`, `enable` and `disable` only save. `deploy`, or a change in the UI, applies them; the UI saves and deploys at once, prints `Applied.` and then the deploy summary; if the deploy fails, it prints `Saved, but not deployed.` instead. `set`, `mode` and `use-selected` print the agent's row.

A deploy writes an agent when it is enabled and either its switch is on, it has a fixed model, or it has an assignment; a command is deployed only while its `agent:` is deployed. Agent rows use four values — `-> <model>`, `-> default`, `-> (no model)` and `-> off`; a deployed command row shows its agent's name. For example, with an assignment for `craft` and `vision` disabled:

```
craft -> provider/model
insight -> (no model)
mind -> default
vision -> off
start -> mind
update -> mind
Reloaded opencode configuration.
```

In the summary, `-> <model>` is an assigned or fixed model; `-> default` means the agent uses the model picked in opencode (its deployed file has no `model:` line); `-> (no model)` is an enabled agent without one; `-> off` is a disabled agent or a command whose agent is off.

A change of mode or switch saves and may print a warning:
- setting any agent to `primary`: `Warning: <agent> is main-agent only: other agents can no longer spawn it.`
- setting `mind` to `subagent`: `Warning: mind is subagent only. /start and /update switch the session to mind; check that this still works in your opencode.`
- turning the switch on for a `needs: image` agent: `Warning: <agent> needs image input; the model picked in opencode is not checked.`

An invalid `<agent>.mode` or `<agent>.use_selected_model` value also warns and falls back to the file's mode or the default.

On OpenCode v2.2.0 the background service keeps old agent files until `opencode reload`; the tool runs it after every deploy. Standalone sessions read fresh. No restart is needed. With `--config-dir`, nothing is reloaded.

## Disabling

- **Everywhere:** `./agents.py disable <agent>` and `enable <agent>` only save; run `./agents.py deploy` to apply the change. A change in the UI deploys by itself. A disabled agent is not deployed. Turning `mind` off takes `/start` and `/update` with it, because a command deploys only while its agent is deployed; run `build` or `plan` instead.
- **In one repo, soft:** add the name to the `Disabled:` line under `# Subagents` in that repo's `AGENTS.md`. `mind` never spawns an agent on that line; if the one it needs is missing, it does without and says so. The UI's "disable in one repo" asks for the path and writes the line:

  ```markdown
  # Subagents

  Disabled: vision
  ```

- **In one repo, hard:** the hard switch is `agents.<id>.disabled: true` in that repo's `.opencode/opencode.jsonc`. A globally deployed agent disappears there:

  ```jsonc
  { "agents": { "vision": { "disabled": true } } }
  ```

  The UI prints this snippet after writing the soft line.

## Adding your own agent

An agent is a markdown file in `agents/`, named by its filename, with V2 frontmatter: `description`, `mode`, `model` (optional) and `permissions`. The `mode:` line is the default mode; the `mode` setting overrides it for an agent in `./agents.py`. The frontmatter must open on the first line and close with `---`; a blank line above it or a missing closing fence leaves it unread, while a UTF-8 BOM is accepted.

The `model:` line has one of three shapes:

- `model: {{MODEL}}` — the `{{MODEL}}` placeholder is where the deploy writes the model you assign in `./agents.py`. The agent starts with an assigned model (`craft`, `insight`, `vision`); `./agents.py` manages its model, `set` assigns it, and the agent is deployed only when it has one unless its switch is on.
- No `model:` line — the agent starts on the model picked in opencode (`mind`); its "use the model picked in opencode" switch is on by default. Assigning a model and turning the switch off makes the deploy insert `model: <assignment>`. On OpenCode v2.4.6 a main agent with no model line runs on the session's selected model, and a subagent inherits its parent's model.
- `model: provider/model` — a fixed model; the tool leaves the line alone and the agent is deployed whenever it is enabled. `./agents.py set` refuses it, and the switch does not apply.

`# needs: image` on the `model:` line marks an agent whose model must accept images. `./agents.py` refuses a model without image input, the deploy removes the comment, and `list` shows `needs image` while the switch is off.

Any agent whose file does not fix a `model:` line can be assigned with `./agents.py set`; a fixed-model agent is refused. Every agent also has a mode setting (`mode` command or `1)` on the agent screen); an agent without a fixed model also has a "use the model picked in opencode" switch (`use-selected` or `4)` on the agent screen). With the switch on, the deployed file has no `model:` line and the agent runs on the model picked in opencode (a subagent inherits its parent's model); the assigned model, if any, is kept unused. With the switch off, the deployed file gets the assigned model, and an agent with no assignment is not deployed. Choosing a model with `set` or in the picker turns the switch off.

Minimal file:

```markdown
---
description: What this agent does
mode: subagent
model: {{MODEL}}
permissions:
  - action: read
    resource: "*"
    effect: allow
---

The agent's prompt.
```

`mode: subagent` is for an agent spawned by another; `mode: primary` is for one you switch to yourself, like `mind`; `mode: all` is both, like `vision` and `insight`. On OpenCode v2.4.6 a `subagent` agent can still be run as the main agent, while a `primary` agent is refused as a subagent.

Two more changes by hand:

- **Let `mind` spawn it.** `mind` spawns only the names allowed in the `subagent` permission block of `agents/mind.md`: `craft`, `insight`, `vision`, and the built-in `explore` and `general`. Until the new name is added there, `mind` cannot spawn the agent. `tests/test_prompt_files.py` pins that list (`test_subagent_allowlist`) and the frontmatter keys allowed in `agents/` and `commands/` (`test_frontmatter_has_no_v1_or_temperature_keys`), so the test needs the same edit.
- **Add a command, if it needs one.** A command is `commands/<name>.md` with `description` and `agent: <name>` in its frontmatter. It is deployed only while that agent is deployed.

Then run `./agents.py deploy` so opencode sees the new agent, the updated `mind`, and the command.

## Upgrading from set-models.sh

The old worker was called `hands`. The new tool never removes a file it did not deploy, so delete `~/.config/opencode/agents/hands.md` once by hand. The old `models` file is replaced by `agents.conf` (created from `agents.example`); assign `craft` a model again in `./agents.py`. On the first deploy, with no manifest yet, existing same-named files — such as an old `mind.md` or `start.md` — are copied to `.tmp/deploy-backup-<timestamp>/` before being overwritten.

After deploying, `insight` has no model and is not deployed yet: run `./agents.py set insight <model>#high` (the strong model) and `./agents.py set mind <model>` (a cheap model for `mind`), then `./agents.py deploy` (or assign both in `./agents.py`, which deploys at once). A leftover line for the old reviewer agent (`doubt=...`) in `agents.conf` stays in the file and is ignored with a notice; delete it to silence the notice. Do not rename its key to `insight=`: when a key appears twice, the last line is read, so the old model can override the one you set, and then the next save keeps only the old model.

## Files

- `agents/mind.md`, `agents/craft.md`, `agents/vision.md`, `agents/insight.md` — agent definitions.
- `commands/start.md` — `/start` scaffolding command.
- `commands/update.md` — `/update` refreshes the `# Workflow` block of an existing `AGENTS.md` and offers the phase-file migration.
- `agents.py` — settings tool and deployer.
- `agents.example` — tracked template for settings.
- `agents.conf` — gitignored, created by `install.sh` or `agents.py`; holds model assignments, modes, the "use the model picked in opencode" switches and the disabled list.
- `install.sh` — first deploy and the optional `opencode-agents` launcher.
- `README.md`, `README.ru.md` — this file and its Russian version.
- `tests/` — unit tests.
- `docs/` — spec, plan, phase files and verification records.

## Legacy branch

The `dark-factory-roles` branch holds only the old multi-agent ("Dark Factory") setup, at commit `d41991c`. The earlier single-agent (`loop`) setup is not on it; it survives only in the history of `main`.
