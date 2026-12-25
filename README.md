English | [Русский](README.ru.md)

# Mind & Craft for OpenCode

mind plans, craft builds, vision sees, doubt questions.

## The idea

- **`mind`** — the planning and review brain: plans, decides, writes task files and orchestrates workers. It writes only under `docs/` and uses the model picked in opencode.
- **`craft`** — the engineering worker: implements one task, or reviews-and-fixes one change in a fresh context, runs the tests, and commits reviewed work. It never pushes.
- **`vision`** — the image analyst: takes image paths and a question, and reports what is in the image, spatial facts, findings and limits. It changes nothing.
- **`doubt`** — the phase reviewer: reviews a finished phase in a fresh context against the spec, writes fix tasks to `docs/tasks/<phase>-fixes.md`, and never fixes the work itself.

### Known limits

- `.env` and `.env.*` files are blocked for `read` and `grep` on every agent; `*.env.example` stays readable. `craft` may run any shell command, so it can still reach a blocked file that way.
- The "read-only git" shell patterns in `mind` and `doubt` also admit git's `--output` option, so a shell write is possible through them.
- The git limit is an open decision for the maintainer.

## Quick start

Needs OpenCode V2 and Python 3.8+. The tool finds `opencode` on the PATH or at `~/.opencode/bin/opencode`.

1. Clone the repo:
   ```bash
   git clone <repo-url> opencode-agents
   cd opencode-agents
   ```
2. Run `./install.sh`. It creates `agents.conf` from `agents.example`, runs the first deploy (initially `mind` and `/start`), and offers the `opencode-agents` launcher. It asks:
   - `Add the opencode-agents command to your PATH? [y/N]`
   - `Install for every user in /usr/local/bin (uses sudo)? [y/N]`

   The default is `~/.local/bin`, no sudo. `/usr/local/bin` is opt-in and uses sudo. If the target directory is not on the PATH, the installer adds a line to `~/.profile`; open a new terminal to use the command.
3. Run `./agents.py` and assign models (and effort) to `craft`, `vision` and `doubt`. `vision` needs a model that accepts images.
4. In any project, run `/start` in opencode to scaffold `docs/` and `AGENTS.md`, then talk to `mind`.
5. Select `mind` as the session's agent in the agent picker (in the TUI, type `/agents`, or press **Ctrl+X** then **A**). A new session starts on `build`, and running `/start` also switches the session to `mind`. To start new sessions on `mind`, set `"default_agent": "mind"` in your `opencode.jsonc`. `/start` belongs to `mind`: with `mind` turned off it is not deployed, a leftover copy fails with `Agent not found: mind`, and new sessions start on `build` — so run `build` or `plan` instead.

## The loop and the gate

`mind` works through the task files in `docs/tasks/`, one task at a time:
1. **Implement** — spawn `craft` with exactly one task; it implements and does not commit.
2. **Review-and-fix** — spawn a fresh `craft` to review the change, fix real problems, run the tests, and commit the task's work (conventional message, never push).
3. **Fix / repeat** — more passes if problems remain; implement and review are always separate workers.
4. **Check off** — mark the task done in the task file and move to the next unchecked task.

When every task in a phase is done, `mind` spawns `doubt` for a phase review. A clean phase gets "no fixes needed" and no file; otherwise the fix tasks in `docs/tasks/<phase>-fixes.md` go through the same loop. For UI, layout and 3D work, `mind` sends screenshots to `vision` before checking a task off.

On OpenCode v2.2.0 a subagent cannot spawn another (limit 1), and built-in `general` has `subagent` denied. `craft`, `vision` and `doubt` are subagents, so the hierarchy stays two levels deep.

### The gate

No code changes start without an explicit go: "implement", "go ahead", "do it", "start the loop", "next task", "next phase". A question, an idea, a bug report or a review request is not a go; `mind` answers in text or proposes a plan or task files and stops. A small fix may skip the task file, never the go. Not sure it was a go? It wasn't. A "yes" or "go ahead" to a change just proposed is a go for that change only. This binds every subagent that can change files (`craft`, `general`), not only the loop.

`/start` writes this gate into the project's `AGENTS.md` under `# Workflow`, so it applies in every project set up with `/start`.

## The settings tool

`./agents.py --help`:

```
usage: agents.py [-h] [--config-dir CONFIG_DIR]
                 {models,list,set,enable,disable,deploy} ...

Configure models and effort for this repo's OpenCode agents.

positional arguments:
  {models,list,set,enable,disable,deploy}
    models              show the live model catalog
    list                show agents with state, model and effort
    set                 assign a model and effort to an agent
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
craft   on   provider/model  effort: default
doubt   on   (no model)  effort: -
mind    on   uses the model picked in opencode  effort: -
vision  on   (no model)  effort: -  needs image
```

Main screen:

```
Mind & Craft — agent settings

  1) craft   on   provider/model  effort: default
  2) doubt   on   (no model)  effort: -
  3) mind    on   uses the model picked in opencode  effort: -
  4) vision  on   (no model)  effort: -

  r) refresh models   46 models · 3 providers · fetched just now
  q) quit
```

The model and provider counts are your own; the sample's numbers come from one machine.

One agent screen (`vision`):

```
vision — on
  model    (none)
  effort   –

  1) change model
  2) change effort
  3) back
  4) turn off everywhere
  5) disable in one repo
```

| Command | Effect |
|---|---|
| `./agents.py` | interactive UI |
| `./agents.py list` | agents with state, model and effort; `needs image` marks an agent that needs an image-capable model |
| `./agents.py models [filter]` | live catalog: provider, model, variants, image tag |
| `./agents.py set <agent> <provider/model[#variant]>` | assign model and effort, validated against the catalog |
| `./agents.py enable <agent>` / `disable <agent>` | turn on or off everywhere |
| `./agents.py deploy` | write enabled agents and commands to the opencode config dir |

`--config-dir <dir>` works with any command (default `~/.config/opencode`). `set`, `enable` and `disable` only save. `deploy`, or a change in the UI, applies them; the UI saves and deploys at once, prints `Applied.` and then the deploy summary.

A deploy writes an agent when it is enabled and, if assignable, has a model; a command is deployed only while its `agent:` is deployed. The summary uses `-> <model>`, `-> (no model)` and `-> off`:

```
craft -> provider/model
doubt -> (no model)
mind -> default
vision -> (no model)
start -> mind
Reloaded opencode configuration.
```

In the summary, `mind -> default` is a non-assignable agent: it is deployed and uses the model picked in opencode.

On OpenCode v2.2.0 the background service keeps old agent files until `opencode reload`; the tool runs it after every deploy. Standalone sessions read fresh. No restart is needed. With `--config-dir`, nothing is reloaded.

## Disabling

- **Everywhere:** `./agents.py disable <agent>` and `enable <agent>` only save; run `./agents.py deploy` to apply the change. A change in the UI deploys by itself. A disabled agent is not deployed. Turning `mind` off takes `/start` with it, because a command deploys only while its agent is deployed; run `build` or `plan` instead.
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

An agent is a markdown file in `agents/`, named by its filename, with V2 frontmatter: `description`, `mode`, `model` (optional) and `permissions`. Two markers on the `model:` line mean something to `./agents.py`:

- `model: {{MODEL}}` — the `{{MODEL}}` placeholder is where the deploy writes the model you assign in `./agents.py`. With it the agent is assignable: `./agents.py` manages its model, `set` assigns it, and the agent is deployed only when it has one.
- `model: {{MODEL}}  # needs: image` — the `# needs: image` comment marks an agent whose model must accept images. `./agents.py` refuses a model without image input, the deploy removes the comment, and `list` shows `needs image`.

A file without `{{MODEL}}` is not assignable: `./agents.py set` refuses it, and the deploy substitutes nothing. It is deployed whenever it is enabled; with no `model:` line opencode runs it on the session's model, like `mind`.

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

`mode: subagent` is for an agent spawned by another agent; `mode: primary` is for one you switch to yourself, like `mind`.

Two more changes by hand:

- **Let `mind` spawn it.** `mind` spawns only the names allowed in the `subagent` permission block of `agents/mind.md`: `craft`, `doubt`, `vision`, and the built-in `explore` and `general`. Until the new name is added there, `mind` cannot spawn the agent. `tests/test_prompt_files.py` pins that list (`test_subagent_allowlist`) and the frontmatter keys allowed in `agents/` and `commands/` (`test_frontmatter_has_no_v1_or_temperature_keys`), so the test needs the same edit.
- **Add a command, if it needs one.** A command is `commands/<name>.md` with `description` and `agent: <name>` in its frontmatter. It is deployed only while that agent is deployed.

Then run `./agents.py deploy` so opencode sees the new agent, the updated `mind`, and the command.

## Upgrading from set-models.sh

The old worker was called `hands`. The new tool never removes a file it did not deploy, so delete `~/.config/opencode/agents/hands.md` once by hand. The old `models` file is replaced by `agents.conf` (created from `agents.example`); assign `craft` a model again in `./agents.py`. On the first deploy, with no manifest yet, existing same-named files — such as an old `mind.md` or `start.md` — are copied to `.tmp/deploy-backup-<timestamp>/` before being overwritten.

## Files

- `agents/mind.md`, `agents/craft.md`, `agents/vision.md`, `agents/doubt.md` — agent definitions.
- `commands/start.md` — `/start` scaffolding command.
- `agents.py` — settings tool and deployer.
- `agents.example` — tracked template for settings.
- `agents.conf` — gitignored, created by `install.sh` or `agents.py`; holds model assignments and the disabled list.
- `install.sh` — first deploy and the optional `opencode-agents` launcher.
- `README.md`, `README.ru.md` — this file and its Russian version.
- `tests/` — unit tests.
- `docs/` — spec, plan, task files and verification records.

## Legacy branch

The `dark-factory-roles` branch holds only the old multi-agent ("Dark Factory") setup, at commit `d41991c`. The earlier single-agent (`loop`) setup is not on it; it survives only in the history of `main`.
