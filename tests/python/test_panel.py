"""The panel, driven by Textual's own test pilot (real key presses on the real application) against a real engine: its
HTTP server in this process, its own tmux server on a socket under a temporary folder, shell sessions only.

Skipped when the extra « panel » (Textual) is not installed. Every screen seen is searched for the owner's token."""

import asyncio
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import unittest

from manager.api import load_token, serve
from manager.client import Client
from manager.sessions import Sessions
from manager.store import Store
from manager.tmux import Tmux

try:
    import textual  # noqa: F401

    from manager.panel.app import Confirm, NewSession, Panel, SessionScreen, SessionsScreen, screen_text
except ImportError:  # the extra is not installed: the tests below say so and are skipped
    textual = None

STAND_IN_ATTACH = """import json, os, sys
with open(sys.argv[1], "w") as f:
    json.dump({"argv": sys.argv[2:], "tmux": os.environ.get("TMUX")}, f)
"""


def flat(text: str) -> str:
    """A screen as one line with single spaces: a sentence the terminal wrapped reads whole."""
    return " ".join(re.sub(r"[│▌▐▎▊]", " ", text).split())


@unittest.skipUnless(textual is not None, 'the panel\'s extra is not installed: pip install "manager[panel]"')
@unittest.skipUnless(shutil.which("tmux"), "tmux is needed")
class PanelTest(unittest.IsolatedAsyncioTestCase):
    SIZE = (80, 24)

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="mgr-panel-", dir="/tmp")  # short: tmux's socket path has a limit
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)
        self.tmux = Tmux("manager-panel-test", tmpdir=self.tmp)
        self.s = Sessions(Store(os.path.join(self.home, "s.sqlite3")), self.tmux, self.home)
        self.token = load_token(self.home)
        self.srv = serve(self.s, self.token, 0)
        self.s.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.client = Client(self.s.port, self.token)
        self.screens: list[str] = []
        self.work = os.path.join(self.tmp, "work")
        os.makedirs(os.path.join(self.work, "api"))

    async def asyncSetUp(self):
        asyncio.get_running_loop().set_debug(False)  # unittest turns it on: it slows the panel several times over

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.tmux.kill_server()  # this test's own socket
        try:
            for text in self.screens:
                self.assertNotIn(self.token, re.sub(r"\s+", "", text), "the owner's token was on a screen")
        finally:
            shutil.rmtree(self.tmp, ignore_errors=True)

    def panel(self, **kw):
        app = Panel(self.client, home=self.home, here=self.work, refresh_s=0.3, light=kw.pop("light", False), **kw)
        # every notice, as it is given: a toast lives a few seconds, and a busy machine may draw the screen later than
        # that (two tests failed now and then reading only the toasts still shown)
        self.notices: list[str] = []
        given = app.notify

        def notify(message, *args, **kwargs):
            self.notices.append(str(message))
            return given(message, *args, **kwargs)

        app.notify = notify  # type: ignore[method-assign]
        return app

    async def see(self, app, pilot, *texts, timeout=15.0, gone=()):
        """Waits until every text is on the screen (and none of `gone`); returns the screen."""
        end = time.monotonic() + timeout
        shown = ""
        while time.monotonic() < end:
            await pilot.pause(0.05)
            # a notification is read from the application: headless, its toast is drawn without its text
            shown = screen_text(app) + "\n".join(n.message for n in app._notifications)
            self.screens.append(shown)
            one = flat(shown)
            ever = flat(shown + "\n".join(getattr(self, "notices", [])))
            if all(t in ever for t in texts) and not any(g in one for g in gone):
                return shown
        self.fail(f"not seen: {texts} (or still there: {gone}) on\n{shown}")

    async def until(self, pilot, test, timeout=15.0, what=""):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            await pilot.pause(0.05)
            if test():
                return
        self.fail("not true in time: " + what)

    def made(self):
        lead = self.s.create("Build the API", "shell", os.path.join(self.work, "api"), "Backend")
        child = self.s.create("Run the tests", "shell", os.path.join(self.work, "api"), "Backend", parent=lead["id"])
        notes = self.s.create("Notes", "shell", self.work)
        return lead, child, notes

    # ------------------------------------------------------------------ the list
    async def test_the_tree_at_80_columns(self):
        lead, child, notes = self.made()
        app = self.panel()
        async with app.run_test(size=self.SIZE) as pilot:
            shown = await self.see(app, pilot, "Notes", "Backend (2)", "Build the API", "Run the tests", "idle", "Shell")
            lines = shown.splitlines()
            self.assertTrue(all(len(line) <= 80 for line in lines))
            row = {name: next(line for line in lines if name in line) for name in ("Notes", "Build the API", "Run the tests")}
            # the child is drawn under its parent, one step in, and every row holds its name, state and tool whole
            self.assertLess(lines.index(row["Build the API"]), lines.index(row["Run the tests"]))
            self.assertGreater(row["Run the tests"].index("Run the tests"), row["Build the API"].index("Build the API"))
            for line in row.values():
                self.assertIn("○ idle", line)
                self.assertIn("Shell", line)
            self.assertIn("└ Run the tests", row["Run the tests"])
            self.assertIn("…", row["Build the API"])  # the folder, cut from the left at 80 columns: the only thing cut
            await pilot.press("question_mark")
            keys = flat(await self.see(app, pilot, "Keys · Sessions"))
            for words in ("n New", "Open", "a Attach", "s Stop", "r Restart", "x Archive", "q Quit"):
                self.assertIn(words, keys)
            await pilot.press("escape")

    async def test_a_refresh_keeps_the_cursor_and_the_rows(self):
        lead, child, notes = self.made()
        app = self.panel()
        async with app.run_test(size=self.SIZE) as pilot:
            await self.see(app, pilot, "Run the tests")
            screen = app.screen
            self.assertIsInstance(screen, SessionsScreen)
            await pilot.press("down", "down", "down")
            selected = screen.current_key()
            self.assertEqual(selected, "s:" + child["id"])
            rebuilds = screen.rebuilds
            self.s.send(child["id"], "sleep 30")  # its state changes; nothing else does
            await self.see(app, pilot, "working")
            await pilot.pause(1.0)  # several refreshes
            self.assertEqual(screen.current_key(), selected)
            self.assertEqual(screen.rebuilds, rebuilds, "the rows were emptied and filled again on a refresh")
            self.s.create("Later", "shell", self.work)  # a new row: then, and only then, the table is filled again
            await self.see(app, pilot, "Later")
            self.assertEqual(screen.rebuilds, rebuilds + 1)
            self.assertEqual(screen.current_key(), selected)

    # ------------------------------------------------------------------ one session
    async def test_a_line_and_a_key_reach_the_session(self):
        lead, child, notes = self.made()
        app = self.panel()
        async with app.run_test(size=(100, 30)) as pilot:
            await self.see(app, pilot, "Notes")
            await pilot.press("enter")
            await self.see(app, pilot, "Notes", "Type a line")
            self.assertIsInstance(app.screen, SessionScreen)
            await pilot.press("t")
            for ch in "echo panel-was-here-$((6*7))":
                await pilot.press(ch if ch != " " else "space")
            await pilot.press("enter")
            await self.see(app, pilot, "panel-was-here-42")
            # the letters typed did not fire the screen's keys (s, a, x, r are in the line above)
            self.assertEqual(self.s.get(notes["id"])["state"], "running")
            await pilot.press("escape")  # closes the field
            self.assertIsInstance(app.screen, SessionScreen)
            await pilot.press("k")
            await self.see(app, pilot, "Send one key", "Shift+Tab")
            await pilot.press("down", "down", "down", "down", "down", "down", "down", "down", "enter")  # y
            await self.see(app, pilot, "Key y sent")
            await self.until(pilot, lambda: self.s.preview(notes["id"], 5).rstrip().endswith("y"), what="y at the prompt")
            await pilot.press("escape")
            await self.see(app, pilot, "Backend (2)")
            self.assertIsInstance(app.screen, SessionsScreen)

    async def test_stop_and_archive_ask_once(self):
        lead, child, notes = self.made()
        app = self.panel()
        async with app.run_test(size=self.SIZE) as pilot:
            await self.see(app, pilot, "Notes")
            await pilot.press("s")
            await self.see(app, pilot, "Stop « Notes »?")
            self.assertIsInstance(app.screen, Confirm)
            await pilot.press("n")
            await pilot.press("s")
            await self.see(app, pilot, "Stop « Notes »?")
            await pilot.press("escape")
            await pilot.pause(0.5)
            self.assertEqual(self.s.get(notes["id"])["state"], "running", "no and Escape must change nothing")
            await pilot.press("s")
            await self.see(app, pilot, "Stop « Notes »?")
            await pilot.press("y")
            await self.until(pilot, lambda: self.s.get(notes["id"])["state"] == "missing", what="stopped")
            await self.see(app, pilot, "✕ missing")
            await pilot.press("r")  # restart makes its tmux session again
            await self.until(pilot, lambda: self.s.get(notes["id"])["state"] == "running", what="restarted")
            await pilot.press("x")
            await self.see(app, pilot, "Archive « Notes »?")
            await pilot.press("escape")
            await pilot.pause(0.5)
            self.assertFalse(self.s.get(notes["id"]).get("archived"))
            await pilot.press("x")
            await self.see(app, pilot, "Archive « Notes »?")
            await pilot.press("y")
            await self.see(app, pilot, "Archived")
            await self.until(pilot, lambda: "s:" + notes["id"] not in app.screen.by_key, what="out of the list")
            self.assertEqual(app.screen.current_key(), "s:" + lead["id"], "the cursor goes to the nearest session")
            self.assertTrue(self.s.get(notes["id"]).get("archived"))

    async def test_attach_hands_over_the_engines_own_command_without_tmux_in_its_environment(self):
        lead, child, notes = self.made()
        seen = os.path.join(self.tmp, "attach.json")
        stand_in = os.path.join(self.tmp, "attach.py")
        with open(stand_in, "w") as f:
            f.write(STAND_IN_ATTACH)

        def runner(command, env):  # a stand-in for tmux attach: it writes what it was given and ends, as a detach
            import subprocess

            subprocess.run([sys.executable, stand_in, seen, *command], env=env, check=True)

        os.environ["TMUX"] = "/tmp/a-tmux-the-panel-runs-in,1,0"  # as when the panel runs inside tmux
        self.addCleanup(os.environ.pop, "TMUX", None)
        app = self.panel(attach_runner=runner)
        async with app.run_test(size=self.SIZE) as pilot:
            await self.see(app, pilot, "Notes")
            await pilot.press("enter")
            await self.see(app, pilot, "Type a line")
            await pilot.press("a")
            await self.until(pilot, lambda: os.path.exists(seen), what="attach ran")
            with open(seen) as f:
                got = json.load(f)
            self.assertIsNone(got["tmux"])
            argv = got["argv"]
            self.assertEqual(argv[1:3], ["-L", "manager-panel-test"])
            self.assertEqual(argv[-3:], ["attach-session", "-t", "am_" + notes["id"]])
            self.assertEqual(os.environ["TMUX"], "/tmp/a-tmux-the-panel-runs-in,1,0", "only the child loses TMUX")
            await self.see(app, pilot, "Notes", "Type a line")  # back on the same session
            self.assertIsInstance(app.screen, SessionScreen)

    # ------------------------------------------------------------------ start a session
    async def test_a_session_started_from_the_panel_has_what_was_chosen(self):
        lead, child, notes = self.made()
        app = self.panel()
        async with app.run_test(size=self.SIZE) as pilot:
            await self.see(app, pilot, "Notes")
            await pilot.press("n")
            await self.see(app, pilot, "Start a session", "the panel is in")
            dialog = app.screen
            self.assertIsInstance(dialog, NewSession)
            for ch in "Checker":
                await pilot.press(ch)
            dialog.query_one("#folder").value = "api"  # relative: taken from where the panel is
            dialog.query_one("#level").value = "edits"
            dialog.query_one("#access").value = "contained"
            dialog.query_one("#group").value = "Tests"
            dialog.query_one("#parent").value = lead["id"]
            await pilot.press("ctrl+s")
            await self.see(app, pilot, "Checker", "Tests (1)")
            made = next(x for x in self.client.tree()["groups"] if x["name"] == "Tests")["sessions"][0]
            self.assertEqual(
                (made["name"], made["tool"], made["cwd"], made["level"], made["access"], made["parent"]),
                ("Checker", "shell", os.path.join(self.work, "api"), "edits", "contained", lead["id"]),
            )
            await pilot.press("enter")  # the new session is the one selected: Enter opens it
            await self.see(app, pilot, "Checker", "Type a line")

    async def test_n_a_name_and_enter_start_a_shell_here(self):
        app = self.panel()
        async with app.run_test(size=self.SIZE) as pilot:
            await self.see(app, pilot, "No session yet")
            await pilot.press("n")
            await self.see(app, pilot, "Start a session")
            for ch in "First":
                await pilot.press(ch)
            await pilot.press("enter")
            await self.see(app, pilot, "First", "○ idle", "Shell")
            (made,) = self.s.list()
            self.assertEqual((made["tool"], made["cwd"], made["grp"], made["parent"]), ("shell", self.work, "", ""))
            await pilot.press("escape")  # nothing happens on the list
            await pilot.press("n")
            await self.see(app, pilot, "Start a session")
            await pilot.press("escape")  # the dialog closes and starts nothing
            await self.see(app, pilot, "First", gone=("Start a session",))
            self.assertEqual(len(self.s.list()), 1)

    async def test_what_the_engine_refuses_is_said_with_its_reason(self):
        app = self.panel()
        async with app.run_test(size=self.SIZE) as pilot:
            await self.see(app, pilot, "No session yet")
            await pilot.press("n")
            await self.see(app, pilot, "Start a session")
            for ch in "Nowhere":
                await pilot.press(ch)
            app.screen.query_one("#folder").value = "not-a-folder"
            await pilot.press("enter")
            await self.see(app, pilot, "start: no such folder", "not-a-folder")
            self.assertEqual(self.s.list(), [])

    def own_path(self):
        """This test's PATH and HOME: tmux, a shell, and a folder of its own; no claude and no codex."""
        bin_dir = os.path.join(self.tmp, "bin")
        os.makedirs(bin_dir, exist_ok=True)
        saved = {k: os.environ.get(k) for k in ("PATH", "HOME")}

        def restore():
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

        self.addCleanup(restore)
        tmux_dir = os.path.dirname(shutil.which("tmux"))
        os.environ["PATH"] = os.pathsep.join(dict.fromkeys([bin_dir, tmux_dir, "/usr/bin", "/bin"]))
        os.environ["HOME"] = self.tmp
        if shutil.which("claude") or shutil.which("codex"):
            self.skipTest("claude or codex is in a system folder of this machine")
        return bin_dir

    async def test_a_session_screen_says_it_is_a_view_and_passes_the_menu_keys(self):
        lead, child, notes = self.made()
        app = self.panel()
        async with app.run_test(size=self.SIZE) as pilot:
            await self.see(app, pilot, "Notes")
            await pilot.press("enter")  # Notes, the first row
            await self.see(app, pilot, "A view, not its terminal: a attaches", "Passed to it:", "k: Escape")
            self.assertIsInstance(app.screen, SessionScreen)
            # digits, Enter and an arrow reach the shell through the engine's keys route
            await pilot.press("1", "2", "3", "left", "2", "enter")
            await self.until(pilot, lambda: "1223" in self.s.preview(notes["id"], 10), what="the keys at the prompt")
            await self.see(app, pilot, "1223")
            # while a line is typed, the same keys are the field's: nothing passes twice
            await pilot.press("t")
            for ch in "echo 321":
                await pilot.press(ch if ch != " " else "space")
            await pilot.press("enter")
            await self.until(pilot, lambda: "echo 321" in self.s.preview(notes["id"], 10), what="the line")
            self.assertNotIn("3213", self.s.preview(notes["id"], 10))
            self.assertNotIn("echo 3211", self.s.preview(notes["id"], 10))
            await pilot.press("escape", "escape")  # the field, then back
            await self.see(app, pilot, "Backend (2)")

    async def test_a_tool_that_is_not_installed_is_marked_and_refused_with_how_to_get_it(self):
        self.own_path()
        app = self.panel()
        async with app.run_test(size=(100, 30)) as pilot:
            await self.see(app, pilot, "No session yet")
            await pilot.press("n")
            await self.see(app, pilot, "Start a session")
            dialog = app.screen
            self.assertIsInstance(dialog, NewSession)
            await self.until(pilot, lambda: dialog.tools.get("claude", {}).get("installed") is False, what="tools read")
            for ch in "Agent":
                await pilot.press(ch)
            dialog.query_one("#tool").value = "claude"
            await self.see(app, pilot, "Claude Code · not installed", "not installed: install it with: curl")
            await pilot.press("enter")
            await self.see(app, pilot, "Claude Code is not installed here", "install.sh")
            self.assertEqual(self.s.list(), [])
            self.assertEqual(self.tmux.sessions(), {})

    async def test_a_program_that_ended_reads_ended_with_its_status(self):
        bin_dir = self.own_path()
        with open(os.path.join(bin_dir, "codex"), "w") as f:
            f.write("#!/bin/sh\nexit 3\n")
        os.chmod(os.path.join(bin_dir, "codex"), 0o755)
        quits = self.s.create("Quits", "codex", self.work)
        app = self.panel()
        async with app.run_test(size=self.SIZE) as pilot:
            await self.see(app, pilot, "Quits", "✕ ended 3", gone=("working",))
            await pilot.press("enter")
            await self.see(app, pilot, "its program has ended", "exit status 3", "r starts it again")
            self.assertEqual(self.s.get(quits["id"])["exit_status"], 3)

    async def test_the_theme_switches_and_is_kept(self):
        app = Panel(self.client, home=self.home, here=self.work, refresh_s=0.3)
        async with app.run_test(size=self.SIZE) as pilot:
            await self.see(app, pilot, "No session yet")
            self.assertEqual(app.theme, "textual-dark")
            await pilot.press("ctrl+t")
            self.assertEqual(app.theme, "textual-light")
        with open(os.path.join(self.home, "panel.json")) as f:
            self.assertEqual(json.load(f), {"theme": "textual-light"})
        again = Panel(self.client, home=self.home, here=self.work, refresh_s=0.3)
        async with again.run_test(size=self.SIZE) as pilot:
            await self.see(again, pilot, "No session yet")
            self.assertEqual(again.theme, "textual-light")

    async def test_an_engine_that_stops_answering_is_said_once_and_the_rows_stay(self):
        self.made()
        app = self.panel()
        async with app.run_test(size=self.SIZE) as pilot:
            await self.see(app, pilot, "Run the tests")
            self.srv.shutdown()
            self.srv.server_close()
            await self.see(app, pilot, "no engine answers", "Run the tests")


if __name__ == "__main__":
    unittest.main()
