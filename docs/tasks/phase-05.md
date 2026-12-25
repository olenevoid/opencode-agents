# Phase 5: `vision` as a worker, mode and model settings, `/update`, language

Read first: the "Design" section of this file, `docs/SPEC.md`, `docs/v2-facts.md`, and the ground rules in `docs/PLAN.md`.

Nothing in this phase writes to the live `~/.config/opencode/`. opencode behavior is checked in a scratch project under `.tmp/` with `opencode --standalone`. The user deploys at the end, by hand. Tests: `python3 -m unittest discover -s tests -t .`. Change `README.md` and `README.ru.md` together, in task 5.5.

- [x] 5.1 Tool core: settings, validation, deploy, scratch facts
- [x] 5.2 Tool interface: commands, `list`, screens
- [x] 5.3 Prompts: `vision`, the language rule, `mind`
- [x] 5.4 `/start`: markers, peak hours, language; the new `/update`
- [x] 5.5 Docs: spec and both READMEs

## Decisions

Agreed with the user before this phase was written.

| # | Decision | Why |
|---|---|---|
| D16 | `vision` is a visual worker with two kinds of jobs: *look* (today's analysis) and *make* (ComfyUI, Blender, image scripts). It gets `craft`'s permissions and the file mode `all`. | The user wants it to do vision-heavy generation and, sometimes, to be the main agent. It is no longer read-only, so D15 keeps default-deny for `doubt` only. |
| D17 | Mode is a setting of every agent: `primary` (main agent only), `subagent` (subagent only), `all` (both). A missing setting means the `mode:` line of the agent's file. | One setting for all agents, for a consistent tool. |
| D18 | "Use the model picked in opencode" is a switch of every agent. | Today it is a property of `mind`'s file alone. |
| D19 | The reply language is a `# Language` section in the project's `AGENTS.md`. `/start` asks for it once. Agents write English when the section is missing. | Per project, and the built-in `build` and `plan` follow it there too. It is not a tool setting: `AGENTS.md` is where a project's rules live. |
| D20 | `/update` brings the `# Workflow` block of an existing `AGENTS.md` up to date and touches nothing else. `/start` keeps its steps and writes markers around that block. | `/start` scaffolds a whole project. Refreshing one file should not. |
| D21 | `/start` explains peak hours in plain words when it asks. | The user found the current wording unclear. |

## Design

### Agent files

The tool reads these from the frontmatter of every `agents/<name>.md`:

- The `mode:` line is the default mode. It may be missing.
- The `model:` line has one of three shapes:
  - `model: {{MODEL}}`, with or without `# needs: image`: the agent starts with an assigned model (`craft`, `doubt`, `vision`).
  - No `model:` line: the agent starts on the model picked in opencode (`mind`).
  - A fixed `model: provider/model`: the tool leaves the line alone, as today.
- `# needs: image` on the `model:` line, as today.

### Settings file

`agents.conf`, with the existing rules: one `key=value` per line, and only the lines of owned keys are rewritten.

```
craft=opencode-go/deepseek-v4.1-flash#low
craft.mode=subagent
mind.use_selected_model=true
disabled=
```

- `<agent>=<provider/model[#variant]>`: unchanged.
- `<agent>.mode=primary|subagent|all`: written only when the user sets it. Missing means the file's mode.
- `<agent>.use_selected_model=true|false`: written only when the user sets it. Missing means the file's default: on for an agent without a `model:` line, off for the others.
- An agent with the switch on keeps its assignment, unused. Turning the switch off brings that model back.

### Rules

- **Effective mode:** the setting when it is a valid mode, else the file's `mode:` line.
- **Uses the selected model:** the setting when it is `true` or `false`, else the file's default. A fixed-model agent never does.
- **Warnings** go to stderr, where invalid assignments are warned today. The tool then uses the default:
  - `Warning: <agent>.mode: '<value>' is not a mode (primary, subagent, all); using the mode in agents/<agent>.md.`
  - `Warning: <agent>.use_selected_model: '<value>' is not true or false; using the default.`
  - An assignment that is not in use, because the switch is on, is not checked and warns about nothing.
  - A key with an unknown agent name (`ghost.mode=...`) is an unknown key, as today.
- **Main agent only:** setting an agent to `primary` saves, and prints: `Warning: <agent> is main-agent only: other agents can no longer spawn it.` (`docs/v2-facts.md` item 13: a `primary` agent is refused as a subagent.)
- **`mind` as subagent only:** setting `mind` to `subagent` saves, and prints: `Warning: mind is subagent only. /start and /update switch the session to mind; check that this still works in your opencode.` On v2.4.6 a `subagent` agent can still be run as the main agent (`docs/v2-facts.md` item 13), so the stronger warning first written here was wrong. The TUI agent picker was not checked.
- **Image input:** turning the switch on for a `needs: image` agent saves, and prints: `Warning: <agent> needs image input; the model picked in opencode is not checked.`

### Deploy

An enabled agent is written under one of these rows:

| Agent | Written when | `model:` line in the written file | Summary |
|---|---|---|---|
| Fixed model | always | the file's line, untouched | `-> <provider/model>` |
| Managed, switch on | always | removed | `-> default` |
| Managed, switch off | it has an assignment | `model: <assignment>` | `-> <model>` |
| Managed, switch off, no assignment | never | none | `-> (no model)` |

- The `mode:` line of every written file carries the effective mode. An existing top-level `mode:` line in the frontmatter gets the new value. A file without one gets `mode: <value>` directly after the opening `---`.
- An agent without a `model:` line that needs one (switch off, assignment present) gets `model: <assignment>` in the same place, after a `mode:` line when both are inserted.
- `{{MODEL}}` is replaced and the `# needs:` comment removed, as today. The prompt body is never changed.
- Commands are deployed as today.

### CLI

| Command | Effect |
|---|---|
| `agents.py mode <agent> <primary\|subagent\|all>` | save the mode; an unknown agent or value is an error |
| `agents.py use-selected <agent> <on\|off\|true\|false>` | save the switch as `true` or `false`; an error for a fixed-model agent |
| `agents.py set <agent> <provider/model[#variant]>` | as today, and it turns the switch off |

The two new commands only save, like `set`: a `deploy` applies them. Each prints the agent's row.

`agents.py list` gains a mode column: `name  state  mode  model  effort: <effort>`. `needs image` is shown only while the switch is off.

### Screens

Main screen, one row per agent:

```
OpenCode agents — agent settings

  1) craft    on   subagent  provider/model  effort: default
  2) doubt    on   subagent  (no model)
  3) mind     on   primary   uses the model picked in opencode
  4) vision   on   all       (no model)  needs image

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

- `model` reads "uses the model picked in opencode" while the switch is on. `effort` reads `-` unless an assigned model is in use.
- A fixed-model agent shows its model and only `1)`, `5)`, `6)` and `0)`.
- `1)` opens the mode picker:

  ```
    1) main agent only    primary
    2) subagent only      subagent
    3) both               all   [current]
    0) back
  ```

- `2)` is the model picker as today. Choosing a model turns the switch off.
- `3)` is the effort picker as today. While the switch is on it says: `Turn off "use the model picked in opencode" and assign a model first.` With the switch off and no model assigned it says: `Assign a model first.`
- `4)` flips the switch.
- `5)`, `6)` and `0)` are today's toggle, per-repo disable and back. Enter also goes back.
- Every change saves and deploys at once, prints `Applied.` and the deploy summary, as today.
- `0) back` is the last line of every screen and picker.

## 5.1 Tool core: settings, validation, deploy, scratch facts

Goal: the tool knows the two settings per agent and writes them to the deployed files. The opencode facts they rely on are recorded.

Files: `agents.py`, `agents.example`, `tests/test_agents.py`, `docs/v2-facts.md`.

Do:

- **Scratch facts first.** In a scratch project under `.tmp/`, with `opencode --standalone`, record each answer as a new numbered item in `docs/v2-facts.md`:
  1. **Modes.** Three agents that differ only in `mode` (`primary`, `subagent`, `all`): which can be run as the main agent with `opencode run --agent <name>`, and which a main agent is offered in the `subagent` tool. Record the exact output for the one that cannot be run.
  2. **No model line.** A main agent with no `model:` line runs on the session's selected model, and a subagent with none inherits its parent's model. Record what `opencode debug agents` shows for their model, and whatever a run shows.
  3. **Markers.** Comment markers in `AGENTS.md` (see task 5.4) give no warning in `opencode debug config`, and the model still receives the text around them.

  If opencode is neither on the PATH nor at `~/.opencode/bin/opencode`, skip the checks, say so in your report, and rely on the documented behavior: the three modes, and "a subagent uses its configured model, or inherits the parent session's model when none is configured".
- **Discovery.** `Agent` carries the `model:` shape (`placeholder`, `none` or `fixed`), `needs_image`, and the file's mode or `None`, all read from between the frontmatter fences. Replace `assignable`, and review every place that used it.
- **Config.** `load_config` reads `<agent>.mode` and `<agent>.use_selected_model` for known agents into the config. `save_config` treats them as owned keys and writes them only when set. `agents.example` documents the two keys.
- **Effective settings and warnings**, per the Design.
- **Deploy**, per the Design. `render_agent_text` gets whatever new parameters it needs. Substitution stays plain text replacement.
- **Tests** for each rule above: loading (valid, invalid, missing, unknown agent, CRLF files, comments preserved on save), effective settings, warnings, each row of the deploy table, mode replaced and mode inserted, `model:` line inserted for an agent without one, a fixed-model file untouched, and the prompt body untouched.

Done when:

- A deploy from a scratch `agents/` directory and a scratch `agents.conf` produces each row of the deploy table, and the tests prove it.
- `./agents.py deploy --config-dir .tmp/<scratch>/.opencode`, against the repo's real `agents/` and no new settings, writes the same `craft`, `doubt`, `mind` and `start` files as before this task.
- `docs/v2-facts.md` has the new items, or the report names what could not be checked.
- The full suite passes.

## 5.2 Tool interface: commands, `list`, screens

Goal: both settings can be changed from the command line and from the screens.

Files: `agents.py`, `tests/test_agents.py`.

Do:

- The two commands of the Design, in `build_parser` and `main`, with the same `--config-dir` handling as the other commands. `--help` lists them, and its description names mode, model and effort.
- `list` and the main screen rows with the mode column.
- The agent screen and the mode picker of the Design. `0) back` is the last line everywhere.
- The flows of the Design: mode change, switch flip, model choice turning the switch off, the effort picker message, the `mind` warning, the image warning, and fixed-model agents.
- **Tests** for each: every command's success and error paths, what each writes to `agents.conf`, the printed row, and scripted UI sessions that end with the expected file contents and deploy output.

Done when:

- `./agents.py --help`, `list`, both screens and the pickers match the Design, checked against their real output.
- Scripted sessions prove that a mode change rewrites the `mode:` line of the deployed file, that the switch on removes the `model:` line, that choosing a model writes `use_selected_model=false`, and that a fixed-model agent has no model, effort or switch option.
- The full suite passes.

## 5.3 Prompts: `vision`, the language rule, `mind`

Goal: `vision` works, every agent follows the project's language, and `mind` knows both kinds of vision jobs.

Files: `agents/vision.md`, `agents/craft.md`, `agents/doubt.md`, `agents/mind.md`, `tests/test_prompt_files.py`.

Do:

- **`vision`.** `mode: all`, `model: {{MODEL}}  # needs: image`, and permissions identical to `craft`'s list. The `description` is one sentence for the model that chooses an agent: it looks at images, it makes visuals with ComfyUI, Blender or scripts, and it checks a result by looking at it. The body is 40 lines or fewer. It calls itself `vision`. Two job types:
  - **Look.** Read every image, all of them, before writing anything. Never guess small or blurry details; say when something is unreadable. Report contents; spatial facts (position, alignment, overlap, proportion); findings against the question, most severe first, each with its location; limits.
  - **Make.** Produce what the job asks for (an image, a render, a ComfyUI workflow, a Blender scene) with what the machine has: ComfyUI's API, Blender's Python, or a script. Scripts and outputs go under `.tmp/` at the project root unless the job names a path. Look at every image it made before reporting it done, and report what it sees, not what it intended.
  - No commit step. Spawned by another agent, it asks nothing and states what the job or the machine is missing. Talking to the user, it may ask in plain text.
  - The report: what it did, the path of every file it made, what it saw in them, and what is missing.
  - Delete every sentence that restates a permission.
- **Language rule**, the same sentence in all four files, replacing today's language sentences: "Write in the language the project's `AGENTS.md` names under `# Language`; English when it names none. If the user asks for another language, use it and never switch mid-job."
- **`mind`.** The gate bullet names `vision` among the subagents that can change files: "This binds every subagent that can change files (`craft`, `vision`, `general`), not only the loop." The Vision section keeps today's look-job rule and adds the make job: visual generation (images, renders, ComfyUI, Blender) goes to `vision` as one worker job, not as a task of the `craft` loop, under the same gate. A make job states what to make, the output paths, and how the result is checked.
- **Tests** in `tests/test_prompt_files.py`. `test_modes` expects `all` for `vision`. `test_default_deny_permissions` covers `doubt` only, and checks that `mind`, `craft` and `vision` have no wildcard deny. A new test asserts that `vision`'s permissions equal `craft`'s. A new test asserts the language sentence in all four files. Line targets are `mind` 65, `craft` 25, `vision` 40, `doubt` 30.
- **Scratch check.** Render `agents/vision.md` by hand (`{{MODEL}}` replaced by any model id) into the scratch project's `.opencode/agents/`. If `vision` is deployed globally, name the copy `vision-check`, so it merges with nothing. `opencode --standalone debug agents`, run from inside the scratch project, must show: mode `all`; `edit`, `shell`, `webfetch` and `websearch` allowed; `subagent`, `question`, `external_directory` and `shell git push*` denied. Put the relevant lines in your report.

Done when:

- The scratch check shows the permissions and the mode, or the report says that opencode was not available.
- `grep -n "English by default" agents` finds nothing.
- The tests pass and the line targets are met.

## 5.4 `/start`: markers, peak hours, language; the new `/update`

Files: `commands/start.md`, `commands/update.md` (new), `tests/test_prompt_files.py`.

Do, in `commands/start.md`:

- **Markers.** `# Workflow` holds only the block below. `<workflow>` is today's text, with the gate sentence word for word and one sentence added: "Visual generation (images, renders, ComfyUI, Blender) goes to `vision` as a single job, under the same gate."

  ```markdown
  <!-- opencode-agents:workflow:start -->
  <workflow>
  <!-- opencode-agents:workflow:end -->
  ```

- **Peak hours (D21).** Step 7 asks in these terms. Peak hours are a window, in local time, when the user's LLM provider charges more, or applies tighter limits. With a window set, `mind` checks the clock before each task of the dev loop and starts no task inside the window: it stops cleanly, says how many tasks are done and left, and resumes after the window. Talking, planning and a single ad-hoc job are not paused. The window may cross midnight (`23:00-02:00`), and the section says that such a window has two parts: from its start to midnight, and from midnight to its end. The section gains one line with the reason: "Why: the LLM provider charges more inside this window." If the answer is no, nothing is added, as today.
- **Language (D19).** A new step asks, in plain text, which language agents should reply in, and says that English is the default. English or no answer: add nothing. Another language: add the section with that language:

  ```markdown
  # Language

  Reply in <Language>. Code, code comments and commit messages stay in English.
  ```

- An existing `AGENTS.md` keeps its sections, as today. `/start` does not convert an unmarked `# Workflow` section; that is `/update`'s job.
- The closing explanation names `/update`.

`commands/update.md` has `description: Update an existing AGENTS.md to the current template` and `agent: mind`. Its body carries the same marked block, byte for byte, and these steps:

1. No `AGENTS.md` in the project root: say so, name `/start`, stop. Create nothing.
2. The command owns only the text between the markers. `# Project Info`, `# Standards`, `# Peak Hours`, `# Subagents` and `# Language` are the project's and stay as they are.
3. Markers present: replace the text between them with the current block. Everything outside the markers stays byte for byte.
4. No markers, but a `# Workflow` section: it was written by an older `/start`. Show its current text and the current block, and ask once "Replace it? [y/N]". Yes replaces the section body with the marked block. No changes nothing.
5. No `# Workflow` section: append it with the marked block, after the last section.
6. Writing follows the same rule as `/start`. Write it yourself if your permissions allow; otherwise hand this one file write to one `craft` worker with the full content. Never report the file updated when it is not.
7. Report which of the three cases applied, and the sections left untouched.

Tests in `tests/test_prompt_files.py`:

- The block between the markers is identical in both command files.
- `/start` still contains the gate sentence, and now also the language question, the `# Language` section and the midnight case.
- `/update` has `agent: mind`, contains "Replace it?", and tells the agent to create nothing when `AGENTS.md` is missing.

Done when:

- A dry run of `/update` on three scratch copies of an `AGENTS.md` (marked, unmarked with `# Workflow`, without `# Workflow`) ends with the expected file each time. Transcripts go under `.tmp/` and are named in the task notes.
- A dry run of `/start` in a scratch directory writes the marked block and asks the peak-hours and language questions as written.
- If no model run is possible, say so in the task notes and check the steps by reading them against the expected files.

Notes: Dry runs on opencode v2.4.6 with `opencode --standalone run --agent build --auto`, the command body pasted as the prompt, under `.tmp/task54/` (transcripts in `.tmp/task54/transcripts/`). `/start` (`start-proj2`, `start-body.out`/`.err`): wrote `docs/`, `.tmp/`, `.gitignore` and `AGENTS.md` with the marked `# Workflow` block, and asked the peak-hours and language questions. `/update` on a marked `AGENTS.md` with extra user sections and text outside the markers (`update-a`, `update-a.out`/`.err`): only the text between the markers changed; everything outside stayed byte-identical. `/update` on an unmarked file from the old `/start` (`update-b`, `update-b-turn1.out`/`.err` then `update-b-turn2.out`/`.err`): asked "Replace it? [y/N]" once, then with "y" replaced the `# Workflow` body with the marked block and left the other sections unchanged. `/update` on a hand-written file without `# Workflow` (`update-c`, `update-c.out`/`.err`): appended `# Workflow` with the marked block, existing content unchanged. `/update` with no `AGENTS.md` (`update-missing`, `update-missing.out`/`.err`): named `/start` and created nothing. A `/start` run that passed `/start` as the prompt (`start-proj`, `start-run1.out`/`.err`) gave the same block and questions. No live `~/.config/opencode/` was written. The review reworded the `/start` peak-hours opening, put the `Why:` line directly under the window line and moved the midnight wording into the `# Peak Hours` section; it also removed the `# Workflow` bullet from `/update`'s lead-in. The block text and the file outcomes above are unchanged. F2 dry run as `mind`, under `.tmp/f2/`: `mind` and `craft` are deployed globally, so the scratch project `.tmp/f2/proj/` holds `mind-check` (real `mind.md` prompt and permissions, `edit` denied outside `docs/**`, `subagent` allowed for its worker `craft-check`) and `craft-check` (real `craft.md` permissions with a fixed `opencode-go/deepseek-v4.1-flash` model). Run from inside the project with `opencode --standalone run --agent mind-check --model opencode-go/deepseek-v4.1-flash --auto` and the body of `commands/update.md` as the prompt (`transcripts/update-mind.out`/`.err`): `mind-check`'s edit was denied, it handed the single write to `craft-check` and told it this was the user's `/update` write, not project code, nothing committed; `craft-check` wrote the file and no commit was created (`git log` still only the baseline commit). `AGENTS.md` matches `.tmp/f2/AGENTS.expected.md` byte for byte, with only the text between markers replaced and everything outside byte-identical. The missing-`AGENTS.md` case in `.tmp/f2/missing/` (`transcripts/update-missing.out`/`.err`, `.tmp/f2/transcripts/missing-before.txt`/`missing-after.txt`) named `/start` and created nothing. No live `~/.config/opencode/` was written. F11 dry run as `mind-check` under `.tmp/f11/`, with the updated `commands/update.md` body as the prompt (scratch `mind-check` and `craft-check` in `.tmp/f11/proj/.opencode/agents/`; `.tmp/f11/transcripts/update-mind.out`/`.err`, `.tmp/f11/proj/AGENTS.md`, `.tmp/f11/AGENTS.expected.md`): `mind-check` read `AGENTS.md`, its own edit was denied, and it handed `craft-check` only the block between the markers with the two marker lines, the byte-for-byte rule and the report request, not the whole file (`.tmp/f11/transcripts/session-export.json`, subagent prompt). `craft-check` read the file and made the edit itself with its edit tool (`.tmp/f11/transcripts/worker-session-export.json`); `AGENTS.md` is byte-identical to `.tmp/f11/AGENTS.expected.md`, only the text between the markers changed, and `git log` in `.tmp/f11/proj/` still shows only the initial baseline commit. No live `~/.config/opencode/` was written.

## 5.5 Docs: spec and both READMEs

Files: `docs/SPEC.md`, `README.md`, `README.ru.md`.

Do:

- **SPEC.** Add D16 to D21. Update:
  - Section 1 (purpose).
  - Section 3: the agent table (`vision` has mode `all` by default and may change the whole repo in make jobs) and the rules (default-deny for `doubt` only).
  - Section 4: the config file, the three `model:` shapes, the CLI table, the deploy rules and the screens, from the real output.
  - Section 5: `vision`, the language rule, the line targets.
  - Section 6: `/start` (markers, the peak-hours and language questions) and the new `/update`.
  - Section 7: the README sections.
  - Section 8: a primary agent's model is no longer out of scope; built-in agents still are.
  - The gate quote names `vision`.
- **READMEs**, same sections in the same order, from the real output of the tool:
  - The idea: `vision` looks and makes. The line for the set becomes "mind plans, craft builds, vision sees and makes, doubt questions."
  - Known limits: `vision` may run any shell command, like `craft`.
  - Quick start: step 2 says the first deploy writes `mind`, `/start` and `/update`. Step 3 explains the mode and the switch in one sentence each.
  - The loop and the gate: make jobs go to `vision`. The hierarchy sentence no longer calls `vision` a subagent by default.
  - The settings tool: `--help`, `list`, both screens, the pickers, the deploy table and the new commands.
  - Disabling: `mind` owns `/start` and `/update`.
  - A new section, "`/start` and `/update`": what `/start` creates and asks (peak hours explained, subagents, language), the `# Language` section, and what `/update` does in each of its three cases.
  - Adding your own agent: the three `model:` shapes, the mode setting, the switch.
  - Files: `commands/update.md`, and `agents.conf` holding modes and the switch too.
  - Russian reads naturally. Agent names, commands, file names and config keys stay in English.
- No README and not `agents.example` names a provider or model.

Done when:

- Every command and screen in both files matches the tool's real output.
- Both files have the same sections in the same order.
- SPEC, READMEs and code agree with each other.
- The full suite passes.
