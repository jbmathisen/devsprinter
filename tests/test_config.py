"""Tests for settings (config.py), quiet/stale times from the team file and task-time reporting.
No network.

Run: python -m unittest discover -s tests
"""
import datetime
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "devsprinter"))
import board  # noqa: E402
import config  # noqa: E402
import context  # noqa: E402
import dashboard  # noqa: E402
import push  # noqa: E402
from test_board import issue  # noqa: E402


def ts(minutes_ago: float) -> str:
    t = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=minutes_ago)
    return t.isoformat(timespec="seconds").replace("+00:00", "Z")


def pulse_body(actor="erik", last=5, since=80, done=1, total=4):
    steps = [{"title": f"s{i}", "status": "done" if i < done else "doing" if i == done else "todo"}
             for i in range(total)]
    return push.render({"actor": actor, "session": "sessA", "task": "#5", "plan_rev": 1,
                        "last_type": "step", "last_ts": ts(last), "since": ts(since), "steps": steps})


class TeamSettingsTest(unittest.TestCase):
    def test_defaults_and_cleaning(self):
        self.assertEqual(config.clean_team(None), config.TEAM_DEFAULTS)
        t = config.clean_team({"quiet_minutes": 10, "stale_minutes": 5, "ready_label": "  go\nnow "})
        self.assertEqual({k: t[k] for k in ("quiet_minutes", "stale_minutes", "ready_label")},
                         {"quiet_minutes": 10, "stale_minutes": 11, "ready_label": "go now"})

    def test_open_sprint_settings(self):
        t = config.clean_team({"sprintmasters": ["@anna", "bad name", "Bo", "bo", "cy"],
                               "who_can_claim": "everyone", "claim_stale_hours": -5,
                               "waiting_labels": {"styrelsen": "the board", " x ": 7, "": "y"},
                               "trusted": "anna", "content_types": ["md", ".HTML", ".exe!", "../x"]})
        self.assertEqual(t["sprintmasters"], ["anna", "Bo"])  # max two, @ stripped, no duplicates
        self.assertEqual(t["who_can_claim"], "anyone")
        self.assertEqual(t["claim_stale_hours"], 1)
        self.assertEqual(t["waiting_labels"], {"styrelsen": "the board", "x": "x"})
        self.assertEqual(t["trusted"], [])
        self.assertEqual(t["content_types"], [".md", ".html"])
        self.assertEqual(config.sprintmasters({}, "owner/repo"), ["owner"])
        self.assertEqual(config.sprintmasters({"sprintmasters": ["anna"]}, "owner/repo"), ["anna"])
        t = config.clean_team({"quiet_minutes": "x", "stale_minutes": True, "ready_label": 7})
        self.assertEqual(t, config.TEAM_DEFAULTS)
        self.assertEqual(config.clean_team({"stale_minutes": 10 ** 9})["stale_minutes"], config.MAX_MINUTES)
        self.assertEqual(config.clean_team({"ready_label": ""})["ready_label"], "")

    def test_team_from_checkout_and_broken_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(config.team_at(tmp), config.TEAM_DEFAULTS)
            f = Path(tmp) / config.TEAM_FILE
            f.parent.mkdir(parents=True)
            f.write_text("{not json", encoding="utf-8")
            self.assertEqual(config.team_at(tmp), config.TEAM_DEFAULTS)
            f.write_text(config.team_text({"quiet_minutes": 10, "stale_minutes": 60}), encoding="utf-8")
            self.assertEqual(config.team_at(tmp)["stale_minutes"], 60)

    def test_save_team_remote_sends_file_and_sha(self):
        sent = {}

        def fake(*args, data=None):
            sent["args"], sent["body"] = args, json.loads(data)
            return True, "{}"

        with mock.patch.object(config, "_gh", side_effect=fake):
            ok, _ = config.save_team_remote("o/r", {"quiet_minutes": 10, "stale_minutes": 60}, "abc")
        self.assertTrue(ok)
        self.assertEqual(sent["args"][:4], ("api", "-X", "PUT", "repos/o/r/contents/.github/devsprinter.json"))
        self.assertEqual(sent["body"]["sha"], "abc")
        import base64
        self.assertEqual(json.loads(base64.b64decode(sent["body"]["content"]))["stale_minutes"], 60)


class LocalSettingsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = mock.patch.dict(os.environ, {"DEVSPRINTER_HOME": self.tmp.name})
        self.env.start()
        for var in config.ENV.values():
            os.environ.pop(var, None)

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def test_save_load_and_reject_bad_values(self):
        self.assertEqual(config.load_local(), config.LOCAL_DEFAULTS)
        saved = config.save_local({"signal": "steps", "push": False, "launch": "rm -rf", "evil": 1})
        self.assertEqual(saved["signal"], "steps")
        self.assertFalse(saved["push"])
        self.assertEqual(saved["launch"], "auto")
        self.assertNotIn("evil", config.load_local())
        self.assertEqual(config.setting("signal"), "steps")
        self.assertEqual(push.signal_mode(), "steps")

    def test_environment_wins(self):
        config.save_local({"signal": "steps", "push": True, "context": True})
        os.environ["DEVSPRINTER_SIGNAL"] = "milestones"
        os.environ["DEVSPRINTER_NO_PUSH"] = "1"
        self.assertEqual(config.setting("signal"), "milestones")
        self.assertFalse(config.setting("push"))
        self.assertTrue(config.setting("context"))
        self.assertEqual(config.overridden("push"), "DEVSPRINTER_NO_PUSH")


class ThresholdAndTimeTest(unittest.TestCase):
    def test_span(self):
        self.assertEqual(context.span(20), "< 1 min")
        self.assertEqual(context.span(45 * 60), "45 min")
        self.assertEqual(context.span(80 * 60), "1 h 20 min")
        self.assertEqual(context.span(2 * 3600), "2 h")
        self.assertEqual(context.span(51 * 3600), "2 d 3 h")

    def test_board_uses_team_times(self):
        i = [issue(5, "Thing", body=None)]
        i[0]["comments"]["nodes"] = [{"author": {"login": "erik"}, "body": pulse_body(last=45)}]
        state = lambda team: board.compute(i, team)[0][0]["state"]  # noqa: E731
        self.assertEqual(state(None), "quiet")  # 45 min > 30 min default
        self.assertEqual(state({"quiet_minutes": 60, "stale_minutes": 120}), "active")
        self.assertEqual(state({"quiet_minutes": 10, "stale_minutes": 40}), "stale")
        body, _, _ = board.build(i, team={"quiet_minutes": 10, "stale_minutes": 60})
        self.assertIn("quiet after 10 min, stale after 1 h", body)

    def test_rows_report_time_and_done_event_has_duration(self):
        i = [issue(5, "Thing")]
        i[0]["comments"]["nodes"] = [{"author": {"login": "erik"}, "body": pulse_body(last=1, since=80)}]
        row = board.compute(i)[0][0]
        self.assertEqual(row["took"], "1 h 20 min")
        _, state, _ = board.build(i)
        done = [issue(5, "Thing")]
        done[0]["comments"]["nodes"] = [{"author": {"login": "erik"},
                                         "body": pulse_body(last=10, since=55, done=4, total=4)}]
        body, _, new = board.build(done, fallback=state)
        self.assertEqual([(e["type"], e["took"]) for e in new], [("done", "45 min")])
        self.assertIn("finished #5 Thing in 45 min", board.event_text(new[0]))
        self.assertIn("done in 45 min", body)

    def test_context_says_how_long_and_uses_team_stale(self):
        i = {"state": "OPEN", "assignees": {"nodes": []},
             "comments": {"nodes": [{"author": {"login": "erik"}, "body": pulse_body(last=70, since=90)}]}}
        text = context.describe("#5", i, "maria", "sessB")
        self.assertIn("working on it for 1 h 30 min", text)
        self.assertNotIn("STALE", text)
        short = context.describe("#5", i, "maria", "sessB", {"quiet_minutes": 10, "stale_minutes": 60})
        self.assertIn("STALE (no activity for over 1 h)", short)


class SetupPageTest(unittest.TestCase):
    def test_duration_report_picks_preset(self):
        ev = lambda s: {"type": "done", "took_s": s}  # noqa: E731
        self.assertIsNone(dashboard.duration_report([{"type": "claimed"}]))
        self.assertEqual(dashboard.duration_report([ev(300), ev(600), ev(900)])["preset"], "short")
        r = dashboard.duration_report([ev(3600), ev(5400), ev(20000)])
        self.assertEqual((r["preset"], r["median"], r["longest"]), ("mixed", "1 h 30 min", "5 h 33 min"))
        self.assertEqual(dashboard.duration_report([ev(5 * 3600)])["preset"], "long")

    def test_render_setup_escapes_and_has_forms(self):
        info = {"repo": "o/r", "checks": [{"ok": False, "title": "<b>x</b>", "detail": "d",
                                           "act": {"act": "label", "label": "Create label", "confirm": "Sure?"}}],
                "local": {"signal": "steps"}, "overrides": {"push": "DEVSPRINTER_NO_PUSH"},
                "team": {"quiet_minutes": 10, "stale_minutes": 60, "ready_label": "<ready>"},
                "team_found": True, "report": {"count": 3, "median": "40 min", "shortest": "5 min",
                                               "longest": "2 h", "preset": "mixed"}}
        page = dashboard.render_setup(info, {"me": "jb", "nonce": "n0"})
        self.assertNotIn("<b>x</b>", page)
        self.assertNotIn('value="<ready>"', page)
        self.assertIn('name="signal" value="steps" checked', page)
        self.assertIn("Set by DEVSPRINTER_NO_PUSH", page)
        self.assertIn('data-act="team"', page)
        self.assertIn('data-act="settings"', page)
        self.assertIn('data-act="label"', page)
        self.assertIn('data-preset="short" data-quiet="10" data-stale="60"', page)
        self.assertIn('value="60"', page)
        self.assertIn("Suggested: <b>Mixed</b>", page)
        self.assertIn('<script nonce="n0">', page)
        self.assertNotIn("onclick", page)


if __name__ == "__main__":
    unittest.main()
