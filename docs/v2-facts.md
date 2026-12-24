# V2 facts — opencode v2.2.0

Verified on this machine on 2026-12-24. OpenCode `v2.2.0`. Scratch project: `.tmp/spike/` (plus isolated `.tmp/spike-h7/` and `.tmp/spike-h8/`). No command wrote to `~/.config/opencode/`.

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
{"location":{"directory":"/home/olenevoid"},"data":[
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

## Consequences for the plan

- **Counts in SPEC D2/D3 are stale for this machine.** Live `/api/model` has 46 models over 3 enabled providers with 15 distinct variant-id sets (SPEC says 27 models / 13 sets); the cached catalog has 9139 models over 236 providers (SPEC says 114 entries). Update those numbers.
- **D3 wording "only providers with credentials" is not exact:** the live list also includes the enabled public `opencode` provider (no credentials); it is the enabled providers, not strictly credentialed ones.
- **No JSON/refresh on `opencode models`:** the tool must use `opencode api GET /api/model` (variants, capabilities); it can read image capability live from `capabilities.input` (36/46 models) without the cache; cache fields are `modalities.input` and `attachment`.
- **`question` still exists in V2** (tool listed by a live agent, plus permission action `question`). Task 1.2's condition for dropping `question: deny` is not met — keep it.
- **Reload is required for the background service:** new `opencode run` sessions do not see edited/new agent files until `opencode reload`; `--standalone` reads fresh. Deploy output/README must tell the user to run `opencode reload` (not `service restart`, and not that a long-running server picks changes up automatically). This replaces the old "restart opencode after any change" claim with a reload step.
- **Default subagent depth is 1** and the key is `experimental.subagent_depth` (unset here). A spawned subagent cannot spawn another (error says `Subagent depth limit reached (1)`). This contradicts SPEC D5's premise that "on V2 defaults a spawned `mind` could spawn `hands`"; a spawned `mind` cannot spawn anything by default. The SPEC note calling "`subagent_depth` default of 1" a false claim is misleading: the default limit 1 is real, but the key is `experimental.subagent_depth`.
- **Per-repo disable confirmed:** `agents.hands.disabled: true` in project config removes globally deployed `hands`; a project `agents.mind.permissions` rule denying `subagent` on `hands` works (last match wins; agent rules append after global/agent defaults).
- **Default-deny is safe but affects Code Mode:** `* * deny` first with allows for `read`, `glob`, `grep`, `skill` works; it also denies `execute`, removing Code Mode and exposing allowed tools directly. Add `execute` allow if Code Mode is desired.
- **`docs/*` matches nested paths** (`docs/tasks/x.md`), so `docs/**` is redundant; either form works.
- **`model: provider/model#variant` is accepted and resolved** in `opencode debug agents` (`{providerID, id, variant}`) and runs.
- **`.opencode-agents.manifest` in `.opencode/` is ignored with no warning.**
- **Tooling notes:** `opencode run --help` does not list `--archived` (not used); `opencode reload` exists and was the working reload command. Experiments are isolated with the scratch project's `.opencode/` directory plus `--standalone`. (`--config-dir` is a flag of the new tool, `agents.py`, not of opencode.)
