"""A tool whose program is not installed, and a program that has ended (Loop 002a).

The engine looks the program up at each start, on its PATH and then in ~/.local/bin: it refuses a session it could
only start dead, says how to get the program, and finds one installed after it started. A session whose program has
ended reads « exited » with the exit status tmux kept. Its own tmux socket under a temporary folder; HOME and PATH are
this test's."""

import os
import shutil
import tempfile
import threading
import time
import unittest

from manager import sessions as sessions_module
from manager.api import load_token, serve
from manager.client import Client, EngineError
from manager.sessions import Sessions
from manager.store import Store
from manager.tmux import Tmux

STAND_IN = "#!/bin/sh\necho stand-in for $0\nexec sleep 60\n"


@unittest.skipUnless(shutil.which("tmux"), "tmux is needed")
class ProgramsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="mgr-prog-", dir="/tmp")  # short: tmux's socket path has a limit
        self.bin = os.path.join(self.tmp, "bin")
        self.work = os.path.join(self.tmp, "work")
        for d in (self.bin, self.work):
            os.makedirs(d)
        tmux_dir = os.path.dirname(shutil.which("tmux") or "/usr/bin/tmux")
        self.saved = {k: os.environ.get(k) for k in ("PATH", "HOME")}
        # a PATH with tmux, a shell and this test's own folder: no claude, no codex
        os.environ["PATH"] = os.pathsep.join(dict.fromkeys([self.bin, tmux_dir, "/usr/bin", "/bin"]))
        os.environ["HOME"] = self.tmp
        for found in ("claude", "codex"):
            if shutil.which(found):
                self.skipTest(f"{found} is in a system folder of this machine: cannot test it missing")
        self.tmux = Tmux("manager-prog-test", tmpdir=self.tmp)
        self.s = Sessions(Store(os.path.join(self.tmp, "s.sqlite3")), self.tmux, os.path.join(self.tmp, "home"))
        self.token = load_token(self.s.home)
        self.srv = serve(self.s, self.token, 0)
        self.s.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.client = Client(self.s.port, self.token)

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

    def put(self, folder: str, name: str, text: str = STAND_IN) -> None:
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, name)
        with open(path, "w") as f:
            f.write(text)
        os.chmod(path, 0o755)

    def test_a_tool_that_is_not_installed_is_refused_and_leaves_nothing(self):
        with self.assertRaises(EngineError) as said:
            self.client.create(name="Agent", tool="claude", cwd=self.work)
        self.assertEqual(said.exception.status, 400)
        sentence = str(said.exception)
        for words in ("Claude Code is not installed", "« claude »", "curl -fsSL https://claude.ai/install.sh | bash", "log in"):
            self.assertIn(words, sentence)
        self.assertEqual(sentence.count(". "), 0, "one sentence")
        self.assertEqual(self.s.store.all(), [])
        self.assertEqual(self.tmux.sessions(), {})
        tools = self.client.tools()
        self.assertEqual({k: v["installed"] for k, v in tools.items()}, {"claude": False, "codex": False, "gemini": False, "opencode": False, "shell": True})
        self.assertIn("install.sh", tools["claude"]["install"])
        self.assertEqual(tools["claude"]["program"], "claude")

    def test_a_program_installed_after_the_engine_started_is_found(self):
        with self.assertRaises(EngineError):
            self.client.create(name="Agent", tool="codex", cwd=self.work)
        self.put(self.bin, "codex")  # installed now, on the engine's PATH; the engine is not restarted
        self.assertTrue(self.client.tools()["codex"]["installed"])
        made = self.client.create(name="Agent", tool="codex", cwd=self.work)
        self.assertEqual(made["state"], "running")

    def test_local_bin_is_looked_in_and_given_to_the_session(self):
        # where Claude Code's installer puts it: not on this PATH, as on a fresh login before the install
        local_bin = os.path.join(self.tmp, ".local", "bin")
        self.put(local_bin, "claude")
        self.assertNotIn(local_bin, os.environ["PATH"].split(os.pathsep))
        self.assertTrue(self.client.tools()["claude"]["installed"])
        made = self.s.create("Agent", "claude", self.work)
        self.assertEqual(made["state"], "running")
        self.assertIn(local_bin, self.s.session_env(made["id"])["PATH"].split(os.pathsep))
        end = time.monotonic() + 10
        while time.monotonic() < end and "stand-in for" not in self.s.preview(made["id"]):
            time.sleep(0.1)
        self.assertIn(f"stand-in for {local_bin}/claude", self.s.preview(made["id"]))

    def test_a_program_that_ended_reads_exited_with_its_status(self):
        self.put(self.bin, "codex", "#!/bin/sh\nexit 3\n")
        made = self.s.create("Quits", "codex", self.work)
        end = time.monotonic() + 10
        d = self.s.get(made["id"])
        while time.monotonic() < end and d["state"] != "exited":
            time.sleep(0.1)
            d = self.s.get(made["id"])
        self.assertEqual((d["state"], d["activity"], d["exit_status"]), ("exited", "exited", 3))
        self.assertEqual(d["message"], "exit status 3")
        # the program removed afterwards: a restart is refused with the same sentence, not started dead
        os.remove(os.path.join(self.bin, "codex"))
        with self.assertRaises(ValueError) as said:
            self.s.restart(made["id"])
        self.assertIn("Codex is not installed", str(said.exception))
        # a program not found by the shell that runs it: 127, said in words
        self.put(self.bin, "codex", "#!/bin/sh\nexec a-program-that-is-not-there\n")
        self.s.restart(made["id"])
        end = time.monotonic() + 10
        d = self.s.get(made["id"])
        while time.monotonic() < end and d.get("exit_status") != 127:
            time.sleep(0.1)
            d = self.s.get(made["id"])
        self.assertEqual(d["message"], "exit status 127: its program was not found")

    def test_the_lookup_follows_the_path_each_time(self):
        self.assertIsNone(sessions_module.find_program("claude"))
        self.put(self.bin, "claude")
        self.assertEqual(sessions_module.find_program("claude"), os.path.join(self.bin, "claude"))
        self.assertTrue(sessions_module.find_program("shell"))


if __name__ == "__main__":
    unittest.main()
