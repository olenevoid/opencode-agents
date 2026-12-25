# Phase 5 review: `vision` as a worker, mode and model settings, `/update`, language

Scope: tasks 5.1 to 5.5. Commits `7a21c82..c2f0fa8` (five commits; `c2f0fa8` is the docs commit). The working tree is clean at `c2f0fa8`.

## Verdict

Not clean: no critical finding, three warnings, eight suggestions. The tool matches its Design on every command, screen, warning and deploy rule I could check. The three points I was asked to probe (CRLF rendering, `set` and the switch, the agent screen after a deploy) are right by reading and by the tests. The prompts and both READMEs agree with the code. The warnings are one hole in `/update`'s instructions for a damaged file, one path of `/update` that no run has exercised, and one silent result on an agent file the tool cannot parse.

Fixes: `docs/tasks/phase-05-fixes.md`.

## How this was reviewed

- Ran: `python3 -m unittest discover -s tests -t .` (146 tests, all pass), `git log`, `git diff 7a21c82..c2f0fa8 -- agents.py`, `git status --short`.
- My shell was limited to that. Writing a scratch script under `/tmp/opencode` and under `.tmp/` was denied, running it was denied, and reading `~/.config/opencode` was denied as an external directory. I stopped there and did not look for another way to run my own scenarios. Whatever the tests do not cover was judged by reading the code and by the worker's saved output under `.tmp/` (`.tmp/docs55/capture.out`, `.tmp/facts51/`, `.tmp/task54/`). Findings that rest on a trace and not on a run say so.
- Read: the diff of `agents.py` and the whole file; both test files; the four `agents/*.md` and both `commands/*.md`; `agents.example`, `agents.conf`, `.gitattributes`, `.gitignore`, `install.sh`; `docs/SPEC.md`, `docs/PLAN.md`, `docs/v2-facts.md`, `docs/tasks/phase-05.md`; both READMEs; `docs/reviews/phase-04.md` for format and severity.

## Critical

None.

## Warning

1. **`/update` has no rule for a damaged or duplicated marker pair.** `commands/update.md:21-22`. Step 3 ("Markers present") and step 4 ("No markers, but a `# Workflow` section") each assume one start marker and one end marker. A file with only one of them, or two of one (a truncated edit, a merge, a block pasted twice) is neither, and step 2 then pulls against step 3: "the text between them" can be read as "to the end of the file", while `# Standards`, `# Peak Hours`, `# Subagents` and `# Language` "stay exactly as they are". The agent that runs `/update` is `mind`, which cannot edit this file (`agents/mind.md:38-43`) and has to compose the whole new content for a worker, so a wrong reading would be written out in full. D20 promises that `/update` touches nothing else. The dry runs under `.tmp/task54/` had no such file.

2. **The write path `/update` takes under `mind` has never been run.** `commands/update.md:24`, `docs/tasks/phase-05.md:267`. Every dry run was `opencode --standalone run --agent build` with the body as the prompt (`.tmp/task54/transcripts/update-a.err:2` shows `> build`), so only the "write it yourself" branch of step 6 ran. With this repo's `mind` that branch never applies: `edit` is denied outside `docs/**`, so `/start` and `/update` always hand the write to one `craft` worker. `/start` says what to tell that worker (`commands/start.md:50`: "tell it this is scaffolding only, no project code"). `/update` says nothing, and the worker reads the project's gate ("No code changes until I explicitly say to implement") in the very file it is asked to rewrite. Nothing here is known to fail. It is unverified.

3. **An agent file whose frontmatter the tool cannot read is deployed with `{{MODEL}}` in it, and the summary says the model was written.** `agents.py:107-117` finds no frontmatter unless the first line is exactly `---`, and `agents.py:146-147` opens with `utf-8`. A UTF-8 BOM before the fence, a blank line above it or a missing closing fence all get there. The agent is then of shape `none`: `list` shows "uses the model picked in opencode", and `render_agent_text` returns the text unchanged (`agents.py:792-793`, `:799-800`). After `set`, the deploy writes the file as it was and prints `-> <model>` (`agents.py:905-909`). No warning. Before this phase `{{MODEL}}` was replaced wherever it stood, so on that input the tool got worse. This is traced from the code, not run. The four files of this repo have no BOM and are not affected.

## Suggestion

1. `agents.py:1560-1561`, `:1657-1658`, `:1727-1728`, `:1739-1740`: all five UI flows print `Applied.` and then call `cmd_deploy` without looking at its result. On its one failure path (`agents.py:997-1001`, an unreadable or malformed manifest) the user reads "Applied." and an error, and gets no summary. The setting was saved; the deploy was not.
2. `agents.py:1611-1616`: `3) change effort` says `Turn off "use the model picked in opencode" and assign a model first.` also when the switch is already off and only a model is missing (`vision` and `doubt` right after a clone). The text is the Design's (`docs/tasks/phase-05.md:141`, `docs/SPEC.md:239`); it misleads in that one case.
3. `commands/start.md:26`: "add this section to `AGENTS.md`, adjusting the times". The section holds the user's window (`18:00-22:00`), the placeholder `HH:MM`, and the midnight example `23:00-02:00` (`:33`). "The times" can be read as all of them. The "yes" answer was never produced by a model run.
4. `agents/mind.md:2`: the description ends "and uses the model selected in opencode". With a model assigned and the switch off (D18) that is false, and the description is what the model choosing an agent reads.
5. `docs/v2-facts.md:520`: the last consequence bullet still says the Design's warning for `mind` as subagent "assumes the opposite and needs checking against v2.4.6", and quotes a sentence from "task 5.2" that is no longer there. The Design was corrected (`docs/tasks/phase-05.md:65`); the bullet was not.
6. The three cases of `/update` are numbered three ways. `commands/update.md:19-25` has seven steps, and the dry runs reported "case 3", "Case 4" and "случай 5" (`.tmp/task54/transcripts/update-a.out:1`, `update-b-turn2.out:1`, `update-c.out:1`); `docs/SPEC.md:336-341` has six steps; `README.md:73-77` says "three cases". Cosmetic, but the report a user reads does not match the README.
7. Tests missing for behavior that exists (`tests/test_agents.py`):
   - A scripted session where the deploy removes the agent on screen. `mind` with no assignment, `4)` to switch off, gives `mind -> (no model)`, `start -> off`, `update -> off` and a screen with `model    (no model)`; `4)` again brings them back. The present switch test (`:3097`) uses `vision`, which stays deployed.
   - A CRLF file with both `mode:` and `model:` missing. `:965` covers CRLF with one insert each; `:855` covers both inserts on LF only.
   - The switch-on removal of a `model:` line in a CRLF file.
   - A general assertion that a rendered file never contains `{{MODEL}}` or `# needs:` once a model is in use. It would pin the fix for Warning 3.
8. `commands/update.md:24`: step 6 sends the whole file through `mind` into a worker prompt, and "byte for byte" then rests on `mind` copying the user's text without error. Letting the worker make the edit between the markers itself keeps everything outside them by construction. This is a design change, so it is the user's call.

## The points I was asked about

- **Deploy rendering with CRLF files and missing `mode:` and `model:` lines.** `agents.py:766-832` splits each frontmatter line from its own ending and takes the newline of the frontmatter for the lines it inserts, so a CRLF file stays CRLF and a mixed file changes only where it must. With both lines missing, `mode:` goes first and `model:` after it (`:827-831`), as the Design says. By reading; the tests cover CRLF replace and each single insert, and both inserts on LF.
- **`set` turning the switch off.** `agents.py:1144-1146` writes `use_selected_model=false` exactly when the switch is on, by a setting or by default (`mind`), and writes nothing when it is off. The model picker goes through the same function (`:1550`). Tested at `tests/test_agents.py:1511`, `:1530`, `:1551`, `:3137`.
- **The agent screen after a deploy.** `_agent_menu` reloads `agents.conf` at the top of every turn (`agents.py:1745`), so the screen shows what was saved, and the scripted tests assert it (`tests/test_agents.py:3133-3135`, `:3167`). The case no test reaches is the one where the deploy removes the agent (Suggestion 7).
- **`/update` for an agent that has only the prompt.** The three cases are clear, and the dry runs show a model getting them right, with the block written without the indentation of the command file. What is not covered is Warning 1 and Warning 2.
- **SPEC, READMEs and code.** No disagreement in the commands, the `list` and screen rows, the warnings, the deploy rules or the prompts. The screens in `docs/SPEC.md` and both READMEs match the captured real output in `.tmp/docs55/capture.out` line for line. The differences are Suggestion 6 and two cosmetic ones: the samples say `fetched just now` where the capture says `fetched never`, and `docs/SPEC.md` folds `/update`'s "owns only the text between the markers" into its lead-in instead of a numbered step.

## Checked and correct

- Config: `<agent>.mode` and `<agent>.use_selected_model` load for known agents only, an unknown name is an unknown key, CRLF and comments survive a save, and the keys are written only when set (`agents.py:221-336`; `tests/test_agents.py:195-459`).
- Effective mode and switch, the three warning texts, and the rule that an unused assignment is not checked (`agents.py:380-505`).
- The deploy table and the four summary values; the body of a prompt is never touched; a fixed-model file is left as written (`agents.py:875-928`; `tests/test_agents.py:719-1018`). With this repo's `agents/` and no new settings, `craft`, `doubt`, `mind` and `start` render as before: traced, and the saved files in `.tmp/deploy-before/` and `.tmp/deploy-after/` agree where I compared them (the frontmatter heads).
- `vision`: `mode: all`, `model: {{MODEL}}  # needs: image`, permissions equal to `craft`'s (`tests/test_prompt_files.py:142`). opencode resolved the scratch copy to mode `all`, with `edit`, `shell`, `webfetch` and `websearch` allowed and `subagent`, `question`, `external_directory` and `shell git push*` denied (`.tmp/facts51/vision-debug-agents.json:1476-1607`).
- The language sentence in all four prompts, the line targets, the gate bullet naming `vision`, and `mind`'s make job (`tests/test_prompt_files.py`).
- `# Workflow` is identical in `/start` and `/update`; the peak-hours and language steps read as D19 and D21 ask.
- `docs/v2-facts.md` items 13 to 15 match the raw outputs in `.tmp/facts51/`.
- Both READMEs: the same headings in the same order, and no provider or model name in them, in `docs/SPEC.md` or in `agents.example`.

## Safety

- `agents/vision.md` denies `subagent`, `question` and `external_directory`, denies `read` and `grep` on `*.env` and `*.env.*`, and denies `shell git push*`. It allows `edit *` and `shell *`, as `craft` does (D16), and both READMEs say so.
- No test deploys to the live config dir: each one passes a config dir under a temporary directory or a temporary `HOME`. I found no trace of a deploy there by the work of this phase.
- One scratch script of task 5.5, `.tmp/docs55/capture.py:31`, ran three UI sessions with the default config dir, which is the live one. The scripted inputs only opened screens, so nothing was deployed (no `Applied.` in `capture.out`), but one other input would have. It is not in the commit range.
- `.tmp/deploy-backup-20261225-083338/` holds the old V1 `mind.md` and the old `start.md`. The tool writes such a backup only before overwriting same-named files, so a deploy at 08:33:38 targeted a config dir that still had the files of the old tool. That was fourteen minutes before `7a21c82` and three hours before the first commit of this phase. It fits the user's own first deploy after phase 4 (`.tmp/task54/debug-agents.json` shows `craft` and `doubt` deployed globally by 11:52), but I could not check the target.

## Not verified

- Anything that needs a scenario of my own: a fresh `./agents.py --help` (the README block adds `mode`, `use-selected` and the new description to a block the phase-4 review had checked; I did not compare its layout against a new run), extra UI transcripts, and the BOM case of Warning 3.
- The state of `~/.config/opencode/`. Reading it was denied.
- That `/update` and `/start` end with a correct file when `mind` hands the write to `craft` (Warning 2).
- The "yes" answer to peak hours and a non-English answer to the language question, as produced by a model. Their text was checked by reading only.
- That the committed lead-in of `/update` behaves like the one that was dry-run. The runs used "The current block:" (`.tmp/task54/transcripts/update-body.txt:3`); the review of task 5.4 then changed it.
- That a subagent with no `model:` line inherits its parent's model rather than the session default. `docs/v2-facts.md` item 14 says "consistent with", which is what the evidence supports; SPEC and the READMEs state it as fact, on opencode's documented behavior.
- Whether opencode accepts a BOM in agent frontmatter. If it does not, an agent file with one was already broken before this tool.
