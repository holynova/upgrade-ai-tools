from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "upgrade-ai-tools" / "scripts" / "upgrade_ai_tools.py"


def load_module():
    spec = importlib.util.spec_from_file_location("upgrade_ai_tools", SCRIPT_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load {SCRIPT_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class UpgradeAiToolsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_module()

    def test_parse_js_package_token_handles_parseable_npm_paths(self):
        parse = self.mod.parse_js_package_token

        self.assertEqual(
            parse("/opt/homebrew/lib/node_modules/@anthropic-ai/claude-code"),
            "@anthropic-ai/claude-code",
        )
        self.assertEqual(
            parse("/opt/homebrew/lib/node_modules/@openai/codex"),
            "@openai/codex",
        )
        self.assertEqual(parse("/opt/homebrew/lib"), "")

    def test_parse_js_package_token_handles_tree_output_and_versions(self):
        parse = self.mod.parse_js_package_token

        self.assertEqual(parse("├── @google/gemini-cli@0.49.0"), "@google/gemini-cli")
        self.assertEqual(parse("└── openclaw@2026.4.21"), "openclaw")
        self.assertEqual(parse("notebooklm-cli v0.7.6"), "notebooklm-cli")

    def test_matches_filter_is_case_insensitive_substring_match(self):
        self.assertTrue(self.mod.matches_filter("@OpenAI/Codex", {"codex"}))
        self.assertTrue(self.mod.matches_filter("Claude.app", {"claude"}))
        self.assertFalse(self.mod.matches_filter("Claude.app", {"windsurf"}))
        self.assertTrue(self.mod.matches_filter("anything", set()))

    def test_tool_sets_include_reference_config_values(self):
        self.assertIn("@openai/codex", self.mod.NPM_SCOPED_HINTS)
        self.assertIn("antigravity-ide", self.mod.BREW_AI_CASKS)
        self.assertIn("gemini-cli", self.mod.BREW_AI_FORMULAE)
        self.assertIn("windsurf", self.mod.EXTENSION_HINTS)

    def test_supported_agent_skill_dirs_include_codex_and_windsurf(self):
        paths = {str(path) for path in self.mod.load_supported_agent_skill_dirs()}

        self.assertIn(str(Path.home() / ".codex" / "skills"), paths)
        self.assertIn(str(Path.home() / ".codeium" / "windsurf" / "skills"), paths)

    def test_normalize_platform_accepts_override(self):
        self.assertEqual(self.mod.normalize_platform("windows"), "windows")
        self.assertIn(self.mod.normalize_platform("auto"), {"macos", "windows", "linux", "other"})

    def test_macos_specific_checks_are_skipped_on_windows(self):
        ctx = self.mod.Context(apply=False, only=set(), platform="windows")

        self.mod.detect_homebrew(ctx)
        self.mod.detect_direct_apps(ctx)

        self.assertIn("Skipped Homebrew checks on windows.", ctx.findings)
        self.assertIn("Skipped direct macOS app checks on windows.", ctx.findings)

    def test_windows_checks_are_skipped_on_macos(self):
        ctx = self.mod.Context(apply=False, only=set(), platform="macos")

        self.mod.detect_windows_package_managers(ctx)

        self.assertEqual(ctx.findings, ["Skipped Windows package manager checks on macos."])

    def test_run_skips_mutating_commands_in_dry_run(self):
        ctx = self.mod.Context(apply=False, only=set())

        result = self.mod.run(ctx, "dangerous", ["definitely-not-a-real-command"], mutate=True)

        self.assertTrue(result.skipped)
        self.assertEqual(result.returncode, None)
        self.assertEqual(result.note, "dry run")
        self.assertEqual(ctx.results, [result])

    def test_write_reports_creates_markdown_and_json(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            ctx = self.mod.Context(apply=False, only={"codex"})
            ctx.report_dir = Path(tmpdir)
            ctx.findings.append("npm packages: @openai/codex")
            ctx.results.append(
                self.mod.CommandResult(
                    label="npm upgrade @openai/codex",
                    command=["npm", "install", "-g", "@openai/codex@latest"],
                    returncode=None,
                    skipped=True,
                    note="dry run",
                )
            )

            md_path, json_path = self.mod.write_reports(ctx)

            self.assertTrue(md_path.exists())
            self.assertTrue(json_path.exists())
            self.assertIn("AI Upgrade Report (DRY RUN)", md_path.read_text())
            self.assertIn("@openai/codex", json_path.read_text())

    def test_write_plan_json_contains_only_skipped_mutating_commands(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            ctx = self.mod.Context(apply=False, only={"codex"}, platform="macos")
            ctx.results.append(
                self.mod.CommandResult(
                    label="read only",
                    command=["npm", "list", "-g"],
                    returncode=0,
                )
            )
            ctx.results.append(
                self.mod.CommandResult(
                    label="npm upgrade @openai/codex",
                    command=["npm", "install", "-g", "@openai/codex@latest"],
                    returncode=None,
                    skipped=True,
                    note="dry run",
                )
            )
            plan_path = Path(tmpdir) / "plan.json"

            self.mod.write_plan_json(ctx, plan_path)
            commands = self.mod.load_plan_commands(plan_path)

            self.assertEqual(len(commands), 1)
            self.assertEqual(commands[0]["label"], "npm upgrade @openai/codex")
            self.assertEqual(commands[0]["command"], ["npm", "install", "-g", "@openai/codex@latest"])

    def test_apply_plan_executes_reviewed_commands(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            plan_path = Path(tmpdir) / "plan.json"
            plan_path.write_text(
                """
                {
                  "schema": 1,
                  "commands": [
                    {
                      "label": "python smoke",
                      "command": ["python3", "-c", "print('ok')"]
                    }
                  ]
                }
                """,
                encoding="utf-8",
            )
            ctx = self.mod.Context(apply=True, only=set(), platform="macos")

            self.mod.apply_plan(ctx, plan_path)

            self.assertEqual(ctx.results[0].returncode, 0)
            self.assertIn("ok", ctx.results[0].stdout)


if __name__ == "__main__":
    unittest.main()
