"""Tests for add_to_project.py: copying Devsprinter into a project and updating it.

Run: python -m unittest discover -s tests
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECK = ".github/workflows/devsprinter-prcheck.yml"


class AddToProjectTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True) if sys.version_info >= (3, 10) else \
            tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "my project å"
        self.dir.mkdir()
        self.git("init", "-q")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.dir), "-c", "user.name=t", "-c", "user.email=t@example.com",
                        "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")

    def add(self, *args, folder=None):
        out = subprocess.run([sys.executable, str(ROOT / "add_to_project.py"), str(folder or self.dir), *args],
                             capture_output=True, encoding="utf-8")
        return out.returncode, out.stdout + out.stderr

    def files(self):
        return sorted(p.relative_to(self.dir).as_posix() for p in self.dir.rglob("*")
                      if p.is_file() and ".git" not in p.relative_to(self.dir).parts)

    def test_new_project(self):
        self.assertEqual(self.add()[0], 0)
        self.assertEqual(self.files(), [])  # only shown
        code, out = self.add("--write", "--sprintmaster", "anna")
        self.assertEqual(code, 0, out)
        found = self.files()
        for p in (ROOT / "devsprinter").glob("*.py"):
            self.assertIn(f"devsprinter/{p.name}", found)
        self.assertIn(".github/workflows/devsprinter-board.yml", found)
        self.assertNotIn(CHECK, found)
        self.assertFalse([f for f in found if f.startswith(("tests/", "docs/", "commands/"))])
        team = json.loads((self.dir / ".github/devsprinter.json").read_text(encoding="utf-8"))
        self.assertEqual(team["sprintmasters"], ["anna"])
        agents = (self.dir / "AGENTS.md").read_text(encoding="utf-8")
        self.assertEqual(agents.count("FILL IN"), 3)
        self.assertNotIn("<!--", agents)
        # the copy works on its own
        for script in ("board.py", "prcheck.py", "sprint.py"):
            run = subprocess.run([sys.executable, f"devsprinter/{script}", "--help"], cwd=self.dir, capture_output=True)
            self.assertEqual(run.returncode, 0, run.stderr)
        self.commit()
        self.assertIn("already has this version", self.add()[1])

    def test_update_keeps_what_is_the_projects_own(self):
        own = {"AGENTS.md": b"mine\n", "CLAUDE.md": b"mine too\n", ".github/devsprinter.json": b'{"ready_label": "go"}'}
        (self.dir / ".github").mkdir()
        for name, data in {**own, ".gitignore": b"dist"}.items():
            (self.dir / name).write_bytes(data)
        self.commit()
        self.assertEqual(self.add("--write", "--pr-check")[0], 0)
        self.commit()
        for name in ("devsprinter/board.py", CHECK):
            (self.dir / name).write_bytes(b"old\n")
        self.commit()
        code, out = self.add("--write")
        self.assertEqual((code, out.count("change  ")), (0, 2), out)  # the PR check is updated where it is used
        for name, data in own.items():
            self.assertEqual((self.dir / name).read_bytes(), data)
        self.assertEqual((self.dir / ".gitignore").read_bytes(), b"dist\n__pycache__/\n")

    def test_refuses(self):
        self.add("--write")
        self.commit()
        (self.dir / "devsprinter/board.py").write_bytes(b"my unsaved work")
        code, out = self.add("--write")
        self.assertEqual(code, 1)
        self.assertIn("devsprinter/board.py", out)
        self.assertEqual((self.dir / "devsprinter/board.py").read_bytes(), b"my unsaved work")
        self.assertEqual(self.add("--write", folder=ROOT)[0], 1)
        self.assertEqual(self.add("--write", folder=self.dir.parent)[0], 1)


if __name__ == "__main__":
    unittest.main()
