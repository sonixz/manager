"""The engine as a process (Loop 002a): `manager panel` starts one when none answers, it outlives the panel, `manager
status` knows it and `manager stop` ends it by its pid; a stop never touches a process it cannot identify.

Everything here has its own port, tmux socket, data folder and TMUX_TMPDIR, in an environment built from nothing.
Every engine a test starts is stopped by its own pid in the cleanup, whatever happened."""

import http.server
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import unittest

from manager import engine

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FAKE_TEXTUAL = (
    "import importlib.machinery, sys, types; m = types.ModuleType('textual'); "
    "m.__spec__ = importlib.machinery.ModuleSpec('textual', None); sys.modules['textual'] = m; "
)
# the panel itself is replaced by a line that proves it was given a working client
STUB_PANEL = (
    "import manager.panel as p; "
    "p.run = lambda client, home, here=None, said='': print('PANEL', client.health()['ok'], len(client.tools())) or 0; "
)
MAIN = "from manager.__main__ import main; sys.exit(main(['panel']))"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@unittest.skipUnless(shutil.which("tmux"), "tmux is needed")
class EngineProcessTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="mgr-ep-", dir="/tmp")  # short: tmux's socket path has a limit
        self.home = os.path.join(self.tmp, "data")
        self.port = free_port()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.addCleanup(self.stop_what_was_started)

    def env(self, **extra: str) -> dict:
        base = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": self.tmp,
            "LANG": "C.UTF-8",
            "PYTHONPATH": ROOT,
            "TMUX_TMPDIR": self.tmp,
            "MANAGER_HOME": self.home,
            "MANAGER_PORT": str(self.port),
            "MANAGER_TMUX_SOCKET": "manager-ep-test",
            "MANAGER_HOST_SAMPLE": "off",
        }
        base.update(extra)
        return base

    def run_code(self, code: str, **extra: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-c", code], env=self.env(**extra), capture_output=True, text=True, timeout=60, cwd=self.tmp
        )

    def manager(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-m", "manager", *args], env=self.env(), capture_output=True, text=True, timeout=60, cwd=self.tmp
        )

    def stop_what_was_started(self) -> None:
        rec = engine.read_record(self.home)
        if rec and rec.get("mark"):
            engine.terminate(int(rec["pid"]), rec["mark"])  # this test's engine, by its own pid and start mark
        subprocess.run(
            ["tmux", "-L", "manager-ep-test", "kill-server"],
            env={"PATH": os.environ.get("PATH", ""), "TMUX_TMPDIR": self.tmp},
            capture_output=True,
        )

    def test_the_panel_starts_an_engine_that_outlives_it_and_stop_ends_it(self):
        out = self.run_code(FAKE_TEXTUAL + STUB_PANEL + MAIN)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("PANEL True 3", out.stdout)
        lines = out.stderr.strip().splitlines()
        self.assertEqual(len(lines), 1, out.stderr)
        for words in ("started in the background", engine.log_path(self.home), "manager stop"):
            self.assertIn(words, lines[0])
        # the panel has ended; its engine answers, in a session of its own, on the loopback only
        found = engine.identify(self.home, self.port)
        self.assertTrue(found.running, found.why)
        self.assertEqual(os.getsid(found.pid), found.pid)
        self.assertIn(f"pid {found.pid}", lines[0])
        with open(engine.log_path(self.home), encoding="utf-8") as f:
            self.assertIn(f"ready on http://127.0.0.1:{self.port}", f.read())
        status = self.manager("status")
        self.assertEqual(status.returncode, 0)
        self.assertIn(f"running: pid {found.pid}, port {self.port}", status.stdout)
        # a second panel finds it and starts nothing
        again = self.run_code(FAKE_TEXTUAL + STUB_PANEL + MAIN)
        self.assertEqual((again.returncode, again.stderr.strip()), (0, ""))
        self.assertEqual(engine.identify(self.home, self.port).pid, found.pid)
        stopped = self.manager("stop")
        self.assertEqual(stopped.returncode, 0, stopped.stderr)
        self.assertIn(f"stopped the engine (pid {found.pid}", stopped.stdout)
        self.assertIsNone(engine.process_mark(found.pid))
        self.assertIsNone(engine.read_record(self.home))
        status = self.manager("status")
        self.assertEqual(status.returncode, 7)
        self.assertIn("not running", status.stdout)
        self.assertEqual(self.manager("stop").returncode, 0)  # nothing to stop: said, not an error

    def test_an_engine_that_cannot_start_is_said_with_its_own_reason(self):
        empty = os.path.join(self.tmp, "bin")
        os.makedirs(empty)
        out = self.run_code(FAKE_TEXTUAL + STUB_PANEL + MAIN, PATH=empty)  # no tmux on this PATH
        self.assertEqual(out.returncode, 7, out.stderr)
        lines = out.stderr.strip().splitlines()
        self.assertEqual(len(lines), 1, out.stderr)
        self.assertIn("the engine stopped while starting (exit 2): tmux is not installed", lines[0])
        self.assertNotIn("PANEL", out.stdout)

    def test_stop_never_touches_what_it_cannot_identify(self):
        # a live process of this test and a port that answers /health as another engine, under a record that names both
        other = subprocess.Popen(["sleep", "60"])
        self.addCleanup(other.wait)
        self.addCleanup(other.kill)  # by its own handle

        class Other(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                body = json.dumps({"ok": True, "version": "9", "instance": "someone-else"}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", self.port), Other)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        os.makedirs(os.path.join(self.home, "runtime"))
        with open(engine.record_path(self.home), "w", encoding="utf-8") as f:
            json.dump({"pid": other.pid, "mark": engine.process_mark(other.pid), "port": self.port, "instance": "mine"}, f)
        out = self.manager("stop")
        self.assertEqual(out.returncode, 8, out.stdout + out.stderr)
        self.assertIn("nothing stopped", out.stderr)
        self.assertIsNone(other.poll(), "a process that was not identified was signalled")
        self.assertEqual(self.manager("status").returncode, 8)
        # no record at all: the port answers, nothing is ours
        os.remove(engine.record_path(self.home))
        out = self.manager("stop")
        self.assertEqual(out.returncode, 8)
        self.assertIsNone(other.poll())
        # a record whose pid was given to another process later (another start mark): not ours either
        with open(engine.record_path(self.home), "w", encoding="utf-8") as f:
            json.dump({"pid": other.pid, "mark": "1", "port": self.port, "instance": "someone-else"}, f)
        self.assertFalse(engine.identify(self.home, self.port).running)
        self.assertEqual(self.manager("stop").returncode, 8)
        self.assertIsNone(other.poll())


if __name__ == "__main__":
    unittest.main()
