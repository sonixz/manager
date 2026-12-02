"""The panel's two panes in a real terminal (Loop 003).

A test tmux server plays the person's terminal: one of its panes runs `manager panel`, exactly as typed, and the test
types into that terminal with send-keys and reads it with capture-pane. The panel starts its own engine (its own port,
tmux socket and data folder, an environment built from nothing), builds its panes on the engine's tmux server, and the
test checks what reaches which session. A `tmux` on the PATH before the real one writes down every tmux command run by
the panel and the engine: each must name the engine's socket. Every engine started here is stopped by its own pid.
"""

import importlib.util
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest

from manager import config, engine
from manager.client import Client
from manager.panel.layout import Layout, link_file
from manager.tmux import Tmux

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SOCKET, TERM = "manager-2p-test", "manager-2p-term"
REAL_TMUX = shutil.which("tmux") or "tmux"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@unittest.skipUnless(shutil.which("tmux"), "tmux is needed")
@unittest.skipUnless(importlib.util.find_spec("textual"), "the panel needs Textual (the extra « panel »)")
class TwoPanesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="mgr-2p-", dir="/tmp")  # short: tmux's socket path has a limit
        self.home = os.path.join(self.tmp, "data")
        self.work = os.path.join(self.tmp, "work")
        self.bin = os.path.join(self.tmp, "bin")
        for d in (self.work, self.bin):
            os.makedirs(d)
        open(os.path.join(self.tmp, ".hushlogin"), "w").close()  # a quiet login shell in the sessions
        self.log = os.path.join(self.tmp, "tmux-commands.log")
        with open(os.path.join(self.bin, "tmux"), "w") as f:  # writes down each tmux command, then runs the real one
            f.write(f'#!/bin/sh\nprintf "%s\\n" "$*" >> "{self.log}"\nexec "{REAL_TMUX}" "$@"\n')
        os.chmod(os.path.join(self.bin, "tmux"), 0o755)
        self.port = free_port()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.addCleanup(self.stop_what_was_started)
        self.engine_tmux = Tmux(SOCKET, binary=REAL_TMUX, tmpdir=self.tmp)

    def env(self) -> dict:
        return {
            "PATH": os.pathsep.join([self.bin, os.path.dirname(sys.executable), os.path.dirname(REAL_TMUX), "/usr/bin", "/bin"]),
            "HOME": self.tmp,
            "LANG": "C.UTF-8",
            "TERM": "xterm-256color",
            "PYTHONPATH": ROOT,
            "TMUX_TMPDIR": self.tmp,
            "MANAGER_HOME": self.home,
            "MANAGER_PORT": str(self.port),
            "MANAGER_TMUX_SOCKET": SOCKET,
            "MANAGER_HOST_SAMPLE": "off",
        }

    def stop_what_was_started(self) -> None:
        rec = engine.read_record(self.home)
        if rec and rec.get("mark"):
            engine.terminate(int(rec["pid"]), rec["mark"])  # this test's engine, by its own pid and start mark
        for sock in (TERM, SOCKET):
            subprocess.run([REAL_TMUX, "-L", sock, "kill-server"], env={"PATH": "/usr/bin:/bin", "TMUX_TMPDIR": self.tmp},
                           capture_output=True)  # fmt: skip

    # ------------------------------------------------------------------ the person's terminal
    def term(self, *args: str) -> str:
        out = subprocess.run([REAL_TMUX, "-L", TERM, *args], env=self.env(), capture_output=True, text=True, timeout=10)
        return out.stdout

    def keys(self, *keys: str) -> None:
        self.term("send-keys", "-t", "t", *keys)

    def type(self, text: str) -> None:
        self.term("send-keys", "-t", "t", "-l", text)

    def screen(self) -> str:
        return self.term("capture-pane", "-p", "-t", "t")

    def wait(self, what, timeout: float = 15.0, said: str = ""):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            got = what()
            if got:
                return got
            time.sleep(0.1)
        self.fail(f"not seen in {timeout} s: {said}\n--- the terminal:\n{self.screen()}")

    def open_panel(self, width: int = 120, height: int = 32) -> Layout:
        cmd = f"cd {self.work} && {sys.executable} -m manager panel; echo PANEL-EXIT $?; sleep 600"
        self.term("new-session", "-d", "-s", "t", "-x", str(width), "-y", str(height), cmd)
        name = self.wait(self.panel_name, 30, "the panel session")
        self.layout = Layout(self.engine_tmux, name)
        self.wait(lambda: "Ctrl+Space" in self.screen(), 20, "the status line")
        # the tree has read the engine once, with no session yet: where the keys go at the start is settled (the
        # tree keeps them), and the sessions the tests make later do not take them
        self.wait(lambda: "No session yet" in self.screen(), 20, "the empty tree")
        rec = engine.read_record(self.home)
        cfg = config.load(self.env())
        with open(cfg.token_path, encoding="utf-8") as f:
            self.client = Client(self.port, f.read().strip())
        self.assertTrue(rec and rec["tmux_socket"] == SOCKET)
        return self.layout

    def panel_name(self) -> str:
        names = self.engine_tmux.run("list-sessions", "-F", "#{session_name}", check=False).split()
        return next((n for n in names if n.startswith("panel-")), "")

    def session_screen(self, sid: str) -> str:
        return self.engine_tmux.run("capture-pane", "-p", "-J", "-S", "-50", "-t", f"=am_{sid}:", check=False)

    def nested_on(self) -> str:
        """The session the session pane's tmux client shows."""
        tty = self.engine_tmux.run("display-message", "-p", "-t", self.layout.session_pane, "#{pane_tty}", check=False).strip()
        for line in self.engine_tmux.run("list-clients", "-F", "#{client_tty} #{session_name}", check=False).splitlines():
            if line.startswith(tty + " "):
                return line.split(" ", 1)[1]
        return ""

    # ------------------------------------------------------------------ the tests
    def test_typing_reaches_the_session_shown_and_nothing_else(self):
        lay = self.open_panel()
        a = self.client.create(name="Alpha", tool="shell", cwd=self.work)
        b = self.client.create(name="Beta", tool="shell", cwd=self.work)
        screen = self.wait(lambda: (s := self.screen()) and "Alpha" in s and "Beta" in s and s, said="the tree")
        for words in ("Sessions", "Ctrl+Space", "to the session", "? keys"):
            self.assertIn(words, screen)
        self.wait(lambda: self.nested_on() == f"am_{a['id']}", said="Alpha shown on the right")
        self.wait(lambda: "$" in self.session_screen(a["id"]), said="Alpha's prompt")

        # Enter: the focus goes to the session; what is typed reaches it
        self.keys("Enter")
        self.wait(lambda: lay.focused() == "session", said="focus on the session")
        self.type("echo one-$((40+2))")
        self.keys("Enter")
        self.wait(lambda: "one-42" in self.session_screen(a["id"]), said="a typed line")
        self.type("cat -v")
        self.keys("Enter")
        time.sleep(0.4)
        self.keys("Escape")
        self.type("x")
        self.keys("Up")
        self.type("y")
        self.keys("Enter")
        self.wait(lambda: "^[x^[[Ay" in self.session_screen(a["id"]) or "^[xy" in self.session_screen(a["id"]), said="Escape and Up")  # fmt: skip
        self.keys("C-c")
        self.wait(lambda: self.session_screen(a["id"]).rstrip().endswith("$"), said="Ctrl+C ends cat")
        self.term("set-buffer", "pasted-words")
        self.term("paste-buffer", "-p", "-t", "t")
        self.wait(lambda: "pasted-words" in self.session_screen(a["id"]), said="a paste")
        self.keys("C-u")
        # nowhere else: not the other session, not the tree
        for text in ("one-42", "pasted-words", "cat -v"):
            self.assertNotIn(text, self.session_screen(b["id"]))
            self.assertNotIn(text, self.engine_tmux.run("capture-pane", "-p", "-t", lay.tree_pane))

        # Ctrl+Space: back to the tree; keys there never reach the session
        self.keys("C-Space")
        self.wait(lambda: lay.focused() == "tree", said="focus on the tree")
        before = self.session_screen(a["id"])
        self.type("jkv")
        time.sleep(0.6)
        self.assertEqual(self.session_screen(a["id"]), before)

        # another session: shown on the right; the time it takes is measured
        t0 = time.monotonic()
        self.keys("Down")
        self.wait(lambda: self.nested_on() == f"am_{b['id']}", said="Beta shown")
        switch = time.monotonic() - t0
        self.assertLess(switch, 2.0)
        print(f"\n[two panes] switch to another session: {switch * 1000:.0f} ms (seen by the test)", file=sys.stderr)
        self.wait(lambda: " Beta " in self.screen().splitlines()[0], said="Beta over the right pane")
        self.keys("Up")
        self.wait(lambda: self.nested_on() == f"am_{a['id']}", said="Alpha shown again")

        # a long link printed in the session: listed whole, copied with l then Enter
        url = "https://example.com/oauth/authorize?client=" + "x" * 150 + "&state=end"
        self.client.send(a["id"], f"printf '%s\\n' '{url}'")
        self.wait(lambda: "state=end" in self.session_screen(a["id"]), said="the link printed")
        self.assertEqual(lay.links(f"am_{a['id']}")[0], url)
        self.type("l")
        self.wait(lambda: "Links on" in self.screen(), said="the links")
        self.keys("Enter")
        self.wait(lambda: os.path.exists(link_file(self.home)), said="the link's file")
        with open(link_file(self.home), encoding="utf-8") as f:
            self.assertEqual(f.read().strip(), url)
        self.assertEqual(self.engine_tmux.run("show-buffer").strip(), url)
        self.assertEqual(oct(os.stat(link_file(self.home)).st_mode & 0o777), "0o600")

        # z: the session alone, the whole width; Ctrl+Space brings the tree back
        self.wait(lambda: not lay.zoomed(), said="the dialog closed")
        self.type("z")
        self.wait(lambda: lay.zoomed() and lay.focused() == "session", said="the tree hidden")
        self.keys("C-Space")
        self.wait(lambda: not lay.zoomed() and lay.focused() == "tree", said="the tree back")

        # the session shown is stopped: the pane says so, the tree goes on
        self.client.stop(a["id"])
        self.wait(
            lambda: "has stopped" in self.engine_tmux.run("capture-pane", "-p", "-t", lay.session_pane), said="stopped, said"
        )
        self.wait(lambda: "Alpha" in self.screen(), said="the tree still there")

        # the panel's session is not one of the engine's
        listed = [s["id"] for g in self.client.tree()["groups"] for s in g["sessions"]]
        self.assertEqual(sorted(listed), sorted([a["id"], b["id"]]))

        # q: the panel ends, its session with it; the sessions and the engine stay
        self.type("q")
        self.wait(lambda: not self.panel_name(), said="the panel session gone")
        self.wait(lambda: "PANEL-EXIT 0" in self.screen(), said="manager panel returned 0")
        self.assertIn(f"am_{b['id']}", self.engine_tmux.run("list-sessions", "-F", "#{session_name}"))
        self.assertTrue(engine.identify(self.home, self.port).running)

        # every tmux command of the panel and the engine named the engine's socket
        with open(self.log, encoding="utf-8") as f:
            lines = [ln.strip() for ln in f if ln.strip()]
        self.assertTrue(any("attach-session" in ln for ln in lines))
        strays = [ln for ln in lines if ln != "-V" and f"-L {SOCKET}" not in ln]
        self.assertEqual(strays, [], "a tmux command without the engine's socket")

    def test_a_narrow_terminal_and_a_terminal_closed(self):
        lay = self.open_panel(width=80, height=24)
        a = self.client.create(name="Narrow", tool="shell", cwd=self.work)
        self.wait(lambda: self.nested_on() == f"am_{a['id']}", said="shown")
        width = int(self.engine_tmux.run("display-message", "-p", "-t", lay.session_pane, "#{pane_width}").strip())
        self.assertGreaterEqual(width, 45)
        self.type("z")
        self.wait(lambda: lay.zoomed(), said="the tree hidden")
        self.assertEqual(int(self.engine_tmux.run("display-message", "-p", "-t", lay.session_pane, "#{pane_width}").strip()), 80)
        self.keys("C-Space")
        self.wait(lambda: not lay.zoomed() and lay.focused() == "tree", said="the tree back")
        # n, a name, Enter: the new session gets the keys, so the first words typed reach it (the owner's « I type
        # and nothing appears » after making one)
        self.type("n")
        self.wait(lambda: "Start a session" in self.screen(), said="the new-session dialog")
        self.type("Made")
        self.keys("Enter")
        made = self.wait(lambda: next((x for g in self.client.tree()["groups"] for x in g["sessions"] if x["name"] == "Made"), None), said="made")  # fmt: skip
        self.wait(lambda: lay.focused() == "session" and self.nested_on() == f"am_{made['id']}", said="the keys to the new session")  # fmt: skip
        self.wait(lambda: "Keys go to « Made » now" in self.screen(), said="the status line says so")
        self.wait(lambda: "$" in self.session_screen(made["id"]), said="its prompt")
        self.type("echo made-$((6*7))")
        self.keys("Enter")
        self.wait(lambda: "made-42" in self.session_screen(made["id"]), said="the first words in the new session")
        self.assertEqual(self.client.session(a["id"])["name"], "Narrow", "nothing typed went to the tree")
        # the person closes the terminal: the panel session ends, nothing else
        self.term("kill-server")
        self.wait(lambda: not self.panel_name(), said="the panel session gone with its terminal")
        self.assertIn(f"am_{a['id']}", self.engine_tmux.run("list-sessions", "-F", "#{session_name}"))
        self.assertTrue(engine.identify(self.home, self.port).running)


if __name__ == "__main__":
    unittest.main()
