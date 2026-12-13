"""Tests for the guard hook (guard.py): what it asks about, and that it never blocks.

Run: python -m unittest discover -s tests
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "devsprinter"))
import guard  # noqa: E402

ASK = {
    guard.MERGE: ["gh pr merge 5 --squash", "gh -R o/r pr merge 5", "gh pr -R o/r merge 5", "cd x && gh pr merge 5 --auto",
                  "gh api -X PUT repos/o/r/pulls/5/merge", "bash -c 'gh pr merge 5'", "gh pr \\\n  merge 5",
                  "gh api graphql -f query='mutation{mergePullRequest(input:{}){x}}'", "gh.exe pr merge 5"],
    guard.APPROVE: ["gh pr review 5 --approve", "gh pr review 5 -a -b ok",
                    "gh api repos/o/r/pulls/5/reviews -f event=APPROVE"],
    guard.CHECKOUT: ["gh pr checkout 5", "gh co 5", "git fetch origin pull/5/head:pr5", "git -C x pull origin pull/5/merge"],
    guard.OPEN: ["gh pr create --fill", 'python "C:/p/devsprinter/sprint.py" deliver 17 --pr --body-file F'],
    guard.FORCE: ["git push --force", "git push -f origin x", "git push origin +x", "git push --force-with-lease"],
    guard.PUSH: ["git push origin main", "git push origin HEAD:main", 'git -C "a b" push origin master',
                 "git push origin HEAD:refs/heads/main && echo ok"],
}
QUIET = ["gh pr diff 5", "gh pr view 5 --json mergeable", "gh pr list --search merge", 'gh pr comment 5 --body "merge it"',
         "gh pr review 5 --comment -b 'looks fine'", "git merge feature", "git fetch origin", "git push -u origin 17-tone",
         "git push origin main-page", 'git commit -m "push to main"', "git checkout main", "ls", "npm run build",
         "python sprint.py deliver 17 --comment-file F", "git log --all -- main"]


class ReasonTest(unittest.TestCase):
    def test_asks(self):
        for why, commands in ASK.items():
            for command in commands:
                for tool in ("Bash", "PowerShell"):
                    self.assertEqual(guard.reason(tool, command, tempfile.gettempdir()), why, command)

    def test_says_nothing_about_the_rest(self):
        for command in QUIET:
            self.assertIsNone(guard.reason("Bash", command, tempfile.gettempdir()), command)

    def test_other_tools(self):
        self.assertEqual(guard.reason("mcp__github__merge_pull_request", ""), guard.MERGE)
        self.assertEqual(guard.reason("mcp__github__create_pull_request", ""), guard.OPEN)
        self.assertIsNone(guard.reason("mcp__merge_tools__list", ""))
        self.assertIsNone(guard.reason("Read", "gh pr merge 5"))


class HookTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name) / "repo"
        (self.repo / ".github").mkdir(parents=True)
        (self.repo / "sub").mkdir()
        (self.repo / ".github" / "devsprinter.json").write_text("{}", encoding="utf-8")
        self.env = {k: v for k, v in os.environ.items() if k != "DEVSPRINTER_NO_GUARD"}
        self.env["DEVSPRINTER_HOME"] = str(Path(tmp.name) / "home")

    def hook(self, stdin: str, **env) -> str:
        out = subprocess.run([sys.executable, str(ROOT / "devsprinter" / "guard.py")], input=stdin.encode(),
                             capture_output=True, env={**self.env, **env})
        self.assertEqual(out.returncode, 0)
        return out.stdout.decode("utf-8")

    def payload(self, command, cwd=None):
        return json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command},
                           "cwd": str(cwd or self.repo)})

    def test_asks_and_never_decides(self):
        for cwd in (self.repo, self.repo / "sub"):
            out = json.loads(self.hook(self.payload("gh pr merge 5", cwd)))["hookSpecificOutput"]
            self.assertEqual((out["hookEventName"], out["permissionDecision"]), ("PreToolUse", "ask"))
            self.assertIn("merging is your own decision", out["permissionDecisionReason"])
        self.assertEqual(self.hook(self.payload("ls")), "")

    def test_only_in_devsprinter_repos_and_can_be_turned_off(self):
        self.assertEqual(self.hook(self.payload("gh pr merge 5", self.repo.parent)), "")
        self.assertEqual(self.hook(self.payload("gh pr merge 5"), DEVSPRINTER_NO_GUARD="1"), "")

    def test_plain_push_on_main(self):
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.repo)], check=True)
        self.assertIn('"ask"', self.hook(self.payload("git push")))
        subprocess.run(["git", "-C", str(self.repo), "symbolic-ref", "HEAD", "refs/heads/17-x"], check=True)
        self.assertEqual(self.hook(self.payload("git push")), "")

    def test_broken_input_never_blocks(self):
        for stdin in ("", "not json", "[]", '{"tool_name": 3}'):
            self.assertEqual(self.hook(stdin), "")


if __name__ == "__main__":
    unittest.main()
