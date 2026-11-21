"""Tests for events (board.py) and the views: feed.py, projects.py, dashboard.py. No network.

Run: python -m unittest discover -s tests
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "devsprinter"))
import board  # noqa: E402
import dashboard  # noqa: E402
import feed  # noqa: E402
import projects  # noqa: E402
from test_board import issue  # noqa: E402


def board_issue_of(body):
    return bot_board(1, "Sprint board", body)


def bot_board(n, title, body):
    """A board issue as the Action opens it (only those count as the board)."""
    return dict(issue(n, title, body=body), author={"__typename": "Bot", "login": "github-actions"})

NOW = "2026-11-12T10:00:00Z"


def row(n, who, state, rev=1, done=0, total=4, title=None):
    return {"n": n, "title": title or f"Task {n}", "who": who, "state": state, "rev": rev,
            "done": done, "total": total, "plan": f"v{rev} · {done}/{total}",
            "pct": 25 * (4 * done // total) if total else 0}


def prev_of(*rows):
    return {"rows": board.snapshot(list(rows)), "events": []}


class DiffTest(unittest.TestCase):
    def types(self, prev, rows, open_numbers=None):
        open_numbers = open_numbers if open_numbers is not None else {r["n"] for r in rows}
        return [(e["type"], e["n"]) for e in board.diff(prev, rows, open_numbers, NOW)]

    def test_first_run_has_no_events(self):
        self.assertEqual(self.types(None, [row(1, "a", "active")]), [])

    def test_claimed_started_milestones_done(self):
        self.assertEqual(self.types(prev_of(), [row(1, "a", "assigned", total=0)]), [("claimed", 1)])
        self.assertEqual(self.types(prev_of(row(1, "a", "assigned", total=0)),
                                    [row(1, "a", "active")]), [("started", 1)])
        self.assertEqual(self.types(prev_of(row(1, "a", "active", done=0)),
                                    [row(1, "a", "active", done=1)]), [("milestone", 1)])
        self.assertEqual(self.types(prev_of(row(1, "a", "active", done=2)),
                                    [row(1, "a", "done", done=4)]), [("done", 1)])

    def test_steps_inside_a_milestone_make_no_event(self):
        prev = prev_of(row(1, "a", "active", done=2, total=8))  # 25 %
        self.assertEqual(self.types(prev, [row(1, "a", "active", done=3, total=8)]), [])
        events = board.diff(prev, [row(1, "a", "active", done=4, total=8)], {1}, NOW)
        self.assertEqual([(e["type"], e["pct"]) for e in events], [("milestone", 50)])
        self.assertIn("reached 50 %", board.event_text(events[0]))

    def test_replan_stale_and_back(self):
        self.assertEqual(self.types(prev_of(row(1, "a", "active")), [row(1, "a", "active", rev=2, total=7)]),
                         [("replanned", 1)])
        self.assertEqual(self.types(prev_of(row(1, "a", "quiet")), [row(1, "a", "stale")]), [("stale", 1)])
        self.assertEqual(self.types(prev_of(row(1, "a", "stale")), [row(1, "a", "active")]),
                         [("back", 1)])

    def test_released_vs_closed(self):
        self.assertEqual(self.types(prev_of(row(1, "a", "active")), [], {1}), [("released", 1)])
        self.assertEqual(self.types(prev_of(row(1, "a", "active"), row(1, "b", "active")), [], set()),
                         [("closed", 1)])

    def test_no_change_no_event(self):
        self.assertEqual(self.types(prev_of(row(1, "a", "active", done=1)), [row(1, "a", "active", done=1)]), [])


class BuildTest(unittest.TestCase):
    def test_state_roundtrip_and_events_kept(self):
        issues = [issue(5, "New thing", ["erik"]), issue(6, "Free")]
        body, state, new = board.build(issues)
        self.assertEqual(new, [])  # first run
        self.assertIn("<!-- devsprinter-state ", body)
        board_issue = board_issue_of(body)
        issues2 = [issue(5, "New thing", ["erik"]), issue(6, "Free", ["anna"]), board_issue]
        body2, state2, new2 = board.build(issues2)
        self.assertEqual([(e["type"], e["n"], e["who"]) for e in new2], [("claimed", 6, "anna")])
        self.assertIn("Recent events", body2)
        self.assertEqual(board.read_state([bot_board(1, "x", body2)])["events"], state2["events"])

    def test_fallback_snapshot_gives_events_without_a_board_issue(self):
        _, state, _ = board.build([issue(5, "Thing")])
        _, _, new = board.build([issue(5, "Thing", ["erik"])], fallback=state)
        self.assertEqual([(e["type"], e["n"]) for e in new], [("claimed", 5)])

    def test_state_cannot_break_out_of_comment(self):
        issues = [issue(5, "evil --> <script>", ["erik"])]
        body, _, _ = board.build(issues)
        state_line = next(ln for ln in body.splitlines() if ln.startswith("<!-- devsprinter-state"))
        self.assertEqual(state_line.count("-->"), 1)
        self.assertTrue(state_line.endswith(" -->"))
        self.assertIsNotNone(board.read_state([bot_board(1, "x", body)]))

    def test_events_capped(self):
        prev = {"rows": {}, "events": [{"ts": NOW, "type": "milestone", "n": 1, "title": "t", "who": "a",
                                        "plan": "–", "pct": 25}] * 150}
        body = board.render([], state=prev)
        issues = [bot_board(1, "x", body), issue(2, "y", ["a"])]
        _, state, _ = board.build(issues)
        self.assertEqual(len(state["events"]), board.MAX_EVENTS)
        self.assertEqual(state["events"][-1]["type"], "claimed")


class FeedTest(unittest.TestCase):
    events = [{"ts": NOW, "type": t, "n": 3, "title": "Title <b>&", "who": "erik", "plan": "v1 · 2/4", "pct": 50}
              for t in ("claimed", "replanned", "milestone", "done")]

    def test_default_filter_sends_milestones_not_fine_grained(self):
        self.assertEqual([e["type"] for e in feed.chosen(self.events)], ["claimed", "milestone", "done"])
        self.assertEqual([e["type"] for e in feed.chosen(self.events, "replanned")], ["replanned"])

    def test_discord_no_mentions_and_link(self):
        line = feed.lines(self.events[:1], "o/r")[0]
        self.assertIn("erik took #3", line)
        self.assertIn("<https://github.com/o/r/issues/3>", line)
        self.assertEqual(feed.discord_payload("x")["allowed_mentions"], {"parse": []})
        self.assertIn("erik reached 50 % on #3", feed.lines(self.events[2:3], "o/r")[0])

    def test_slack_escapes(self):
        line = feed.lines(self.events[:1], "o/r", "Slack")[0]
        self.assertIn("Title &lt;b&gt;&amp;", line)
        self.assertIn("<https://github.com/o/r/issues/3|open>", line)

    def test_slack_escapes_every_field(self):
        """A number or plan from saved state must not ping the channel or add a disguised link."""
        evil = {**self.events[0], "type": "closed", "n": "<!channel> <https://evil.example|Click>"}
        line = feed.lines([evil], "o/r", "Slack")[0]
        self.assertNotIn("<!channel>", line)
        self.assertNotIn("<https://evil.example", line)
        self.assertNotIn("issues/<", line)

    def test_chunks_respect_limit(self):
        parts = feed.chunks(["x" * 800] * 5, limit=1900)
        self.assertTrue(all(len(p) <= 1900 for p in parts))
        self.assertEqual(sum(p.count("x") for p in parts), 4000)


class ProjectsTest(unittest.TestCase):
    state = {"repo": "o/r",
             "rows": [dict(row(3, "erik", "active", done=1), id="I3", now="Build", ts="2026-11-12T09:58:00Z"),
                      dict(row(3, "anna", "assigned", total=0), id="I3", now="–", ts=None)],
             "free": [{"n": 4, "title": "Free", "id": "I4"}]}

    def test_desired_merges_people_and_picks_top_state(self):
        want = projects.desired(self.state)
        self.assertEqual(want[3]["Devsprinter"], "active")
        self.assertEqual(want[3]["Who"], "erik, anna")
        self.assertEqual(want[3]["Plan"], "v1 · 1/4 (25 %)")
        self.assertEqual(want[3]["Last active"], "2026-11-12 09:58:00 UTC")
        self.assertEqual(want[4]["Devsprinter"], "free")

    def test_plan_only_changes(self):
        want = projects.desired(self.state)
        have = {3: {"item": "P3", "values": dict(want[3], **{"Now": "Read"})}}
        add, updates = projects.plan(want, have)
        self.assertEqual(add, [4])
        self.assertIn((3, "Now", "Build"), updates)
        self.assertNotIn((3, "Who", "erik, anna"), updates)
        self.assertEqual(len([u for u in updates if u[0] == 4]), 5)

    def test_current_filters_other_repos(self):
        project = {"items": {"nodes": [
            {"id": "P1", "content": {"number": 3, "repository": {"nameWithOwner": "o/r"}},
             "fieldValues": {"nodes": [{"name": "active", "field": {"name": "Devsprinter"}},
                                       {"text": "erik", "field": {"name": "Who"}}, {}]}},
            {"id": "P2", "content": {"number": 3, "repository": {"nameWithOwner": "x/y"}}},
            {"id": "P3", "content": {}}]}}
        have = projects.current(project, "O/R")
        self.assertEqual(have, {3: {"item": "P1", "values": {"Devsprinter": "active", "Who": "erik"}}})


class DashboardTest(unittest.TestCase):
    data = {"repo": "o/r", "generated": NOW,
            "rows": [dict(row(3, "erik", "active", done=2), now="<img src=x>", when="just now", secs=10),
                     dict(row(5, "jb", "active", done=1), now="Build", when="2 min ago", secs=120)],
            "free": [{"n": 4, "title": "Free & easy", "labels": ["ready"]},
                     {"n": 6, "title": "Not yet", "labels": ["idea"]}],
            "events": [{"ts": NOW, "type": "claimed", "n": 3, "title": "<script>", "who": "erik",
                        "plan": "–"}]}

    def test_static_render_escapes_and_contains_sections(self):
        page = dashboard.render(self.data)
        self.assertNotIn("<img src=x>", page)
        self.assertNotIn("<script>", page)
        self.assertIn("&lt;img src=x&gt;", page)
        self.assertIn("Free &amp; easy", page)
        self.assertIn('width:50%', page)
        self.assertIn("50 %", page)
        self.assertIn("@erik took #3", page)
        self.assertIn('http-equiv="refresh"', page)
        self.assertNotIn("data-act", page)  # no buttons on the static page

    def test_interactive_render_has_my_work_and_start_only_when_ready(self):
        page = dashboard.render(self.data, app={"me": "JB", "ready_label": "ready", "nonce": "n0nce"})
        self.assertIn("My work (@JB)", page)
        my_work = page.split("My work (@")[1].split('class="layout"')[0]
        self.assertIn("#5</a>", my_work)
        self.assertIn('data-act="release" data-n="5"', my_work)
        self.assertNotIn("#3</a>", my_work)
        self.assertIn('data-act="start" data-n="4"', page)
        self.assertNotIn('data-act="start" data-n="6"', page)
        self.assertIn("not ready", page)
        self.assertIn('<script nonce="n0nce">', page)
        self.assertNotIn('http-equiv="refresh"', page)
        self.assertNotIn("onclick", page)

    def test_no_ready_label_means_every_free_task_can_start(self):
        page = dashboard.render(self.data, app={"me": "x", "ready_label": "", "nonce": "n"})
        self.assertIn('data-act="start" data-n="6"', page)

    def test_empty(self):
        page = dashboard.render({"repo": "o/r", "rows": [], "free": [], "events": []})
        self.assertIn("Nobody is working on anything right now", page)
        self.assertIn("No events yet", page)


if __name__ == "__main__":
    unittest.main()
