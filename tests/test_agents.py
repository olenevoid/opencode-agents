import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from types import SimpleNamespace
from unittest import mock

import agents

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "catalog_sample.json")


def fixture_payload():
    with open(FIXTURE, "r", encoding="utf-8") as handle:
        return json.load(handle)


def fixture_text():
    with open(FIXTURE, "r", encoding="utf-8") as handle:
        return handle.read()


def write_file(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


class DiscoveryTests(unittest.TestCase):
    def test_discover_agents_fixture_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            agents_dir = os.path.join(tmp, "agents")
            write_file(
                os.path.join(agents_dir, "worker.md"),
                "---\nmodel: {{MODEL}}\n---\n# needs: image only in body\n",
            )
            write_file(
                os.path.join(agents_dir, "vision.md"),
                "---\nmodel: {{MODEL}} # needs: image\n---\nbody\n",
            )
            write_file(
                os.path.join(agents_dir, "mind.md"),
                "---\nmode: all\n---\nbody mentions {{MODEL}}\n",
            )
            write_file(os.path.join(agents_dir, "notes.txt"), "model: {{MODEL}}\n")

            found = agents.discover_agents(agents_dir)
            self.assertEqual([a.name for a in found], ["mind", "vision", "worker"])
            by_name = {a.name: a for a in found}
            self.assertEqual(by_name["worker"].model_shape, "placeholder")
            self.assertFalse(by_name["worker"].needs_image)
            self.assertEqual(by_name["vision"].model_shape, "placeholder")
            self.assertTrue(by_name["vision"].needs_image)
            self.assertEqual(by_name["mind"].model_shape, "none")
            self.assertFalse(by_name["mind"].needs_image)
            self.assertEqual(by_name["mind"].mode, "all")
            self.assertIsNone(by_name["worker"].mode)

    def test_discover_agents_accepts_utf8_bom(self):
        with tempfile.TemporaryDirectory() as tmp:
            agents_dir = os.path.join(tmp, "agents")
            write_file(
                os.path.join(agents_dir, "bom.md"),
                "\ufeff---\nmode: subagent\nmodel: {{MODEL}}  # needs: image\n"
                "---\nbody\n",
            )

            found = agents.discover_agents(agents_dir)
            self.assertEqual([a.name for a in found], ["bom"])
            self.assertEqual(found[0].mode, "subagent")
            self.assertEqual(found[0].model_shape, "placeholder")
            self.assertTrue(found[0].needs_image)


class ConfigTests(unittest.TestCase):
    def test_load_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "agents.conf")
            write_file(
                path,
                "# comment\n"
                "craft=opencode-go/deepseek-v4.1-flash#low\n"
                "vision=\n"
                "disabled=mind,insight\n"
                "ghost=provider/model\n",
            )
            names = ["craft", "vision", "insight", "mind"]
            config = agents.load_config(path, names)

            self.assertEqual(
                config.assignments,
                {
                    "craft": "opencode-go/deepseek-v4.1-flash#low",
                    "vision": "",
                    "insight": "",
                    "mind": "",
                },
            )
            self.assertEqual(config.disabled, ["mind", "insight"])
            self.assertEqual(config.unknown_keys, ["ghost"])

            with open(path, "r", encoding="utf-8", newline="") as handle:
                before = handle.read()
            agents.save_config(path, config, names)
            with open(path, "r", encoding="utf-8", newline="") as handle:
                after = handle.read()
            self.assertEqual(before, after)

    def test_missing_file_starts_from_template_and_is_not_created_by_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            template = os.path.join(tmp, "agents.example")
            path = os.path.join(tmp, "agents.conf")
            write_file(template, "# template line\n# managed by the tool\n")

            config = agents.load_config(path, ["craft", "mind"], template)
            self.assertFalse(os.path.exists(path))
            self.assertEqual(config.lines, ["# template line\n", "# managed by the tool\n"])
            self.assertEqual(config.assignments, {"craft": "", "mind": ""})

            config.assignments["craft"] = "provider/model#low"
            agents.save_config(path, config, ["craft", "mind"])
            with open(path, "r", encoding="utf-8", newline="") as handle:
                self.assertEqual(
                    handle.read(),
                    "# template line\n# managed by the tool\ncraft=provider/model#low\n",
                )

    def test_save_preserves_every_other_byte_and_crlf(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "agents.conf")
            original = (
                "# header stays\r\n"
                "craft=provider/old#low\r\n"
                "# a comment\r\n"
                "\r\n"
                "vision=provider/vis\r\n"
                "custom-key=anything\r\n"
                "user line with spaces\r\n"
                "disabled=mind\r\n"
            )
            write_file(path, original)
            names = ["craft", "vision", "mind", "insight"]
            config = agents.load_config(path, names)
            self.assertEqual(config.unknown_keys, ["custom-key"])

            config.assignments["craft"] = "provider/new#high"
            config.assignments["vision"] = ""
            config.assignments["insight"] = "provider/z"
            config.disabled = []
            agents.save_config(path, config, names)

            with open(path, "r", encoding="utf-8", newline="") as handle:
                saved = handle.read()
            expected = (
                "# header stays\r\n"
                "craft=provider/new#high\r\n"
                "# a comment\r\n"
                "\r\n"
                "vision=\r\n"
                "custom-key=anything\r\n"
                "user line with spaces\r\n"
                "disabled=\r\n"
                "insight=provider/z\r\n"
            )
            self.assertEqual(saved, expected)

            reloaded = agents.load_config(path, names)
            self.assertEqual(reloaded.assignments["craft"], "provider/new#high")
            self.assertEqual(reloaded.assignments["insight"], "provider/z")
            self.assertEqual(reloaded.disabled, [])
            self.assertEqual(reloaded.unknown_keys, ["custom-key"])

    def test_save_preserves_missing_disabled_and_no_trailing_newline(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "agents.conf")
            write_file(path, "# note\ncraft=provider/model#low\nvision=")
            names = ["craft", "vision", "insight"]
            config = agents.load_config(path, names)
            self.assertEqual(config.disabled, [])
            config.assignments["craft"] = "provider/other"
            agents.save_config(path, config, names)
            with open(path, "r", encoding="utf-8", newline="") as handle:
                self.assertEqual(
                    handle.read(), "# note\ncraft=provider/other\nvision="
                )

    def test_agents_example_is_comments_only(self):
        with open(os.path.join(REPO_ROOT, "agents.example"), "r", encoding="utf-8") as handle:
            for line in handle.read().splitlines():
                if line.strip():
                    self.assertTrue(line.lstrip().startswith("#"), line)

    def test_split_model_spec(self):
        self.assertEqual(
            agents.split_model_spec("opencode-go/deepseek-v4.1-flash#low"),
            ("opencode-go/deepseek-v4.1-flash", "low"),
        )
        self.assertEqual(
            agents.split_model_spec("provider/model"), ("provider/model", "")
        )
        self.assertEqual(agents.split_model_spec(""), ("", ""))


class SettingsConfigTests(unittest.TestCase):
    def test_discovery_reads_shapes_needs_image_and_mode_from_frontmatter_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            agents_dir = os.path.join(tmp, "agents")
            write_file(
                os.path.join(agents_dir, "placeholder.md"),
                "---\nmode: subagent\nmodel: {{MODEL}}\n---\n"
                "body model: {{MODEL}} # needs: image\n",
            )
            write_file(
                os.path.join(agents_dir, "image.md"),
                "---\nmode: all\nmodel: {{MODEL}}  # needs: image\n---\nbody\n",
            )
            write_file(
                os.path.join(agents_dir, "no_model.md"),
                "---\nmode: primary\ndescription: x\n---\n"
                "model: {{MODEL}}  # needs: image\n",
            )
            write_file(
                os.path.join(agents_dir, "fixed.md"),
                "---\nmode: subagent\nmodel: p/fixed#high  # needs: image\n---\nbody\n",
            )
            write_file(os.path.join(agents_dir, "plain.md"), "body\n")

            by_name = {
                agent.name: agent
                for agent in agents.discover_agents(agents_dir)
            }
            self.assertEqual(
                sorted(by_name),
                ["fixed", "image", "no_model", "placeholder", "plain"],
            )
            self.assertEqual(by_name["placeholder"].model_shape, "placeholder")
            self.assertFalse(by_name["placeholder"].needs_image)
            self.assertEqual(by_name["placeholder"].mode, "subagent")

            self.assertEqual(by_name["image"].model_shape, "placeholder")
            self.assertTrue(by_name["image"].needs_image)
            self.assertEqual(by_name["image"].mode, "all")

            self.assertEqual(by_name["no_model"].model_shape, "none")
            self.assertFalse(by_name["no_model"].needs_image)
            self.assertEqual(by_name["no_model"].mode, "primary")

            self.assertEqual(by_name["fixed"].model_shape, "fixed")
            self.assertEqual(by_name["fixed"].model_value, "p/fixed#high")
            self.assertTrue(by_name["fixed"].needs_image)
            self.assertEqual(by_name["fixed"].mode, "subagent")

            self.assertEqual(by_name["plain"].model_shape, "none")
            self.assertIsNone(by_name["plain"].mode)
            self.assertIsNone(by_name["plain"].model_value)
            self.assertFalse(by_name["plain"].needs_image)

    def test_load_reads_modes_and_switches_for_known_agents(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "agents.conf")
            write_file(
                path,
                "# comment\n"
                "craft=provider/one#low\n"
                "craft.mode=all\n"
                "craft.use_selected_model=true\n"
                "mind.mode=subagent\n"
                "mind.use_selected_model=false\n"
                "ghost.mode=primary\n"
                "ghost.use_selected_model=true\n"
                "ghost=provider/two\n",
            )
            config = agents.load_config(path, ["craft", "mind"])
            self.assertEqual(
                config.assignments, {"craft": "provider/one#low", "mind": ""}
            )
            self.assertEqual(
                config.modes, {"craft": "all", "mind": "subagent"}
            )
            self.assertEqual(
                config.use_selected_model, {"craft": "true", "mind": "false"}
            )
            self.assertEqual(
                config.unknown_keys,
                ["ghost.mode", "ghost.use_selected_model", "ghost"],
            )

    def test_load_missing_and_empty_settings_are_unset_without_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            template = os.path.join(tmp, "agents.example")
            path = os.path.join(tmp, "agents.conf")
            write_file(template, "# template\n")
            config = agents.load_config(path, ["craft", "mind"], template)
            self.assertEqual(config.modes, {"craft": "", "mind": ""})
            self.assertEqual(
                config.use_selected_model, {"craft": "", "mind": ""}
            )
            err = io.StringIO()
            self.assertEqual(
                agents.warn_invalid_settings(
                    agents.discover_agents(os.path.join(tmp, "agents")),
                    config,
                    err,
                ),
                [],
            )
            self.assertEqual(err.getvalue(), "")

            write_file(
                path, "craft.mode=\nmind.use_selected_model=\n"
            )
            loaded = agents.load_config(path, ["craft", "mind"])
            self.assertEqual(loaded.modes, {"craft": "", "mind": ""})
            self.assertEqual(
                loaded.use_selected_model, {"craft": "", "mind": ""}
            )
            err = io.StringIO()
            craft = agents.Agent(name="craft", model_shape="placeholder")
            mind = agents.Agent(name="mind", model_shape="none")
            self.assertEqual(
                agents.warn_invalid_settings([craft, mind], loaded, err), []
            )
            self.assertEqual(err.getvalue(), "")

    def test_save_writes_modes_and_switches_only_when_set_preserving_crlf_comments(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "agents.conf")
            write_file(
                path,
                "# header\r\n"
                "craft=provider/old#low\r\n"
                "# keep me\r\n"
                "craft.mode=primary\r\n"
                "mind.use_selected_model=true\r\n"
                "\r\n",
            )
            names = ["craft", "mind", "insight"]
            config = agents.load_config(path, names)
            self.assertEqual(config.modes["craft"], "primary")
            config.modes["craft"] = "all"
            config.use_selected_model["craft"] = "true"
            config.modes["insight"] = "subagent"
            config.assignments["insight"] = "provider/new#high"
            config.use_selected_model["mind"] = "false"
            agents.save_config(path, config, names)

            with open(path, "r", encoding="utf-8", newline="") as handle:
                saved = handle.read()
            self.assertEqual(
                saved,
                "# header\r\n"
                "craft=provider/old#low\r\n"
                "# keep me\r\n"
                "craft.mode=all\r\n"
                "mind.use_selected_model=false\r\n"
                "\r\n"
                "craft.use_selected_model=true\r\n"
                "insight=provider/new#high\r\n"
                "insight.mode=subagent\r\n",
            )
            reloaded = agents.load_config(path, names)
            self.assertEqual(reloaded.modes["craft"], "all")
            self.assertEqual(reloaded.modes["insight"], "subagent")
            self.assertEqual(reloaded.modes["mind"], "")
            self.assertEqual(reloaded.use_selected_model["craft"], "true")
            self.assertEqual(reloaded.use_selected_model["mind"], "false")
            self.assertEqual(reloaded.use_selected_model["insight"], "")
            self.assertEqual(reloaded.assignments["insight"], "provider/new#high")
            self.assertEqual(reloaded.unknown_keys, [])

    def test_save_from_template_appends_new_keys_only_when_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            template = os.path.join(tmp, "agents.example")
            path = os.path.join(tmp, "agents.conf")
            write_file(template, "# template\n")
            config = agents.load_config(path, ["craft", "mind", "insight"], template)
            config.modes["craft"] = "subagent"
            config.use_selected_model["mind"] = "true"
            agents.save_config(path, config, ["craft", "mind", "insight"])
            with open(path, "r", encoding="utf-8", newline="") as handle:
                self.assertEqual(
                    handle.read(),
                    "# template\n"
                    "craft.mode=subagent\n"
                    "mind.use_selected_model=true\n",
                )

    def test_agents_example_documents_mode_and_switch_keys(self):
        with open(
            os.path.join(REPO_ROOT, "agents.example"), "r", encoding="utf-8"
        ) as handle:
            text = handle.read()
        self.assertIn("<agent>.mode=primary|subagent|all", text)
        self.assertIn("<agent>.use_selected_model=true|false", text)
        self.assertIn("disabled=", text)

    def test_discovery_handles_quoted_and_commented_mode_and_fixed_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            agents_dir = os.path.join(tmp, "agents")
            write_file(
                os.path.join(agents_dir, "quoted.md"),
                '---\nmode: "primary"  # main agent\n'
                'model: "p/fixed#high"  # fixed\n---\nbody\n',
            )
            write_file(
                os.path.join(agents_dir, "commented.md"),
                "---\nmode: 'subagent' # only subagents\n"
                "model: {{MODEL}}  # needs: image\n---\nbody\n",
            )
            write_file(
                os.path.join(agents_dir, "fixed_comment.md"),
                "---\nmode: all  # both\nmodel: p/fixed#high  # note\n---\nbody\n",
            )
            write_file(
                os.path.join(agents_dir, "unclosed.md"),
                "---\nmode: primary\nmodel: p/notfront\n",
            )
            by_name = {
                agent.name: agent
                for agent in agents.discover_agents(agents_dir)
            }
            quoted = by_name["quoted"]
            self.assertEqual(quoted.mode, "primary")
            self.assertEqual(quoted.model_shape, "fixed")
            self.assertEqual(quoted.model_value, "p/fixed#high")
            self.assertFalse(quoted.needs_image)

            commented = by_name["commented"]
            self.assertEqual(commented.mode, "subagent")
            self.assertEqual(commented.model_shape, "placeholder")
            self.assertTrue(commented.needs_image)

            fixed_comment = by_name["fixed_comment"]
            self.assertEqual(fixed_comment.mode, "all")
            self.assertEqual(fixed_comment.model_shape, "fixed")
            self.assertEqual(fixed_comment.model_value, "p/fixed#high")
            self.assertFalse(fixed_comment.needs_image)

            unclosed = by_name["unclosed"]
            self.assertIsNone(unclosed.mode)
            self.assertEqual(unclosed.model_shape, "none")

    def test_save_preserves_comments_between_owned_keys_and_value_with_equals(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "agents.conf")
            write_file(
                path,
                "craft.mode=all\r\n"
                "# between\r\n"
                "craft.use_selected_model=true\r\n"
                "ghost.key=left=right\r\n",
            )
            config = agents.load_config(path, ["craft", "mind"])
            self.assertEqual(config.modes["craft"], "all")
            self.assertEqual(config.use_selected_model["craft"], "true")
            self.assertEqual(config.unknown_keys, ["ghost.key"])
            config.modes["craft"] = "subagent"
            config.use_selected_model["craft"] = "false"
            agents.save_config(path, config, ["craft", "mind"])
            with open(path, "r", encoding="utf-8", newline="") as handle:
                saved = handle.read()
            self.assertEqual(
                saved,
                "craft.mode=subagent\r\n"
                "# between\r\n"
                "craft.use_selected_model=false\r\n"
                "ghost.key=left=right\r\n",
            )


class EffectiveSettingsTests(unittest.TestCase):
    def test_effective_mode_uses_valid_setting_else_file_mode(self):
        agent = agents.Agent(name="craft", model_shape="placeholder", mode="subagent")
        self.assertEqual(
            agents.effective_mode(agent, agents.Config()), "subagent"
        )
        self.assertEqual(
            agents.effective_mode(
                agent, agents.Config(modes={"craft": "all"})
            ),
            "all",
        )
        self.assertEqual(
            agents.effective_mode(
                agent, agents.Config(modes={"craft": "bogus"})
            ),
            "subagent",
        )
        self.assertEqual(
            agents.effective_mode(
                agent, agents.Config(modes={"craft": ""})
            ),
            "subagent",
        )
        no_mode = agents.Agent(name="craft", model_shape="placeholder")
        self.assertIsNone(
            agents.effective_mode(no_mode, agents.Config())
        )
        self.assertEqual(
            agents.effective_mode(
                no_mode, agents.Config(modes={"craft": "primary"})
            ),
            "primary",
        )

    def test_uses_selected_model_defaults_and_overrides(self):
        none_agent = agents.Agent(name="mind", model_shape="none")
        placeholder = agents.Agent(name="craft", model_shape="placeholder")
        fixed = agents.Agent(name="fixed", model_shape="fixed")

        self.assertTrue(agents.uses_selected_model(none_agent, agents.Config()))
        self.assertFalse(agents.uses_selected_model(placeholder, agents.Config()))
        self.assertFalse(agents.uses_selected_model(fixed, agents.Config()))

        self.assertFalse(
            agents.uses_selected_model(
                none_agent, agents.Config(use_selected_model={"mind": "false"})
            )
        )
        self.assertTrue(
            agents.uses_selected_model(
                placeholder,
                agents.Config(use_selected_model={"craft": "true"}),
            )
        )
        # Invalid values fall back to the file default.
        self.assertTrue(
            agents.uses_selected_model(
                none_agent,
                agents.Config(use_selected_model={"mind": "maybe"}),
            )
        )
        self.assertFalse(
            agents.uses_selected_model(
                placeholder,
                agents.Config(use_selected_model={"craft": "maybe"}),
            )
        )
        # A fixed-model agent never uses the selected model.
        self.assertFalse(
            agents.uses_selected_model(
                fixed,
                agents.Config(use_selected_model={"fixed": "true"}),
            )
        )


class SettingsWarningTests(unittest.TestCase):
    def make_agents(self):
        return {
            "craft": agents.Agent(
                name="craft", model_shape="placeholder", mode="subagent"
            ),
            "mind": agents.Agent(
                name="mind", model_shape="none", mode="primary"
            ),
            "vision": agents.Agent(
                name="vision",
                model_shape="placeholder",
                needs_image=True,
                mode="subagent",
            ),
            "fixed": agents.Agent(
                name="fixed",
                model_shape="fixed",
                model_value="p/fixed",
                mode="subagent",
            ),
        }

    def test_invalid_mode_warning_exact_and_falls_back(self):
        craft = self.make_agents()["craft"]
        config = agents.Config(modes={"craft": "bogus"})
        err = io.StringIO()
        warnings = agents.warn_invalid_settings([craft], config, err)
        expected = (
            "Warning: craft.mode: 'bogus' is not a mode (primary, subagent, all); "
            "using the mode in agents/craft.md."
        )
        self.assertEqual(warnings, [expected])
        self.assertEqual(err.getvalue(), expected + "\n")
        self.assertEqual(agents.effective_mode(craft, config), "subagent")

    def test_invalid_switch_warning_exact_and_falls_back(self):
        mind = self.make_agents()["mind"]
        craft = self.make_agents()["craft"]
        config = agents.Config(
            use_selected_model={"mind": "maybe", "craft": "maybe"}
        )
        err = io.StringIO()
        warnings = agents.warn_invalid_settings([mind, craft], config, err)
        self.assertEqual(
            warnings,
            [
                "Warning: mind.use_selected_model: 'maybe' is not true or false; using the default.",
                "Warning: craft.use_selected_model: 'maybe' is not true or false; using the default.",
            ],
        )
        self.assertEqual(err.getvalue(), "\n".join(warnings) + "\n")
        self.assertTrue(agents.uses_selected_model(mind, config))
        self.assertFalse(agents.uses_selected_model(craft, config))

    def test_assignment_unused_by_switch_on_or_fixed_is_not_checked(self):
        craft = self.make_agents()["craft"]
        fixed = self.make_agents()["fixed"]
        config = agents.Config(
            assignments={"craft": "not-a-model", "fixed": "not-a-model"},
            use_selected_model={"craft": "true"},
        )
        err = io.StringIO()
        self.assertEqual(
            agents.warn_invalid_assignments([craft, fixed], config, err), []
        )
        self.assertEqual(err.getvalue(), "")

        # Switching off brings the assignment back into validation.
        config.use_selected_model["craft"] = "false"
        err = io.StringIO()
        warnings = agents.warn_invalid_assignments(
            [craft, fixed], config, err
        )
        self.assertEqual(
            warnings,
            ["Warning: craft: 'not-a-model' is not a valid model assignment."],
        )
        self.assertEqual(err.getvalue(), warnings[0] + "\n")

    def test_unknown_agent_setting_key_is_an_unknown_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "agents.conf")
            write_file(
                path,
                "ghost.mode=primary\n"
                "ghost.use_selected_model=true\n"
                "craft.mode=all\n",
            )
            config = agents.load_config(path, ["craft"])
            self.assertEqual(
                config.unknown_keys,
                ["ghost.mode", "ghost.use_selected_model"],
            )
            err = io.StringIO()
            agents._notify_unknown_keys(config, err)
            self.assertEqual(
                err.getvalue().splitlines(),
                [
                    "Notice: ignoring unknown agent key 'ghost.mode'",
                    "Notice: ignoring unknown agent key 'ghost.use_selected_model'",
                ],
            )

    def test_mind_subagent_warning_exact(self):
        mind = self.make_agents()["mind"]
        craft = self.make_agents()["craft"]
        err = io.StringIO()
        warnings = agents.warn_mode_setting(mind, "subagent", err)
        expected = (
            "Warning: mind is subagent only. /start and /update switch the "
            "session to mind; check that this still works in your opencode."
        )
        self.assertEqual(warnings, [expected])
        self.assertEqual(err.getvalue(), expected + "\n")

        err = io.StringIO()
        primary_mind = (
            "Warning: mind is main-agent only: other agents can no longer spawn it."
        )
        self.assertEqual(agents.warn_mode_setting(mind, "primary", err), [primary_mind])
        self.assertEqual(agents.warn_mode_setting(mind, "all", err), [])
        self.assertEqual(agents.warn_mode_setting(craft, "subagent", err), [])
        self.assertEqual(err.getvalue(), primary_mind + "\n")

        err = io.StringIO()
        primary_craft = (
            "Warning: craft is main-agent only: other agents can no longer spawn it."
        )
        self.assertEqual(
            agents.warn_mode_setting(craft, "primary", err), [primary_craft]
        )
        self.assertEqual(err.getvalue(), primary_craft + "\n")

    def test_needs_image_switch_on_warning_exact(self):
        vision = self.make_agents()["vision"]
        craft = self.make_agents()["craft"]
        err = io.StringIO()
        warnings = agents.warn_switch_setting(vision, True, err)
        expected = (
            "Warning: vision needs image input; the model picked in opencode "
            "is not checked."
        )
        self.assertEqual(warnings, [expected])
        self.assertEqual(err.getvalue(), expected + "\n")

        err = io.StringIO()
        self.assertEqual(agents.warn_switch_setting(vision, False, err), [])
        self.assertEqual(agents.warn_switch_setting(craft, True, err), [])
        self.assertEqual(err.getvalue(), "")

    def test_cmd_list_prints_invalid_setting_warnings(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_file(
                os.path.join(tmp, "agents", "craft.md"),
                "---\nmode: subagent\nmodel: {{MODEL}}\n---\nbody\n",
            )
            write_file(
                os.path.join(tmp, "agents", "mind.md"),
                "---\nmode: primary\n---\nbody\n",
            )
            write_file(os.path.join(tmp, "agents.example"), "# template\n")
            write_file(
                os.path.join(tmp, "agents.conf"),
                "craft.mode=bogus\nmind.use_selected_model=maybe\n",
            )
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_list(
                agents.Settings(root=tmp), out=out, err=err
            )
            self.assertEqual(rc, 0)
            self.assertEqual(
                err.getvalue().splitlines(),
                [
                    "Warning: craft.mode: 'bogus' is not a mode (primary, subagent, all); using the mode in agents/craft.md.",
                    "Warning: mind.use_selected_model: 'maybe' is not true or false; using the default.",
                ],
            )


class DeploySettingsTests(unittest.TestCase):
    def deploy(self, tmp, conf):
        write_file(os.path.join(tmp, "agents.example"), "# template\n")
        write_file(os.path.join(tmp, "agents.conf"), conf)
        config_dir = os.path.join(tmp, "config")
        out, err = io.StringIO(), io.StringIO()
        with mock.patch(
            "subprocess.run", side_effect=AssertionError("opencode must not run")
        ):
            rc = agents.cmd_deploy(
                agents.Settings(
                    root=tmp, config_dir=config_dir, config_dir_explicit=True
                ),
                opencode="/fake/opencode",
                runner=lambda cmd: (_ for _ in ()).throw(
                    AssertionError("opencode must not run")
                ),
                out=out,
                err=err,
            )
        return rc, out.getvalue(), err.getvalue(), config_dir

    def read(self, *parts):
        with open(
            os.path.join(*parts), "r", encoding="utf-8", newline=""
        ) as handle:
            return handle.read()

    def test_deploy_scratch_repo_produces_each_row_of_the_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_file(
                os.path.join(tmp, "agents", "fixed.md"),
                "---\ndescription: fixed\nmode: subagent\n"
                "model: p/fixed#high  # needs: image\n---\nfixed body\n",
            )
            write_file(
                os.path.join(tmp, "agents", "on.md"),
                "---\nmode: subagent\nmodel: {{MODEL}}\n---\non body\n",
            )
            write_file(
                os.path.join(tmp, "agents", "none_on.md"),
                "---\nmode: primary\n---\nnone on body\n",
            )
            write_file(
                os.path.join(tmp, "agents", "off.md"),
                "---\nmode: subagent\n"
                "model: {{MODEL}}  # needs: image\n---\noff body\n",
            )
            write_file(
                os.path.join(tmp, "agents", "none_off.md"),
                "---\nmode: primary\ndescription: no model line\n---\n"
                "none off body\n",
            )
            write_file(
                os.path.join(tmp, "agents", "empty_placeholder.md"),
                "---\nmode: subagent\nmodel: {{MODEL}}\n---\nbody\n",
            )
            write_file(
                os.path.join(tmp, "agents", "empty_none.md"),
                "---\nmode: primary\n---\nbody\n",
            )
            conf = (
                "fixed=p/ignored#low\n"
                "fixed.use_selected_model=true\n"
                "on=p/unused#low\n"
                "on.use_selected_model=true\n"
                "none_on.use_selected_model=true\n"
                "off=p/used#low\n"
                "none_off=p/insert\n"
                "none_off.use_selected_model=false\n"
                "empty_placeholder=\n"
                "empty_placeholder.use_selected_model=false\n"
                "empty_none.use_selected_model=false\n"
                "disabled=\n"
            )
            rc, out, err, config_dir = self.deploy(tmp, conf)
            self.assertEqual(rc, 0, err)
            self.assertEqual(err, "")

            # Fixed model: the file is written as-is with its line untouched.
            self.assertEqual(
                self.read(config_dir, "agents", "fixed.md"),
                "---\ndescription: fixed\nmode: subagent\n"
                "model: p/fixed#high  # needs: image\n---\nfixed body\n",
            )
            # Managed, switch on: model line removed, summary -> default.
            self.assertEqual(
                self.read(config_dir, "agents", "on.md"),
                "---\nmode: subagent\n---\non body\n",
            )
            self.assertEqual(
                self.read(config_dir, "agents", "none_on.md"),
                "---\nmode: primary\n---\nnone on body\n",
            )
            # Managed, switch off with an assignment: model line written.
            self.assertEqual(
                self.read(config_dir, "agents", "off.md"),
                "---\nmode: subagent\nmodel: p/used#low\n---\noff body\n",
            )
            # No model line: it is inserted (the mode line already exists).
            self.assertEqual(
                self.read(config_dir, "agents", "none_off.md"),
                "---\nmodel: p/insert\nmode: primary\n"
                "description: no model line\n---\nnone off body\n",
            )
            # Managed, switch off, no assignment: not written.
            self.assertFalse(
                os.path.exists(
                    os.path.join(config_dir, "agents", "empty_placeholder.md")
                )
            )
            self.assertFalse(
                os.path.exists(
                    os.path.join(config_dir, "agents", "empty_none.md")
                )
            )
            self.assertEqual(
                agents.load_manifest(config_dir),
                [
                    "agents/fixed.md",
                    "agents/none_off.md",
                    "agents/none_on.md",
                    "agents/off.md",
                    "agents/on.md",
                ],
            )
            self.assertEqual(
                out.splitlines(),
                [
                    "empty_none -> (no model)",
                    "empty_placeholder -> (no model)",
                    "fixed -> p/fixed#high",
                    "none_off -> p/insert",
                    "none_on -> default",
                    "off -> p/used#low",
                    "on -> default",
                ],
            )

    def test_deploy_replaces_mode_and_inserts_it_when_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_file(
                os.path.join(tmp, "agents", "replaced.md"),
                "---\ndescription: mode replaced\nmode: subagent\n"
                "model: {{MODEL}}\n---\nbody\n",
            )
            write_file(
                os.path.join(tmp, "agents", "inserted.md"),
                "---\ndescription: mode inserted\nmodel: {{MODEL}}\n---\nbody\n",
            )
            write_file(
                os.path.join(tmp, "agents", "both.md"),
                "---\ndescription: both inserted\n---\nbody\n",
            )
            write_file(
                os.path.join(tmp, "agents", "plain.md"),
                "---\nmodel: {{MODEL}}\n---\nbody\n",
            )
            conf = (
                "replaced=p/replaced#low\n"
                "replaced.mode=primary\n"
                "inserted=p/inserted\n"
                "inserted.mode=all\n"
                "both=p/both#high\n"
                "both.mode=subagent\n"
                "both.use_selected_model=false\n"
                "plain=p/plain\n"
            )
            rc, out, err, config_dir = self.deploy(tmp, conf)
            self.assertEqual(rc, 0, err)
            self.assertEqual(
                self.read(config_dir, "agents", "replaced.md"),
                "---\ndescription: mode replaced\nmode: primary\n"
                "model: p/replaced#low\n---\nbody\n",
            )
            self.assertEqual(
                self.read(config_dir, "agents", "inserted.md"),
                "---\nmode: all\ndescription: mode inserted\n"
                "model: p/inserted\n---\nbody\n",
            )
            self.assertEqual(
                self.read(config_dir, "agents", "both.md"),
                "---\nmode: subagent\nmodel: p/both#high\n"
                "description: both inserted\n---\nbody\n",
            )
            self.assertEqual(
                self.read(config_dir, "agents", "plain.md"),
                "---\nmodel: p/plain\n---\nbody\n",
            )

    def test_deploy_fixed_file_untouched_and_mode_setting_only_changes_mode(self):
        original = (
            "---\ndescription: fixed\nmode: subagent\n"
            "model: p/fixed#high  # needs: image\n---\n"
            "model: {{MODEL}}\n# needs: image\nbody\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            write_file(
                os.path.join(tmp, "agents", "fixed.md"), original
            )
            rc, out, err, config_dir = self.deploy(
                tmp,
                "fixed=p/other#low\n"
                "fixed.use_selected_model=true\n",
            )
            self.assertEqual(rc, 0, err)
            self.assertEqual(
                self.read(config_dir, "agents", "fixed.md"), original
            )
            self.assertIn("fixed -> p/fixed#high", out.splitlines())

        with tempfile.TemporaryDirectory() as tmp:
            write_file(
                os.path.join(tmp, "agents", "fixed.md"), original
            )
            rc, out, err, config_dir = self.deploy(
                tmp, "fixed.mode=all\n"
            )
            self.assertEqual(rc, 0, err)
            self.assertEqual(
                self.read(config_dir, "agents", "fixed.md"),
                "---\ndescription: fixed\nmode: all\n"
                "model: p/fixed#high  # needs: image\n---\n"
                "model: {{MODEL}}\n# needs: image\nbody\n",
            )

    def test_deploy_prompt_body_never_changes(self):
        body = (
            "model: {{MODEL}}\n"
            "mode: subagent\n"
            "model: {{MODEL}}  # needs: image\n"
            "# needs: image\n"
            "a line with {{MODEL}} only\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            write_file(
                os.path.join(tmp, "agents", "managed.md"),
                "---\nmode: subagent\nmodel: {{MODEL}}  # needs: image\n---\n"
                + body,
            )
            rc, out, err, config_dir = self.deploy(
                tmp, "managed=p/m#high\nmanaged.mode=primary\n"
            )
            self.assertEqual(rc, 0, err)
            self.assertEqual(
                self.read(config_dir, "agents", "managed.md"),
                "---\nmode: primary\nmodel: p/m#high\n---\n" + body,
            )

    def test_deploy_preserves_crlf_when_inserting_and_replacing(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_file(
                os.path.join(tmp, "agents", "a.md"),
                "---\r\ndescription: x\r\n"
                "model: {{MODEL}}  # needs: image\r\n---\r\nbody\r\n",
            )
            write_file(
                os.path.join(tmp, "agents", "b.md"),
                "---\r\nmode: primary\r\n---\r\nbody\r\n",
            )
            conf = (
                "a=p/a#low\n"
                "a.mode=all\n"
                "b=p/b\n"
                "b.use_selected_model=false\n"
            )
            rc, out, err, config_dir = self.deploy(tmp, conf)
            self.assertEqual(rc, 0, err)
            self.assertEqual(
                self.read(config_dir, "agents", "a.md"),
                "---\r\nmode: all\r\ndescription: x\r\n"
                "model: p/a#low\r\n---\r\nbody\r\n",
            )
            self.assertEqual(
                self.read(config_dir, "agents", "b.md"),
                "---\r\nmodel: p/b\r\nmode: primary\r\n---\r\nbody\r\n",
            )

    def test_deploy_inserts_missing_mode_and_model_in_crlf_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_file(
                os.path.join(tmp, "agents", "both.md"),
                "---\r\ndescription: both inserted\r\n---\r\nbody\r\n",
            )
            rc, out, err, config_dir = self.deploy(
                tmp,
                "both=p/both#high\n"
                "both.mode=subagent\n"
                "both.use_selected_model=false\n",
            )
            self.assertEqual(rc, 0, err)
            self.assertEqual(err, "")
            written = self.read(config_dir, "agents", "both.md")
            self.assertEqual(
                written,
                "---\r\nmode: subagent\r\nmodel: p/both#high\r\n"
                "description: both inserted\r\n---\r\nbody\r\n",
            )
            self.assertNotIn("\n", written.replace("\r\n", ""))
            self.assertEqual(out.splitlines(), ["both -> p/both#high"])
            self.assertEqual(
                agents.load_manifest(config_dir), ["agents/both.md"]
            )

    def test_deploy_removes_model_line_from_crlf_file_and_keeps_body(self):
        body = "body line\r\nsecond line\r\n"
        with tempfile.TemporaryDirectory() as tmp:
            write_file(
                os.path.join(tmp, "agents", "vision.md"),
                "---\r\nmode: all\r\n"
                "model: {{MODEL}}  # needs: image\r\n---\r\n" + body,
            )
            rc, out, err, config_dir = self.deploy(
                tmp, "vision.use_selected_model=true\n"
            )
            self.assertEqual(rc, 0, err)
            self.assertEqual(err, "")
            written = self.read(config_dir, "agents", "vision.md")
            self.assertEqual(written, "---\r\nmode: all\r\n---\r\n" + body)
            self.assertNotIn("model:", written)
            self.assertNotIn("{{MODEL}}", written)
            self.assertNotIn("\n", written.replace("\r\n", ""))
            self.assertTrue(written.endswith(body))
            self.assertEqual(out.splitlines(), ["vision -> default"])
            self.assertEqual(
                agents.load_manifest(config_dir), ["agents/vision.md"]
            )

    def test_deploy_rendered_files_have_no_placeholder_or_needs_comment(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_file(
                os.path.join(tmp, "agents", "fixed.md"),
                "---\nmode: subagent\nmodel: p/fixed#high\n---\nfixed body\n",
            )
            write_file(
                os.path.join(tmp, "agents", "placeholder_on.md"),
                "---\nmode: subagent\n"
                "model: {{MODEL}}  # needs: image\n---\nplaceholder on body\n",
            )
            write_file(
                os.path.join(tmp, "agents", "placeholder_off.md"),
                "---\nmode: subagent\n"
                "model: {{MODEL}}  # needs: image\n---\nplaceholder off body\n",
            )
            write_file(
                os.path.join(tmp, "agents", "placeholder_empty.md"),
                "---\nmode: subagent\nmodel: {{MODEL}}\n---\nplaceholder empty body\n",
            )
            write_file(
                os.path.join(tmp, "agents", "noline_on.md"),
                "---\nmode: primary\n---\nnoline on body\n",
            )
            write_file(
                os.path.join(tmp, "agents", "noline_off.md"),
                "---\nmode: primary\n---\nnoline off body\n",
            )
            write_file(
                os.path.join(tmp, "agents", "noline_empty.md"),
                "---\nmode: primary\n---\nnoline empty body\n",
            )
            rc, out, err, config_dir = self.deploy(
                tmp,
                "fixed.mode=all\n"
                "fixed.use_selected_model=true\n"
                "placeholder_on.use_selected_model=true\n"
                "placeholder_on=p/ignored\n"
                "placeholder_off=p/off#low\n"
                "placeholder_off.use_selected_model=false\n"
                "placeholder_empty.use_selected_model=false\n"
                "noline_off=p/noline\n"
                "noline_off.use_selected_model=false\n"
                "noline_empty.use_selected_model=false\n",
            )
            self.assertEqual(rc, 0, err)
            self.assertEqual(err, "")
            deployed = sorted(os.listdir(os.path.join(config_dir, "agents")))
            self.assertEqual(
                deployed,
                [
                    "fixed.md",
                    "noline_off.md",
                    "noline_on.md",
                    "placeholder_off.md",
                    "placeholder_on.md",
                ],
            )
            for name in deployed:
                rendered = self.read(config_dir, "agents", name)
                self.assertNotIn("{{MODEL}}", rendered, name)
                self.assertNotIn("# needs:", rendered, name)
            self.assertEqual(
                out.splitlines(),
                [
                    "fixed -> p/fixed#high",
                    "noline_empty -> (no model)",
                    "noline_off -> p/noline",
                    "noline_on -> default",
                    "placeholder_empty -> (no model)",
                    "placeholder_off -> p/off#low",
                    "placeholder_on -> default",
                ],
            )
            self.assertEqual(
                agents.load_manifest(config_dir),
                [
                    "agents/fixed.md",
                    "agents/noline_off.md",
                    "agents/noline_on.md",
                    "agents/placeholder_off.md",
                    "agents/placeholder_on.md",
                ],
            )

    def test_deploy_warns_for_invalid_settings_and_uses_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_file(
                os.path.join(tmp, "agents", "craft.md"),
                "---\nmode: subagent\nmodel: {{MODEL}}\n---\nbody\n",
            )
            rc, out, err, config_dir = self.deploy(
                tmp,
                "craft=not-a-model\n"
                "craft.mode=bogus\n"
                "craft.use_selected_model=maybe\n",
            )
            self.assertEqual(rc, 0)
            self.assertEqual(
                err.splitlines(),
                [
                    "Warning: craft.mode: 'bogus' is not a mode (primary, subagent, all); using the mode in agents/craft.md.",
                    "Warning: craft.use_selected_model: 'maybe' is not true or false; using the default.",
                    "Warning: craft: 'not-a-model' is not a valid model assignment.",
                ],
            )
            self.assertEqual(
                self.read(config_dir, "agents", "craft.md"),
                "---\nmode: subagent\nmodel: not-a-model\n---\nbody\n",
            )

    def test_deploy_reads_utf8_bom_and_drops_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_file(
                os.path.join(tmp, "agents", "bom.md"),
                "\ufeff---\nmode: subagent\nmodel: {{MODEL}}\n---\nbody\n",
            )
            rc, out, err, config_dir = self.deploy(tmp, "bom=p/bom#low\n")
            self.assertEqual(rc, 0, err)
            self.assertEqual(err, "")
            self.assertEqual(
                self.read(config_dir, "agents", "bom.md"),
                "---\nmode: subagent\nmodel: p/bom#low\n---\nbody\n",
            )
            self.assertEqual(out.splitlines(), ["bom -> p/bom#low"])

    def test_deploy_warns_when_closing_fence_is_missing(self):
        original = "---\nmode: subagent\nmodel: {{MODEL}}\nbody\n"
        with tempfile.TemporaryDirectory() as tmp:
            write_file(os.path.join(tmp, "agents", "unclosed.md"), original)
            rc, out, err, config_dir = self.deploy(
                tmp,
                "unclosed=p/unclosed#low\n"
                "unclosed.use_selected_model=false\n",
            )
            self.assertEqual(rc, 0)
            self.assertEqual(
                err.splitlines(),
                [
                    "Warning: unclosed: agents/unclosed.md has no frontmatter the tool can read; deployed as written, {{MODEL}} not replaced.",
                ],
            )
            self.assertEqual(
                self.read(config_dir, "agents", "unclosed.md"), original
            )
            self.assertEqual(out.splitlines(), ["unclosed -> p/unclosed#low"])

    def test_deploy_warns_when_blank_line_precedes_fence(self):
        original = "\n---\nmode: subagent\nmodel: {{MODEL}}\n---\nbody\n"
        with tempfile.TemporaryDirectory() as tmp:
            write_file(os.path.join(tmp, "agents", "blank.md"), original)
            rc, out, err, config_dir = self.deploy(
                tmp,
                "blank=p/blank\nblank.use_selected_model=false\n",
            )
            self.assertEqual(rc, 0)
            self.assertEqual(
                err.splitlines(),
                [
                    "Warning: blank: agents/blank.md has no frontmatter the tool can read; deployed as written, {{MODEL}} not replaced.",
                ],
            )
            self.assertEqual(self.read(config_dir, "agents", "blank.md"), original)
            self.assertEqual(out.splitlines(), ["blank -> p/blank"])

    def test_deploy_no_warning_when_body_mentions_placeholder(self):
        body = "The prompt documents {{MODEL}} without replacing it.\n"
        with tempfile.TemporaryDirectory() as tmp:
            write_file(
                os.path.join(tmp, "agents", "doc.md"),
                "---\nmode: subagent\nmodel: {{MODEL}}\n---\n" + body,
            )
            rc, out, err, config_dir = self.deploy(tmp, "doc=p/doc#low\n")
            self.assertEqual(rc, 0, err)
            self.assertEqual(err, "")
            self.assertEqual(
                self.read(config_dir, "agents", "doc.md"),
                "---\nmode: subagent\nmodel: p/doc#low\n---\n" + body,
            )
            self.assertEqual(out.splitlines(), ["doc -> p/doc#low"])


class CatalogTests(unittest.TestCase):
    def test_parse_recorded_sample(self):
        catalog = agents.parse_catalog(fixture_payload())
        self.assertEqual(
            sorted(catalog.providers),
            ["opencode", "opencode-go", "zai-coding-plan"],
        )
        counts = {p: len(models) for p, models in catalog.providers.items()}
        self.assertEqual(
            counts, {"opencode": 9, "opencode-go": 34, "zai-coding-plan": 3}
        )
        all_models = [m for models in catalog.providers.values() for m in models]
        self.assertEqual(len(all_models), 46)
        self.assertEqual(sum(1 for m in all_models if m.image is True), 36)
        self.assertEqual(sum(1 for m in all_models if not m.variants), 9)

        by_key = {m.provider + "/" + m.id: m for m in all_models}
        flash = by_key["opencode-go/deepseek-v4.1-flash"]
        self.assertEqual(flash.variants, ["low", "high", "max"])
        self.assertTrue(flash.image)
        pro = by_key["opencode-go/deepseek-v4-pro"]
        self.assertEqual(pro.variants, ["high", "max"])
        self.assertFalse(pro.image)

    def test_parse_unknown_image_capability_and_bad_payload(self):
        catalog = agents.parse_catalog(
            {"data": [{"providerID": "p", "id": "m", "variants": []}]}
        )
        self.assertIsNone(catalog.providers["p"][0].image)
        with self.assertRaises(ValueError):
            agents.parse_catalog({"models": []})

    def test_fetch_caches_and_reports_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            calls = []

            def runner(cmd):
                calls.append(cmd)
                return SimpleNamespace(
                    returncode=0, stdout=fixture_text(), stderr=""
                )

            catalog = agents.fetch_catalog(
                root=tmp, opencode="/fake/opencode", runner=runner, now=1234.0
            )
            self.assertEqual(calls, [["/fake/opencode", "api", "GET", "/api/model"]])
            self.assertFalse(catalog.stale)
            self.assertEqual(catalog.fetched_at, 1234.0)
            self.assertEqual(
                sum(len(models) for models in catalog.providers.values()), 46
            )

            cached_path = os.path.join(tmp, ".tmp", "catalog.json")
            self.assertTrue(os.path.isfile(cached_path))
            with open(cached_path, "r", encoding="utf-8") as handle:
                stored = json.load(handle)
            self.assertEqual(stored["fetched_at"], 1234.0)
            self.assertEqual(len(stored["result"]["data"]), 46)

    def test_fetch_failure_falls_back_to_stale_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            agents.save_cache(tmp, fixture_payload(), 100.0)

            def failing_runner(cmd):
                return SimpleNamespace(returncode=1, stdout="", stderr="boom")

            catalog = agents.fetch_catalog(
                root=tmp,
                opencode="/fake/opencode",
                runner=failing_runner,
                now=999.0,
            )
            self.assertTrue(catalog.stale)
            self.assertEqual(catalog.fetched_at, 100.0)
            self.assertIn("boom", catalog.error)
            self.assertEqual(
                sum(len(models) for models in catalog.providers.values()), 46
            )
            self.assertIn("stale", agents.stale_notice(catalog).lower())

            out, err = io.StringIO(), io.StringIO()
            settings = agents.Settings(root=tmp)
            rc = agents.cmd_models(
                settings, fetch=lambda root: catalog, out=out, err=err
            )
            self.assertEqual(rc, 0)
            self.assertIn("stale", err.getvalue().lower())
            self.assertIn("Total: 46 models", out.getvalue())

    def test_fetch_failure_without_cache_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            def failing_runner(cmd):
                return SimpleNamespace(returncode=1, stdout="", stderr="no")

            with self.assertRaises(agents.CatalogUnavailable):
                agents.fetch_catalog(
                    root=tmp, opencode="/fake/opencode", runner=failing_runner
                )

    def test_find_opencode_path_then_home_fallback_then_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path_bin = os.path.join(tmp, "bin")
            exe = os.path.join(path_bin, "opencode")
            write_file(exe, "#!/bin/sh\n")
            os.chmod(exe, 0o755)

            empty_home = os.path.join(tmp, "empty-home")
            os.makedirs(empty_home)
            self.assertEqual(
                agents.find_opencode(path=path_bin, home=empty_home), exe
            )

            home = os.path.join(tmp, "home")
            fallback = os.path.join(home, ".opencode", "bin", "opencode")
            write_file(fallback, "#!/bin/sh\n")
            os.chmod(fallback, 0o755)
            empty_path = os.path.join(tmp, "empty-bin")
            os.makedirs(empty_path)
            self.assertEqual(
                agents.find_opencode(path=empty_path, home=home), fallback
            )

            other_home = os.path.join(tmp, "other-home")
            os.makedirs(other_home)
            self.assertIsNone(
                agents.find_opencode(path=empty_path, home=other_home)
            )

    def test_cmd_models_without_opencode_exits_with_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(agents, "find_opencode", return_value=None):
                rc = agents.cmd_models(
                    agents.Settings(root=tmp), out=out, err=err
                )
            self.assertEqual(rc, 1)
            self.assertIn("opencode not found", err.getvalue())

    def test_format_catalog_and_filter(self):
        catalog = agents.parse_catalog(fixture_payload())
        lines = agents.format_catalog(catalog)
        text = "\n".join(lines)
        self.assertIn("opencode-go (34 models)", text)
        self.assertIn("opencode (9 models)", text)
        self.assertIn("zai-coding-plan (3 models)", text)
        self.assertIn("deepseek-v4.1-flash  variants: low, high, max  [image]", text)
        self.assertIn("Total: 46 models", text)
        self.assertIn("3 providers", text)

        filtered = agents.format_catalog(catalog, "deepseek-v4.1-flash")
        filtered_text = "\n".join(filtered)
        self.assertIn("Total: 3 models", filtered_text)
        self.assertIn("2 providers", filtered_text)
        self.assertNotIn("subq-savant-1.5", filtered_text)


class CliTests(unittest.TestCase):
    def test_list_prints_every_discovered_agent(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_file(
                os.path.join(tmp, "agents", "craft.md"),
                "---\nmodel: {{MODEL}}\n---\n",
            )
            write_file(
                os.path.join(tmp, "agents", "vision.md"),
                "---\nmodel: {{MODEL}} # needs: image\n---\n",
            )
            write_file(
                os.path.join(tmp, "agents", "mind.md"), "---\nmode: all\n---\n"
            )
            write_file(os.path.join(tmp, "agents.example"), "# template\n")
            write_file(
                os.path.join(tmp, "agents.conf"),
                "# keep\n"
                "craft=opencode-go/deepseek-v4.1-flash#low\n"
                "vision=\n"
                "disabled=mind\n"
                "ghost=provider/model\n",
            )
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_list(
                agents.Settings(root=tmp), out=out, err=err
            )
            self.assertEqual(rc, 0)
            lines = out.getvalue().splitlines()
            self.assertEqual(len(lines), 3)
            by_name = {line.split()[0]: line for line in lines}
            self.assertEqual(sorted(by_name), ["craft", "mind", "vision"])
            self.assertIn("on", by_name["craft"])
            self.assertIn("opencode-go/deepseek-v4.1-flash", by_name["craft"])
            self.assertIn("effort: low", by_name["craft"])
            self.assertIn("(no model)", by_name["vision"])
            self.assertIn("off", by_name["mind"])
            self.assertIn("uses the model picked in opencode", by_name["mind"])
            self.assertIn("ghost", err.getvalue())
            self.assertIn("ignoring unknown agent key", err.getvalue())

    def test_list_marks_needs_image_agent_with_suffix(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_file(
                os.path.join(tmp, "agents", "craft.md"),
                "---\nmodel: {{MODEL}}\n---\n",
            )
            write_file(
                os.path.join(tmp, "agents", "vision.md"),
                "---\nmodel: {{MODEL}} # needs: image\n---\n",
            )
            write_file(os.path.join(tmp, "agents.example"), "# template\n")
            write_file(
                os.path.join(tmp, "agents.conf"),
                "craft=opencode-go/deepseek-v4.1-flash\nvision=opencode-go/deepseek-v4.1-flash\n",
            )
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_list(agents.Settings(root=tmp), out=out, err=err)
            self.assertEqual(rc, 0, err.getvalue())
            lines = out.getvalue().splitlines()
            by_name = {line.split()[0]: line for line in lines}
            self.assertTrue(by_name["vision"].endswith("needs image"), by_name["vision"])
            self.assertNotIn("needs image", by_name["craft"])

            # The main screen shows the same suffix while the switch is off.
            ui_agents = agents.discover_agents(os.path.join(tmp, "agents"))
            config = agents.load_config(
                os.path.join(tmp, "agents.conf"), [a.name for a in ui_agents]
            )
            screen = "\n".join(agents.render_main_screen(ui_agents, config, None))
            self.assertIn("needs image", screen)

            # With the switch on, neither list nor the screen shows the suffix.
            write_file(
                os.path.join(tmp, "agents.conf"),
                "craft=opencode-go/deepseek-v4.1-flash\n"
                "vision=opencode-go/deepseek-v4.1-flash\n"
                "vision.use_selected_model=true\n",
            )
            config = agents.load_config(
                os.path.join(tmp, "agents.conf"), [a.name for a in ui_agents]
            )
            screen = "\n".join(agents.render_main_screen(ui_agents, config, None))
            self.assertNotIn("needs image", screen)
            out = io.StringIO()
            agents.cmd_list(agents.Settings(root=tmp), out=out, err=io.StringIO())
            self.assertNotIn("needs image", out.getvalue())

    def test_list_uses_example_when_config_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_file(os.path.join(tmp, "agents", "mind.md"), "body\n")
            write_file(os.path.join(tmp, "agents.example"), "# template\n")
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_list(
                agents.Settings(root=tmp), out=out, err=err
            )
            self.assertEqual(rc, 0)
            self.assertIn("mind", out.getvalue())
            self.assertEqual(err.getvalue(), "")
            self.assertFalse(os.path.exists(os.path.join(tmp, "agents.conf")))

    def test_config_dir_accepted_for_every_command(self):
        parser = agents.build_parser()
        first = parser.parse_args(["--config-dir", "/x", "models"])
        self.assertEqual(first.config_dir, "/x")
        self.assertEqual(first.command, "models")
        self.assertIsNone(first.filter)

        second = parser.parse_args(["models", "--config-dir", "/y", "deepseek"])
        self.assertEqual(second.config_dir, "/y")
        self.assertEqual(second.filter, "deepseek")

        third = parser.parse_args(["list", "--config-dir", "/z"])
        self.assertEqual(third.config_dir, "/z")
        self.assertEqual(third.command, "list")

        default = parser.parse_args(["list"])
        self.assertIsNone(default.config_dir)

    def test_paths_are_relative_to_repo_root_not_cwd(self):
        self.assertEqual(agents.Settings().root, REPO_ROOT)
        self.assertEqual(
            agents.cache_path(agents.ROOT),
            os.path.join(REPO_ROOT, ".tmp", "catalog.json"),
        )
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run(
                [sys.executable, os.path.join(REPO_ROOT, "agents.py"), "list"],
                cwd=tmp,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("mind", proc.stdout)
            self.assertFalse(os.path.exists(os.path.join(tmp, "agents.conf")))

    def test_cmd_models_catalog_unavailable_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            def unavailable(root):
                raise agents.CatalogUnavailable("no catalog")

            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_models(
                agents.Settings(root=tmp), fetch=unavailable, out=out, err=err
            )
            self.assertEqual(rc, 1)
            self.assertIn("no catalog", err.getvalue())
            self.assertEqual(out.getvalue(), "")


class CommandTests(unittest.TestCase):
    def make_catalog(self):
        def entry(provider, model_id, variants=(), image=True):
            item = {
                "providerID": provider,
                "id": model_id,
                "variants": [{"id": variant} for variant in variants],
            }
            if image is not None:
                item["capabilities"] = {
                    "input": ["text", "image"] if image else ["text"]
                }
            return item

        return agents.parse_catalog(
            {
                "data": [
                    entry("p", "model", ["low", "high"], True),
                    entry("p", "noimage", ["low"], False),
                    entry("p", "unknownimage", [], None),
                    entry("p", "org/nested", ["high"], True),
                    entry("p", "novariants", [], True),
                ]
            }
        )

    def setup_repo(self, tmp, conf=None):
        write_file(
            os.path.join(tmp, "agents", "craft.md"),
            "---\nmodel: {{MODEL}}\n---\n",
        )
        write_file(
            os.path.join(tmp, "agents", "vision.md"),
            "---\nmodel: {{MODEL}} # needs: image\n---\n",
        )
        write_file(
            os.path.join(tmp, "agents", "mind.md"),
            "---\nmode: all\n---\n",
        )
        write_file(os.path.join(tmp, "agents.example"), "# template\n")
        if conf is not None:
            write_file(os.path.join(tmp, "agents.conf"), conf)

    def read_conf(self, tmp):
        with open(os.path.join(tmp, "agents.conf"), "r", encoding="utf-8", newline="") as handle:
            return handle.read()

    def test_parse_model_spec_handles_nested_model_ids_and_variants(self):
        self.assertEqual(
            agents.parse_model_spec("opencode-go/deepseek-v4.1-flash#low"),
            ("opencode-go", "deepseek-v4.1-flash", "low"),
        )
        self.assertEqual(
            agents.parse_model_spec("openrouter/anthropic/claude-3.5#high"),
            ("openrouter", "anthropic/claude-3.5", "high"),
        )
        self.assertEqual(
            agents.parse_model_spec("nested/provider/model/id"),
            ("nested", "provider/model/id", ""),
        )
        for bad in ["", "noslash", "/model", "provider/", "#high"]:
            self.assertIsNone(agents.parse_model_spec(bad))

    def test_set_assigns_model_and_variant_and_prints_list_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "craft=p/old#low\n")
            catalog = self.make_catalog()
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_set(
                agents.Settings(root=tmp),
                "craft",
                "p/model#high",
                fetch=lambda root: catalog,
                out=out,
                err=err,
            )
            self.assertEqual(rc, 0, err.getvalue())
            self.assertIn("p/model", out.getvalue())
            self.assertIn("effort: high", out.getvalue())
            self.assertEqual(err.getvalue(), "")
            self.assertIn("craft=p/model#high\n", self.read_conf(tmp))

            list_out = io.StringIO()
            agents.cmd_list(agents.Settings(root=tmp), out=list_out, err=err)
            craft_row = [
                line for line in list_out.getvalue().splitlines() if line.startswith("craft")
            ][0]
            self.assertEqual(out.getvalue().strip(), craft_row)

    def test_set_without_variant_means_provider_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_set(
                agents.Settings(root=tmp),
                "craft",
                "p/model",
                fetch=lambda root: self.make_catalog(),
                out=out,
                err=err,
            )
            self.assertEqual(rc, 0, err.getvalue())
            self.assertIn("effort: default", out.getvalue())
            self.assertIn("craft=p/model\n", self.read_conf(tmp))

    def test_set_model_id_with_extra_slashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_set(
                agents.Settings(root=tmp),
                "craft",
                "p/org/nested#high",
                fetch=lambda root: self.make_catalog(),
                out=out,
                err=err,
            )
            self.assertEqual(rc, 0, err.getvalue())
            self.assertIn("p/org/nested", out.getvalue())
            self.assertIn("craft=p/org/nested#high\n", self.read_conf(tmp))

    def test_set_creates_config_from_example(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            conf_path = os.path.join(tmp, "agents.conf")
            self.assertFalse(os.path.exists(conf_path))
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_set(
                agents.Settings(root=tmp),
                "craft",
                "p/model#low",
                fetch=lambda root: self.make_catalog(),
                out=out,
                err=err,
            )
            self.assertEqual(rc, 0, err.getvalue())
            text = self.read_conf(tmp)
            self.assertTrue(text.startswith("# template\n"))
            self.assertIn("craft=p/model#low\n", text)

    def test_set_unknown_agent_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)

            def must_not_fetch(root):
                raise AssertionError("catalog should not be fetched")

            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_set(
                agents.Settings(root=tmp),
                "ghost",
                "p/model",
                fetch=must_not_fetch,
                out=out,
                err=err,
            )
            self.assertEqual(rc, 1)
            self.assertIn("ghost", err.getvalue())
            self.assertEqual(out.getvalue(), "")
            self.assertFalse(os.path.exists(os.path.join(tmp, "agents.conf")))

    def test_set_fixed_model_agent_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            write_file(
                os.path.join(tmp, "agents", "fixed.md"),
                "---\nmode: subagent\nmodel: p/fixed#high\n---\n",
            )
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_set(
                agents.Settings(root=tmp),
                "fixed",
                "p/model",
                fetch=lambda root: self.make_catalog(),
                out=out,
                err=err,
            )
            self.assertEqual(rc, 1)
            self.assertIn("fixed model", err.getvalue())
            self.assertIn("not assignable", err.getvalue())
            self.assertEqual(out.getvalue(), "")
            self.assertFalse(os.path.exists(os.path.join(tmp, "agents.conf")))

    def test_set_on_agent_without_model_line_assigns_and_turns_switch_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_set(
                agents.Settings(root=tmp),
                "mind",
                "p/model#low",
                fetch=lambda root: self.make_catalog(),
                out=out,
                err=err,
            )
            self.assertEqual(rc, 0, err.getvalue())
            self.assertEqual(err.getvalue(), "")
            self.assertIn("mind=p/model#low\n", self.read_conf(tmp))
            self.assertIn("mind.use_selected_model=false\n", self.read_conf(tmp))
            self.assertIn("p/model", out.getvalue())
            self.assertIn("effort: low", out.getvalue())

    def test_set_turns_switch_off_when_it_was_on(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(
                tmp, "craft=p/old#low\ncraft.use_selected_model=true\n"
            )
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_set(
                agents.Settings(root=tmp),
                "craft",
                "p/model#high",
                fetch=lambda root: self.make_catalog(),
                out=out,
                err=err,
            )
            self.assertEqual(rc, 0, err.getvalue())
            self.assertIn(
                "craft=p/model#high\ncraft.use_selected_model=false\n",
                self.read_conf(tmp),
            )
            self.assertIn("p/model", out.getvalue())

    def test_set_leaves_switch_unset_when_it_was_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "craft=p/old#low\n")
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_set(
                agents.Settings(root=tmp),
                "craft",
                "p/model#high",
                fetch=lambda root: self.make_catalog(),
                out=out,
                err=err,
            )
            self.assertEqual(rc, 0, err.getvalue())
            self.assertEqual(self.read_conf(tmp), "craft=p/model#high\n")

    def test_set_malformed_model_spec_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_set(
                agents.Settings(root=tmp),
                "craft",
                "model-without-provider",
                fetch=lambda root: self.make_catalog(),
                out=out,
                err=err,
            )
            self.assertEqual(rc, 1)
            self.assertIn("provider/model", err.getvalue())

    def test_set_model_not_in_catalog_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_set(
                agents.Settings(root=tmp),
                "craft",
                "p/missing",
                fetch=lambda root: self.make_catalog(),
                out=out,
                err=err,
            )
            self.assertEqual(rc, 1)
            self.assertIn("not in the catalog", err.getvalue())
            self.assertFalse(os.path.exists(os.path.join(tmp, "agents.conf")))

    def test_set_unknown_variant_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_set(
                agents.Settings(root=tmp),
                "craft",
                "p/model#extreme",
                fetch=lambda root: self.make_catalog(),
                out=out,
                err=err,
            )
            self.assertEqual(rc, 1)
            self.assertIn("extreme", err.getvalue())
            self.assertIn("low, high", err.getvalue())

    def test_set_variant_on_model_without_variants_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_set(
                agents.Settings(root=tmp),
                "craft",
                "p/novariants#low",
                fetch=lambda root: self.make_catalog(),
                out=out,
                err=err,
            )
            self.assertEqual(rc, 1)
            self.assertIn("no variants", err.getvalue())

    def test_set_image_agent_refuses_model_without_image_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_set(
                agents.Settings(root=tmp),
                "vision",
                "p/noimage",
                fetch=lambda root: self.make_catalog(),
                out=out,
                err=err,
            )
            self.assertEqual(rc, 1)
            self.assertIn("needs image input", err.getvalue())
            self.assertFalse(os.path.exists(os.path.join(tmp, "agents.conf")))

    def test_set_image_agent_accepts_unknown_image_capability_with_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_set(
                agents.Settings(root=tmp),
                "vision",
                "p/unknownimage",
                fetch=lambda root: self.make_catalog(),
                out=out,
                err=err,
            )
            self.assertEqual(rc, 0)
            self.assertIn("Warning", err.getvalue())
            self.assertIn("image", err.getvalue())
            self.assertIn("p/unknownimage", out.getvalue())
            self.assertIn("vision=p/unknownimage\n", self.read_conf(tmp))

    def test_set_image_agent_accepts_image_model_silently(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_set(
                agents.Settings(root=tmp),
                "vision",
                "p/model#low",
                fetch=lambda root: self.make_catalog(),
                out=out,
                err=err,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(err.getvalue(), "")
            self.assertIn("vision=p/model#low\n", self.read_conf(tmp))

    def test_set_without_catalog_refused_with_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)

            def unavailable(root):
                raise agents.CatalogUnavailable("no live catalog and no cache")

            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_set(
                agents.Settings(root=tmp),
                "craft",
                "p/model",
                fetch=unavailable,
                out=out,
                err=err,
            )
            self.assertEqual(rc, 1)
            self.assertIn("no live catalog and no cache", err.getvalue())

            def no_opencode(root):
                raise agents.OpencodeNotFound(
                    "opencode not found on PATH or at ~/.opencode/bin/opencode"
                )

            err = io.StringIO()
            rc = agents.cmd_set(
                agents.Settings(root=tmp),
                "craft",
                "p/model",
                fetch=no_opencode,
                out=io.StringIO(),
                err=err,
            )
            self.assertEqual(rc, 1)
            self.assertIn("opencode not found", err.getvalue())

    def test_set_reports_stale_catalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            catalog = self.make_catalog()
            catalog.stale = True
            catalog.fetched_at = 100.0
            catalog.error = "boom"
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_set(
                agents.Settings(root=tmp),
                "craft",
                "p/model",
                fetch=lambda root: catalog,
                out=out,
                err=err,
            )
            self.assertEqual(rc, 0)
            self.assertIn("stale", err.getvalue())

    def test_mode_saves_setting_prints_row_and_primary_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "craft=p/model#low\n")
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_mode(
                agents.Settings(root=tmp), "craft", "primary", out=out, err=err
            )
            self.assertEqual(rc, 0, err.getvalue())
            self.assertEqual(
                self.read_conf(tmp), "craft=p/model#low\ncraft.mode=primary\n"
            )
            self.assertIn("craft", out.getvalue())
            self.assertIn("primary", out.getvalue())
            self.assertIn("p/model", out.getvalue())
            self.assertEqual(
                err.getvalue().splitlines(),
                [
                    "Warning: craft is main-agent only: other agents can no longer spawn it."
                ],
            )

            list_out = io.StringIO()
            agents.cmd_list(agents.Settings(root=tmp), out=list_out, err=io.StringIO())
            craft_row = [
                line
                for line in list_out.getvalue().splitlines()
                if line.startswith("craft")
            ][0]
            self.assertEqual(out.getvalue().strip(), craft_row)

    def test_mode_all_and_subagent_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "craft=p/model\n")
            for mode_value in ["subagent", "all", "primary"]:
                with self.subTest(mode_value=mode_value):
                    out, err = io.StringIO(), io.StringIO()
                    rc = agents.cmd_mode(
                        agents.Settings(root=tmp),
                        "craft",
                        mode_value,
                        out=out,
                        err=err,
                    )
                    self.assertEqual(rc, 0, err.getvalue())
                    self.assertIn("craft.mode=" + mode_value + "\n", self.read_conf(tmp))
                    self.assertIn(mode_value, out.getvalue())
                    if mode_value == "primary":
                        self.assertIn("main-agent only", err.getvalue())
                    else:
                        self.assertEqual(err.getvalue(), "")

    def test_mode_mind_subagent_warns_with_new_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "mind.mode=all\n")
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_mode(
                agents.Settings(root=tmp), "mind", "subagent", out=out, err=err
            )
            self.assertEqual(rc, 0, err.getvalue())
            self.assertEqual(
                err.getvalue().splitlines(),
                [
                    "Warning: mind is subagent only. /start and /update switch the "
                    "session to mind; check that this still works in your opencode."
                ],
            )
            self.assertIn("mind.mode=subagent\n", self.read_conf(tmp))
            self.assertIn("subagent", out.getvalue())

            # mind as primary prints the general primary warning only.
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_mode(
                agents.Settings(root=tmp), "mind", "primary", out=out, err=err
            )
            self.assertEqual(rc, 0, err.getvalue())
            self.assertEqual(
                err.getvalue().splitlines(),
                [
                    "Warning: mind is main-agent only: other agents can no longer spawn it."
                ],
            )

    def test_mode_unknown_agent_and_invalid_value_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_mode(
                agents.Settings(root=tmp), "ghost", "all", out=out, err=err
            )
            self.assertEqual(rc, 1)
            self.assertIn("unknown agent", err.getvalue())
            self.assertEqual(out.getvalue(), "")
            self.assertFalse(os.path.exists(os.path.join(tmp, "agents.conf")))

            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_mode(
                agents.Settings(root=tmp), "craft", "boss", out=out, err=err
            )
            self.assertEqual(rc, 1)
            self.assertIn("'boss' is not a mode", err.getvalue())
            self.assertIn("primary, subagent or all", err.getvalue())
            self.assertEqual(out.getvalue(), "")
            self.assertFalse(os.path.exists(os.path.join(tmp, "agents.conf")))

    def test_use_selected_maps_values_and_saves_true_or_false(self):
        cases = [
            ("on", "true"),
            ("true", "true"),
            ("off", "false"),
            ("false", "false"),
        ]
        for given, saved in cases:
            with self.subTest(given=given), tempfile.TemporaryDirectory() as tmp:
                self.setup_repo(tmp, "craft=p/model\n")
                out, err = io.StringIO(), io.StringIO()
                rc = agents.cmd_use_selected(
                    agents.Settings(root=tmp), "craft", given, out=out, err=err
                )
                self.assertEqual(rc, 0, err.getvalue())
                self.assertEqual(err.getvalue(), "")
                self.assertEqual(
                    self.read_conf(tmp),
                    "craft=p/model\ncraft.use_selected_model={}\n".format(saved),
                )
                if saved == "true":
                    self.assertIn("uses the model picked in opencode", out.getvalue())
                    self.assertIn("effort: -", out.getvalue())
                else:
                    self.assertIn("p/model", out.getvalue())
                    self.assertIn("effort: default", out.getvalue())

    def test_use_selected_vision_on_warns_and_off_is_silent(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_use_selected(
                agents.Settings(root=tmp), "vision", "on", out=out, err=err
            )
            self.assertEqual(rc, 0, err.getvalue())
            self.assertEqual(
                err.getvalue().splitlines(),
                [
                    "Warning: vision needs image input; the model picked in opencode is not checked."
                ],
            )
            self.assertIn("vision.use_selected_model=true\n", self.read_conf(tmp))
            self.assertIn("uses the model picked in opencode", out.getvalue())
            self.assertNotIn("needs image", out.getvalue())

            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_use_selected(
                agents.Settings(root=tmp), "vision", "off", out=out, err=err
            )
            self.assertEqual(rc, 0, err.getvalue())
            self.assertEqual(err.getvalue(), "")
            self.assertIn("vision.use_selected_model=false\n", self.read_conf(tmp))
            self.assertIn("(no model)", out.getvalue())
            self.assertTrue(out.getvalue().strip().endswith("needs image"))

    def test_use_selected_on_hides_invalid_assignment_and_off_reveals_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "craft=opencode-go/no-such#low\n")
            agents.save_cache(tmp, fixture_payload(), 100.0)
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_use_selected(
                agents.Settings(root=tmp), "craft", "on", out=out, err=err
            )
            self.assertEqual(rc, 0, err.getvalue())
            self.assertEqual(err.getvalue(), "")
            self.assertIn("craft.use_selected_model=true\n", self.read_conf(tmp))

            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_use_selected(
                agents.Settings(root=tmp), "craft", "off", out=out, err=err
            )
            self.assertEqual(rc, 0, err.getvalue())
            self.assertIn(
                "is not a valid model assignment: model 'opencode-go/no-such' is not in the cached catalog.",
                err.getvalue(),
            )

    def test_use_selected_refusals(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            write_file(
                os.path.join(tmp, "agents", "fixed.md"),
                "---\nmode: subagent\nmodel: p/fixed#high\n---\n",
            )
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_use_selected(
                agents.Settings(root=tmp), "fixed", "on", out=out, err=err
            )
            self.assertEqual(rc, 1)
            self.assertIn("fixed model", err.getvalue())
            self.assertEqual(out.getvalue(), "")

            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_use_selected(
                agents.Settings(root=tmp), "ghost", "on", out=out, err=err
            )
            self.assertEqual(rc, 1)
            self.assertIn("unknown agent", err.getvalue())

            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_use_selected(
                agents.Settings(root=tmp), "craft", "maybe", out=out, err=err
            )
            self.assertEqual(rc, 1)
            self.assertIn("'maybe' is not on, off, true or false", err.getvalue())
            self.assertFalse(os.path.exists(os.path.join(tmp, "agents.conf")))

    def test_disable_adds_agent_to_disabled_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "craft=p/model\ndisabled=vision\n")
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_disable(
                agents.Settings(root=tmp), "craft", out=out, err=err
            )
            self.assertEqual(rc, 0, err.getvalue())
            self.assertIn("craft", out.getvalue())
            self.assertIn("off", out.getvalue())
            self.assertIn("disabled=vision,craft\n", self.read_conf(tmp))

    def test_enable_removes_agent_from_disabled_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "vision=p/model\ndisabled=craft,vision\n")
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_enable(
                agents.Settings(root=tmp), "vision", out=out, err=err
            )
            self.assertEqual(rc, 0, err.getvalue())
            self.assertIn("vision", out.getvalue())
            self.assertIn("on", out.getvalue())
            self.assertIn("disabled=craft\n", self.read_conf(tmp))

    def test_enable_already_on_is_harmless(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "craft=p/model\n")
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_enable(
                agents.Settings(root=tmp), "craft", out=out, err=err
            )
            self.assertEqual(rc, 0, err.getvalue())
            self.assertIn("on", out.getvalue())
            self.assertIn("craft=p/model\n", self.read_conf(tmp))

    def test_disable_already_off_is_harmless(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "disabled=craft\n")
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_disable(
                agents.Settings(root=tmp), "craft", out=out, err=err
            )
            self.assertEqual(rc, 0, err.getvalue())
            self.assertIn("off", out.getvalue())
            self.assertIn("disabled=craft\n", self.read_conf(tmp))

    def test_enable_and_disable_create_config_from_example(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_disable(
                agents.Settings(root=tmp), "craft", out=out, err=err
            )
            self.assertEqual(rc, 0, err.getvalue())
            text = self.read_conf(tmp)
            self.assertTrue(text.startswith("# template\n"))
            self.assertIn("disabled=craft\n", text)

    def test_enable_and_disable_unknown_agent_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "disabled=\n")
            for command in [agents.cmd_enable, agents.cmd_disable]:
                with self.subTest(command=command.__name__):
                    out, err = io.StringIO(), io.StringIO()
                    rc = command(
                        agents.Settings(root=tmp), "ghost", out=out, err=err
                    )
                    self.assertEqual(rc, 1)
                    self.assertIn("unknown agent", err.getvalue())
                    self.assertEqual(out.getvalue(), "")

    def test_missing_arguments_exit_with_error_naming_them(self):
        cases = [
            (["set"], "agent"),
            (["set", "craft"], "model"),
            (["mode"], "agent"),
            (["mode", "craft"], "mode"),
            (["use-selected"], "agent"),
            (["use-selected", "craft"], "value"),
            (["enable"], "agent"),
            (["disable"], "agent"),
        ]
        for argv, name in cases:
            with self.subTest(argv=argv):
                err = io.StringIO()
                with redirect_stderr(err), self.assertRaises(SystemExit) as caught:
                    agents.main(argv)
                self.assertNotEqual(caught.exception.code, 0)
                self.assertIn(name, err.getvalue())

    def test_new_commands_accept_config_dir(self):
        parser = agents.build_parser()
        first = parser.parse_args(["--config-dir", "/x", "set", "craft", "p/m"])
        self.assertEqual(first.config_dir, "/x")
        self.assertEqual((first.command, first.agent, first.model), ("set", "craft", "p/m"))
        second = parser.parse_args(["disable", "vision", "--config-dir", "/y"])
        self.assertEqual(second.config_dir, "/y")
        self.assertEqual((second.command, second.agent), ("disable", "vision"))
        third = parser.parse_args(["enable", "insight"])
        self.assertEqual(third.command, "enable")
        self.assertEqual(third.agent, "insight")
        fourth = parser.parse_args(["mode", "craft", "all", "--config-dir", "/z"])
        self.assertEqual(fourth.config_dir, "/z")
        self.assertEqual(
            (fourth.command, fourth.agent, fourth.mode), ("mode", "craft", "all")
        )
        fifth = parser.parse_args(["--config-dir", "/w", "use-selected", "mind", "on"])
        self.assertEqual(fifth.config_dir, "/w")
        self.assertEqual(
            (fifth.command, fifth.agent, fifth.value),
            ("use-selected", "mind", "on"),
        )

    def test_help_lists_mode_and_use_selected_and_names_mode_model_effort(self):
        proc = subprocess.run(
            [sys.executable, os.path.join(REPO_ROOT, "agents.py"), "--help"],
            cwd=REPO_ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("mode", proc.stdout)
        self.assertIn("use-selected", proc.stdout)
        self.assertIn("Configure mode, model and effort", proc.stdout)


class DeployTests(unittest.TestCase):
    def setup_repo(self, tmp, conf="hands=p/org/nested#high\n"):
        write_file(
            os.path.join(tmp, "agents", "hands.md"),
            "---\nmodel: {{MODEL}}\n---\nbody\n",
        )
        write_file(
            os.path.join(tmp, "agents", "vision.md"),
            "---\nmodel: {{MODEL}} # needs: image\n---\nbody\n",
        )
        write_file(
            os.path.join(tmp, "agents", "mind.md"),
            "---\nmode: all\n---\nbody\n",
        )
        write_file(
            os.path.join(tmp, "commands", "start.md"),
            "---\nagent: mind\n---\nstart body\n",
        )
        write_file(
            os.path.join(tmp, "commands", "help.md"),
            "---\nagent: hands\n---\nhelp body\n",
        )
        write_file(os.path.join(tmp, "agents.example"), "# template\n")
        if conf is not None:
            write_file(os.path.join(tmp, "agents.conf"), conf)

    def deploy(self, tmp, config_dir=None, runner=None, opencode="/fake/opencode",
               explicit=False, **kwargs):
        if runner is None:
            def runner(cmd):
                raise AssertionError("opencode must not run")
        out, err = io.StringIO(), io.StringIO()
        config_dir = config_dir or os.path.join(tmp, "config")
        settings = agents.Settings(
            root=tmp,
            config_dir=config_dir,
            config_dir_explicit=explicit,
        )
        rc = agents.cmd_deploy(
            settings, opencode=opencode, runner=runner, out=out, err=err, **kwargs
        )
        return rc, out.getvalue(), err.getvalue(), config_dir

    def read(self, *parts):
        with open(os.path.join(*parts), "r", encoding="utf-8", newline="") as handle:
            return handle.read()

    def test_render_agent_text_is_literal_and_removes_needs_comment(self):
        self.assertEqual(
            agents.render_agent_text(
                "---\nmodel: {{MODEL}} # needs: image\n---\nbody\n",
                "p/org/nested#high",
            ),
            "---\nmodel: p/org/nested#high\n---\nbody\n",
        )
        self.assertEqual(
            agents.render_agent_text("---\nmode: all\n---\nbody\n", None),
            "---\nmode: all\n---\nbody\n",
        )

    def test_deploy_renders_agents_and_commands_and_writes_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "hands=p/org/nested#high\nvision=p/model#low\n")
            rc, out, err, config_dir = self.deploy(tmp)
            self.assertEqual(rc, 0, err)
            self.assertEqual(
                self.read(config_dir, "agents", "hands.md"),
                "---\nmodel: p/org/nested#high\n---\nbody\n",
            )
            self.assertEqual(
                self.read(config_dir, "agents", "vision.md"),
                "---\nmodel: p/model#low\n---\nbody\n",
            )
            self.assertEqual(
                self.read(config_dir, "agents", "mind.md"),
                "---\nmode: all\n---\nbody\n",
            )
            self.assertEqual(
                self.read(config_dir, "commands", "start.md"),
                "---\nagent: mind\n---\nstart body\n",
            )
            self.assertEqual(
                self.read(config_dir, "commands", "help.md"),
                "---\nagent: hands\n---\nhelp body\n",
            )
            self.assertEqual(
                agents.load_manifest(config_dir),
                [
                    "agents/hands.md",
                    "agents/mind.md",
                    "agents/vision.md",
                    "commands/help.md",
                    "commands/start.md",
                ],
            )
            lines = out.splitlines()
            self.assertIn("hands -> p/org/nested#high", lines)
            self.assertIn("mind -> default", lines)
            self.assertIn("vision -> p/model#low", lines)
            self.assertIn("help -> hands", lines)
            self.assertIn("start -> mind", lines)
            self.assertNotIn("restart", out.lower())

    def test_disabled_agent_and_its_command_are_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "hands=p/model\ndisabled=mind\n")
            rc, out, err, config_dir = self.deploy(tmp)
            self.assertEqual(rc, 0, err)
            self.assertFalse(os.path.exists(os.path.join(config_dir, "agents", "mind.md")))
            self.assertFalse(os.path.exists(os.path.join(config_dir, "commands", "start.md")))
            self.assertTrue(os.path.exists(os.path.join(config_dir, "agents", "hands.md")))
            self.assertTrue(os.path.exists(os.path.join(config_dir, "commands", "help.md")))
            self.assertIn("mind -> off", out.splitlines())

            # Deploy with mind on, then off again: the manifest tracks removal.
            write_file(os.path.join(tmp, "agents.conf"), "hands=p/model\n")
            rc, _, err, config_dir = self.deploy(tmp)
            self.assertEqual(rc, 0, err)
            self.assertTrue(os.path.exists(os.path.join(config_dir, "agents", "mind.md")))
            self.assertTrue(os.path.exists(os.path.join(config_dir, "commands", "start.md")))
            write_file(os.path.join(tmp, "agents.conf"), "hands=p/model\ndisabled=mind\n")
            rc, _, err, config_dir = self.deploy(tmp)
            self.assertEqual(rc, 0, err)
            self.assertFalse(os.path.exists(os.path.join(config_dir, "agents", "mind.md")))
            self.assertFalse(os.path.exists(os.path.join(config_dir, "commands", "start.md")))

    def test_ownership_unmanaged_untouched_and_manifest_entry_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "hands=p/model\n")
            config_dir = os.path.join(tmp, "config")
            write_file(os.path.join(config_dir, "agents", "unmanaged.md"), "keep me\n")
            write_file(os.path.join(config_dir, "agents", "old.md"), "stale\n")
            # Same-named source (vision) but not deployed and not in manifest.
            write_file(os.path.join(config_dir, "agents", "vision.md"), "local copy\n")
            agents.save_manifest(config_dir, ["agents/old.md"])

            rc, out, err, _ = self.deploy(tmp, config_dir=config_dir)
            self.assertEqual(rc, 0, err)
            self.assertEqual(self.read(config_dir, "agents", "unmanaged.md"), "keep me\n")
            self.assertEqual(self.read(config_dir, "agents", "vision.md"), "local copy\n")
            self.assertFalse(os.path.exists(os.path.join(config_dir, "agents", "old.md")))
            self.assertEqual(
                agents.load_manifest(config_dir),
                ["agents/hands.md", "agents/mind.md", "commands/help.md", "commands/start.md"],
            )
            self.assertIn("vision -> (no model)", out.splitlines())

    def test_unrelated_files_in_agents_and_commands_survive_every_deploy(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "hands=p/model\n")
            config_dir = os.path.join(tmp, "config")
            write_file(os.path.join(config_dir, "agents", "custom.md"), "keep agent\n")
            write_file(os.path.join(config_dir, "commands", "custom.md"), "keep command\n")

            # No manifest yet.
            rc, _, err, _ = self.deploy(tmp, config_dir=config_dir, timestamp="t1")
            self.assertEqual(rc, 0, err)
            self.assertEqual(self.read(config_dir, "agents", "custom.md"), "keep agent\n")
            self.assertEqual(self.read(config_dir, "commands", "custom.md"), "keep command\n")
            self.assertNotIn(
                "agents/custom.md", agents.load_manifest(config_dir)
            )
            self.assertNotIn(
                "commands/custom.md", agents.load_manifest(config_dir)
            )

            # With a manifest and a removal in progress.
            write_file(os.path.join(tmp, "agents.conf"), "hands=p/model\ndisabled=hands\n")
            rc, _, err, _ = self.deploy(tmp, config_dir=config_dir, timestamp="t2")
            self.assertEqual(rc, 0, err)
            self.assertFalse(os.path.exists(os.path.join(config_dir, "agents", "hands.md")))
            self.assertEqual(self.read(config_dir, "agents", "custom.md"), "keep agent\n")
            self.assertEqual(self.read(config_dir, "commands", "custom.md"), "keep command\n")

    def test_manifest_entries_outside_config_dir_are_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "hands=p/model\n")
            config_dir = os.path.join(tmp, "config")
            outside = os.path.join(tmp, "outside.md")
            write_file(outside, "do not touch\n")
            write_file(os.path.join(config_dir, "agents", "old.md"), "stale\n")
            agents.save_manifest(
                config_dir,
                [
                    "../outside.md",
                    "agents/../../outside.md",
                    outside,
                    "agents/old.md",
                ],
            )

            rc, _, err, _ = self.deploy(tmp, config_dir=config_dir)
            self.assertEqual(rc, 0, err)
            self.assertEqual(self.read(outside), "do not touch\n")
            self.assertFalse(os.path.exists(os.path.join(config_dir, "agents", "old.md")))
            self.assertEqual(
                agents.load_manifest(config_dir),
                [
                    "agents/hands.md",
                    "agents/mind.md",
                    "commands/help.md",
                    "commands/start.md",
                ],
            )

    def test_first_run_backup_copies_same_named_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "hands=p/model\n")
            config_dir = os.path.join(tmp, "config")
            write_file(os.path.join(config_dir, "agents", "hands.md"), "OLD hands\n")
            write_file(os.path.join(config_dir, "commands", "start.md"), "OLD start\n")

            rc, out, err, _ = self.deploy(tmp, config_dir=config_dir, timestamp="20261224-000000")
            self.assertEqual(rc, 0, err)
            backup = os.path.join(tmp, ".tmp", "deploy-backup-20261224-000000")
            self.assertEqual(self.read(backup, "agents", "hands.md"), "OLD hands\n")
            self.assertEqual(self.read(backup, "commands", "start.md"), "OLD start\n")
            self.assertEqual(
                self.read(config_dir, "agents", "hands.md"),
                "---\nmodel: p/model\n---\nbody\n",
            )

            # With the manifest in place, a later deploy makes no backup.
            rc, _, err, _ = self.deploy(tmp, config_dir=config_dir, timestamp="20261224-000001")
            self.assertEqual(rc, 0, err)
            self.assertFalse(
                os.path.exists(os.path.join(tmp, ".tmp", "deploy-backup-20261224-000001"))
            )

    def test_first_run_without_same_named_files_makes_no_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "hands=p/model\n")
            rc, _, err, _ = self.deploy(tmp, timestamp="20261224-000000")
            self.assertEqual(rc, 0, err)
            self.assertFalse(os.path.exists(os.path.join(tmp, ".tmp", "deploy-backup-20261224-000000")))

    def test_manifest_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "hands=p/model\n")
            rc, _, err, config_dir = self.deploy(tmp)
            self.assertEqual(rc, 0, err)
            manifest_file = os.path.join(config_dir, ".opencode-agents.manifest")
            first = self.read(manifest_file)
            rc, _, err, _ = self.deploy(tmp)
            self.assertEqual(rc, 0, err)
            self.assertEqual(self.read(manifest_file), first)
            self.assertEqual(
                agents.load_manifest(config_dir),
                ["agents/hands.md", "agents/mind.md", "commands/help.md", "commands/start.md"],
            )
            self.assertIsNone(agents.load_manifest(os.path.join(tmp, "nowhere")))

    def test_summary_distinguishes_no_model_from_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "hands=p/model\ndisabled=mind\n")
            rc, out, err, _ = self.deploy(tmp)
            self.assertEqual(rc, 0, err)
            lines = out.splitlines()
            self.assertIn("hands -> p/model", lines)
            self.assertIn("vision -> (no model)", lines)
            self.assertIn("mind -> off", lines)
            self.assertIn("start -> off", lines)
            self.assertIn("help -> hands", lines)

    def test_command_without_agent_frontmatter_is_not_deployed(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "hands=p/model\n")
            write_file(
                os.path.join(tmp, "commands", "orphan.md"),
                "---\ndescription: naked command\n---\nbody\n",
            )
            rc, out, err, config_dir = self.deploy(tmp)
            self.assertEqual(rc, 0, err)
            self.assertFalse(os.path.exists(os.path.join(config_dir, "commands", "orphan.md")))
            self.assertIn("orphan -> off", out.splitlines())

    def test_reload_runs_for_default_config_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "hands=p/model\n")
            home = os.path.join(tmp, "home")
            default_dir = os.path.join(home, ".config", "opencode")
            calls = []

            def runner(cmd):
                calls.append(cmd)
                return SimpleNamespace(returncode=0, stdout="", stderr="")

            with mock.patch.dict(os.environ, {"HOME": home}):
                rc, out, err, _ = self.deploy(
                    tmp, config_dir=default_dir, runner=runner, opencode="/fake/opencode"
                )
            self.assertEqual(rc, 0, err)
            self.assertEqual(calls, [["/fake/opencode", "reload"]])
            self.assertIn("Reloaded opencode configuration.", out)
            self.assertNotIn("restart", out.lower())
            self.assertTrue(os.path.exists(os.path.join(default_dir, "agents", "hands.md")))

    def test_explicit_config_dir_never_reloads(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "hands=p/model\n")
            home = os.path.join(tmp, "home")
            default_dir = os.path.join(home, ".config", "opencode")
            with mock.patch.dict(os.environ, {"HOME": home}):
                # Same path as the default, but passed explicitly via --config-dir.
                rc, out, err, _ = self.deploy(
                    tmp, config_dir=default_dir, explicit=True
                )
            self.assertEqual(rc, 0, err)
            self.assertNotIn("Reloaded", out)
            self.assertNotIn("opencode reload", out)

    def test_reload_failure_and_missing_opencode_print_manual_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "hands=p/model\n")
            home = os.path.join(tmp, "home")
            default_dir = os.path.join(home, ".config", "opencode")

            def failing(cmd):
                return SimpleNamespace(returncode=1, stdout="", stderr="boom")

            with mock.patch.dict(os.environ, {"HOME": home}):
                rc, out, err, _ = self.deploy(
                    tmp, config_dir=default_dir, runner=failing, opencode="/fake/opencode"
                )
            self.assertEqual(rc, 0, err)
            self.assertIn("Run: opencode reload", out)
            self.assertNotIn("Reloaded", out)

        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "hands=p/model\n")
            home = os.path.join(tmp, "home")
            default_dir = os.path.join(home, ".config", "opencode")
            with mock.patch.dict(os.environ, {"HOME": home}), mock.patch.object(
                agents, "find_opencode", return_value=None
            ):
                rc, out, err, _ = self.deploy(
                    tmp, config_dir=default_dir, opencode=None
                )
            self.assertEqual(rc, 0, err)
            self.assertIn("Run: opencode reload", out)
            self.assertNotIn("restart", out.lower())

    def test_parser_accepts_deploy_with_config_dir(self):
        parser = agents.build_parser()
        first = parser.parse_args(["deploy", "--config-dir", "/x"])
        self.assertEqual((first.command, first.config_dir), ("deploy", "/x"))
        second = parser.parse_args(["--config-dir", "/y", "deploy"])
        self.assertEqual((second.command, second.config_dir), ("deploy", "/y"))


class InteractiveHelperTests(unittest.TestCase):
    def make_catalog(self):
        def entry(provider, model_id, variants=(), image=True):
            item = {
                "providerID": provider,
                "id": model_id,
                "variants": [{"id": variant} for variant in variants],
            }
            if image is not None:
                item["capabilities"] = {
                    "input": ["text", "image"] if image else ["text"]
                }
            return item

        return agents.parse_catalog(
            {
                "data": [
                    entry("a", "m-image", ["low"], True),
                    entry("a", "m-noimage", ["high"], False),
                    entry("a", "m-unknown", [], None),
                    entry("b", "b-image", ["low", "high"], True),
                    entry("b", "b-noimage", [], False),
                ]
            }
        )

    def test_main_screen_rows_and_refresh_summary(self):
        catalog = agents.parse_catalog(fixture_payload())
        catalog.fetched_at = 1000.0
        hands = agents.Agent(
            name="hands",
            model_shape="placeholder",
            needs_image=False,
            mode="subagent",
        )
        mind = agents.Agent(
            name="mind", model_shape="none", needs_image=False, mode="primary"
        )
        config = agents.Config(
            assignments={"hands": "opencode-go/deepseek-v4.1-flash#low", "mind": ""}
        )
        lines = agents.render_main_screen([hands, mind], config, catalog, now=1120.0)
        text = "\n".join(lines)
        self.assertEqual(lines[0], "OpenCode agents — agent settings")
        self.assertIn("1) hands", text)
        self.assertIn("2) mind", text)
        self.assertIn("subagent", lines[2])
        self.assertIn("primary", lines[3])
        self.assertIn("opencode-go/deepseek-v4.1-flash", text)
        self.assertIn("effort: low", text)
        self.assertIn("uses the model picked in opencode", text)
        self.assertIn(
            "r) refresh models   46 models · 3 providers · fetched 2 min ago", text
        )
        self.assertIn("q) quit", text)

        self.assertEqual(
            agents.format_catalog_summary(None), "models unavailable"
        )

    def test_agent_screen_matches_design_for_managed_agents(self):
        hands = agents.Agent(
            name="hands", model_shape="placeholder", mode="subagent"
        )
        config = agents.Config(assignments={"hands": "p/model#high"})
        lines = agents.render_agent_screen(hands, config)
        self.assertEqual(
            lines,
            [
                "hands — on",
                "  mode     subagent",
                "  model    p/model",
                "  effort   high",
                "",
                "  1) change mode",
                "  2) change model",
                "  3) change effort",
                "  4) use the model picked in opencode: off",
                "  5) turn off everywhere",
                "  6) disable in one repo",
                "  0) back",
            ],
        )

        vision = agents.Agent(
            name="vision", model_shape="placeholder", needs_image=True
        )
        self.assertEqual(
            agents.render_agent_screen(vision, agents.Config()),
            [
                "vision — on",
                "  mode     -",
                "  model    (no model)",
                "  effort   -",
                "",
                "  1) change mode",
                "  2) change model",
                "  3) change effort",
                "  4) use the model picked in opencode: off",
                "  5) turn off everywhere",
                "  6) disable in one repo",
                "  0) back",
            ],
        )

        mind = agents.Agent(name="mind", model_shape="none", mode="primary")
        off_config = agents.Config(disabled=["mind"])
        mind_lines = agents.render_agent_screen(mind, off_config)
        self.assertEqual(mind_lines[0], "mind — off")
        self.assertIn("  mode     primary", mind_lines)
        self.assertIn("  model    uses the model picked in opencode", mind_lines)
        self.assertIn("  effort   -", mind_lines)
        self.assertIn("  4) use the model picked in opencode: on", mind_lines)
        self.assertIn("  5) turn on everywhere", mind_lines)
        self.assertEqual(mind_lines[-1], "  0) back")

    def test_agent_screen_for_fixed_model_has_only_mode_toggle_and_back(self):
        fixed = agents.Agent(
            name="fixed",
            model_shape="fixed",
            model_value="p/fixed#high",
            mode="subagent",
        )
        lines = agents.render_agent_screen(fixed, agents.Config())
        self.assertEqual(
            lines,
            [
                "fixed — on",
                "  mode     subagent",
                "  model    p/fixed",
                "  effort   high",
                "",
                "  1) change mode",
                "  5) turn off everywhere",
                "  6) disable in one repo",
                "  0) back",
            ],
        )
        text = "\n".join(lines)
        for absent in ("change model", "change effort", "use the model picked"):
            self.assertNotIn(absent, text)

    def test_mode_picker_marks_current_and_ends_with_back(self):
        agent = agents.Agent(name="vision", model_shape="placeholder", mode="all")
        lines = agents.render_mode_picker(agent, agents.Config())
        self.assertEqual(
            lines,
            [
                "  1) main agent only    primary",
                "  2) subagent only      subagent",
                "  3) both               all   [current]",
                "  0) back",
            ],
        )
        current_primary = agents.render_mode_picker(
            agent, agents.Config(modes={"vision": "primary"})
        )
        self.assertEqual(
            current_primary,
            [
                "  1) main agent only    primary   [current]",
                "  2) subagent only      subagent",
                "  3) both               all",
                "  0) back",
            ],
        )
        no_mode = agents.render_mode_picker(
            agents.Agent(name="plain", model_shape="none"), agents.Config()
        )
        self.assertNotIn("[current]", "\n".join(no_mode))
        self.assertEqual(no_mode[-1], "  0) back")

    def test_filter_models_and_more_than_30_rule(self):
        catalog = agents.parse_catalog(fixture_payload())
        self.assertEqual(len(agents.filter_models(catalog, "")), 46)
        self.assertEqual(
            len(agents.filter_models(catalog, "deepseek-v4.1-flash")), 3
        )
        self.assertEqual(agents.filter_models(catalog, "no-such-model"), [])
        self.assertEqual(agents.MAX_MODEL_CHOICES, 30)
        model = catalog.providers["opencode-go"][0]
        self.assertFalse(agents.too_many_models([model] * 30))
        self.assertTrue(agents.too_many_models([model] * 31))

    def test_model_picker_order_for_needs_image_and_marks(self):
        catalog = self.make_catalog()
        models = agents.filter_models(catalog, "")
        self.assertEqual(
            [m.id for m in models],
            ["m-image", "m-noimage", "m-unknown", "b-image", "b-noimage"],
        )
        self.assertEqual(
            [m.id for m in agents.order_model_choices(models, False)],
            ["m-image", "m-noimage", "m-unknown", "b-image", "b-noimage"],
        )
        ordered = agents.order_model_choices(models, True)
        self.assertEqual(
            [m.id for m in ordered],
            ["m-image", "b-image", "m-unknown", "m-noimage", "b-noimage"],
        )
        self.assertTrue(all(m.image is True for m in ordered[:2]))

        lines = agents.build_model_choices(ordered, "a/m-image#low")
        text = "\n".join(lines)
        self.assertEqual(lines[0], "a")
        self.assertIn("  1) m-image  [image]  [current]", lines)
        self.assertIn("  2) b-image  [image]", lines)
        self.assertIn("  3) m-unknown  [image?]", lines)
        self.assertIn("  4) m-noimage", lines)
        self.assertIn("b", lines)
        self.assertIn("  5) b-noimage", lines)

    def test_effort_options_are_provider_default_then_variants(self):
        model = agents.Model(
            provider="p", id="m", variants=["low", "high", "max"], image=True
        )
        options = agents.effort_options(model)
        self.assertEqual(options, ["", "low", "high", "max"])
        self.assertEqual(agents.effort_options(None), [""])
        self.assertEqual(
            agents.effort_options(
                agents.Model(provider="p", id="m", variants=[], image=None)
            ),
            [""],
        )
        lines = agents.effort_option_lines(options, "high")
        self.assertEqual(
            lines,
            [
                "  1) provider default",
                "  2) low",
                "  3) high  [current]",
                "  4) max",
            ],
        )

    def test_soft_and_hard_snippets(self):
        self.assertEqual(
            agents.soft_snippet("vision"),
            "# Subagents\n\nDisabled: vision",
        )
        self.assertEqual(
            agents.hard_snippet("vision"),
            '{ "agents": { "vision": { "disabled": true } } }',
        )

    def test_agents_md_new_file(self):
        self.assertEqual(
            agents.add_disabled_to_agents_md("", "vision"),
            "# Subagents\n\nDisabled: vision\n",
        )
        self.assertEqual(
            agents.add_disabled_to_agents_md(None, "vision"),
            "# Subagents\n\nDisabled: vision\n",
        )

    def test_agents_md_existing_file_without_section(self):
        text = "# Workflow\n\nSome rules.\n"
        updated = agents.add_disabled_to_agents_md(text, "vision")
        self.assertEqual(
            updated,
            "# Workflow\n\nSome rules.\n\n# Subagents\n\nDisabled: vision\n",
        )
        self.assertTrue(updated.startswith(text))
        updated_no_newline = agents.add_disabled_to_agents_md(
            "# Workflow\n\nNo trailing newline", "insight"
        )
        self.assertTrue(updated_no_newline.startswith("# Workflow\n\nNo trailing newline\n"))
        self.assertIn("# Subagents\n\nDisabled: insight\n", updated_no_newline)

    def test_agents_md_existing_section_adds_to_disabled_line(self):
        text = (
            "# Workflow\n\nRules.\n\n"
            "# Subagents\n\nDisabled: craft, insight\n\n"
            "# Peak Hours\n\nWindow.\n"
        )
        updated = agents.add_disabled_to_agents_md(text, "vision")
        self.assertEqual(
            updated,
            "# Workflow\n\nRules.\n\n"
            "# Subagents\n\nDisabled: craft, insight, vision\n\n"
            "# Peak Hours\n\nWindow.\n",
        )

        section_without_line = "# Subagents\n\nOther notes.\n"
        updated = agents.add_disabled_to_agents_md(section_without_line, "vision")
        self.assertEqual(
            updated,
            "# Subagents\n\nDisabled: vision\n\nOther notes.\n",
        )

    def test_agents_md_name_already_present_is_unchanged(self):
        text = "# Subagents\n\nDisabled: craft, vision\n"
        self.assertEqual(agents.add_disabled_to_agents_md(text, "vision"), text)
        self.assertEqual(
            agents.add_disabled_to_agents_md(text, "vision").count("vision"), 1
        )

    def test_disable_in_repo_fixture_missing_file_asks_before_creating(self):
        agent = agents.Agent(name="vision", model_shape="placeholder", needs_image=True)
        with tempfile.TemporaryDirectory() as tmp:
            answers = [tmp, "y", "n"]
            prompts = []
            out, err = io.StringIO(), io.StringIO()

            def read(prompt):
                prompts.append(prompt)
                return answers.pop(0)

            agents._ui_disable_in_repo(agent, read, out, err)
            agents_md = os.path.join(tmp, "AGENTS.md")
            self.assertFalse(os.path.exists(agents_md))
            self.assertTrue(any("does not exist" in p for p in prompts))

            answers = [tmp, "y", "y"]
            out, err = io.StringIO(), io.StringIO()
            agents._ui_disable_in_repo(agent, lambda prompt: answers.pop(0), out, err)
            self.assertTrue(os.path.isfile(agents_md))
            with open(agents_md, "r", encoding="utf-8", newline="") as handle:
                self.assertEqual(handle.read(), "# Subagents\n\nDisabled: vision\n")
            output = out.getvalue()
            self.assertIn("Hard switch for this repo", output)
            self.assertIn(".opencode/opencode.jsonc", output)
            self.assertIn(
                '{ "agents": { "vision": { "disabled": true } } }', output
            )

    def test_disable_in_repo_fixture_present_file_twice_does_not_duplicate(self):
        agent = agents.Agent(name="vision", model_shape="placeholder", needs_image=True)
        with tempfile.TemporaryDirectory() as tmp:
            agents_md = os.path.join(tmp, "AGENTS.md")
            with open(agents_md, "w", encoding="utf-8", newline="") as handle:
                handle.write(
                    "# Workflow\n\nRules.\n\n"
                    "# Subagents\n\nDisabled: craft\n\n"
                    "# Peak Hours\n\nWindow.\n"
                )
            out = io.StringIO()
            answers = iter([tmp, "y"])
            agents._ui_disable_in_repo(
                agent,
                lambda prompt: next(answers),
                out,
                io.StringIO(),
            )
            with open(agents_md, "r", encoding="utf-8", newline="") as handle:
                first = handle.read()
            self.assertIn("Disabled: craft, vision\n", first)

            out = io.StringIO()
            answers = iter([tmp, "y"])
            agents._ui_disable_in_repo(
                agent,
                lambda prompt: next(answers),
                out,
                io.StringIO(),
            )
            with open(agents_md, "r", encoding="utf-8", newline="") as handle:
                second = handle.read()
            self.assertEqual(first, second)
            self.assertEqual(second.count("vision"), 1)
            self.assertIn("already disabled", out.getvalue())


class AssignmentWarningTests(unittest.TestCase):
    def setup_repo(self, tmp, conf):
        write_file(
            os.path.join(tmp, "agents", "craft.md"),
            "---\nmodel: {{MODEL}}\n---\nbody\n",
        )
        write_file(
            os.path.join(tmp, "agents", "mind.md"),
            "---\nmode: all\n---\nbody\n",
        )
        write_file(os.path.join(tmp, "agents.example"), "# template\n")
        write_file(os.path.join(tmp, "agents.conf"), conf)

    def test_invalid_syntax_warns_and_still_lists_the_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "craft=x-y\n")
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(
                agents, "fetch_catalog", side_effect=AssertionError("no fetch")
            ):
                rc = agents.cmd_list(
                    agents.Settings(root=tmp), out=out, err=err
                )
            self.assertEqual(rc, 0)
            self.assertIn("craft", out.getvalue())
            self.assertEqual(
                err.getvalue().splitlines(),
                [
                    "Warning: craft: 'x-y' is not a valid model assignment.",
                ],
            )

    def test_unknown_model_against_cached_catalog_names_the_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "craft=opencode-go/no-such#low\n")
            agents.save_cache(tmp, fixture_payload(), 100.0)
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(
                agents, "fetch_catalog", side_effect=AssertionError("no fetch")
            ):
                rc = agents.cmd_list(
                    agents.Settings(root=tmp), out=out, err=err
                )
            self.assertEqual(rc, 0)
            self.assertIn("opencode-go/no-such", out.getvalue())
            self.assertIn("effort: low", out.getvalue())
            self.assertEqual(
                err.getvalue().splitlines(),
                [
                    "Warning: craft: 'opencode-go/no-such#low' is not a valid model assignment: model 'opencode-go/no-such' is not in the cached catalog."
                ],
            )

    def test_unknown_variant_against_cached_catalog_warns(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "craft=opencode-go/deepseek-v4.1-flash#hgh\n")
            agents.save_cache(tmp, fixture_payload(), 100.0)
            err = io.StringIO()
            warnings = agents.warn_invalid_assignments(
                agents.discover_agents(os.path.join(tmp, "agents")),
                agents.load_config(
                    os.path.join(tmp, "agents.conf"), ["craft", "mind"]
                ),
                err,
                agents.load_cache(tmp),
                from_cache=True,
            )
            self.assertEqual(len(warnings), 1)
            self.assertIn("has no variant 'hgh'", warnings[0])
            self.assertIn("cached catalog", warnings[0])
            self.assertEqual(err.getvalue(), warnings[0] + "\n")

    def test_valid_assignment_has_no_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "craft=opencode-go/deepseek-v4.1-flash#low\n")
            agents.save_cache(tmp, fixture_payload(), 100.0)
            out, err = io.StringIO(), io.StringIO()
            rc = agents.cmd_list(agents.Settings(root=tmp), out=out, err=err)
            self.assertEqual(rc, 0)
            self.assertEqual(err.getvalue(), "")
            self.assertIn("opencode-go/deepseek-v4.1-flash", out.getvalue())

    def test_deploy_warns_but_still_writes_bad_assignment_without_fetching(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "craft=not-a-model\n")
            config_dir = os.path.join(tmp, "config")
            out, err = io.StringIO(), io.StringIO()

            def must_not_run(cmd):
                raise AssertionError("opencode must not run")

            with mock.patch.object(
                agents, "fetch_catalog", side_effect=AssertionError("no fetch")
            ):
                rc = agents.cmd_deploy(
                    agents.Settings(
                        root=tmp,
                        config_dir=config_dir,
                        config_dir_explicit=True,
                    ),
                    opencode="/fake/opencode",
                    runner=must_not_run,
                    out=out,
                    err=err,
                )
            self.assertEqual(rc, 0)
            with open(
                os.path.join(config_dir, "agents", "craft.md"),
                "r",
                encoding="utf-8",
            ) as handle:
                self.assertIn("model: not-a-model", handle.read())
            self.assertEqual(
                err.getvalue().splitlines(),
                [
                    "Warning: craft: 'not-a-model' is not a valid model assignment.",
                ],
            )

    def test_deploy_unknown_model_uses_cached_catalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "craft=opencode-go/no-such\n")
            agents.save_cache(tmp, fixture_payload(), 100.0)
            config_dir = os.path.join(tmp, "config")
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(
                agents, "fetch_catalog", side_effect=AssertionError("no fetch")
            ):
                rc = agents.cmd_deploy(
                    agents.Settings(
                        root=tmp,
                        config_dir=config_dir,
                        config_dir_explicit=True,
                    ),
                    opencode="/fake/opencode",
                    runner=lambda cmd: (_ for _ in ()).throw(
                        AssertionError("opencode must not run")
                    ),
                    out=out,
                    err=err,
                )
            self.assertEqual(rc, 0)
            self.assertIn("not in the cached catalog", err.getvalue())
            with open(
                os.path.join(config_dir, "agents", "craft.md"),
                "r",
                encoding="utf-8",
            ) as handle:
                self.assertIn("model: opencode-go/no-such", handle.read())

    def test_both_ui_screens_report_invalid_assignment(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp, "craft=not-a-model\n")
            answers = iter(["1", "0", "q"])
            out, err = io.StringIO(), io.StringIO()
            with mock.patch("subprocess.run", side_effect=AssertionError("no opencode")):
                rc = agents.cmd_ui(
                    agents.Settings(
                        root=tmp,
                        config_dir=os.path.join(tmp, "config"),
                        config_dir_explicit=True,
                    ),
                    fetch=lambda root: agents.parse_catalog(fixture_payload()),
                    out=out,
                    err=err,
                    input_fn=lambda prompt: next(answers),
                )
            self.assertEqual(rc, 0)
            warning = "Warning: craft: 'not-a-model' is not a valid model assignment."
            self.assertGreaterEqual(err.getvalue().count(warning), 2)
            self.assertIn("craft — on", out.getvalue())


class InteractiveLoopTests(unittest.TestCase):
    def setup_repo(self, tmp, conf="hands=opencode-go/deepseek-v4.1-flash\n"):
        write_file(
            os.path.join(tmp, "agents", "hands.md"),
            "---\nmodel: {{MODEL}}\n---\nbody\n",
        )
        write_file(
            os.path.join(tmp, "agents", "mind.md"),
            "---\nmode: all\n---\nbody\n",
        )
        write_file(
            os.path.join(tmp, "commands", "start.md"),
            "---\nagent: mind\n---\nstart body\n",
        )
        write_file(os.path.join(tmp, "agents.example"), "# template\n")
        if conf is not None:
            write_file(os.path.join(tmp, "agents.conf"), conf)

    def scripted(self, answers, on_empty=None, before_prompt=None):
        queue = list(answers)

        def read(prompt):
            if before_prompt is not None:
                before_prompt(prompt)
            if not queue:
                if on_empty is not None:
                    raise on_empty
                raise AssertionError("unexpected prompt '{}'".format(prompt))
            return queue.pop(0)

        return read

    def run_ui(self, tmp, input_fn, config_dir=None):
        config_dir = config_dir or os.path.join(tmp, "config")
        out, err = io.StringIO(), io.StringIO()
        settings = agents.Settings(
            root=tmp,
            config_dir=config_dir,
            config_dir_explicit=True,
        )
        fetch = lambda root: agents.parse_catalog(fixture_payload())
        with mock.patch(
            "subprocess.run", side_effect=AssertionError("opencode must not run")
        ) as run_mock:
            rc = agents.cmd_ui(
                settings,
                fetch=fetch,
                out=out,
                err=err,
                input_fn=input_fn,
            )
        self.assertEqual(run_mock.call_count, 0)
        return rc, out.getvalue(), err.getvalue()

    def read(self, *parts):
        with open(os.path.join(*parts), "r", encoding="utf-8", newline="") as handle:
            return handle.read()

    def setup_agent(self, tmp, name, text):
        write_file(os.path.join(tmp, "agents", name + ".md"), text)

    def test_scripted_mode_change_rewrites_deployed_mode_line_and_warns(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_agent(
                tmp,
                "craft",
                "---\nmode: subagent\ndescription: craft\n"
                "model: {{MODEL}}\n---\ncraft body\n",
            )
            self.setup_agent(tmp, "mind", "---\nmode: primary\n---\nmind body\n")
            write_file(
                os.path.join(tmp, "commands", "start.md"),
                "---\nagent: mind\n---\nstart body\n",
            )
            write_file(os.path.join(tmp, "agents.example"), "# template\n")
            write_file(
                os.path.join(tmp, "agents.conf"),
                "craft=opencode-go/deepseek-v4.1-flash#low\n",
            )
            config_dir = os.path.join(tmp, "config")
            rc, out, err = self.run_ui(
                tmp,
                input_fn=self.scripted(["1", "1", "1", "0", "q"]),
                config_dir=config_dir,
            )
            self.assertEqual(rc, 0, err)
            self.assertIn(
                "Warning: craft is main-agent only: other agents can no longer spawn it.",
                err.splitlines(),
            )
            self.assertEqual(
                self.read(tmp, "agents.conf"),
                "craft=opencode-go/deepseek-v4.1-flash#low\ncraft.mode=primary\n",
            )
            self.assertEqual(
                self.read(config_dir, "agents", "craft.md"),
                "---\nmode: primary\ndescription: craft\n"
                "model: opencode-go/deepseek-v4.1-flash#low\n---\ncraft body\n",
            )
            self.assertIn("Applied.", out)
            blocks = out.split("Applied.\n")
            self.assertEqual(len(blocks), 2)
            self.assertTrue(
                blocks[1].startswith(
                    "craft -> opencode-go/deepseek-v4.1-flash#low\n"
                    "mind -> default\n"
                    "start -> mind\n"
                ),
                blocks[1],
            )
            # The picker marked the current mode and ended with back.
            self.assertIn("  3) both               all", out)
            self.assertIn("  2) subagent only      subagent   [current]", out)
            self.assertIn("  0) back", out)

    def test_scripted_mind_subagent_warning_and_mode_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_agent(tmp, "mind", "---\nmode: primary\n---\nmind body\n")
            write_file(os.path.join(tmp, "agents.example"), "# template\n")
            write_file(os.path.join(tmp, "agents.conf"), "mind.mode=primary\n")
            config_dir = os.path.join(tmp, "config")
            rc, out, err = self.run_ui(
                tmp,
                input_fn=self.scripted(["1", "1", "2", "0", "q"]),
                config_dir=config_dir,
            )
            self.assertEqual(rc, 0, err)
            self.assertIn(
                "Warning: mind is subagent only. /start and /update switch the "
                "session to mind; check that this still works in your opencode.",
                err.splitlines(),
            )
            self.assertEqual(self.read(tmp, "agents.conf"), "mind.mode=subagent\n")
            self.assertEqual(
                self.read(config_dir, "agents", "mind.md"),
                "---\nmode: subagent\n---\nmind body\n",
            )
            self.assertIn("Applied.", out)

    def test_scripted_switch_on_removes_model_line_and_warns_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_agent(
                tmp,
                "vision",
                "---\nmode: all\nmodel: {{MODEL}}  # needs: image\n"
                "---\nvision body\n",
            )
            write_file(os.path.join(tmp, "agents.example"), "# template\n")
            write_file(
                os.path.join(tmp, "agents.conf"),
                "vision=opencode-go/deepseek-v4.1-flash#low\n",
            )
            config_dir = os.path.join(tmp, "config")
            rc, out, err = self.run_ui(
                tmp,
                input_fn=self.scripted(["1", "4", "0", "q"]),
                config_dir=config_dir,
            )
            self.assertEqual(rc, 0, err)
            self.assertIn(
                "Warning: vision needs image input; the model picked in opencode "
                "is not checked.",
                err.splitlines(),
            )
            self.assertEqual(
                self.read(tmp, "agents.conf"),
                "vision=opencode-go/deepseek-v4.1-flash#low\n"
                "vision.use_selected_model=true\n",
            )
            self.assertEqual(
                self.read(config_dir, "agents", "vision.md"),
                "---\nmode: all\n---\nvision body\n",
            )
            self.assertIn("Applied.", out)
            self.assertIn("vision -> default", out)
            # The screen now shows the switch on and the selected-model text.
            self.assertIn("  4) use the model picked in opencode: on", out)
            self.assertIn("  model    uses the model picked in opencode", out)

    def test_scripted_switch_off_removes_agent_and_commands_then_restores(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_agent(tmp, "mind", "---\nmode: all\n---\nmind body\n")
            write_file(
                os.path.join(tmp, "commands", "start.md"),
                "---\nagent: mind\n---\nstart body\n",
            )
            write_file(
                os.path.join(tmp, "commands", "update.md"),
                "---\nagent: mind\n---\nupdate body\n",
            )
            write_file(os.path.join(tmp, "agents.example"), "# template\n")
            write_file(
                os.path.join(tmp, "agents.conf"),
                "mind.use_selected_model=true\n",
            )
            config_dir = os.path.join(tmp, "config")

            out, err = io.StringIO(), io.StringIO()
            with mock.patch(
                "subprocess.run", side_effect=AssertionError("opencode must not run")
            ):
                rc = agents.cmd_deploy(
                    agents.Settings(
                        root=tmp, config_dir=config_dir, config_dir_explicit=True
                    ),
                    opencode="/fake/opencode",
                    runner=lambda cmd: (_ for _ in ()).throw(
                        AssertionError("opencode must not run")
                    ),
                    out=out,
                    err=err,
                )
            self.assertEqual(rc, 0, err.getvalue())
            self.assertEqual(err.getvalue(), "")
            self.assertEqual(
                out.getvalue().splitlines(),
                ["mind -> default", "start -> mind", "update -> mind"],
            )
            expected_manifest = [
                "agents/mind.md",
                "commands/start.md",
                "commands/update.md",
            ]
            for relative in expected_manifest:
                self.assertTrue(
                    os.path.isfile(os.path.join(config_dir, relative)), relative
                )
            self.assertEqual(agents.load_manifest(config_dir), expected_manifest)

            snapshots = []

            def snapshot(prompt):
                snapshots.append(
                    (
                        os.path.isfile(os.path.join(config_dir, "agents", "mind.md")),
                        os.path.isfile(
                            os.path.join(config_dir, "commands", "start.md")
                        ),
                        os.path.isfile(
                            os.path.join(config_dir, "commands", "update.md")
                        ),
                        agents.load_manifest(config_dir),
                        self.read(tmp, "agents.conf"),
                    )
                )

            rc, out, err = self.run_ui(
                tmp,
                input_fn=self.scripted(
                    ["1", "4", "4", "0", "q"], before_prompt=snapshot
                ),
                config_dir=config_dir,
            )
            self.assertEqual(rc, 0, err)
            self.assertEqual(err, "")
            deployed = (
                True,
                True,
                True,
                expected_manifest,
                "mind.use_selected_model=true\n",
            )
            removed = (
                False,
                False,
                False,
                [],
                "mind.use_selected_model=false\n",
            )
            self.assertEqual(
                snapshots, [deployed, deployed, removed, deployed, deployed]
            )
            blocks = out.split("Applied.\n")
            self.assertEqual(len(blocks), 3)
            self.assertTrue(
                blocks[1].startswith(
                    "mind -> (no model)\nstart -> off\nupdate -> off\n"
                ),
                blocks[1],
            )
            self.assertTrue(
                blocks[2].startswith(
                    "mind -> default\nstart -> mind\nupdate -> mind\n"
                ),
                blocks[2],
            )
            # The agent screen after the switch-off deploy shows no model.
            self.assertIn("  model    (no model)\n", blocks[1])
            # After the second 4) the screen shows the selected model again.
            self.assertIn("  model    uses the model picked in opencode\n", blocks[2])

    def test_scripted_choosing_model_turns_switch_off_and_writes_false(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_agent(tmp, "mind", "---\nmode: all\n---\nmind body\n")
            write_file(os.path.join(tmp, "agents.example"), "# template\n")
            write_file(os.path.join(tmp, "agents.conf"), "# template\n")
            config_dir = os.path.join(tmp, "config")
            rc, out, err = self.run_ui(
                tmp,
                input_fn=self.scripted(
                    ["1", "2", "deepseek-v4.1-flash", "2", "0", "q"]
                ),
                config_dir=config_dir,
            )
            self.assertEqual(rc, 0, err)
            self.assertIn(
                "  model    uses the model picked in opencode", out
            )
            self.assertEqual(
                self.read(tmp, "agents.conf"),
                "# template\n"
                "mind=opencode-go/deepseek-v4.1-flash\n"
                "mind.use_selected_model=false\n",
            )
            self.assertEqual(
                self.read(config_dir, "agents", "mind.md"),
                "---\nmodel: opencode-go/deepseek-v4.1-flash\n"
                "mode: all\n---\nmind body\n",
            )
            self.assertIn("Applied.", out)
            self.assertIn("mind -> opencode-go/deepseek-v4.1-flash", out)
            self.assertIn("  4) use the model picked in opencode: off", out)

    def test_scripted_mode_picker_zero_and_enter_go_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_agent(
                tmp,
                "craft",
                "---\nmode: subagent\nmodel: {{MODEL}}\n---\nbody\n",
            )
            write_file(os.path.join(tmp, "agents.example"), "# template\n")
            write_file(
                os.path.join(tmp, "agents.conf"),
                "craft=opencode-go/deepseek-v4.1-flash#low\n",
            )
            rc, out, err = self.run_ui(
                tmp, input_fn=self.scripted(["1", "1", "", "1", "0", "0", "q"])
            )
            self.assertEqual(rc, 0, err)
            self.assertEqual(err, "")
            self.assertNotIn("Applied.", out)
            self.assertEqual(
                self.read(tmp, "agents.conf"),
                "craft=opencode-go/deepseek-v4.1-flash#low\n",
            )
            self.assertEqual(out.count("  1) main agent only    primary"), 2)
            self.assertEqual(out.count("  2) subagent only      subagent"), 2)
            self.assertGreaterEqual(out.count("  0) back"), 2)

    def test_scripted_effort_picker_message_when_no_model_in_use(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_agent(
                tmp,
                "craft",
                "---\nmode: subagent\nmodel: {{MODEL}}\n---\nbody\n",
            )
            self.setup_agent(tmp, "mind", "---\nmode: primary\n---\nbody\n")
            write_file(os.path.join(tmp, "agents.example"), "# template\n")
            write_file(os.path.join(tmp, "agents.conf"), "# template\n")
            rc, out, err = self.run_ui(
                tmp,
                input_fn=self.scripted(["1", "3", "0", "2", "3", "0", "q"]),
            )
            self.assertEqual(rc, 0, err)
            self.assertEqual(err, "")
            switch_on_message = (
                'Turn off "use the model picked in opencode" and assign a model first.'
            )
            switch_off_message = "Assign a model first."
            lines = out.splitlines()
            # craft (first, switch off) gets the plain message; mind (second,
            # switch on by default) gets the one that mentions the switch.
            self.assertEqual(lines.count(switch_off_message), 1)
            self.assertEqual(lines.count(switch_on_message), 1)
            self.assertLess(
                lines.index(switch_off_message),
                lines.index(switch_on_message),
            )
            self.assertNotIn("Applied.", out)
            self.assertEqual(
                self.read(tmp, "agents.conf"), "# template\n"
            )

    def test_scripted_effort_picker_reads_switch_from_saved_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_agent(tmp, "mind", "---\nmode: primary\n---\nbody\n")
            write_file(os.path.join(tmp, "agents.example"), "# template\n")
            write_file(os.path.join(tmp, "agents.conf"), "# template\n")
            rc, out, err = self.run_ui(
                tmp,
                input_fn=self.scripted(["1", "3", "4", "3", "4", "3", "0", "q"]),
            )
            self.assertEqual(rc, 0, err)
            self.assertEqual(err, "")
            switch_on_message = (
                'Turn off "use the model picked in opencode" and assign a model first.'
            )
            switch_off_message = "Assign a model first."
            lines = out.splitlines()
            self.assertEqual(lines.count(switch_on_message), 2)
            self.assertEqual(lines.count(switch_off_message), 1)
            first = lines.index(switch_on_message)
            second = lines.index(switch_off_message)
            last = len(lines) - 1 - lines[::-1].index(switch_on_message)
            self.assertLess(first, second)
            self.assertLess(second, last)
            self.assertEqual(
                self.read(tmp, "agents.conf"),
                "# template\nmind.use_selected_model=true\n",
            )

    def test_scripted_fixed_agent_has_no_model_effort_or_switch_option(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_agent(
                tmp,
                "fixed",
                "---\nmode: subagent\nmodel: p/fixed#high\n---\nfixed body\n",
            )
            write_file(os.path.join(tmp, "agents.example"), "# template\n")
            rc, out, err = self.run_ui(
                tmp, input_fn=self.scripted(["1", "2", "3", "4", "0", "q"])
            )
            self.assertEqual(rc, 0, err)
            for absent in (
                "change model",
                "change effort",
                "use the model picked in opencode",
            ):
                self.assertNotIn(absent, out)
            self.assertIn("  model    p/fixed", out)
            self.assertIn("  effort   high", out)
            self.assertIn("  1) change mode", out)
            self.assertIn("  5) turn off everywhere", out)
            self.assertIn("  6) disable in one repo", out)
            self.assertIn("  0) back", out)
            self.assertEqual(out.count("Unknown choice."), 3)
            self.assertNotIn("Applied.", out)

    def test_eof_at_first_prompt_exits_zero_without_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            rc, out, err = self.run_ui(
                tmp,
                input_fn=self.scripted([], on_empty=EOFError()),
            )
            self.assertEqual(rc, 0)
            self.assertEqual(err, "")
            self.assertNotIn("Traceback", out)
            self.assertIn("OpenCode agents — agent settings", out)

    def test_keyboard_interrupt_at_later_prompt_exits_zero_without_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            rc, out, err = self.run_ui(
                tmp,
                input_fn=self.scripted(["1"], on_empty=KeyboardInterrupt()),
            )
            self.assertEqual(rc, 0)
            self.assertEqual(err, "")
            self.assertNotIn("Traceback", out)
            self.assertIn("hands — on", out)

    def test_agent_menu_unknown_choice_and_disable_in_one_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            repo = os.path.join(tmp, "repo")
            os.makedirs(repo)
            agents_md = os.path.join(repo, "AGENTS.md")
            with open(agents_md, "w", encoding="utf-8", newline="") as handle:
                handle.write("# Workflow\n\nRules.\n")
            rc, out, err = self.run_ui(
                tmp,
                input_fn=self.scripted(
                    ["1", "9", "6", repo, "y", "0", "q"]
                ),
            )
            self.assertEqual(rc, 0, err)
            self.assertEqual(err, "")
            self.assertIn("Unknown choice.", out)
            with open(agents_md, "r", encoding="utf-8", newline="") as handle:
                self.assertIn("Disabled: hands", handle.read())

    def test_scripted_session_with_malformed_manifest_reports_not_deployed(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_agent(
                tmp,
                "craft",
                "---\nmode: subagent\ndescription: craft\n"
                "model: {{MODEL}}\n---\ncraft body\n",
            )
            self.setup_agent(tmp, "mind", "---\nmode: primary\n---\nmind body\n")
            write_file(
                os.path.join(tmp, "commands", "start.md"),
                "---\nagent: mind\n---\nstart body\n",
            )
            write_file(os.path.join(tmp, "agents.example"), "# template\n")
            write_file(
                os.path.join(tmp, "agents.conf"),
                "craft=opencode-go/deepseek-v4.1-flash#low\n",
            )
            config_dir = os.path.join(tmp, "config")
            manifest = os.path.join(config_dir, ".opencode-agents.manifest")
            write_file(manifest, "{}\n")
            rc, out, err = self.run_ui(
                tmp,
                input_fn=self.scripted(["1", "1", "1", "0", "q"]),
                config_dir=config_dir,
            )
            self.assertEqual(rc, 0, err)
            self.assertIn("Saved, but not deployed.", out)
            self.assertNotIn("Applied.", out)
            self.assertIn(
                "Error: manifest {} is not a JSON list of paths".format(manifest),
                err.splitlines(),
            )
            self.assertEqual(
                self.read(tmp, "agents.conf"),
                "craft=opencode-go/deepseek-v4.1-flash#low\ncraft.mode=primary\n",
            )
            self.assertFalse(
                os.path.exists(os.path.join(config_dir, "agents", "craft.md"))
            )
            self.assertEqual(self.read(manifest), "{}\n")

    def test_scripted_session_applies_changes_and_deploys_without_opencode(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.setup_repo(tmp)
            config_dir = os.path.join(tmp, "config")
            snapshots = []

            def read_file(path):
                if not os.path.isfile(path):
                    return None
                with open(path, "r", encoding="utf-8", newline="") as handle:
                    return handle.read()

            def record(prompt):
                if prompt == "> ":
                    snapshots.append(
                        (
                            read_file(os.path.join(tmp, "agents.conf")),
                            read_file(
                                os.path.join(config_dir, "agents", "hands.md")
                            ),
                        )
                    )

            answers = [
                "1",
                "2",
                "opencode-go/deepseek-v4.1-flash",
                "2",
                "3",
                "3",
                "5",
                "5",
                "0",
                "q",
            ]
            rc, out, err = self.run_ui(
                tmp,
                input_fn=self.scripted(answers, before_prompt=record),
                config_dir=config_dir,
            )
            self.assertEqual(rc, 0, err)
            self.assertEqual(err, "")

            initial = ("hands=opencode-go/deepseek-v4.1-flash\n", None)
            after_model = (
                "hands=opencode-go/deepseek-v4.1-flash-fast\n",
                "---\nmodel: opencode-go/deepseek-v4.1-flash-fast\n---\nbody\n",
            )
            after_effort = (
                "hands=opencode-go/deepseek-v4.1-flash-fast#high\n",
                "---\nmodel: opencode-go/deepseek-v4.1-flash-fast#high\n---\nbody\n",
            )
            after_off = (
                "hands=opencode-go/deepseek-v4.1-flash-fast#high\n"
                "disabled=hands\n",
                None,
            )
            after_on = (
                "hands=opencode-go/deepseek-v4.1-flash-fast#high\n"
                "disabled=\n",
                "---\nmodel: opencode-go/deepseek-v4.1-flash-fast#high\n---\nbody\n",
            )
            self.assertEqual(
                snapshots,
                [
                    initial,
                    initial,
                    after_model,
                    after_effort,
                    after_off,
                    after_on,
                    after_on,
                ],
            )

            summaries = [
                "hands -> opencode-go/deepseek-v4.1-flash-fast\n"
                "mind -> default\n"
                "start -> mind\n",
                "hands -> opencode-go/deepseek-v4.1-flash-fast#high\n"
                "mind -> default\n"
                "start -> mind\n",
                "hands -> off\n"
                "mind -> default\n"
                "start -> mind\n",
                "hands -> opencode-go/deepseek-v4.1-flash-fast#high\n"
                "mind -> default\n"
                "start -> mind\n",
            ]
            blocks = out.split("Applied.\n")
            self.assertEqual(len(blocks), 5)
            for block, summary in zip(blocks[1:], summaries):
                self.assertTrue(block.startswith(summary), block[:200])
            self.assertNotIn("Reloaded", out)
            self.assertNotIn("opencode reload", out)


class SampleScreenDocsTests(unittest.TestCase):
    def test_rendered_rows_and_main_screen_match_readmes_and_spec(self):
        agents_list = agents.discover_agents(os.path.join(REPO_ROOT, "agents"))
        config = agents.Config(assignments={"craft": "provider/model"})
        rows = agents.render_agent_rows(agents_list, config)
        self.assertEqual(len(rows), 4)
        vision_row = next(row for row in rows if row.startswith("vision "))
        self.assertTrue(vision_row.startswith("vision   on"))
        catalog = agents.parse_catalog(fixture_payload())
        catalog.fetched_at = 1000.0
        main_screen = "\n".join(
            agents.render_main_screen(agents_list, config, catalog, now=1000.0)
        )
        list_block = "\n".join(rows)
        for name in ("README.md", "README.ru.md"):
            path = os.path.join(REPO_ROOT, name)
            with open(path, "r", encoding="utf-8") as handle:
                text = handle.read()
            self.assertIn(list_block, text, path)
            self.assertIn(main_screen, text, path)
        spec_path = os.path.join(REPO_ROOT, "docs", "SPEC.md")
        with open(spec_path, "r", encoding="utf-8") as handle:
            spec = handle.read()
        self.assertIn(main_screen, spec, spec_path)


class InstallerTests(unittest.TestCase):
    def run_launcher_functions(self, home, path_entries):
        env = dict(os.environ, HOME=home)
        env["PATH"] = os.pathsep.join(path_entries)
        script = (
            'source "$1"\n'
            "install_local_launcher\n"
            'verify_launcher "$HOME/.local/bin/opencode-agents"\n'
        )
        return subprocess.run(
            ["bash", "-c", script, "bash", os.path.join(REPO_ROOT, "install.sh")],
            cwd=home,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    def test_launcher_warns_when_earlier_path_entry_shadows_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = os.path.join(tmp, "home")
            old_dir = os.path.join(tmp, "oldbin")
            new_dir = os.path.join(home, ".local", "bin")
            os.makedirs(home)
            os.makedirs(old_dir)
            old = os.path.join(old_dir, "opencode-agents")
            write_file(old, "#!/bin/bash\necho old\n")
            os.chmod(old, 0o755)
            target = os.path.join(new_dir, "opencode-agents")
            proc = self.run_launcher_functions(
                home, [old_dir, new_dir, "/usr/bin", "/bin"]
            )
            output = proc.stdout + proc.stderr
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(os.path.isfile(target))
            self.assertIn(
                f"Warning: installed {target}, but {old} comes first on the "
                "PATH and shadows the new launcher.",
                proc.stderr,
            )
            self.assertIn(
                f"Remove or rename {old}, or put {new_dir} first in the PATH.",
                proc.stderr,
            )
            self.assertNotIn("Verified", output)

    def test_launcher_verified_when_found_is_installed(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = os.path.join(tmp, "home")
            new_dir = os.path.join(home, ".local", "bin")
            os.makedirs(home)
            target = os.path.join(new_dir, "opencode-agents")
            proc = self.run_launcher_functions(home, [new_dir, "/usr/bin", "/bin"])
            output = proc.stdout + proc.stderr
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn(f"Verified: opencode-agents -> {target}", proc.stdout)
            self.assertNotIn("Warning", output)

    def test_launcher_compares_real_paths(self):
        for label in ("symlink", "dotdot"):
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                home = os.path.join(tmp, "home")
                new_dir = os.path.join(home, ".local", "bin")
                os.makedirs(new_dir)
                if label == "symlink":
                    alias = os.path.join(tmp, "alias")
                    os.symlink(new_dir, alias)
                    path_dir = alias
                else:
                    os.makedirs(os.path.join(tmp, "sub"))
                    path_dir = os.path.join(tmp, "sub", "..", "home", ".local", "bin")
                proc = self.run_launcher_functions(
                    home, [path_dir, "/usr/bin", "/bin"]
                )
                output = proc.stdout + proc.stderr
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertIn("Verified: opencode-agents ->", proc.stdout)
                self.assertNotIn("Warning", output)

    def test_installer_uses_python3_without_executable_bit(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("install.sh", "agents.py"):
                shutil.copy2(
                    os.path.join(REPO_ROOT, name), os.path.join(tmp, name)
                )
            os.chmod(os.path.join(tmp, "agents.py"), 0o644)
            write_file(os.path.join(tmp, "agents.example"), "# template\n")
            write_file(
                os.path.join(tmp, "agents", "mind.md"),
                "---\nmode: all\n---\nbody\n",
            )
            config_dir = os.path.join(tmp, "config")
            home_dir = os.path.join(tmp, "home")
            os.makedirs(home_dir)
            proc = subprocess.run(
                ["bash", os.path.join(tmp, "install.sh"), "--config-dir", config_dir],
                cwd=tmp,
                env=dict(os.environ, HOME=home_dir),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("mind -> default", proc.stdout)
            self.assertIn(
                "No terminal: skipped adding the opencode-agents launcher.",
                proc.stdout,
            )
            self.assertNotIn("Permission denied", proc.stderr)
            self.assertTrue(
                os.path.isfile(os.path.join(config_dir, "agents", "mind.md"))
            )
            self.assertEqual(os.listdir(home_dir), [])


if __name__ == "__main__":
    unittest.main()
