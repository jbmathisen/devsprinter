"""Tests for /devsprinter:claim (claim.py) against GitHub, with gh and GraphQL faked. No network.

Run: python -m unittest discover -s tests
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "devsprinter"))
import claim  # noqa: E402
import emit  # noqa: E402
import push  # noqa: E402


def issue(assignees=(), comments=(), open_=True):
    return {"state": "OPEN" if open_ else "CLOSED", "title": "x",
            "assignees": {"nodes": [{"login": a} for a in assignees]},
            "comments": {"nodes": [{"author": {"login": a}, "body": b} for a, b in comments]}}


def pulse(actor="erik"):
    return actor, push.render({"actor": actor, "session": "sessA", "task": "#33", "plan_rev": 1,
                               "last_type": "step", "last_ts": emit.now_iso(),
                               "steps": [{"title": "Build", "status": "doing"}]})


class ClaimGitHubTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=self.repo, check=True)
        os.environ["DEVSPRINTER_HOME"] = str(Path(self.tmp.name) / "home")
        self.gh_calls = []
        ctx = {"repo": "a/b", "actor": "maria", "task": None}
        self.patches = [mock.patch.object(claim, "resolve_context", return_value=ctx),
                        mock.patch.object(claim, "gh", side_effect=self.fake_gh)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def fake_gh(self, cwd, *args):
        self.gh_calls.append(args)
        return "123\n" if args[0] == "api" and "-X" not in args else ""

    def marker(self):
        return emit.read_claim(str(self.repo / ".git"))

    def with_issue(self, i):
        return mock.patch.object(claim, "fetch_issue", return_value=i)

    def test_free_issue_is_claimed_and_assigned(self):
        with self.with_issue(issue()):
            code, msg = claim.do_claim(str(self.repo), "33")
        self.assertEqual(code, 0)
        self.assertEqual(self.marker(), "#33")
        self.assertIn(("issue", "edit", "33", "--repo", "a/b", "--add-assignee", "@me"), self.gh_calls)
        self.assertIn("assignee", msg)

    def test_taken_issue_is_refused_without_force(self):
        with self.with_issue(issue(assignees=["erik"], comments=[pulse()])):
            code, msg = claim.do_claim(str(self.repo), "33")
        self.assertEqual(code, claim.TAKEN)
        self.assertIn("taken by @erik", msg)
        self.assertIsNone(self.marker())
        self.assertEqual(self.gh_calls, [])

    def test_force_takes_it_anyway(self):
        with self.with_issue(issue(assignees=["erik"])):
            code, msg = claim.do_claim(str(self.repo), "33", force=True)
        self.assertEqual(code, 0)
        self.assertEqual(self.marker(), "#33")
        self.assertIn("--force", msg)

    def test_closed_issue_is_refused(self):
        with self.with_issue(issue(open_=False)):
            code, _ = claim.do_claim(str(self.repo), "33")
        self.assertEqual(code, claim.TAKEN)
        self.assertIsNone(self.marker())

    def test_already_assigned_to_me_skips_assign(self):
        with self.with_issue(issue(assignees=["Maria"])):
            code, _ = claim.do_claim(str(self.repo), "33")
        self.assertEqual(code, 0)
        self.assertEqual(self.gh_calls, [])

    def test_unreadable_issue_gives_local_claim_with_warning(self):
        with self.with_issue(None):
            code, msg = claim.do_claim(str(self.repo), "33")
        self.assertEqual(code, 0)
        self.assertIn("Local claim only", msg)
        self.assertEqual(self.marker(), "#33")

    def test_release_unassigns_and_deletes_own_comment(self):
        with self.with_issue(issue()):
            claim.do_claim(str(self.repo), "33")
        self.gh_calls.clear()
        code, msg = claim.do_release(str(self.repo))
        self.assertEqual(code, 0)
        self.assertIsNone(self.marker())
        self.assertIn(("issue", "edit", "33", "--repo", "a/b", "--remove-assignee", "@me"), self.gh_calls)
        self.assertIn(("api", "-X", "DELETE", "repos/a/b/issues/comments/123"), self.gh_calls)
        self.assertIn("Removed your Devsprinter comment", msg)


if __name__ == "__main__":
    unittest.main()
