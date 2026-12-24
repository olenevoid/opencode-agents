import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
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
            self.assertTrue(by_name["worker"].assignable)
            self.assertFalse(by_name["worker"].needs_image)
            self.assertTrue(by_name["vision"].assignable)
            self.assertTrue(by_name["vision"].needs_image)
            self.assertFalse(by_name["mind"].assignable)
            self.assertFalse(by_name["mind"].needs_image)


class ConfigTests(unittest.TestCase):
    def test_load_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "agents.conf")
            write_file(
                path,
                "# comment\n"
                "craft=opencode-go/deepseek-v4.1-flash#low\n"
                "vision=\n"
                "disabled=mind,doubt\n"
                "ghost=provider/model\n",
            )
            names = ["craft", "vision", "doubt", "mind"]
            config = agents.load_config(path, names)

            self.assertEqual(
                config.assignments,
                {
                    "craft": "opencode-go/deepseek-v4.1-flash#low",
                    "vision": "",
                    "doubt": "",
                    "mind": "",
                },
            )
            self.assertEqual(config.disabled, ["mind", "doubt"])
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
            names = ["craft", "vision", "mind", "doubt"]
            config = agents.load_config(path, names)
            self.assertEqual(config.unknown_keys, ["custom-key"])

            config.assignments["craft"] = "provider/new#high"
            config.assignments["vision"] = ""
            config.assignments["doubt"] = "provider/z"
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
                "doubt=provider/z\r\n"
            )
            self.assertEqual(saved, expected)

            reloaded = agents.load_config(path, names)
            self.assertEqual(reloaded.assignments["craft"], "provider/new#high")
            self.assertEqual(reloaded.assignments["doubt"], "provider/z")
            self.assertEqual(reloaded.disabled, [])
            self.assertEqual(reloaded.unknown_keys, ["custom-key"])

    def test_save_preserves_missing_disabled_and_no_trailing_newline(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "agents.conf")
            write_file(path, "# note\ncraft=provider/model#low\nvision=")
            names = ["craft", "vision", "doubt"]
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


if __name__ == "__main__":
    unittest.main()
