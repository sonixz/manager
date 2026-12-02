"""The start command, run as a person runs it: its own port, tmux socket and data folder, a clean environment."""

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest

import manager
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class CliTest(unittest.TestCase):
    def setUp(self):
        # a short folder: tmux's socket path must stay under the system's limit
        self.tmp = tempfile.mkdtemp(prefix="mgr-cli-", dir="/tmp")
        self.port = free_port()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def env(self, **extra):
        # never os.environ: inside a session of the live Agent Manager GD it holds AGMGD_* and TMUX
        base = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": self.tmp,
            "LANG": "C.UTF-8",
            "PYTHONPATH": ROOT,
            "TMUX_TMPDIR": self.tmp,
            "MANAGER_HOME": os.path.join(self.tmp, "data"),
            "MANAGER_PORT": str(self.port),
            "MANAGER_TMUX_SOCKET": "manager-cli-test",
            "MANAGER_HOST_SAMPLE": "off",
        }
        base.update(extra)
        return base

    def run_manager(self, *args, **extra):
        return subprocess.run(
            [sys.executable, "-m", "manager", *args],
            env=self.env(**extra),
            capture_output=True,
            text=True,
            timeout=30,
            cwd=self.tmp,
        )

    def one_line(self, out, code, *words):
        self.assertEqual(out.returncode, code, out.stderr)
        lines = out.stderr.strip().splitlines()
        self.assertEqual(len(lines), 1, out.stderr)
        for w in words:
            self.assertIn(w, lines[0])

    def test_a_wrong_value_stops_the_start_with_one_line_naming_it(self):
        self.one_line(self.run_manager("serve", MANAGER_PORT="nope"), 4, "MANAGER_PORT")
        self.one_line(self.run_manager("serve", MANAGER_TMUX_SOCKET="agmgd"), 4, "MANAGER_TMUX_SOCKET", "Agent Manager GD")
        self.one_line(self.run_manager("serve", MANAGER_HOST="0.0.0.0"), 4, "MANAGER_HOST")

    def test_a_busy_port_stops_the_start_with_one_line(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", self.port))
            s.listen(1)
            self.one_line(self.run_manager("serve"), 3, "port", str(self.port), "busy")

    def test_a_missing_tmux_stops_the_start_with_one_line(self):
        bin_dir = os.path.join(self.tmp, "bin")
        os.makedirs(bin_dir)
        os.symlink(sys.executable, os.path.join(bin_dir, "python3"))
        out = subprocess.run(
            [sys.executable, "-m", "manager", "serve"],
            env=self.env(PATH=bin_dir),
            capture_output=True,
            text=True,
            timeout=30,
            cwd=self.tmp,
        )
        self.one_line(out, 2, "tmux is not installed")

    def test_config_and_token_before_the_first_start(self):
        out = self.run_manager("config")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn(f"port={self.port}", out.stdout)
        self.assertIn("tmux_socket=manager-cli-test", out.stdout)
        self.one_line(self.run_manager("token"), 5, "no token yet")

    @unittest.skipUnless(shutil.which("tmux"), "tmux is needed")
    def test_the_engine_starts_answers_health_and_gives_its_token(self):
        proc = subprocess.Popen(
            [sys.executable, "-m", "manager"],
            env=self.env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=self.tmp,
        )
        try:
            health = None
            end = time.monotonic() + 15
            while time.monotonic() < end and health is None:
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health", timeout=2) as r:
                        health = json.loads(r.read())
                except OSError:
                    time.sleep(0.2)
            self.assertEqual({k: v for k, v in health.items() if k != "instance"}, {"ok": True, "version": manager.__version__})
            with open(os.path.join(self.tmp, "data", "runtime", "engine.json")) as f:
                record = json.load(f)
            self.assertEqual((record["pid"], record["port"], record["instance"]), (proc.pid, self.port, health["instance"]))
            token = self.run_manager("token")
            self.assertEqual(token.returncode, 0)
            self.assertGreaterEqual(len(token.stdout.strip()), 40)
            path = os.path.join(self.tmp, "data", "runtime", "api_token")
            self.assertEqual(oct(os.stat(path).st_mode & 0o777), "0o600")
            # an engine in the foreground is known to status and stopped by stop, by its record
            status = self.run_manager("status")
            self.assertEqual(status.returncode, 0, status.stdout + status.stderr)
            self.assertIn(f"running: pid {proc.pid}, port {self.port}", status.stdout)
            stopped = self.run_manager("stop")
            self.assertEqual(stopped.returncode, 0, stopped.stderr)
            self.assertIn(f"stopped the engine (pid {proc.pid}", stopped.stdout)
            self.assertEqual(proc.wait(timeout=10), 0)
            self.assertFalse(os.path.exists(os.path.join(self.tmp, "data", "runtime", "engine.json")))
            self.assertEqual(self.run_manager("status").returncode, 7)
        finally:
            proc.terminate()  # the process this test started, by its own handle
            proc.wait(timeout=10)
            proc.stdout.close()
            proc.stderr.close()
            subprocess.run(
                ["tmux", "-L", "manager-cli-test", "kill-server"],
                env={"PATH": os.environ.get("PATH", ""), "TMUX_TMPDIR": self.tmp},
                capture_output=True,
            )


if __name__ == "__main__":
    unittest.main()
