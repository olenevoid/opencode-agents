# Phase 1: V2 facts and migration

Read first: `docs/SPEC.md` (decisions D1 to D7 and D15), `docs/PLAN.md` (ground rules and names).

The worker is still named `hands` in this phase and throughout phase 2. It is renamed in task 3.3.

- [x] 1.1 Verify the V2 facts this plan depends on
- [x] 1.2 Migrate `hands.md` and `mind.md` to V2 frontmatter

## 1.1 Verify the V2 facts

Goal: replace the plan's assumptions with evidence, recorded in `docs/v2-facts.md`.

Several SPEC decisions rest on opencode behavior that has only been read in the docs, not observed on this machine. This task observes it. Do the experiments in a scratch project (`.tmp/spike/`, with its own `.opencode/` directory). The live config stays untouched.

Answer each item with the command that was run and its output, trimmed:

1. **Version.** `opencode --version`.
2. **Model catalog.** `opencode models --help`, then `opencode models`. Is there a refresh flag and a JSON output? Does the list contain only providers with credentials, and does it show variants per model? If not, find an `opencode api` call that returns providers, models and variants as JSON. Record the exact command and a trimmed sample.
3. **Image capability.** Does any live source say which models accept image input? If not, does the cached catalog (find it with `opencode debug paths`) carry input modalities per model? Record the field names.
4. **Baseline.** `opencode debug agents` for `mind` and `hands` as deployed today. Paste both resolved permission lists. Also: does V2 have a `question` tool or permission action?
5. **Reload.** Define an agent in the scratch project's `.opencode/agents/`, change it, and check that a new `opencode run` session sees the change without `opencode service restart`. If a nested `opencode run` misbehaves, try `--standalone`.
6. **Depth.** Is `subagent_depth` set anywhere in the effective configuration? Look only for that key. In the scratch project, can a spawned subagent spawn another? What are built-in `general`'s resolved permissions? The V2 docs contradict each other on this.
7. **Per-repo disable.** In the scratch project's `.opencode/opencode.jsonc`, set `agents.hands.disabled: true` (`hands` is deployed globally). Is `hands` gone when opencode runs from that directory? Does a project-level rule that denies `subagent` on `hands` for `mind` work?
8. **Default deny.** Define a scratch agent whose `permissions` start with `{action: "*", resource: "*", effect: deny}`, followed by allows for `read`, `glob`, `grep` and `skill`. Can it still read files and load a skill? List anything essential that breaks.
9. **Permission patterns.** For that agent, allow `edit` on `docs/**` only. Confirm a write to `docs/tasks/x.md` works and one to `x.md` is denied. Record whether `docs/*` alone would match nested paths.
10. **Variant in frontmatter.** Put `model: <provider/model#variant>` into a scratch agent, using a real variant from item 2. Does `opencode debug agents` show it resolved?
11. **Stray file.** Put `.opencode-agents.manifest` into the scratch `.opencode/` directory. Any warning from `opencode debug config`?

Done when:

- `docs/v2-facts.md` answers all eleven items with evidence.
- It flags everything that contradicts the SPEC, and ends with a "Consequences for the plan" list.
- The live config is untouched.

## 1.2 Migrate to V2 frontmatter

Goal: both agent files become native V2 with identical behavior. The prompt bodies stay as they are in this task; they are rewritten in phase 3.

Read first: `docs/v2-facts.md` (item 4 for the baseline, item 9 for permission patterns).

This is a translation, not a redesign. The V2 guide reads each file in one format, so convert a whole file at once and never mix the two:

| V1 | V2 |
|---|---|
| `permission:` map | `permissions:`, an ordered list of `action`, `resource`, `effect` |
| action `bash` | `shell` |
| action `task` | `subagent` |
| actions `write` and `patch` | `edit` |
| `disable` | `disabled` |
| `temperature`, `top_p` | removed. V2 never sends them for agents. |

Do:

- Convert `agents/hands.md` and `agents/mind.md`. Keep `mode`, `model`, `{{MODEL}}` and the bodies unchanged.
- Keep `external_directory` denied. V2 allows access outside the project by default.
- Keep `question` denied. V2 has the tool: write it as `{action: question, resource: "*", effect: deny}`.
- Write each `edit` rule once. The V1 `write` and `edit` maps both become `edit`, which is why the baseline lists duplicates.
- Order the rules broad first. The last matching rule wins.
- Do not introduce a default-deny list here. D15 is applied in phase 3.

Done when:

- No V1 key or action remains in either file.
- Rendered into the scratch project and checked with `opencode --standalone debug agents` from inside it, both agents show the same distinct rules as the baseline.
- In a scratch trial with `opencode --standalone run --auto --agent mind`, `mind` can write `docs/tasks/t.md` and cannot write a file at the scratch project's root.
- The old `set-models.sh deploy` logic still renders `hands.md` correctly. Check this by substituting `{{MODEL}}` by hand into the scratch copy. Do not run the real deploy.

Start the scratch checks from a clean state: remove the scratch project's `.opencode/opencode.jsonc` and its trial agents first, so the `hands.disabled` experiment from item 7 does not hide the worker.
