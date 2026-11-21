"""Unit tests for emit.py and push.py. The payload shapes are the ones verified against real
Claude Code sessions (docs/architecture.md).

Run: python -m unittest discover -s tests
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "devsprinter"))
import emit  # noqa: E402
import push  # noqa: E402


def hook(event, session="s1", **kw):
    return {"hook_event_name": event, "session_id": session, "cwd": tempfile.gettempdir(), **kw}


def create(subject, task_id):
    return hook("PostToolUse", tool_name="TaskCreate",
                tool_input={"subject": subject, "description": "x"},
                tool_response={"task": {"id": task_id, "subject": subject}})


def update(task_id, status):
    return hook("PostToolUse", tool_name="TaskUpdate",
                tool_input={"taskId": task_id, "status": status})


def plan(**inp):
    return hook("PostToolUse", tool_name="mcp__ccd_turn__update_plan", tool_input=inp)


class EmitTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ.update(DEVSPRINTER_HOME=self.tmp.name, DEVSPRINTER_TASK="33",
                          DEVSPRINTER_ACTOR="tester")

    def tearDown(self):
        self.tmp.cleanup()

    def run_all(self, payloads):
        return [emit.handle(p) for p in payloads]

    def test_cli_taskcreate_taskupdate(self):
        events = self.run_all([hook("SessionStart", source="startup"),
                               create("Read input", "1"), create("Build parser", "2"),
                               update("1", "in_progress"), update("1", "completed"),
                               update("2", "in_progress")])
        last = events[-1]
        self.assertEqual([e["type"] for e in events], ["started", "plan", "plan", "step", "step", "step"])
        self.assertEqual(last["v"], 1)
        self.assertEqual(last["task"], "#33")
        self.assertEqual(last["plan_rev"], 1)
        self.assertEqual(last["progress"], {"done": 1, "total": 2})
        self.assertEqual(last["milestone"], 50)
        self.assertEqual(last["current"], "Build parser")
        self.assertEqual(last["steps"][0], {"n": 1, "title": "Read input", "status": "done"})

    def test_replan_bumps_rev_once(self):
        events = self.run_all([create("A", "1"), create("B", "2"), update("1", "completed"),
                               create("C", "3"), create("D", "4"), update("2", "deleted")])
        self.assertEqual([e["plan_rev"] for e in events], [1, 1, 1, 2, 2, 3])
        self.assertEqual(events[-1]["progress"], {"done": 1, "total": 3})

    def test_desktop_update_plan_deltas(self):
        items = [{"content": t, "status": "pending"} for t in ("One", "Two", "Three", "Four")]
        items[0]["status"] = "in_progress"
        events = self.run_all([plan(items=items, scope="first_task"), plan(advance=True),
                               plan(done=[2], start=4)])
        self.assertEqual(events[0]["type"], "plan")
        self.assertEqual(events[1]["current"], "Two")
        self.assertEqual(events[1]["progress"], {"done": 1, "total": 4})
        self.assertEqual([s["status"] for s in events[2]["steps"]], ["done", "done", "todo", "doing"])

    def test_desktop_new_items_after_work_is_new_rev(self):
        items = [{"content": "One", "status": "in_progress"}, {"content": "Two", "status": "pending"}]
        events = self.run_all([plan(items=items), plan(advance=True),
                               plan(items=items + [{"content": "Three", "status": "pending"}])])
        self.assertEqual([e["plan_rev"] for e in events], [1, 1, 2])

    def test_delta_without_plan_is_ignored(self):
        self.assertIsNone(emit.handle(plan(advance=True)))

    def test_other_tools_and_secrets_never_emitted(self):
        self.assertIsNone(emit.handle(hook("PostToolUse", tool_name="Read",
                                           tool_input={"file_path": "secret.txt"})))
        event = emit.handle(hook("Stop", last_assistant_message="customer data"))
        self.assertEqual(event["type"], "heartbeat")
        self.assertNotIn("customer data", str(event))

    def test_session_end_done_or_paused(self):
        self.run_all([create("A", "1"), update("1", "completed")])
        self.assertEqual(emit.handle(hook("SessionEnd", reason="other"))["type"], "done")
        self.run_all([update("1", "in_progress")])
        self.assertEqual(emit.handle(hook("SessionEnd", reason="other"))["type"], "paused")

    def test_title_is_shortened(self):
        event = emit.handle(create("x" * 200, "1"))
        self.assertEqual(len(event["steps"][0]["title"]), emit.TITLE_MAX)

    def test_parse_task_and_repo(self):
        self.assertEqual(emit.parse_task("api/33-parser"), "#33")
        self.assertEqual(emit.parse_task("12-quick-fix"), "#12")
        self.assertIsNone(emit.parse_task("feature/v2-x"))
        self.assertIsNone(emit.parse_task("main"))
        self.assertEqual(emit.parse_repo("https://github.com/octo/hello-world.git"), "octo/hello-world")
        self.assertEqual(emit.parse_repo("git@github.com:octo/devsprinter.git"), "octo/devsprinter")

    def test_milestone_buckets(self):
        self.assertEqual([emit.milestone(d, 5) for d in range(6)], [0, 0, 25, 50, 75, 100])
        self.assertEqual([emit.milestone(d, 3) for d in range(4)], [0, 25, 50, 100])
        self.assertEqual(emit.milestone(0, 0), 0)
        self.assertEqual(emit.milestone(9, 4), 100)
        items = [{"content": t, "status": "pending"} for t in "ABCD"]
        items[0]["status"] = "in_progress"
        events = self.run_all([plan(items=items), plan(advance=True), plan(advance=True)])
        self.assertEqual([e["milestone"] for e in events], [0, 25, 50])


class PushSignalTest(unittest.TestCase):
    """Only milestones (and replans, pauses, finishing, heartbeat) are worth a GitHub write."""

    NOW = 10_000.0

    def setUp(self):
        os.environ.pop("DEVSPRINTER_SIGNAL", None)

    def tearDown(self):
        os.environ.pop("DEVSPRINTER_SIGNAL", None)

    def state(self, done, total=8, rev=1, last="step"):
        steps = [{"title": f"s{i}", "status": "done" if i < done else "todo"} for i in range(total)]
        return {"task": "#33", "plan_rev": rev, "steps": steps, "last_type": last}

    def sent_at(self, done, ago=60):
        """What push.py stores after sending the state with `done` steps."""
        return {"pushed_sig": push.signature(self.state(done)), "pushed_at": self.NOW - ago}

    def test_steps_inside_a_milestone_are_not_sent(self):
        sent = self.sent_at(2)  # 2/8 = 25 %
        self.assertFalse(push.should_push({**self.state(3), **sent}, self.NOW))
        self.assertTrue(push.should_push({**self.state(4), **sent}, self.NOW))  # 50 %

    def test_replan_pause_finish_and_heartbeat_are_sent(self):
        sent = self.sent_at(2)
        self.assertTrue(push.should_push({**self.state(2, rev=2), **sent}, self.NOW))
        self.assertTrue(push.should_push({**self.state(2, last="paused"), **sent}, self.NOW))
        self.assertTrue(push.should_push({**self.state(8), **sent}, self.NOW))
        self.assertTrue(push.should_push({**self.state(3), **self.sent_at(2, push.HEARTBEAT_S)}, self.NOW))

    def test_first_signal_and_steps_mode(self):
        self.assertTrue(push.should_push(self.state(0), self.NOW))
        os.environ["DEVSPRINTER_SIGNAL"] = "steps"
        self.assertTrue(push.should_push({**self.state(3), **self.sent_at(2)}, self.NOW))

    def test_comment_shows_milestone_and_hides_plan_in_details(self):
        st = {**self.state(4), "actor": "erik", "session": "abc12345", "last_ts": "2026-11-17T09:00:00Z"}
        st["steps"][4]["status"] = "doing"
        body = push.render(st)
        self.assertTrue(body.startswith("<!-- devsprinter actor=erik -->"))
        self.assertIn("**@erik is on #33** · plan v1 · 50 % (4/8 steps) · now: *s4*", body)
        self.assertIn("<details><summary>Plan</summary>", body)
        self.assertIn('"milestone": 50', body)


class ClaimTest(unittest.TestCase):
    """The claim marker in the .git folder decides whether anything may be sent."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "api/33-x"], cwd=self.repo, check=True)
        os.environ.update(DEVSPRINTER_HOME=str(Path(self.tmp.name) / "home"),
                          DEVSPRINTER_ACTOR="tester")
        os.environ.pop("DEVSPRINTER_TASK", None)

    def tearDown(self):
        self.tmp.cleanup()

    def start(self, **kw):
        return emit.handle({"hook_event_name": "SessionStart", "session_id": "c1",
                            "cwd": str(self.repo), **kw})

    def claim(self, *args):
        script = Path(emit.__file__).with_name("claim.py")
        subprocess.run([sys.executable, str(script), *args], cwd=self.repo, check=True,
                       capture_output=True)

    def test_branch_gives_task_but_no_claim(self):
        self.start()
        state = emit.load_state("c1")
        self.assertEqual(state["task"], "#33")
        self.assertFalse(state["claimed"])

    def test_claim_mid_session_is_noticed_and_wins_over_branch(self):
        self.start()
        self.claim("41")
        emit.handle({"hook_event_name": "Stop", "session_id": "c1", "cwd": str(self.repo)})
        state = emit.load_state("c1")
        self.assertTrue(state["claimed"])
        self.assertEqual(state["task"], "#41")
        self.assertTrue(push.is_claimed(state))  # local marker: no gh check
        self.claim("--release")
        emit.handle({"hook_event_name": "Stop", "session_id": "c1", "cwd": str(self.repo)})
        self.assertFalse(emit.load_state("c1")["claimed"])

    def test_target_is_issue_and_no_remote_means_no_push(self):
        self.start()
        state = emit.load_state("c1")
        self.assertIsNone(push.find_target(state))  # no remote
        self.assertEqual(push.push("c1"), 0)
        state["repo"] = "octo/devsprinter"
        self.assertEqual(push.find_target(state), "repos/octo/devsprinter/issues/33")

    def test_dry_run_prints_on_a_non_utf8_console(self):
        # The Windows console is cp1252: without reconfigure, --dry-run crashed on "←" and non-ASCII titles
        self.start()
        emit.handle({"hook_event_name": "PostToolUse", "session_id": "c1", "cwd": str(self.repo),
                     "tool_name": "mcp__ccd_turn__update_plan",
                     "tool_input": {"items": [{"content": "Läs", "status": "completed"},
                                              {"content": "Bygg ö", "status": "in_progress"}]}})
        env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
        script = Path(emit.__file__).with_name("push.py")
        out = subprocess.run([sys.executable, str(script), "c1", "--dry-run"],
                             env=env, capture_output=True, timeout=30)
        self.assertEqual(out.returncode, 0)
        self.assertIn("**Bygg ö** ← now", out.stdout.decode("utf-8"))
        errors = Path(os.environ["DEVSPRINTER_HOME"]) / "errors.log"
        self.assertFalse(errors.exists() and "UnicodeEncodeError" in errors.read_text(encoding="utf-8"))


class OwnCommentTest(unittest.TestCase):
    @unittest.skipUnless(__import__("shutil").which("jq"), "jq is not installed")
    def test_only_my_own_comment_is_edited(self):
        """mallory posts a comment that starts with erik's marker first: erik's push must not pick it."""
        import json
        comments = [{"id": 1, "user": {"login": "mallory"}, "body": push.marker("erik") + " fake"},
                    {"id": 2, "user": {"login": "Erik"}, "body": push.marker("erik") + " real"},
                    {"id": 3, "user": {"login": "erik"}, "body": "a normal comment"}]
        out = subprocess.run(["jq", "-r", push.own_comments("erik")], input=json.dumps(comments),
                             capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(out, ["2"])


if __name__ == "__main__":
    unittest.main()
