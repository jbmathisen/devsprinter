"""Tests for the sprint board table (board.py), without network.

Run: python -m unittest discover -s tests
"""
import datetime
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "devsprinter"))
import board  # noqa: E402
import push  # noqa: E402


def ts(minutes_ago: float) -> str:
    t = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=minutes_ago)
    return t.isoformat(timespec="seconds").replace("+00:00", "Z")


def pulse(actor, minutes_ago, steps, rev=1, last="step"):
    body = push.render({"actor": actor, "session": f"s-{actor}", "task": "#x", "plan_rev": rev,
                        "last_type": last, "last_ts": ts(minutes_ago),
                        "steps": [{"title": t, "status": s} for t, s in steps]})
    return {"author": {"login": actor}, "body": body}


def issue(n, title, assignees=(), comments=(), body="", labels=()):
    return {"number": n, "title": title, "body": body, "isPinned": False,
            "assignees": {"nodes": [{"login": a} for a in assignees]},
            "labels": {"nodes": [{"name": lb} for lb in labels]},
            "comments": {"nodes": list(comments)}}


class BoardTest(unittest.TestCase):
    def setUp(self):
        self.issues = [
            issue(33, "Search filter", ["erik"],
                  [pulse("erik", 4, [("Read", "done"), ("Build", "done"), ("Verify", "doing"),
                                      ("Write", "todo"), ("Answer", "todo")])]),
            issue(34, "Scorecard", ["anna"], [pulse("anna", 45, [("Measure", "doing")])]),
            issue(35, "Old one", ["bo"], [pulse("bo", 5 * 60, [("X", "doing")])]),
            issue(36, "Done thing", ["jb"], [pulse("jb", 2, [("A", "done")], last="done")]),
            issue(37, "Only assigned", ["kim"]),
            issue(38, "Free task", labels=["ready", "ui"]),
            dict(issue(1, "Sprint board", body=board.BOARD_MARKER + "\nold"),
                 author={"__typename": "Bot", "login": "github-actions"}),
        ]
        self.text = board.render(self.issues)

    def line(self, needle):
        return next(ln for ln in self.text.splitlines() if needle in ln)

    def test_states(self):
        self.assertIn("🟢 active", self.line("#33"))
        self.assertIn("v1 · 2/5 (25 %)", self.line("#33"))
        self.assertIn("Verify", self.line("#33"))
        self.assertIn("🟡 quiet", self.line("#34"))
        self.assertIn("🔴 stale", self.line("#35"))
        self.assertIn("✅ done", self.line("#36"))
        self.assertIn("⚪ assigned", self.line("#37"))

    def test_free_list_labels_and_board_issue_excluded(self):
        free = self.text.split("### Free")[1]
        self.assertIn("#38 Free task", free)
        self.assertNotIn("#37", free)
        self.assertNotIn("#1 Sprint board", self.text)
        self.assertTrue(self.text.startswith(board.BOARD_MARKER))
        _, free_rows = board.compute(self.issues)
        self.assertEqual(free_rows[0]["labels"], ["ready", "ui"])

    def test_order_active_first_done_last(self):
        order = [ln.split("| #")[1].split()[0] for ln in self.text.splitlines()
                 if ln.startswith("| ") and "| #" in ln]
        self.assertEqual(order, ["33", "34", "37", "35", "36"])

    def test_summary_counts(self):
        self.assertIn("🟢 active 1 · 🟡 quiet 1 · ⚪ assigned 1 · 🔴 stale 1 · ✅ done 1 · free 1", self.text)

    def test_pipe_in_title_is_escaped_and_empty_board(self):
        text = board.render([issue(9, "a|b")])
        self.assertIn("#9 a\\|b", text)
        self.assertIn("Nobody is working on anything right now", text)
        self.assertEqual(text.splitlines()[2], "free 1")  # no leading " · "


class ForgedBoardTest(unittest.TestCase):
    """Anyone can open an issue that starts with the board marker. Only the Action's or the
    team's board counts: a stranger's is neither updated, pinned, nor its state trusted."""

    def test_stranger_board_is_ignored(self):
        import json
        state = {"v": 1, "events": [], "rows": {}, "seen": []}
        fake = dict(issue(99, "Hi", body=board.BOARD_MARKER + "\n<!-- devsprinter-state "
                          + json.dumps(state) + " -->"),
                    author={"__typename": "User", "login": "mallory"}, authorAssociation="NONE")
        real = dict(issue(1, "Sprint board", body=board.BOARD_MARKER + "\n<!-- devsprinter-state "
                          + json.dumps({"v": 1, "events": [], "rows": {}, "seen": ["C1"]}) + " -->"),
                    author={"__typename": "Bot", "login": "github-actions"}, authorAssociation="NONE")
        ready = issue(8, "Task", comments=[{"id": "C1", "createdAt": ts(60), "authorAssociation": "OWNER",
                                             "author": {"__typename": "User", "login": "owner"}, "body": "/ready"}])
        issues = [fake, real, ready]  # GitHub lists the most recently updated first
        self.assertFalse(board.is_board(fake))
        self.assertTrue(board.is_board(real))
        self.assertTrue(board.is_board(dict(fake, author={"login": "anna"}, authorAssociation="MEMBER")))
        self.assertEqual(board.todo(issues, {"sprintmasters": ["owner"]}), [])  # no replay of old commands
        calls = []
        real_gh, board.gh = board.gh, lambda *a, body=None: calls.append(a) or ""
        try:
            board.publish("o/r", issues, "BODY")
        finally:
            board.gh = real_gh
        self.assertEqual(calls[0][:3], ("issue", "edit", "1"))
        self.assertNotIn("99", [c[2] for c in calls])


class HostileTextTest(unittest.TestCase):
    """Anyone can write an issue or a comment: neither may break the board or act through it."""

    def issue(self, title="T", body=""):
        return {"number": 5, "title": title, "body": "", "assignees": {"nodes": []}, "labels": {"nodes": []},
                "comments": {"nodes": [{"id": "C", "createdAt": "2026-12-01T00:00:00Z", "body": body,
                                        "author": {"__typename": "User", "login": "eve"}}]}}

    def test_no_comment_can_crash_the_board(self):
        values = ([], {}, [[1]], None, True, -5, 1e400, "x", "\\u0000")
        fields = ("session", "plan_rev", "done", "total", "milestone", "current", "ts", "type", "since")
        blobs = [json.dumps({f: v}) for f in fields for v in values] + ['{"a":' + "[" * 30000 + "}", "{}", "{oops}"]
        for blob in blobs:
            body = f"<!-- devsprinter actor=eve -->\n<!-- devsprinter-data {blob} -->"
            text, _, _ = board.build([self.issue(body=body)])
            self.assertIn("#5 T", text, blob[:60])

    def test_titles_are_plain_text(self):
        title = "<!-- <img src=x> @victim [pay](https://evil.example) `x` a|b"
        for body in ("", "/claim"):
            text, _, _ = board.build([self.issue(title, body)])
            shown = board.STATE_RE.sub("", text).replace(board.BOARD_MARKER, "")
            for bad in ("<!--", "<img", "@victim", "a|b"):
                self.assertNotIn(bad, shown)
            self.assertNotRegex(shown, r"(?<!\\)\[pay\]")


if __name__ == "__main__":
    unittest.main()
