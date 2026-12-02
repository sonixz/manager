"""The tree of the two-pane panel (Loop 003), driven with Textual's pilot against a real engine.

The engine runs in this process on a temporary port, with its own tmux socket and folder; stand-in programs play
Claude Code and Codex. The tmux side of the panel (layout.Layout) is replaced by a recorder: what the tree asks of it
is checked here, and test_two_panes.py checks the real one in a terminal."""

import asyncio
import importlib.util
import os
import shutil
import tempfile
import threading
import time
import unittest

from manager.api import load_token, serve
from manager.client import Client
from manager.sessions import Sessions
from manager.store import Store
from manager.tmux import Tmux

HAS_TEXTUAL = importlib.util.find_spec("textual") is not None
STAND_IN = "#!/bin/sh\necho stand-in $0 $*\nexec sleep 600\n"


class Recorder:
    """What the tree asked of tmux, in order."""

    def __init__(self, links: list[str] | None = None) -> None:
        self.calls: list[tuple] = []
        self.found = links or []
        self.copied: list[str] = []

    def __getattr__(self, name):
        def call(*args):
            self.calls.append((name, *args))
            if name == "links":
                return self.found
            if name == "copy":
                self.copied.append(args[0])
                return ["the tmux buffer", "a file"]
            return None

        return call

    def named(self, name: str) -> list[tuple]:
        return [c for c in self.calls if c[0] == name]


@unittest.skipUnless(shutil.which("tmux"), "tmux is needed")
@unittest.skipUnless(HAS_TEXTUAL, "the panel needs Textual (the extra « panel »)")
class TreeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="mgr-tree-", dir="/tmp")
        self.bin = os.path.join(self.tmp, "bin")
        self.work = os.path.join(self.tmp, "work")
        for d in (self.bin, self.work):
            os.makedirs(d)
        for prog in ("claude", "codex"):
            with open(os.path.join(self.bin, prog), "w") as f:
                f.write(STAND_IN)
            os.chmod(os.path.join(self.bin, prog), 0o755)
        self.saved = {k: os.environ.get(k) for k in ("PATH", "HOME")}
        os.environ["PATH"] = os.pathsep.join(
            [self.bin, os.path.dirname(shutil.which("tmux") or "/usr/bin/tmux"), "/usr/bin", "/bin"]
        )
        os.environ["HOME"] = self.tmp
        self.tmux = Tmux("manager-tree-test", tmpdir=self.tmp)
        self.s = Sessions(Store(os.path.join(self.tmp, "s.sqlite3")), self.tmux, os.path.join(self.tmp, "home"))
        self.srv = serve(self.s, load_token(self.s.home), 0)
        self.s.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.client = Client(self.s.port, load_token(self.s.home))

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.tmux.kill_server()  # this test's own socket
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(self.tmp, ignore_errors=True)

    def drive(self, steps, rec: Recorder | None = None, size=(30, 24)):
        from manager.panel.tree import Tree

        rec = rec or Recorder()
        app = Tree(self.client, rec, home=self.s.home, here=self.work, refresh_s=0.3)  # type: ignore[arg-type]

        async def run():
            async with app.run_test(size=size) as pilot:
                await pilot.pause(0.8)
                await steps(app, pilot)

        asyncio.run(run())
        return app, rec

    def wait(self, what, timeout=10.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if what():
                return
            time.sleep(0.05)
        self.fail("not seen")

    def names(self) -> dict[str, dict]:
        return {s["name"]: s for g in self.client.tree()["groups"] for s in g["sessions"]}

    def test_the_right_pane_follows_the_cursor_and_enter_gives_it_the_keys(self):
        a = self.client.create(name="Alpha", tool="shell", cwd=self.work)
        b = self.client.create(name="Beta", tool="codex", cwd=self.work, level="ask")

        async def steps(app, pilot):
            from manager.panel.app import screen_text

            text = screen_text(app)
            self.assertIn("○ ❯ Alpha", text)
            self.assertIn("◎ Beta ?", text)
            await pilot.press("down")
            await pilot.pause(0.4)
            await pilot.press("enter")
            await pilot.pause(0.3)
            await pilot.press("question_mark")
            await pilot.pause(0.3)
            self.assertIn("Ctrl+Space", screen_text(app))
            await pilot.press("escape")
            await pilot.pause(0.3)

        _app, rec = self.drive(steps)
        shown = [c[1] for c in rec.named("show")]
        self.assertEqual(shown[0], f"am_{a['id']}")  # at once, the first session
        self.assertIn(f"am_{b['id']}", shown)
        self.assertEqual(len(rec.named("focus_session")), 1)
        self.assertTrue(any("« Beta »" in c[1] for c in rec.named("set_status")))
        wide = [c[1] for c in rec.named("tree_wide")]
        self.assertIn(True, wide)  # the keys took the whole window, and gave it back
        self.assertEqual(wide[-1], False)

    def test_rename_move_to_a_new_group_fold_and_remove(self):
        a = self.client.create(name="Alpha", tool="shell", cwd=self.work)

        async def steps(app, pilot):
            from textual.widgets import Input

            await pilot.press("e")
            await pilot.pause(0.3)
            app.screen.query_one(Input).value = "Renamed"
            await pilot.press("enter")
            await pilot.pause(0.6)
            await pilot.press("g")
            await pilot.pause(0.3)
            await pilot.press("down", "enter")  # (no group), then « A new group… »
            await pilot.pause(0.3)
            app.screen.query_one(Input).value = "Backend"
            await pilot.press("enter")
            await pilot.pause(0.8)
            await pilot.press("up")  # the group's row
            await pilot.pause(0.2)
            await pilot.press("left")
            await pilot.pause(0.8)
            self.assertNotIn("Renamed", [r.session["name"] for r in app.screen.shown_rows if r.session])
            await pilot.press("right", "down")
            await pilot.pause(0.6)
            await pilot.press("d")
            await pilot.pause(0.3)
            await pilot.press("y")
            await pilot.pause(0.8)

        self.drive(steps)
        tree = self.client.tree()
        self.assertEqual(tree["groups"][1]["name"], "Backend")
        self.assertFalse(tree["groups"][1]["folded"])
        self.assertEqual(self.names(), {})
        self.assertEqual(self.s.store.get(a["id"]), None)

    def test_stop_restart_resume_fork_wrap_up_and_archive(self):
        a = self.client.create(name="Agent", tool="codex", cwd=self.work)

        async def steps(app, pilot):
            await pilot.press("f")  # fork: the copy's name proposed
            await pilot.pause(0.3)
            await pilot.press("enter")
            await pilot.pause(1.0)
            app.screen.table.move_cursor(row=0)
            await pilot.pause(0.3)
            await pilot.press("w", "y")  # wrap up: asks, then the agent is asked for its summary
            await pilot.pause(1.0)
            self.assertEqual(self.client.session(a["id"])["activity"], "wrapping")
            await pilot.press("s", "y")
            await pilot.pause(1.0)
            await pilot.press("r")
            await pilot.pause(1.0)
            await pilot.press("u", "y")
            await pilot.pause(1.0)
            app.screen.table.move_cursor(row=1)
            await pilot.pause(0.3)
            await pilot.press("x", "y")
            await pilot.pause(1.0)

        _app, rec = self.drive(steps)
        names = self.names()
        self.assertEqual(list(names), ["Agent"])  # the fork was made, then archived
        forks = [s for s in self.s.store.all(archived=True) if s["name"] == "Agent (fork)"]
        self.assertEqual((len(forks), forks[0]["parent"], bool(forks[0]["archived"])), (1, a["id"], True))
        self.assertEqual(self.client.session(a["id"])["state"], "running")  # stopped, started again, resumed
        self.assertGreaterEqual(
            len([c for c in rec.named("show") if c[1] == f"am_{a['id']}"]), 2
        )  # shown again after the restart

    def test_links_are_listed_and_one_is_copied(self):
        self.client.create(name="Login", tool="shell", cwd=self.work)
        rec = Recorder(["https://example.com/newest", "https://example.com/older"])

        async def steps(app, pilot):
            from manager.panel.app import screen_text

            await pilot.press("l")
            await pilot.pause(0.5)
            text = screen_text(app)
            self.assertIn("https://example.com/newest", text)
            self.assertIn("Enter copies it", text)
            await pilot.press("enter")
            await pilot.pause(0.3)

        self.drive(steps, rec, size=(80, 24))
        self.assertEqual(rec.copied, ["https://example.com/newest"])

    def test_the_new_session_dialog_keeps_the_installed_tools(self):
        os.remove(os.path.join(self.bin, "claude"))

        async def steps(app, pilot):
            from manager.panel.app import screen_text

            await pilot.press("n")
            await pilot.pause(0.8)
            self.assertIn("Start a session", screen_text(app))
            self.assertFalse(app.tools["claude"]["installed"])
            self.assertTrue(app.tools["codex"]["installed"])
            await pilot.press("escape")
            await pilot.pause(0.3)

        _app, rec = self.drive(steps, size=(80, 30))
        self.assertEqual([c[1] for c in rec.named("tree_wide")][-1], False)

    def notices(self, app) -> list[str]:
        said: list[str] = []
        given = app.notify

        def notify(message, *args, **kwargs):
            said.append(str(message))
            return given(message, *args, **kwargs)

        app.notify = notify
        return said

    def test_a_session_made_here_gets_the_keys_and_the_status_line_says_so(self):
        self.client.create(name="Alpha", tool="shell", cwd=self.work)
        self.client.create(name="Beta", tool="shell", cwd=self.work)  # two: the tree keeps the keys at the start

        async def steps(app, pilot):
            from textual.widgets import Input

            self.assertEqual(rec.named("focus_session"), [])
            await pilot.press("n")
            await pilot.pause(0.5)
            app.screen.query_one("#name", Input).value = "Made here"
            await pilot.press("ctrl+s")
            await pilot.pause(1.5)

        rec = Recorder()
        _app, rec = self.drive(steps, rec, size=(80, 30))
        made = self.names()["Made here"]
        order = [c[0] for c in rec.calls if c[0] in ("show", "focus_session")]
        self.assertEqual(order[-2:], ["show", "focus_session"], "shown, then given the keys")
        self.assertEqual(rec.named("show")[-1][1], f"am_{made['id']}")
        self.assertEqual(len(rec.named("focus_session")), 1)
        self.assertTrue(any("Keys go to « Made here » now" in c[1] for c in rec.named("set_status")))
        self.assertEqual([c[1] for c in rec.named("tree_wide")][-1], False)

    def test_where_the_keys_go_when_the_panel_opens(self):
        from manager.panel.app import keep

        a = self.client.create(name="Alpha", tool="shell", cwd=self.work)

        async def nothing(app, pilot):
            await pilot.pause(0.3)

        # one session, its program running: it gets the keys
        _app, rec = self.drive(nothing)
        self.assertEqual(rec.named("show")[0][1], f"am_{a['id']}")
        self.assertEqual(len(rec.named("focus_session")), 1)
        self.assertTrue(any("Keys go to « Alpha »" in c[1] for c in rec.named("set_status")))

        # two, and none shown last: the tree keeps the keys
        b = self.client.create(name="Beta", tool="shell", cwd=self.work)
        keep(self.s.home, shown="")
        _app, rec = self.drive(nothing)
        self.assertEqual(rec.named("focus_session"), [])

        # two, one shown last time: that one, the cursor on it
        keep(self.s.home, shown=b["id"])
        app, rec = self.drive(nothing)
        self.assertEqual(rec.named("show")[0][1], f"am_{b['id']}")
        self.assertEqual(len(rec.named("focus_session")), 1)

        # the one shown last has stopped: the tree keeps the keys
        self.client.stop(b["id"])
        _app, rec = self.drive(nothing)
        self.assertEqual(rec.named("focus_session"), [])

    def test_restart_asks_when_the_program_runs_and_a_stray_letter_is_said(self):
        a = self.client.create(name="Alpha", tool="shell", cwd=self.work)
        self.client.create(name="Beta", tool="shell", cwd=self.work)
        pid = self.tmux.run("display-message", "-p", "-t", f"=am_{a['id']}:", "#{pane_pid}").strip()

        async def steps(app, pilot):
            from manager.panel.app import Confirm, screen_text

            said = self.notices(app)
            await pilot.press("r")
            await pilot.pause(0.4)
            self.assertIsInstance(app.screen, Confirm)
            self.assertIn("Restart « Alpha »?", screen_text(app))
            await pilot.press("n")
            await pilot.pause(0.6)
            for key in ("j", "c", "h", "o"):  # « echo » without its e: not commands
                await pilot.press(key)
            await pilot.pause(0.3)
            self.assertEqual(len([m for m in said if m.startswith("That key went to the tree")]), 4)
            self.assertIn("Enter: type in « Alpha »", said[-1])

        self.drive(steps, size=(80, 30))
        self.assertEqual(self.tmux.run("display-message", "-p", "-t", f"=am_{a['id']}:", "#{pane_pid}").strip(), pid)


if __name__ == "__main__":
    unittest.main()
