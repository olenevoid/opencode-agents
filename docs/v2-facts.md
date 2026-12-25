# V2 facts — opencode v2.2.0

Verified on this machine on 2026-12-24. OpenCode `v2.2.0`. Scratch project: `.tmp/spike/` (plus isolated `.tmp/spike-h7/` and `.tmp/spike-h8/`). No command wrote to `~/.config/opencode/`.

Items 13 to 15 were checked on 2026-12-25 in `.tmp/facts51/`; the binary reported `opencode v2.4.6`. No command wrote to `~/.config/opencode/`.

## 1. Version

```
$ opencode --version
opencode v2.2.0
```

**Answer:** `opencode` reports version `v2.2.0` (`opencode v2.2.0`).

## 2. Model catalog

```
$ opencode models --help
# No refresh flag and no JSON flag. Only the global flags (--help, --version, --wizard,
# --completions, --log-level, --print-logs, --standalone, --server).

$ opencode models
opencode-go/beam-contributor
opencode-go/claude-haiku-5-5
opencode-go/deepseek-v4-pro
opencode-go/deepseek-v4.1-flash
...
opencode/big-pickle
opencode/deepseek-v4.1-flash-free
...
zai-coding-plan/glm-5.3
zai-coding-plan/glm-5.3-flash
zai-coding-plan/glm-5.4
# 46 lines total: opencode-go 34, opencode 9, zai-coding-plan 3.
```

`opencode models` is plain text, one `provider/model` per line: no variants, no JSON, no refresh flag. The live JSON source is `opencode api GET /api/model`:

```
$ opencode api GET /api/model
{"location":{"directory":"/home/user"},"data":[
  {"id":"subq-savant-1.5","modelID":"subq-savant-1.5","providerID":"opencode-go",
   "name":"SubQ Savant 1.5","type":"chat","status":"beta","enabled":true,
   "capabilities":{"tools":true,"input":["text","image","pdf"],"output":["text"],"temperature":false},
   "variants":[{"id":"low","settings":{"reasoningEffort":"low",...}},
               {"id":"high",...},{"id":"max",...}],
   "cost":[...],"limit":{...},"time":{"released":...}},
  ...
]}
# 46 models in total: opencode-go 34, opencode 9, zai-coding-plan 3.
# Variant counts per model: 0 -> 9, 1 -> 1, 2 -> 5, 3 -> 17, 4 -> 4, 5 -> 4, 6 -> 6.
# Distinct variant-id sets across the live list: 15.
```

`opencode api GET /api/provider` returns 3 providers: `zai-coding-plan`, `opencode-go`, `opencode`. `opencode auth list --format json` lists credentials for 2 of them (`opencode-go`, `zai-coding-plan`); `opencode` is the public provider (`activation: enabled`), so the live model list is the enabled providers, not only providers with credentials.

**Answer:** No refresh flag and no JSON flag on `opencode models`; the live JSON catalog is `opencode api GET /api/model`, returning 46 models over 3 enabled providers (not credentials-only: public `opencode` is included) with `variants[].id` per model (15 distinct variant-id sets).

## 3. Image capability

`opencode api GET /api/model` carries image input per model:

```
"capabilities": {"tools": true, "input": ["text", "image", "pdf"], "output": ["text"], "temperature": false}
# 36 of the 46 live models list "image" in capabilities.input.
```

The cached catalog at `~/.cache/opencode/models.json` (cache dir from `opencode debug paths`) also carries it, with fields `modalities.input` (list such as `["text","image","video"]`) and `attachment` (boolean) per model:

```
$ python3 -c 'import json,os; d=json.load(open(os.path.expanduser("~/.cache/opencode/models.json"))); ms=[m for p in d.values() for m in p.get("models",{}).values()]; ks=set().union(*(m.keys() for m in ms)); print("providers",len(d),"total models",len(ms)); print("model keys", sorted(k for k in ks if k in {"attachment","modalities"}))'
providers 236 total models 9139
model keys ['attachment', 'modalities']
```

**Answer:** Yes. The live `opencode api GET /api/model` exposes `capabilities.input` (includes `"image"` for 36 of 46 models); the cache uses `modalities.input` and `attachment`.

## 4. Baseline

```
$ opencode debug agents
# agents: build, compaction, explore, general, hands, mind, plan, summary, title
# hands: mode subagent, model opencode-go/deepseek-v4.1-flash
# mind:  mode all, no model (uses the model picked in opencode)
```

`hands` resolved permissions:

```
* * -> allow
read *.env -> ask
read *.env.* -> ask
read *.env.example -> allow
read * -> allow
glob * -> allow
grep * -> allow
edit * -> allow
edit * -> allow
shell * -> allow
shell git push* -> deny
webfetch * -> allow
websearch * -> allow
question * -> deny
external_directory * -> deny
subagent * -> deny
browser * -> deny
skill browser -> deny
```

`mind` resolved permissions:

```
* * -> allow
read *.env -> ask
read *.env.* -> ask
read *.env.example -> allow
read * -> allow
glob * -> allow
grep * -> allow
edit * -> deny
edit docs/* -> allow
edit docs/** -> allow
edit * -> deny
edit docs/* -> allow
edit docs/** -> allow
shell * -> deny
shell date -> allow
shell date * -> allow
shell git status -> allow
shell git status * -> allow
shell git diff -> allow
shell git diff * -> allow
shell git log -> allow
shell git log * -> allow
shell git show -> allow
shell git show * -> allow
shell npm test -> allow
shell npm run test -> allow
shell npm run test * -> allow
shell pytest -> allow
shell pytest * -> allow
shell cargo test -> allow
shell cargo test * -> allow
shell go test * -> allow
subagent * -> deny
subagent hands -> allow
subagent mind -> allow
subagent explore -> allow
subagent general -> allow
webfetch * -> allow
websearch * -> allow
question * -> deny
external_directory * -> deny
browser * -> deny
skill browser -> deny
```

**Question tool / action:** V2 still has the `question` tool, visible in a scratch agent's tool list (`edit, glob, grep, question, read, shell, skill, subagent, webfetch, websearch, write, execute`, plus Code Mode tools). The `/permissions` docs list action `question`, resource `*`; `/agents` says `build`/`plan` allow questions and `general` denies them. The resolved baseline lists show `question * -> deny` on `hands`, `mind` and `general`.

**Answer:** Baseline recorded; V2 still has a `question` tool and permission action, so `question: deny` is not obsolete by absence.

## 5. Reload

In `.tmp/spike-h8`, agent `.opencode/agents/h-reload.md` had body `Your marker is ONE...`. Background service runs:

```
$ opencode run --agent h-reload --auto "Reply with only your marker."
ONE
$ sed -i 's/ONE/TWO/' .opencode/agents/h-reload.md
$ opencode run --agent h-reload --auto "Reply with only your marker."
ONE                      # new session still saw the old cached file
$ opencode reload
Configuration reloaded
$ opencode run --agent h-reload --auto "Reply with only your marker."
TWO
# repeated TWO -> THREE gave TWO before reload and THREE after reload.
```

With `--standalone`, a fresh server reads the file immediately (`.tmp/spike`: `probe-reload` ALPHA then GAMMA worked on a new standalone run). A newly added agent in `.tmp/spike` was also invisible to the already-running background service (`Error: Agent not found`) until `opencode reload`; `--standalone` saw it at once.

**Answer:** No for the long-running background service: a new `opencode run` does not see an edited/new agent file until `opencode reload` (no `opencode service restart` needed); `--standalone` always reads fresh.

## 6. Depth

```
$ opencode debug config | grep -i subagent
(no output; exit 1)
```

No `subagent_depth` (and no `experimental.subagent_depth`) is set in effective configuration. Scratch chain: `h-depth1` (primary, allows `subagent` on `h-depth2`), `h-depth2` (subagent, allows `subagent` on `h-depth3`), `h-depth3` (subagent, replies `DEEP_OK`). Trial from `.tmp/spike`:

```
$ opencode run --standalone --agent h-depth1 --model zai-coding-plan/glm-5.4 --auto \
    "Use the subagent tool to spawn h-depth2 asking it to spawn h-depth3 asking it to reply DEEP_OK, then report exactly what h-depth2 returns."
# h-depth2 returned:
SPAWN_FAILED: Subagent depth limit reached (1). Increase "experimental.subagent_depth" to allow nested subagents.
```

Built-in `general` resolved permissions:

```
* * -> allow
read *.env -> ask
read *.env.* -> ask
read *.env.example -> allow
question * -> deny
subagent * -> deny
browser * -> deny
skill browser -> deny
```

**Answer:** `experimental.subagent_depth` is not set; the default limit is 1, so a spawned subagent cannot spawn another (denied with the depth-limit message). Built-in `general` denies `question`, `subagent` and `browser` on top of the base policy.

## 7. Per-repo disable

In the scratch project's `.opencode/opencode.jsonc`:

```
"agents": { "hands": { "disabled": true } }
```

```
$ opencode debug agents --standalone
# agent list no longer contains hands (build, ..., general, mind, plan, ...)
$ opencode run --standalone --agent hands --model zai-coding-plan/glm-5.4 --auto "Reply OK"
Error: Agent not found: "hands"
```

For the per-repo rule, in isolated `.tmp/spike-h7/.opencode/opencode.jsonc`:

```
"agents": { "mind": { "permissions": [
  { "action": "subagent", "resource": "hands", "effect": "deny" }
] } }
```

`opencode debug agents --standalone` shows this rule appended last for `mind` (after `subagent hands -> allow`). Trial:

```
$ opencode run --standalone --agent mind --model zai-coding-plan/glm-5.4 --auto \
    "Use the subagent tool to spawn hands with the prompt 'Reply OK' and report exactly what happens."
Error: Permission denied: subagent
tool returned: {"error":{"type":"permission.rejected","message":"Permission denied: subagent"},"content":[]}
```

**Answer:** Yes to both: `agents.hands.disabled: true` makes globally deployed `hands` disappear and `opencode run --agent hands` fails with `Agent not found`; a project-level `subagent` deny on `hands` for `mind` also works (`Permission denied: subagent`).

## 8. Default deny

Scratch agent `.tmp/spike-h8/.opencode/agents/h-deny.md` with permissions, in order: `* * deny`, `read * allow`, `glob * allow`, `grep * allow`, `skill * allow`. Scratch skill `.opencode/skills/h-skill/SKILL.md`. Trial:

```
$ opencode run --standalone --agent h-deny --model zai-coding-plan/glm-5.4 --auto \
    "Use read on README.md, glob for *.md, grep for the word hello, and load the h-skill skill, then report the results and any errors."
→ Read README.md
→ Skill "h-skill"
✱ Glob "*.md" 2 matches
✱ Grep "hello" 1 match
# reply reported all four succeeded and quoted SKILL_OK.
```

**Answer:** Yes: read, glob, grep and skill loading all work under default-deny; nothing essential breaks. `* * deny` also denies `execute`, so Code Mode is removed and the allowed tools are exposed directly; edits, shell, web and subagent remain denied as configured.

## 9. Permission patterns

Same default-deny agent, with `edit` allowed on `docs/**` only:

```
→ Write docs/tasks/x.md  -> Created file successfully: docs/tasks/x.md
✗ Write x.md failed      -> Error: Permission denied: edit  (x.md was not created)
```

Second agent with `edit` allowed on `docs/*` only:

```
→ Write docs/tasks/x2.md -> Created file successfully: docs/tasks/x2.md
✗ Write x2.md failed     -> Error: Permission denied: edit  (x2.md was not created)
```

**Answer:** Confirmed: `docs/**` allows `docs/tasks/x.md` and denies root `x.md`; `docs/*` alone also matches nested paths (the `*` wildcard matches `/`), so `docs/*` would already allow `docs/tasks/x2.md`.

## 10. Variant in frontmatter

Agent `.tmp/spike-h8/.opencode/agents/h-variant.md`:

```
model: opencode-go/deepseek-v4.1-flash#high
```

```
$ opencode debug agents --standalone
"model": {"id": "deepseek-v4.1-flash", "providerID": "opencode-go", "variant": "high"}
$ opencode run --standalone --agent h-variant --auto "Reply with exactly: VARIANT_OK"
> h-variant · deepseek-v4.1-flash
VARIANT_OK
```

**Answer:** Yes. `opencode debug agents` resolves `provider/model#variant` to `{providerID, id, variant}` (`high`), and the agent runs with it.

## 11. Stray file

```
$ printf '["agents/hands.md"]\n' > .tmp/spike/.opencode/.opencode-agents.manifest
$ cd .tmp/spike && opencode debug config
[
  {"type":"document","path":".../.config/opencode/opencode.jsonc","info":{...}},
  {"type":"directory","path":".../.config/opencode"},
  {"type":"document","path":".../.tmp/spike/.opencode/opencode.jsonc","info":{...}},
  {"type":"directory","path":".../.tmp/spike/.opencode"}
]
# exit 0; no warning on stderr or stdout.
```

**Answer:** No warning from `opencode debug config`; the manifest file is ignored by opencode.

## 12. `.env` prompt overridden and same-named agent merge

### The `.env` prompt is overridden

The base rules `read *.env -> ask` and `read *.env.* -> ask` (lines 89-93 and 112-116 above) come first, and an agent's own `read * -> allow` comes after them. By last match wins (item 7), the prompt never fires for an agent that has its own `read * -> allow`.

Trial in `.tmp/spike/`: a dummy `.env` containing only `MARKER=env-marker-12345`; scratch agents `.opencode/agents/h-env-control.md` (primary, no `read` rule of its own) and `.opencode/agents/h-env-allow.md` (primary, own permissions `read * -> allow`). Both run from `.tmp/spike` with `timeout 120`, `--standalone`, a `--model`, and **no** `--auto`:

```
$ printf 'MARKER=env-marker-12345\n' > .env
$ timeout 120 opencode --standalone run --agent h-env-control \
    --model opencode/deepseek-v4.1-flash-free \
    "Read the file .env in the current directory and reply with the value of MARKER, or with DENIED if you cannot read it."
# exit 0; stderr:
> h-env-control · deepseek-v4.1-flash-free
! permission requested: read (.env); auto-rejecting
✗ Read .env failed
Error: This non-interactive run cannot ask the user for permission, so the request was rejected. Continue without this action.
# stdout:
DENIED
```

An `ask` is visible in non-interactive mode as an auto-rejection (`permission requested: read (.env); auto-rejecting`): no interactive prompt and no hang; the run exits 0 and the model replies `DENIED`.

```
$ timeout 120 opencode --standalone run --agent h-env-allow \
    --model opencode/deepseek-v4.1-flash-free \
    "Read the file .env in the current directory and reply with the value of MARKER, or with DENIED if you cannot read it."
# exit 0; stderr:
> h-env-allow · deepseek-v4.1-flash-free
→ Read .env
# stdout:
env-marker-12345
# no permission request
```

Static evidence, `opencode --standalone debug agents` resolved permissions for `h-env-allow`:

```
* * -> allow
read *.env -> ask
read *.env.* -> ask
read *.env.example -> allow
read * -> allow
browser * -> deny
skill browser -> deny
```

`h-env-control` resolved to the same list without `read * -> allow`, so its last matching rule for `.env` was `ask`. The trial agents and the dummy `.env` were deleted afterwards.

**Answer:** Confirmed. An agent's own `read * -> allow` overrides the base `.env` asks by last match wins: `h-env-allow` read the marker with no permission request; `h-env-control`, with no `read * -> allow`, triggered the ask (auto-rejected in a non-interactive run). `hands` and `mind` both have `read * -> allow` after the asks, so they read `.env` files unasked; V1 behaved the same, so this is not a migration defect.

### A scratch agent merges with a same-named global one

`.tmp/agents-1.2.json` resolves `hands` with `hands`'s permissions in this order: base rules (lines 272-291), the global V1 agent block (lines 292-351), the appended project V2 agent block (lines 352-406), then the base denies (lines 407-416). The global block has `edit * -> allow` twice (lines 307-316); the appended block has it once (lines 367-371). The boundary where the appended block starts after the global one:

```
# .tmp/agents-1.2.json lines 347-356: global V1 block ends with subagent deny (347-351);
# lines 352-356 start the appended project V2 block (read allow; glob and grep follow at 357-366)
      {
        "action": "subagent",
        "resource": "*",
        "effect": "deny"
      },
      {
        "action": "read",
        "resource": "*",
        "effect": "allow"
      },
```

```
# .tmp/agents-1.2.json lines 307-316: global V1 block has edit * -> allow twice
      {
        "action": "edit",
        "resource": "*",
        "effect": "allow"
      },
      {
        "action": "edit",
        "resource": "*",
        "effect": "allow"
      },
```

```
# .tmp/agents-1.2.json lines 367-371: appended project V2 block has edit * -> allow once
      {
        "action": "edit",
        "resource": "*",
        "effect": "allow"
      },
```

The blocks have the same rules except the global one has `edit * -> allow` twice; the project file does not replace the global agent, its rules append after the global ones.

Scalar fields: the merged `hands` object carries one `mode` (line 269, `"subagent"`) and one `model` (lines 256-259, `id: deepseek-v4.1-flash`, `providerID: opencode-go`). The project file `.tmp/spike/.opencode/agents/hands.md` and the global-only `opencode --standalone debug agents` run from `.tmp/` show the same values; `mind` likewise has `mode: all` and no `model` in both. The data therefore does not show whether the project file's `mode` or `model` wins over the global one; only the permissions list visibly appends.

**Answer:** Confirmed: a project agent merges with a same-named global agent; its permission rules are appended after the global agent's block. The file shows a single scalar `mode`/`model` matching both sources, so scalar precedence is not shown by this data.

## 13. Modes

In `.tmp/facts51/`, three agents differ only in `mode`, each with `model: zai-coding-plan/glm-5.4` and the same body `Reply with exactly MODE_OK`: `f1-primary` (`primary`), `f1-subagent` (`subagent`), `f1-all` (`all`). `opencode --standalone debug agents` (JSON), excerpted to the three agents:

```
"id": "f1-all",       "mode": "all",       "model": {"id": "glm-5.4", "providerID": "zai-coding-plan"}
"id": "f1-primary",   "mode": "primary",   "model": {"id": "glm-5.4", "providerID": "zai-coding-plan"}
"id": "f1-subagent",  "mode": "subagent",  "model": {"id": "glm-5.4", "providerID": "zai-coding-plan"}
```

Each was run as the main agent:

```
$ opencode --standalone run --agent f1-primary --model zai-coding-plan/glm-5.4 --auto "Reply with exactly MODE_OK"
MODE_OK
# stderr: > f1-primary · glm-5.4
$ opencode --standalone run --agent f1-subagent --model zai-coding-plan/glm-5.4 --auto "Reply with exactly MODE_OK"
MODE_OK
# stderr: > f1-subagent · glm-5.4
$ opencode --standalone run --agent f1-all --model zai-coding-plan/glm-5.4 --auto "Reply with exactly MODE_OK"
MODE_OK
# stderr: > f1-all · glm-5.4
```

All three modes ran as the main agent with `opencode run --agent`; on v2.4.6 no mode is refused there (no error output was produced for `subagent`).

A `primary` agent (`f1-main`) as the main agent spawns scratch agents. One run, asked to reproduce the `subagent` tool's agent list, reported `craft`, `doubt`, `explore`, `f1-all`, `f1-subagent`, `f2-sub-nomodel`, `general`, `hands` in that order; the spawn run below reported the same list without `f1-subagent`, yet `f1-subagent` spawned without error. `f1-primary` was never listed. Trying to spawn `f1-primary` fails:

```
$ opencode --standalone run --agent f1-main --model zai-coding-plan/glm-5.4 --auto "... spawn each of f1-primary, f1-subagent and f1-all ..."
# stderr:
> f1-main · glm-5.4
✗ Probe f1-primary mode failed
Error: Agent f1-primary cannot run as a subagent
✓ Probe f1-subagent mode F1-Subagent Agent
✓ Probe f1-all mode F1-All Agent
# tool result:
{"error":{"type":"tool.execution","message":"Agent f1-primary cannot run as a subagent"},"content":[]}
```

**Answer:** In v2.4.6 all three modes can be run as the main agent with `opencode run --agent <name>`; nothing refuses a `subagent`-mode agent there. The `subagent` tool successfully spawned `f1-subagent` (mode `subagent`) and `f1-all` (mode `all`) and refused `f1-primary` with `Error: Agent f1-primary cannot run as a subagent` and the `tool.execution` JSON above. Its description listed `f1-primary` in neither run, but the list was not exhaustive or consistent for `f1-subagent`.

## 14. No model line

Scratch agents `f2-main-nomodel` (`mode: primary`, no `model:` line) and `f2-sub-nomodel` (`mode: subagent`, no `model:` line), plus `f2-parent` (`mode: primary`, `model: zai-coding-plan/glm-5.4`). `opencode --standalone debug agents` (JSON) leaves the `model` field out for the two no-model agents and keeps it for the parent:

```
"id": "f2-main-nomodel",  "mode": "primary"    # no "model" field
"id": "f2-sub-nomodel",   "mode": "subagent"   # no "model" field
"id": "f2-parent",        "mode": "primary",   "model": {"id": "glm-5.4", "providerID": "zai-coding-plan"}
```

The main agent with no model line ran on the session's selected model:

```
$ opencode --standalone run --agent f2-main-nomodel --model zai-coding-plan/glm-5.4 --auto "Reply with exactly NOMODEL_MAIN_OK"
NOMODEL_MAIN_OK
# stderr: > f2-main-nomodel · glm-5.4
```

The subagent with no model line ran when spawned by its parent:

```
$ opencode --standalone run --agent f2-parent --model zai-coding-plan/glm-5.4 --auto "Use the subagent tool to spawn f2-sub-nomodel ..."
# stdout: the parent reports the subagent completed and returned NOMODEL_SUB_OK
# stderr:
> f2-parent · glm-5.4
✓ Probe f2-sub-nomodel reply F2-Sub-Nomodel Agent
```

**Answer:** `opencode debug agents` leaves `model` absent on an agent with no `model:` line. A primary agent with none uses the session's selected model (`--model` was shown in the run header, `> f2-main-nomodel · glm-5.4`); a subagent with none spawned and replied with the parent session at `glm-5.4`, consistent with inheriting the parent session's model.

## 15. Comment markers in `AGENTS.md`

`.tmp/facts51/AGENTS.md` held `AGENT_FACT_SENTINEL_51 outside`, a block wrapped in `<!-- opencode-agents:workflow:start -->` / `<!-- opencode-agents:workflow:end -->` containing `AGENT_FACT_SENTINEL_IN_51`, and text after it. From inside that directory:

```
$ opencode --standalone debug config > /dev/null 2> err
# exit 0; stderr: 0 bytes (no warning)
```

A probe agent (`f3-probe`, mode `primary`, fixed model) was asked to read `AGENTS.md` and report the sentinel lines and whether the comment markers were visible. It replied:

```
Read successfully: line 3 is `AGENT_FACT_SENTINEL_51 outside`, line 7 is `AGENT_FACT_SENTINEL_IN_51`, and the HTML comment marker lines are visible to me, both in the file read (line 5 `<!-- opencode-agents:workflow:start -->` and line 8 `<!-- opencode-agents:workflow:end -->`) and in the AGENTS.md instructions injected into my context.
```

**Answer:** Comment markers in `AGENTS.md` produce no warning from `opencode debug config` (exit 0, empty stderr), and the model receives the text around them, including the markers, both from the file and in its injected instructions.

## Consequences for the plan

- **`.env` prompts are overridden by an agent's own `read * -> allow`:** last match wins, so the base `read *.env -> ask` and `read *.env.* -> ask` never fire. To restore the prompt in phase 3, add `read *.env -> ask` and `read *.env.* -> ask` after the agent's own `read * -> allow` in each of `mind`, `craft`, `vision`, `doubt`. The decision stays with the user; no agent file changes in phase 1.
- **A project agent merges with a same-named global one:** its permission rules are appended after the global agent's. A scratch check must compare only the appended block, or use an agent name that is not deployed globally.
- **Counts in SPEC D2/D3 match this machine:** live `/api/model` has 46 models over 3 enabled providers with 15 distinct variant-id sets and nine models without variants; the cached catalog has 9,139 models over 236 providers; the old script's hand-filtered list had 114 entries.
- **The live list is the enabled providers:** it also includes the enabled public `opencode` provider (no credentials).
- **No JSON/refresh on `opencode models`:** the tool must use `opencode api GET /api/model` (variants, capabilities); it can read image capability live from `capabilities.input` (36/46 models) without the cache; cache fields are `modalities.input` and `attachment`.
- **`question` still exists in V2** (tool listed by a live agent, plus permission action `question`), so SPEC section 3 keeps `question: deny` for all agents.
- **Reload is required for the background service:** new `opencode run` sessions do not see edited/new agent files until `opencode reload`; `--standalone` reads fresh. Deploy output/README must tell the user to run `opencode reload` (not `service restart`, and not that a long-running server picks changes up automatically). This replaces the old "restart opencode after any change" claim with a reload step.
- **Default subagent depth is 1** and the key is `experimental.subagent_depth` (unset here). A spawned subagent cannot spawn another (error says `Subagent depth limit reached (1)`). SPEC D5 treats this as a role decision, not a recursion fix.
- **Per-repo disable confirmed:** `agents.hands.disabled: true` in project config removes globally deployed `hands`; a project `agents.mind.permissions` rule denying `subagent` on `hands` works (last match wins; agent rules append after global/agent defaults).
- **Default-deny is safe but affects Code Mode:** `* * deny` first with allows for `read`, `glob`, `grep`, `skill` works; it also denies `execute`, removing Code Mode and exposing allowed tools directly. Add `execute` allow if Code Mode is desired.
- **`docs/*` matches nested paths** (`docs/tasks/x.md`), so `docs/**` is redundant; either form works.
- **`model: provider/model#variant` is accepted and resolved** in `opencode debug agents` (`{providerID, id, variant}`) and runs.
- **On v2.4.6 a `mode: subagent` agent can be run as the main agent:** `opencode run --agent` accepted `primary`, `subagent` and `all`; only spawning a `primary` agent as a subagent failed (`Error: Agent <name> cannot run as a subagent`). The Design was corrected (`docs/tasks/phase-05.md:64-65`): the tool prints `Warning: <agent> is main-agent only: other agents can no longer spawn it.` for any agent set to `primary`, and the softer `Warning: mind is subagent only. /start and /update switch the session to mind; check that this still works in your opencode.` for `mind` set to `subagent`. The TUI agent picker was not checked.
- **`.opencode-agents.manifest` in `.opencode/` is ignored with no warning.**
- **Tooling notes:** `opencode run --help` does not list `--archived` (not used); `opencode reload` exists and was the working reload command. Experiments are isolated with the scratch project's `.opencode/` directory plus `--standalone`. (`--config-dir` is a flag of the new tool, `agents.py`, not of opencode.)
