import os
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGENTS_DIR = os.path.join(REPO_ROOT, "agents")
COMMANDS_DIR = os.path.join(REPO_ROOT, "commands")
SPEC_PATH = os.path.join(REPO_ROOT, "docs", "SPEC.md")


def _unquote(value):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def parse_prompt(path):
    """Parse the small YAML subset the prompt files use: scalars and a list of maps."""
    with open(path, "r", encoding="utf-8") as handle:
        text = handle.read()
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise AssertionError("missing opening frontmatter fence: " + path)
    end = None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            end = index
            break
    if end is None:
        raise AssertionError("missing closing frontmatter fence: " + path)

    frontmatter = {}
    current_list = None
    current_item = None
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line.startswith((" ", "\t")):
            key, _, value = line.partition(":")
            key = key.strip()
            value = value.strip()
            if value:
                frontmatter[key] = _unquote(value)
                current_list = None
            else:
                frontmatter[key] = []
                current_list = frontmatter[key]
            current_item = None
        else:
            stripped = line.strip()
            if current_list is None:
                raise AssertionError("unexpected indented line in " + path)
            if stripped.startswith("- "):
                current_item = {}
                key, _, value = stripped[2:].partition(":")
                current_item[key.strip()] = _unquote(value)
                current_list.append(current_item)
            else:
                if current_item is None:
                    raise AssertionError("list item continuation before item in " + path)
                key, _, value = stripped.partition(":")
                current_item[key.strip()] = _unquote(value)

    body = "\n".join(lines[end + 1 :])
    return frontmatter, body


def prompt_path(directory, name):
    return os.path.join(directory, name + ".md")


WORKFLOW_START = "<!-- opencode-agents:workflow:start -->"
WORKFLOW_END = "<!-- opencode-agents:workflow:end -->"


def workflow_block(text):
    start = text.index(WORKFLOW_START) + len(WORKFLOW_START)
    end = text.index(WORKFLOW_END, start)
    return text[start:end]


def spec_gate_bullets():
    with open(SPEC_PATH, "r", encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    start = None
    for index, line in enumerate(lines):
        if line.strip() == "### The gate":
            start = index + 1
            break
    if start is None:
        raise AssertionError("SPEC has no '### The gate' section")

    quote = []
    in_quote = False
    for line in lines[start:]:
        stripped = line.strip()
        if not in_quote:
            if stripped.startswith(">"):
                in_quote = True
            else:
                continue
        elif not stripped.startswith(">"):
            break
        quote.append(stripped[1:].lstrip())
    bullets = [line for line in quote if line.startswith("- ")]
    if not bullets:
        raise AssertionError("SPEC gate quote has no bullets")
    return bullets


class PromptFileContractTests(unittest.TestCase):
    def test_modes(self):
        expected = {
            "mind": "primary",
            "craft": "subagent",
            "vision": "all",
            "insight": "all",
        }
        for name, mode in expected.items():
            frontmatter, _ = parse_prompt(prompt_path(AGENTS_DIR, name))
            self.assertEqual(frontmatter.get("mode"), mode, name)

    def test_default_deny_permissions(self):
        frontmatter, _ = parse_prompt(prompt_path(AGENTS_DIR, "insight"))
        permissions = frontmatter["permissions"]
        self.assertTrue(permissions)
        self.assertEqual(
            permissions[0],
            {"action": "*", "resource": "*", "effect": "deny"},
        )
        for name in ("mind", "craft", "vision"):
            frontmatter, _ = parse_prompt(prompt_path(AGENTS_DIR, name))
            wildcard_denies = [
                permission
                for permission in frontmatter["permissions"]
                if permission.get("action") == "*"
                and permission.get("resource") == "*"
                and permission.get("effect") == "deny"
            ]
            self.assertEqual(wildcard_denies, [], name)

    def test_vision_permissions_equal_craft(self):
        craft_frontmatter, _ = parse_prompt(prompt_path(AGENTS_DIR, "craft"))
        vision_frontmatter, _ = parse_prompt(prompt_path(AGENTS_DIR, "vision"))
        self.assertEqual(
            vision_frontmatter["permissions"], craft_frontmatter["permissions"]
        )

    def test_language_rule_in_every_agent(self):
        sentence = (
            "Write in the language the project's `AGENTS.md` names under "
            "`# Language`; English when it names none. If the user asks for "
            "another language, use it and never switch mid-job."
        )
        for name in ("mind", "craft", "vision", "insight"):
            _, body = parse_prompt(prompt_path(AGENTS_DIR, name))
            self.assertIn(sentence, body, name)

    def _assert_env_rules(self, action):
        for name in ("mind", "craft", "vision", "insight"):
            frontmatter, _ = parse_prompt(prompt_path(AGENTS_DIR, name))
            permissions = frontmatter["permissions"]

            def index_of(action_name, resource, effect):
                matches = [
                    index
                    for index, permission in enumerate(permissions)
                    if permission.get("action") == action_name
                    and permission.get("resource") == resource
                    and permission.get("effect") == effect
                ]
                self.assertEqual(
                    len(matches), 1, (name, action_name, resource, effect)
                )
                return matches[0]

            read_allow = index_of("read", "*", "allow")
            grep_allow = index_of("grep", "*", "allow")
            env_deny = index_of(action, "*.env", "deny")
            env_any_deny = index_of(action, "*.env.*", "deny")
            example_allow = index_of(action, "*.env.example", "allow")
            for index in (env_deny, env_any_deny):
                self.assertGreater(index, read_allow, (name, action))
                self.assertGreater(index, grep_allow, (name, action))
            self.assertGreater(example_allow, env_any_deny, (name, action))

    def test_env_read_rules(self):
        self._assert_env_rules("read")

    def test_env_grep_rules(self):
        self._assert_env_rules("grep")

    def test_subagent_allowlist(self):
        expected = {"craft", "insight", "vision", "explore", "general"}
        frontmatter, _ = parse_prompt(prompt_path(AGENTS_DIR, "mind"))
        allows = [
            permission["resource"]
            for permission in frontmatter["permissions"]
            if permission.get("action") == "subagent"
            and permission.get("effect") == "allow"
        ]
        self.assertEqual(len(allows), len(expected), allows)
        self.assertEqual(set(allows), expected)

        for name in ("craft", "vision", "insight"):
            frontmatter, _ = parse_prompt(prompt_path(AGENTS_DIR, name))
            allows = [
                permission["resource"]
                for permission in frontmatter["permissions"]
                if permission.get("action") == "subagent"
                and permission.get("effect") == "allow"
            ]
            self.assertEqual(allows, [], name)

    def test_craft_does_not_mention_vision(self):
        with open(prompt_path(AGENTS_DIR, "craft"), "r", encoding="utf-8") as handle:
            self.assertNotIn("vision", handle.read().lower())

    def test_no_file_mentions_hands(self):
        for directory in (AGENTS_DIR, COMMANDS_DIR):
            for root, _, files in os.walk(directory):
                for name in sorted(files):
                    path = os.path.join(root, name)
                    with open(path, "r", encoding="utf-8") as handle:
                        text = handle.read()
                    self.assertNotIn("hands", text.lower(), path)

    def test_no_file_mentions_retired_reviewer_name(self):
        # Built at runtime so the old name appears in no source file and does
        # not fold into a string constant in a bytecode cache.
        old_name = "".join(("dou", "bt"))
        for directory in (AGENTS_DIR, COMMANDS_DIR):
            for root, _, files in os.walk(directory):
                for name in sorted(files):
                    path = os.path.join(root, name)
                    with open(path, "r", encoding="utf-8") as handle:
                        text = handle.read()
                    self.assertNotIn(old_name, text.lower(), path)

    def test_mind_edit_allows_are_the_three_in_order(self):
        frontmatter, _ = parse_prompt(prompt_path(AGENTS_DIR, "mind"))
        edits = [
            permission
            for permission in frontmatter["permissions"]
            if permission.get("action") == "edit"
        ]
        self.assertEqual(
            edits,
            [
                {"action": "edit", "resource": "*", "effect": "deny"},
                {"action": "edit", "resource": "docs/**", "effect": "allow"},
                {"action": "edit", "resource": "AGENTS.md", "effect": "allow"},
                {"action": "edit", "resource": ".gitignore", "effect": "allow"},
            ],
        )

    def test_start_command(self):
        frontmatter, body = parse_prompt(prompt_path(COMMANDS_DIR, "start"))
        self.assertEqual(frontmatter.get("agent"), "mind")
        gate_sentence = (
            "Discuss first. No code changes until I explicitly say to implement. "
            "A question, an idea or a bug report gets an answer and a plan, never a patch."
        )
        self.assertIn(gate_sentence, body)
        self.assertIn(
            "Visual generation (images, renders, ComfyUI, Blender) "
            "goes to `vision` as a single job, under the same gate.",
            body,
        )
        self.assertIn("which language agents should reply in", body)
        self.assertIn("English is the default", body)
        self.assertIn("# Language", body)
        self.assertIn(
            "Reply in <Language>. Code, code comments and commit messages stay in English.",
            body,
        )
        self.assertIn("23:00-02:00", body)
        self.assertIn(
            "with the user's window in place of `18:00-22:00`, "
            "the window's end in place of `HH:MM`, "
            "and the `23:00-02:00` example kept as written",
            body,
        )
        self.assertNotIn("adjusting the times", body)
        self.assertIn(
            "from its start to midnight, and from midnight to its end", body
        )
        self.assertIn("Why: the LLM provider charges more inside this window.", body)
        self.assertIn(
            "Paused for peak hours: X done, Y to go, resuming after HH:MM", body
        )
        self.assertIn("/update", body)
        self.assertIn("Create `docs/` with `phases/` as its only subdirectory", body)
        self.assertIn("If `docs/tasks/` exists and `docs/phases/` does not", body)
        self.assertIn("`/update` can move the files when asked", body)
        self.assertIn("Write `AGENTS.md` and `.gitignore` yourself", body)
        self.assertIn("state that workers create it when they work", body)
        self.assertNotIn("craft", body.lower())
        with open(prompt_path(COMMANDS_DIR, "start"), "r", encoding="utf-8") as handle:
            self.assertNotIn("docs/reviews", handle.read())

    def test_workflow_block_identical_in_start_and_update(self):
        with open(prompt_path(COMMANDS_DIR, "start"), "r", encoding="utf-8") as handle:
            start_text = handle.read()
        with open(prompt_path(COMMANDS_DIR, "update"), "r", encoding="utf-8") as handle:
            update_text = handle.read()
        for text in (start_text, update_text):
            lines = [line.strip() for line in text.splitlines()]
            self.assertEqual(lines.count(WORKFLOW_START), 1)
            self.assertEqual(lines.count(WORKFLOW_END), 1)
        self.assertEqual(workflow_block(start_text), workflow_block(update_text))
        block = workflow_block(start_text)
        self.assertIn("Discuss first.", block)
        self.assertIn(
            "Visual generation (images, renders, ComfyUI, Blender) "
            "goes to `vision` as a single job, under the same gate.",
            block,
        )
        self.assertIn("Docs: `docs/SPEC.md`", block)
        self.assertIn("the phase file in `docs/phases/`", block)
        self.assertIn("reviewed by `insight`", block)
        self.assertIn(
            "`docs/phases/` (phase files; `docs/tasks/` in projects that have not migrated; `phase-NN-fixes.md` holds fix tasks)",
            block,
        )

    def test_update_command(self):
        frontmatter, body = parse_prompt(prompt_path(COMMANDS_DIR, "update"))
        self.assertEqual(frontmatter.get("agent"), "mind")
        self.assertEqual(
            frontmatter.get("description"),
            "Update an existing AGENTS.md to the current template",
        )
        self.assertIn("not scaffolding", body)
        self.assertIn("No `AGENTS.md` in the project root", body)
        self.assertIn("name `/start`", body)
        self.assertIn("Create nothing", body)
        self.assertIn('Replace it? [y/N]', body)
        self.assertIn("byte for byte", body)
        self.assertIn("each marker must appear exactly once", body)
        self.assertIn(
            "only one of the two is present, or either appears more than once", body
        )
        self.assertIn("change nothing", body)
        self.assertIn("show the marker lines you found with their line numbers", body)
        self.assertIn("ask the user how to continue", body)
        self.assertIn("fix the markers by hand", body)
        self.assertIn(
            "replace the whole `# Workflow` section with the marked block after a yes",
            body,
        )
        for section in ("Project Info", "Standards", "Peak Hours", "Subagents", "Language"):
            self.assertIn("# " + section, body)
        block = workflow_block(body)
        self.assertIn("the phase file in `docs/phases/`", block)
        self.assertIn("reviewed by `insight`", block)
        self.assertIn(
            "`docs/phases/` (phase files; `docs/tasks/` in projects that have not migrated; `phase-NN-fixes.md` holds fix tasks)",
            block,
        )
        self.assertIn("Write `AGENTS.md` yourself", body)
        self.assertIn("run `git diff` and show its output", body)
        self.assertIn("never describe a diff you did not run", body)
        self.assertIn("not project code", body)
        self.assertIn("nothing is committed", body)
        for phrase in (
            "offered, not forced",
            "default no",
            "On an explicit yes",
            "byte for byte when missing",
            "including a missing trailing newline",
            "check each copied file against its source with `git diff --no-index` yourself and show the output",
            "Never hand the diff to another agent",
            "never describe a diff you did not run",
            "never overwrite a file already in `docs/phases/`",
            "name those skipped files in the report",
            "never delete `docs/tasks/`",
            "cannot be copied as bytes (binary, unreadable, CRLF on a Windows checkout)",
            "still differs after one rewrite",
            "left in place and named",
            "the migration is not complete",
            "must not run until those files are copied by hand",
            'git rm -r -q docs/tasks && git commit -m "chore: move task files to docs/phases"',
            "On no or on Enter: change nothing",
            "under `docs/tasks/` in projects that have not migrated",
            "already on `docs/phases/`",
            "`/start` creates one",
        ):
            self.assertIn(phrase, body)
        names = (
            "markers replaced",
            "old section replaced",
            "section appended",
            "damaged markers, nothing changed",
            "no AGENTS.md, nothing changed",
        )
        report_lines = [
            line for line in body.splitlines() if line.startswith("7. ")
        ]
        self.assertEqual(len(report_lines), 1)
        report = report_lines[0]
        for name in names:
            self.assertIn(name, report)
        self.assertNotIn("three cases", report)
        for digit in "0123456789":
            self.assertNotIn("case " + digit, report)
        self.assertNotIn("which of the three", report)

    def test_marker_count_rule_in_spec_and_readmes(self):
        expected = {
            SPEC_PATH: (
                "each marker must appear exactly once",
                "only one of the two is present, or either appears more than once",
                "line numbers",
            ),
            os.path.join(REPO_ROOT, "README.md"): (
                "Each marker must appear exactly once.",
                "only one of the two is present, or either appears more than once",
                "line numbers",
            ),
            os.path.join(REPO_ROOT, "README.ru.md"): (
                "Каждый маркер должен встречаться ровно один раз.",
                "только один из двух или любой из них встречается больше одного раза",
                "номера строк",
            ),
        }
        for path, phrases in expected.items():
            with open(path, "r", encoding="utf-8") as handle:
                text = handle.read()
            for phrase in phrases:
                self.assertIn(phrase, text, (path, phrase))

    def test_update_case_names_in_spec_and_readmes(self):
        english = [
            "markers replaced",
            "old section replaced",
            "section appended",
            "damaged markers, nothing changed",
            "no AGENTS.md, nothing changed",
        ]
        expected = {
            SPEC_PATH: english,
            os.path.join(REPO_ROOT, "README.md"): english,
            os.path.join(REPO_ROOT, "README.ru.md"): [
                "маркеры заменены",
                "старый раздел заменён",
                "раздел добавлен",
                "маркеры повреждены, ничего не изменено",
                "нет AGENTS.md, ничего не изменено",
            ],
        }
        for path, names in expected.items():
            with open(path, "r", encoding="utf-8") as handle:
                text = handle.read().lower()
            positions = []
            for name in names:
                needle = name.lower()
                self.assertIn(needle, text, (path, name))
                positions.append(text.index(needle))
            self.assertEqual(positions, sorted(positions), path)

    def test_update_d25_writing_in_spec_and_readmes(self):
        expected = {
            SPEC_PATH: (
                "Writing follows D25: `mind` writes `AGENTS.md` itself and shows the `git diff` afterwards.",
                "only the block (the text between the markers) is rewritten",
                "the whole file is not sent",
            ),
            os.path.join(REPO_ROOT, "README.md"): (
                "writes `AGENTS.md` itself",
                "shows its `git diff`",
                "Comment markers in `AGENTS.md` give no warning",
            ),
            os.path.join(REPO_ROOT, "README.ru.md"): (
                "сам пишет `AGENTS.md`",
                "показывает его `git diff`",
                "Маркеры-комментарии в `AGENTS.md` не дают предупреждений",
            ),
        }
        for path, phrases in expected.items():
            with open(path, "r", encoding="utf-8") as handle:
                text = handle.read()
            for phrase in phrases:
                self.assertIn(phrase, text, (path, phrase))

    def test_prompt_body_line_targets(self):
        # Body lines are the lines after the closing fence, with leading and
        # trailing blank lines trimmed; blank lines between sections count.
        targets = {"mind": 65, "craft": 25, "vision": 40, "insight": 45}
        for name, target in targets.items():
            _, body = parse_prompt(prompt_path(AGENTS_DIR, name))
            lines = body.strip("\n").splitlines()
            self.assertTrue(lines, name)
            self.assertLessEqual(len(lines), target, name)

    def test_frontmatter_has_no_v1_or_temperature_keys(self):
        allowed = {
            AGENTS_DIR: {"description", "mode", "model", "permissions"},
            COMMANDS_DIR: {"description", "agent"},
        }
        for directory, keys in allowed.items():
            for name in sorted(os.listdir(directory)):
                if not name.endswith(".md"):
                    continue
                path = os.path.join(directory, name)
                frontmatter, _ = parse_prompt(path)
                self.assertNotIn("temperature", frontmatter, path)
                self.assertNotIn("permission", frontmatter, path)
                self.assertLessEqual(set(frontmatter), keys, path)

    def test_mind_consults_says_relative_paths(self):
        _, mind_body = parse_prompt(prompt_path(AGENTS_DIR, "mind"))
        consults = mind_body.split("## Consults", 1)[1].split("## Vision", 1)[0]
        self.assertIn("Use paths relative to the project root.", consults)

    def test_insight_handoff_line(self):
        _, body = parse_prompt(prompt_path(AGENTS_DIR, "insight"))
        self.assertIn(
            "Phase file: `docs/phases/<name>.md`. Next: `/new`, switch to "
            "`mind`, say go and name the file.",
            body,
        )

    def test_insight_review_writes_only_the_fixes_file(self):
        _, body = parse_prompt(prompt_path(AGENTS_DIR, "insight"))
        self.assertIn("the fixes file is the only file you write", body)

    def test_insight_direct_question_answers_as_a_consult_and_writes_nothing(self):
        _, body = parse_prompt(prompt_path(AGENTS_DIR, "insight"))
        self.assertIn("Direct question", body)
        self.assertIn("answer as a consult and write nothing", body)

    def test_mind_consults_insight_only_on_direct_ask_and_applies_same_turn(self):
        _, body = parse_prompt(prompt_path(AGENTS_DIR, "mind"))
        self.assertIn("Consult `insight` only when the user directly asks", body)
        self.assertIn("in the same turn", body)

    def test_mind_falls_back_to_docs_tasks(self):
        _, body = parse_prompt(prompt_path(AGENTS_DIR, "mind"))
        self.assertIn(
            "`docs/phases/`, or under `docs/tasks/` in projects that have "
            "not migrated",
            body,
        )

    def test_mind_gate_has_every_spec_bullet(self):
        _, mind_body = parse_prompt(prompt_path(AGENTS_DIR, "mind"))
        bullets = spec_gate_bullets()

        # Short phrases, one per SPEC gate bullet, matched against
        # mind.md rather than the SPEC so wording edits to the SPEC alone do
        # not break this test.
        phrases = [
            "is not a go",
            "Normal flow: discuss, write phase files, wait, explicit go, run the loop.",
            "may skip the phase file, never the go",
            "Not sure it was a go? It wasn't",
            "for that change only",
            "binds every subagent that can change files",
        ]
        self.assertEqual(len(bullets), len(phrases))
        for phrase in phrases:
            self.assertIn(phrase, mind_body)


if __name__ == "__main__":
    unittest.main()
