"""Tests for comment commands (commands.py) and how the board uses them and open PRs.

Run: python -m unittest discover -s tests
"""
import datetime
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "devsprinter"))
import board  # noqa: E402
import commands  # noqa: E402

N = 0


def ts(minutes_ago: float) -> str:
    t = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=minutes_ago)
    return t.isoformat(timespec="seconds").replace("+00:00", "Z")


def c(who, body, minutes_ago=5, assoc="NONE", bot=False):
    global N
    N += 1
    return {"id": f"IC_{N}", "createdAt": ts(minutes_ago), "authorAssociation": assoc, "body": body,
            "author": {"login": who, "__typename": "Bot" if bot else "User"}}


def issue(n, title="Task", comments=(), assignees=(), labels=(), prs=()):
    return {"number": n, "title": title, "body": "", "isPinned": False,
            "assignees": {"nodes": [{"login": a} for a in assignees]},
            "labels": {"nodes": [{"name": lb} for lb in labels]},
            "comments": {"nodes": list(comments)}, "prs": list(prs)}


def pr(n, author, draft=False, decision=None):
    return {"number": n, "isDraft": draft, "reviewDecision": decision, "author": {"login": author}}


BOARD = {"number": 1, "title": "Sprint board", "body": board.BOARD_MARKER + "\n", "author": {"__typename": "Bot", "login": "github-actions"}, "authorAssociation": "NONE", "isPinned": True,
         "assignees": {"nodes": []}, "labels": {"nodes": []}, "comments": {"nodes": []}}


class ParseTest(unittest.TestCase):
    def test_lines(self):
        self.assertEqual(commands.parse("/claim"), [("claim", "")])
        self.assertEqual(commands.parse("Hej!\n  /CLAIM – I'll start tonight"), [("claim", "– I'll start tonight")])
        self.assertEqual(commands.parse("/waiting @Anna-B on the wording"), [("waiting", "@Anna-B on the wording")])
        self.assertEqual(commands.parse("I will /claim this later"), [])  # not at the start of a line
        self.assertEqual(commands.parse("```\n/claim\n```"), [])  # code blocks are examples
        self.assertEqual(commands.parse("/claimed it"), [])  # whole words only
        self.assertEqual(len(commands.parse("/join\n/done\n/back\n/release")), commands.MAX_COMMANDS)
        self.assertEqual(len(commands.parse("/waiting " + "x" * 100)[0][1]), 40)

    def test_target(self):
        self.assertEqual(commands.target("@jb please"), {"user": "jb"})
        self.assertEqual(commands.target("#12"), {"issue": 12})
        self.assertEqual(commands.target("the board"), {"text": "the board"})
        self.assertEqual(commands.target(""), {"text": "someone"})


class FoldTest(unittest.TestCase):
    def fold(self, comments, **kw):
        return commands.fold(issue(5, comments=comments, **{k: v for k, v in kw.items() if k in ("assignees", "labels")}),
                             kw.get("masters", ["jb"]), kw.get("who", "anyone"))

    def test_claim_and_refuse(self):
        f = self.fold([c("anna", "/claim"), c("bo", "/claim")])
        self.assertEqual(list(f["people"]), ["anna"])
        self.assertEqual([(a["do"], a.get("who"), a.get("text")) for a in f["actions"]],
                         [("assign", "anna", None), ("reply", "bo", "taken")])
        self.assertEqual(f["actions"][1]["holders"], ["anna"])
        self.assertIn("/join", commands.reply_text(f["actions"][1], ["jb"]))

    def test_claim_on_assigned_issue_is_refused(self):
        f = self.fold([c("anna", "/claim")], assignees=["kim"])
        self.assertEqual(f["people"], {})
        self.assertEqual(f["actions"][0]["text"], "taken")

    def test_join_release_done(self):
        f = self.fold([c("anna", "/claim", 50), c("bo", "/join", 40), c("anna", "/release", 30),
                       c("bo", "/done", 20)])
        self.assertEqual(list(f["people"]), ["bo"])
        self.assertTrue(f["people"]["bo"]["done"])
        self.assertEqual([a["do"] for a in f["actions"]], ["assign", "assign", "unassign"])

    def test_only_sprintmaster_releases_others(self):
        f = self.fold([c("anna", "/claim"), c("bo", "/release @anna"), c("jb", "/release @anna")])
        self.assertEqual(f["people"], {})
        self.assertEqual([(a["do"], a["who"]) for a in f["actions"]], [("assign", "anna"), ("unassign", "anna")])

    def test_waiting_ends_when_the_awaited_person_answers(self):
        f = self.fold([c("anna", "/claim"), c("anna", "/waiting @jb on the wording")])
        self.assertEqual(f["people"]["anna"]["waiting"], {"user": "jb"})
        f = self.fold([c("anna", "/claim"), c("anna", "/waiting @jb"), c("jb", "Use version 2.")])
        self.assertIsNone(f["people"]["anna"]["waiting"])
        f = self.fold([c("anna", "/claim"), c("anna", "/waiting the board"), c("anna", "/back")])
        self.assertIsNone(f["people"]["anna"]["waiting"])

    def test_commands_only_count_for_people_on_the_task(self):
        f = self.fold([c("bo", "/done"), c("bo", "/waiting @jb")])
        self.assertEqual(f["people"], {})

    def test_ready_only_for_sprintmasters(self):
        f = self.fold([c("bo", "/ready"), c("jb", "/ready")])
        self.assertEqual([(a["do"], a.get("text") or a.get("label")) for a in f["actions"]],
                         [("reply", "not-master"), ("label", "ready")])
        f = self.fold([c("jb", "/ready")], labels=["ready"])
        self.assertEqual(f["actions"], [])

    def test_bots_are_ignored(self):
        f = self.fold([c("github-actions", "/claim", bot=True), c("x[bot]", "/claim")])
        self.assertEqual(f["people"], {})
        self.assertEqual(f["actions"], [])

    def test_collaborators_only(self):
        f = self.fold([c("stranger", "/claim", assoc="CONTRIBUTOR"), c("anna", "/claim", assoc="COLLABORATOR")],
                      who="collaborators")
        self.assertEqual(list(f["people"]), ["anna"])
        self.assertEqual(f["actions"][0]["text"], "collaborators")

    def test_reply_text_has_only_logins(self):
        for kind in ("taken", "not-master", "collaborators"):
            text = commands.reply_text({"who": "bo", "text": kind, "holders": ["anna"]}, ["jb"])
            self.assertTrue(text.startswith("@bo "))
            self.assertNotIn("<", text)


class BoardOpenSprintTest(unittest.TestCase):
    TEAM = {"ready_label": "ready", "waiting_labels": {"styrelsen": "the board"}, "claim_stale_hours": 72}

    def text(self, issues):
        return board.render(issues, team=self.TEAM, masters=["jb"])

    def line(self, text, needle):
        return next(ln for ln in text.splitlines() if needle in ln)

    def test_states_from_commands_and_prs(self):
        t = self.text([
            BOARD,
            issue(13, "Quotes", [c("anna", "/claim")]),
            issue(14, "Review A", [c("anna", "/claim"), c("bo", "/join"), c("bo", "/waiting @jb")]),
            issue(15, "Review B", [c("cy", "/claim", 5 * 24 * 60)]),
            issue(16, "Tone", prs=[pr(30, "dee")]),
            issue(17, "Facts", prs=[pr(31, "eve", decision="CHANGES_REQUESTED")]),
            issue(18, "Draft", prs=[pr(32, "fay", draft=True)]),
            issue(19, "Done", [c("gus", "/claim", 60), c("gus", "/done")]),
        ])
        self.assertIn("🙋 claimed", self.line(t, "#13"))
        self.assertIn("⏳ waiting", self.line(t, "@bo"))
        self.assertIn("waiting on @jb", self.line(t, "@bo"))
        self.assertIn("🔴 stale", self.line(t, "#15"))
        self.assertIn("👀 in review", self.line(t, "#16"))
        self.assertIn("PR #30 · waiting on @jb", self.line(t, "#16"))
        self.assertIn("waiting on @eve", self.line(t, "#17"))
        self.assertIn("draft PR #32", self.line(t, "#18"))
        self.assertIn("✅ done", self.line(t, "#19"))
        self.assertIn("### Free (0)", t)

    def test_free_is_grouped(self):
        t = self.text([BOARD, issue(2, "Pick a sentence", labels=["styrelsen"]),
                       issue(3, "Review C", labels=["ready"]), issue(4, "Later")])
        self.assertIn("### Free to take (1)\n- #3 Review C", t)
        self.assertIn("### Not ready yet (1)\n- #4 Later", t)
        self.assertIn("### Waiting on a decision (1)\n- #2 Pick a sentence · waiting on the board", t)
        self.assertIn("write <code>/claim</code> in the issue", t)

    def test_waiting_on_a_closed_issue_ends(self):
        t = self.text([BOARD, issue(2, "Pick a sentence", labels=["styrelsen"]),
                       issue(21, "Posts", [c("anna", "/claim"), c("anna", "/waiting #2")]),
                       issue(22, "Other", [c("bo", "/claim"), c("bo", "/waiting #99")])])
        self.assertIn("⏳ waiting", self.line(t, "#21"))  # #2 is open
        self.assertIn("🙋 claimed", self.line(t, "#22"))  # #99 is not open any more

    def test_link_prs(self):
        issues = [issue(5), issue(6)]
        for i in issues:
            del i["prs"]
        board.link_prs(issues, [{"number": 9, "closingIssuesReferences": {"nodes": [{"number": 6}, {"number": 77}]}}])
        self.assertNotIn("prs", issues[0])
        self.assertEqual(issues[1]["prs"][0]["number"], 9)

    def test_actions_run_once(self):
        claim = c("anna", "/claim")
        issues = [dict(BOARD), issue(13, comments=[claim])]
        # A board from before commands existed: old comments are not replayed
        self.assertEqual(board.todo(issues, self.TEAM, ["jb"]), [])
        _, state, _ = board.build(issues, team=self.TEAM, masters=["jb"])
        self.assertIn(claim["id"], state["seen"])
        # A new command after that is carried out, once
        later = c("bo", "/claim")
        issues[1]["comments"]["nodes"].append(later)
        todo = board.todo(issues, self.TEAM, ["jb"], prev=state)
        self.assertEqual([(n, a["do"], a["who"]) for n, a in todo], [(13, "reply", "bo")])
        _, state2, _ = board.build(issues, team=self.TEAM, masters=["jb"], fallback=state)
        self.assertEqual(board.todo(issues, self.TEAM, ["jb"], prev=state2), [])

    def test_act_calls_gh(self):
        calls = []
        real = board.gh
        board.gh = lambda *a, body=None: calls.append((a, body)) or "ok"
        try:
            log = board.act("o/r", [(13, {"do": "assign", "who": "anna", "comment": "x"}),
                                    (13, {"do": "reply", "who": "bo", "text": "taken", "holders": ["anna"],
                                          "comment": "y"}),
                                    (3, {"do": "label", "label": "ready", "comment": "z"})], ["jb"])
        finally:
            board.gh = real
        self.assertEqual(calls[0][0], ("issue", "edit", "13", "--repo", "o/r", "--add-assignee", "anna"))
        self.assertEqual(calls[1][0][:3], ("issue", "comment", "13"))
        self.assertTrue(calls[1][1].startswith(board.REPLY_MARKER))
        self.assertEqual(calls[2][0][-2:], ("--add-label", "ready"))
        self.assertEqual(log, ["#13 assign anna", "#13 reply bo", "#3 label"])


class ReplayTest(unittest.TestCase):
    """A command is carried out once, also when there are more than the state can remember."""

    def run_board(self, issues, prev):
        todo = board.todo(issues, {}, ["jb"], prev=prev)
        _, state, _ = board.build(issues, fallback=prev, masters=["jb"])
        return todo, state

    def test_a_flood_never_brings_an_old_ready_back(self):
        start = {"v": 1, "rows": {}, "events": [], "seen": []}
        ready = issue(2, comments=[c("jb", "/ready", 900)])
        todo, state = self.run_board([ready], start)
        self.assertEqual([a["do"] for _, a in todo], ["label"])
        flood = [issue(n, comments=[c(f"u{k}", "/claim", 800 - k) for k in range(50)]) for n in range(3, 11)]
        _, state = self.run_board([ready, *flood], state)
        for _ in range(3):
            todo, state = self.run_board([ready, *flood], state)
            self.assertEqual(todo, [])
            self.assertLessEqual(len(state["seen"]), board.MAX_SEEN)
        # Also when the issue was out of sight during the flood, e.g. closed and opened again
        new = issue(40, comments=[c("eve", "/claim", 0)])
        todo, state = self.run_board([ready, *flood, new], state)
        self.assertEqual([(n, a["do"]) for n, a in todo], [(40, "assign")])  # new ones still work
        self.assertEqual(self.run_board([ready, *flood, new], state)[0], [])

    def test_state_from_an_older_board(self):
        ready = issue(2, comments=[c("jb", "/ready", 900)])
        seen = [ready["comments"]["nodes"][0]["id"]]
        self.assertEqual(self.run_board([ready], {"v": 1, "rows": {}, "events": [], "seen": seen})[0], [])


if __name__ == "__main__":
    unittest.main()
