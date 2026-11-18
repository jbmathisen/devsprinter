"""Tests for the plugin's own files: hooks and commands must work with `python` or `python3`.

Run: python -m unittest discover -s tests
"""
import ast
import json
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
            self.assertEqual(len(found), 6)
            for command in found:
                first, _, second = command.partition(" || ")
                self.assertTrue(first.startswith("python "), command)
                self.assertEqual(second, first.replace("python ", "python3 ", 1), command)

    def test_commands_may_run_python3(self):
        for path in (ROOT / "commands").glob("*.md"):
            text = path.read_text(encoding="utf-8")
            self.assertIn("Bash(python3:*)", text, path.name)
            self.assertIn("use `python3`" if path.name != "claim.md" else "with `python3`", text, path.name)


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


if __name__ == "__main__":
    unittest.main()
