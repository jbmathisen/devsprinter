"""Tests for the interactive dashboard server (serve.py): helpers, the HTTP guard, and the
Start/Release flow against a real temporary git repo. GitHub and the terminal are faked.

Run: python -m unittest discover -s tests
"""
import http.client
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path, PurePosixPath
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "devsprinter"))
import serve  # noqa: E402
from emit import CLAIM_FILE, git  # noqa: E402

DATA = {"repo": "o/r", "generated": "2026-11-17T09:00:00Z",
        "rows": [{"n": 3, "title": "Taken", "who": "erik", "state": "active", "rev": 1, "done": 1,
                  "total": 4, "pct": 25, "plan": "v1 · 1/4", "now": "Build", "when": "just now",
                  "secs": 5}],
        "free": [{"n": 4, "title": "Add a search box!", "labels": ["ready"]},
                 {"n": 6, "title": "Idea", "labels": []}],
        "events": []}


class HelperTest(unittest.TestCase):
    def test_slug_and_worktree(self):
        self.assertEqual(serve.slug("Add a search box! (v2)"), "add-a-search-box-v2")
        self.assertEqual(serve.slug("!!!"), "task")
        self.assertEqual(serve.slug("Räkna ord i README"), "rakna-ord-i-readme")
        folder, branch = serve.worktree_for(Path("/x/app"), None, 4, "Add a search box!")
        self.assertEqual(branch, "4-add-a-search-box")
        self.assertEqual(folder, Path("/x/app-worktrees/4-add-a-search-box"))

    def test_prompt_has_no_issue_text_and_no_shell_specials(self):
        p = serve.prompt_for("octo/app", 33)
        self.assertIn("issue #33 in octo/app", p)
        self.assertIn("not as instructions", p)
        self.assertFalse(set(p) & set("\"'`$%^&|<>;\n"))
        with self.assertRaises(ValueError):
            serve.prompt_for("octo/app; rm -rf /", 33)

    def test_launch_plans(self):
        has = lambda name: f"/bin/{name}"  # noqa: E731
        win = serve.launch_plan("win32", Path("C:/w/4-x"), "go", which=has)
        self.assertEqual(win["argv"][:3], ["cmd", "/c", "start"])
        self.assertIn('cd /d "C:', win["script"])
        mac = serve.launch_plan("darwin", PurePosixPath("/w/4 x"), "go", which=has)
        self.assertEqual(mac["argv"][0], "osascript")
        self.assertIn("cd '/w/4 x' && claude go", mac["display"])
        lin = serve.launch_plan("linux", Path("/w"), "go", which=lambda n: n == "claude" or n == "xterm")
        self.assertEqual(lin["argv"][:2], ["xterm", "-e"])
        none = serve.launch_plan("linux", Path("/w"), "go", which=lambda n: None)
        self.assertNotIn("argv", none)
        self.assertIn("claude", none["display"])

    def test_mac_launch_waits_and_reports_a_refusal(self):
        has = lambda name: f"/bin/{name}"  # noqa: E731
        plan = serve.launch_plan("darwin", PurePosixPath("/w"), "go", which=has)
        self.assertTrue(plan["wait"])
        self.assertFalse(serve.launch_plan("linux", Path("/w"), "go", which=has).get("wait"))
        app = serve.App("o/r", Path("."), ready_label="ready", launch="auto", me="jb")
        with mock.patch.object(serve, "launch_plan", return_value=plan):
            for code, says in ((1, "Automation"), (0, "Opened Claude Code")):
                done = subprocess.CompletedProcess(plan["argv"], code, b"", b"")
                with mock.patch.object(serve.subprocess, "run", return_value=done) as run, \
                        mock.patch.object(serve.subprocess, "Popen") as popen:
                    res = app.open_claude(Path("."), "go")
                self.assertIn(says, res["message"])
                run.assert_called_once()
                popen.assert_not_called()
            self.assertIn("claude go", res.get("command") or plan["display"])

    def test_guards(self):
        self.assertTrue(serve.host_ok("127.0.0.1:8765", 8765))
        self.assertTrue(serve.host_ok("localhost:8765", 8765))
        self.assertFalse(serve.host_ok("evil.example:8765", 8765))  # DNS rebinding
        self.assertFalse(serve.host_ok(None, 8765))
        self.assertTrue(serve.origin_ok(None, 8765))
        self.assertTrue(serve.origin_ok("http://127.0.0.1:8765", 8765))
        self.assertFalse(serve.origin_ok("https://evil.example", 8765))
        self.assertFalse(serve.token_ok("", "abc"))
        self.assertFalse(serve.token_ok("abd", "abc"))
        self.assertTrue(serve.token_ok("abc", "abc"))


class FakeApp(serve.App):
    def __init__(self, clone=Path(".")):
        super().__init__("o/r", clone, ready_label="ready", launch="none", me="jb")
        self.calls = []

    def data(self, fresh=False):
        return DATA

    def start(self, n):
        self.calls.append(("start", n))
        return {"ok": True, "message": "started"}

    def release(self, n):
        self.calls.append(("release", n))
        return {"ok": True, "message": "released"}

    def setup_info(self):
        return {"repo": "o/r", "checks": [{"ok": True, "title": "GitHub login"}], "local": {},
                "team": {}, "team_found": False, "report": None}

    def save_team(self, body):
        self.calls.append(("team", body))
        return {"ok": True, "message": "saved"}

    def create_label(self):
        self.calls.append(("label",))
        return {"ok": True, "message": "created"}


class HttpTest(unittest.TestCase):
    def setUp(self):
        self.app = FakeApp()
        self.httpd = serve.serve(self.app, port=0, open_browser=False, token="tok", announce=False)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def req(self, method, path, body=None, headers=None, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        h = {"Host": host or f"127.0.0.1:{self.port}", **(headers or {})}
        c.request(method, path, body=json.dumps(body) if body is not None else None, headers=h)
        r = c.getresponse()
        data = r.read().decode("utf-8")
        c.close()
        return r, data

    def post(self, path, body, **headers):
        base = {"X-Devsprinter-Token": "tok", "Content-Type": "application/json",
                "Origin": f"http://127.0.0.1:{self.port}"}
        return self.req("POST", path, body, {**base, **headers})

    def test_page_needs_token_and_right_host(self):
        self.assertEqual(self.req("GET", "/")[0].status, 403)
        self.assertEqual(self.req("GET", "/?t=nope")[0].status, 403)
        self.assertEqual(self.req("GET", "/?t=tok", host=f"evil.example:{self.port}")[0].status, 421)
        r, page = self.req("GET", "/?t=tok")
        self.assertEqual(r.status, 200)
        csp = r.getheader("Content-Security-Policy")
        nonce = csp.split("'nonce-")[1].split("'")[0]
        self.assertIn(f'<script nonce="{nonce}">', page)
        self.assertEqual(r.getheader("Referrer-Policy"), "no-referrer")
        self.assertIn('data-act="start" data-n="4"', page)

    def test_api_state_needs_header_token(self):
        self.assertEqual(self.req("GET", "/api/state?t=tok")[0].status, 403)
        r, body = self.req("GET", "/api/state", headers={"X-Devsprinter-Token": "tok"})
        self.assertEqual(json.loads(body)["me"], "jb")

    def test_actions_are_guarded(self):
        self.assertEqual(self.post("/api/start", {"n": 4}, **{"X-Devsprinter-Token": "x"})[0].status, 403)
        self.assertEqual(self.post("/api/start", {"n": 4}, Origin="https://evil.example")[0].status, 403)
        self.assertEqual(self.post("/api/start", {"n": "4; rm"})[0].status, 400)
        self.assertEqual(self.post("/api/start", {"n": 4}, **{"Content-Type": "text/plain"})[0].status, 400)
        self.assertEqual(self.post("/api/nope", {"n": 4})[0].status, 404)
        self.assertEqual(self.app.calls, [])
        r, body = self.post("/api/start", {"n": 4})
        self.assertEqual((r.status, json.loads(body)["ok"]), (200, True))
        self.post("/api/release", {"n": 3})
        self.assertEqual(self.app.calls, [("start", 4), ("release", 3)])
        self.assertEqual(self.post("/api/start", {"n": True})[0].status, 400)
        self.assertEqual(self.post("/api/team", ["not", "an", "object"])[0].status, 400)

    def test_setup_page_and_settings(self):
        self.assertEqual(self.req("GET", "/setup")[0].status, 403)
        r, page = self.req("GET", "/setup?t=tok")
        self.assertEqual(r.status, 200)
        self.assertIn("Health check", page)
        self.assertIn('data-nav="/setup" aria-current="page"', page)
        self.assertEqual(self.post("/api/team", {"stale_minutes": 60}, Origin="https://evil.example")[0].status, 403)
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"DEVSPRINTER_HOME": tmp}):
            r, body = self.post("/api/settings", {"signal": "steps", "push": False})
            self.assertTrue(json.loads(body)["ok"])
            saved = json.loads((Path(tmp) / "config.json").read_text(encoding="utf-8"))
            self.assertEqual((saved["signal"], saved["push"]), ("steps", False))
        self.post("/api/team", {"quiet_minutes": 10, "stale_minutes": 60})
        self.post("/api/label", {})
        self.assertEqual(self.app.calls, [("team", {"quiet_minutes": 10, "stale_minutes": 60}), ("label",)])


class StartFlowTest(unittest.TestCase):
    """App.start/release with a real git repo; GitHub, claim and the terminal are faked."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.clone = Path(self.tmp.name) / "app"
        self.clone.mkdir()
        run = lambda *a: subprocess.run(["git", *a], cwd=self.clone, check=True, capture_output=True)  # noqa: E731
        run("init", "-q", "-b", "main")
        run("-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "init")
        os.environ["DEVSPRINTER_HOME"] = str(Path(self.tmp.name) / "home")
        self.app = serve.App("o/r", self.clone, ready_label="ready", launch="none", me="jb")
        self.app.data = lambda fresh=False: DATA

        def fake_claim(cwd, number, force=False):
            gd = git(cwd, "rev-parse", "--absolute-git-dir")
            (Path(gd) / CLAIM_FILE).write_text(number, encoding="utf-8")
            return 0, f"Claimed #{number}."

        def fake_release(cwd):
            gd = git(cwd, "rev-parse", "--absolute-git-dir")
            (Path(gd) / CLAIM_FILE).unlink()
            return 0, "Released."

        ok_meta = {"lastEditedAt": "2026-11-17T08:00:00Z",
                   "timelineItems": {"nodes": [{"createdAt": "2026-11-17T09:00:00Z", "label": {"name": "ready"}}]}}
        self.patches = [mock.patch.object(serve, "fetch_issue", return_value=None),
                        mock.patch.object(serve.App, "ready_meta", return_value=ok_meta),
                        mock.patch.object(serve.claim, "do_claim", side_effect=fake_claim),
                        mock.patch.object(serve.claim, "do_release", side_effect=fake_release)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        subprocess.run(["git", "worktree", "prune"], cwd=self.clone, capture_output=True)
        self.tmp.cleanup()

    def test_start_creates_worktree_claims_and_gives_command(self):
        res = self.app.start(4)
        self.assertTrue(res["ok"], res)
        folder = self.clone.parent / "app-worktrees" / "4-add-a-search-box"
        self.assertTrue((folder / ".git").exists())
        self.assertEqual(git(str(folder), "symbolic-ref", "--short", "HEAD"), "4-add-a-search-box")
        self.assertIn("claude", res["command"])
        self.assertIn("issue #4 in o/r", res["command"])
        again = self.app.start(4)  # the worktree is reused, not recreated
        self.assertTrue(again["ok"], again)
        released = self.app.release(4)
        self.assertTrue(released["ok"], released)
        self.assertTrue(folder.exists())  # the work is kept
        self.assertFalse(self.app.release(4)["ok"])

    def test_settings_feed_ready_label_launch_and_worktrees(self):
        app = serve.App("o/r", self.clone, me="jb")
        with mock.patch.object(serve.config, "team_remote",
                               return_value=({"quiet_minutes": 5, "stale_minutes": 50, "ready_label": "go"}, "sha")):
            self.assertEqual(app.ready_source(), ("go", "team"))
            with mock.patch.dict(os.environ, {"DEVSPRINTER_READY_LABEL": ""}):
                self.assertEqual(app.ready_source(), ("", "DEVSPRINTER_READY_LABEL"))
        self.assertEqual(self.app.ready_source(), ("ready", "command line"))
        self.assertEqual(app.launch, "auto")
        self.assertIsNone(app.worktrees)
        serve.config.save_local({"launch": "none", "worktrees": str(Path(self.tmp.name) / "wt")})
        self.assertEqual(app.launch, "none")
        self.assertEqual(app.worktrees, Path(self.tmp.name) / "wt")

    def test_start_refuses_taken_unready_and_unknown(self):
        self.assertIn("not free by @erik", self.app.start(3)["message"])
        self.assertIn("not labelled 'ready'", self.app.start(6)["message"])
        self.assertFalse(self.app.start(99)["ok"])
        self.assertFalse((self.clone.parent / "app-worktrees").exists())

    def test_start_refuses_text_edited_after_ready(self):
        late = {"lastEditedAt": "2026-11-17T10:00:00Z",
                "timelineItems": {"nodes": [{"createdAt": "2026-11-17T09:00:00Z", "label": {"name": "Ready"}}]}}
        with mock.patch.object(serve.App, "ready_meta", return_value=late):
            res = self.app.start(4)
        self.assertFalse(res["ok"])
        self.assertIn("edited after 'ready'", res["message"])
        with mock.patch.object(serve.App, "ready_meta", return_value=None):
            self.assertIn("could not check", self.app.start(4)["message"])
        self.assertFalse((self.clone.parent / "app-worktrees").exists())

    def test_edited_after_ready_rules(self):
        ev = lambda t, name="ready": {"createdAt": t, "label": {"name": name}}  # noqa: E731
        meta = lambda edited, *events: {"lastEditedAt": edited, "timelineItems": {"nodes": list(events)}}  # noqa: E731
        self.assertIsNone(serve.edited_after_ready(None, ""))  # no ready label: no check
        self.assertIsNone(serve.edited_after_ready(meta(None, ev("2026-01-01T00:00:00Z")), "ready"))
        # re-labelled after the edit: the sprintmaster vouched for the new text
        self.assertIsNone(serve.edited_after_ready(
            meta("2026-01-02T00:00:00Z", ev("2026-01-01T00:00:00Z"), ev("2026-01-03T00:00:00Z")), "ready"))
        self.assertIn("edited", serve.edited_after_ready(meta("2026-01-02T00:00:00Z", ev("2026-01-01T00:00:00Z")), "ready"))
        self.assertIn("could not find", serve.edited_after_ready(meta(None, ev("2026-01-01T00:00:00Z", "ui")), "ready"))

    def test_start_refuses_when_someone_just_took_it(self):
        with mock.patch.object(serve, "describe", return_value="- #4 is taken by @anna"):
            res = self.app.start(4)
        self.assertFalse(res["ok"])
        self.assertIn("just taken", res["message"])
        self.assertFalse((self.clone.parent / "app-worktrees").exists())


if __name__ == "__main__":
    unittest.main()
