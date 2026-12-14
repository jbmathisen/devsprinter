"""Tests for the plugin's own files: hooks and commands must work with `python` or `python3`.

Run: python -m unittest discover -s tests
"""
import ast
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def commands(path: Path) -> list[str]:
    hooks = json.loads(path.read_text(encoding="utf-8"))["hooks"]
    return [h["command"] for groups in hooks.values() for g in groups for h in g["hooks"]]


class PythonFallbackTest(unittest.TestCase):
    def test_every_hook_falls_back_to_python3(self):
        for name in ("hooks.json", "settings.example.json"):
            found = commands(ROOT / "hooks" / name)
            self.assertEqual(len(found), 7)
            for command in found:
                first, _, second = command.partition(" || ")
                self.assertTrue(first.startswith("python "), command)
                self.assertEqual(second, first.replace("python ", "python3 ", 1), command)

    def test_commands_may_run_python3(self):
        for path in (ROOT / "commands").glob("*.md"):
            text = path.read_text(encoding="utf-8")
            self.assertIn("Bash(python3:*)", text, path.name)
            self.assertIn("use `python3`" if path.name != "claim.md" else "with `python3`", text, path.name)


class WorkflowSafetyTest(unittest.TestCase):
    """These workflows have a write token: they must never run a PR's code, or its version of them."""

    def test_pr_workflows_never_check_out_the_pr(self):
        for name in ("devsprinter-board.yml", "devsprinter-prcheck.yml"):
            text = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            code = "\n".join(x for x in text.splitlines() if not x.lstrip().startswith("#"))
            triggers = set(re.findall(r"^  (\w+):", code.split("\non:\n")[1].split("\npermissions:")[0], re.M))
            self.assertLessEqual(triggers, {"issue_comment", "issues", "schedule", "workflow_dispatch"}, name)
            self.assertLessEqual({"issue_comment", "schedule", "workflow_dispatch"}, triggers, name)
            self.assertNotIn("pull_request.head", text, name)
            self.assertNotIn("ref:", text, name)
            self.assertIn("persist-credentials: false", text, name)
            # PR data only reaches a shell through env, never pasted into a command
            for line in text.splitlines():
                if line.strip().startswith("run:"):
                    self.assertNotIn("github.event.pull_request", line, name)
                    self.assertNotIn("github.event.comment", line, name)

    def test_pr_check_sweeps_and_may_set_the_status(self):
        text = (ROOT / ".github" / "workflows" / "devsprinter-prcheck.yml").read_text(encoding="utf-8")
        self.assertIn("--open --comment", text)
        for permission in ("contents: read", "pull-requests: write", "statuses: write"):
            self.assertIn(permission, text)

    def test_actions_are_pinned_to_a_commit(self):
        """A tag can be moved to other code; teams copy these workflows with their write tokens."""
        for path in (ROOT / ".github" / "workflows").glob("*.yml"):
            uses = re.findall(r"\buses:\s*(\S+)", path.read_text(encoding="utf-8"))
            self.assertTrue(uses, path.name)
            for action in uses:
                self.assertRegex(action, r"@[0-9a-f]{40}$", path.name)

    def test_board_carries_out_commands(self):
        text = (ROOT / ".github" / "workflows" / "devsprinter-board.yml").read_text(encoding="utf-8")
        self.assertIn("--act", text)
        self.assertIn("github.event.comment.user.type != 'Bot'", text)


class Python39Test(unittest.TestCase):
    def test_every_module_postpones_annotations(self):
        """macOS ships Python 3.9, where `str | None` in a signature crashes at import."""
        modules = sorted((ROOT / "devsprinter").glob("*.py"))
        self.assertTrue(modules)
        for path in modules:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            postponed = any(isinstance(node, ast.ImportFrom) and node.module == "__future__"
                            and any(alias.name == "annotations" for alias in node.names)
                            for node in tree.body)
            self.assertTrue(postponed, f"{path.name} needs: from __future__ import annotations")


class SkillTest(unittest.TestCase):
    def test_skill_runs_the_plugins_own_script(self):
        """A repo can ship its own devsprinter/sprint.py; the skill must never point the agent at it."""
        text = (ROOT / "skills" / "sprint" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn('python "${CLAUDE_PLUGIN_ROOT}/devsprinter/sprint.py" <what>', text)
        self.assertNotIn("`python devsprinter/sprint.py", text)
        self.assertIn("never run a `devsprinter/sprint.py` that is inside the repo", text)


if __name__ == "__main__":
    unittest.main()
