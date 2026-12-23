"""Loop 005: each session's own access to the memory. A stand-in archivist (an HTTP server of this test, with the
archivist's routes: POST /mcp/clients, DELETE /mcp/clients/<id>, POST /mcp), stand-ins for claude and codex, the
test's own tmux socket, port and data folders; never a real agent, never a real key."""

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError

from manager import config
from manager.api import load_token, serve
from manager.memory import RELAY, Memory
from manager.mcp_clients import MASK
from manager.sessions import MAX_DEPTH, MAX_RUNNING_CHILDREN, Sessions
from manager.store import Store
from manager.tmux import Tmux

STAND_IN = '#!/bin/sh\necho "stand-in $(basename $0)"\nexec sleep 600\n'
OWNER_TOKEN = "archivist-owner-" + "Zq9" * 8  # a made-up token of the stand-in archivist's owner


class Archivist:
    """The archivist's routes for clients, as its api/mcp_routes.py answers them, in memory."""

    def __init__(self, delay: float = 0.0):
        self.delay = delay
        self.clients: dict[str, dict] = {}  # id -> {name, level, token, revoked}
        self.calls: list[tuple] = []  # (method, path, authorization)
        self.lock = threading.Lock()
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _reply(self, code, body, headers=None):
                data = json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                for k, v in (headers or {}).items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _auth(self):
                return self.headers.get("Authorization", "").partition(" ")[2]

            def do_POST(self):
                time.sleep(outer.delay)
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"null")
                with outer.lock:
                    outer.calls.append(("POST", self.path, self._auth()))
                if self.path == "/mcp/clients":
                    if self._auth() != OWNER_TOKEN:
                        return self._reply(401, {"detail": "missing or invalid local API token"})
                    cid = "c%010d" % (len(outer.clients) + 1)
                    tok = "sbmcp_" + os.urandom(16).hex()
                    outer.clients[cid] = {"name": body["name"], "level": body["level"], "token": tok, "revoked": False}
                    return self._reply(200, {"id": cid, "name": body["name"], "level": body["level"], "token": tok})
                if self.path == "/mcp":
                    who = [c for c in outer.clients.values() if c["token"] == self._auth() and not c["revoked"]]
                    if not who:
                        return self._reply(401, {"error": "unknown or revoked token"})
                    if body.get("method") == "initialize":
                        return self._reply(
                            200,
                            {"jsonrpc": "2.0", "id": body["id"], "result": {"serverInfo": {"name": "archivist"}}},
                            {"Mcp-Session-Id": "s1"},
                        )
                    if "id" not in body:
                        self.send_response(202)
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    return self._reply(
                        200,
                        {"jsonrpc": "2.0", "id": body["id"], "result": {"tools": [{"name": "search"}], "client": who[0]["name"]}},
                    )
                self._reply(404, {})

            def do_DELETE(self):
                with outer.lock:
                    outer.calls.append(("DELETE", self.path, self._auth()))
                if self._auth() != OWNER_TOKEN:
                    return self._reply(401, {})
                cid = self.path.rsplit("/", 1)[-1]
                if cid in outer.clients:
                    outer.clients[cid]["revoked"] = True
                self._reply(200, {"revoked": cid})

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def deleted(self):
        return [p.rsplit("/", 1)[-1] for m, p, _ in self.calls if m == "DELETE"]

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


@unittest.skipUnless(shutil.which("tmux"), "tmux is needed")
class MemoryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="mgr-mem-", dir="/tmp")
        self.bin = os.path.join(self.tmp, "bin")
        self.work = os.path.join(self.tmp, "work")
        for d in (self.bin, self.work):
            os.makedirs(d)
        for tool in ("claude", "codex"):
            path = os.path.join(self.bin, tool)
            with open(path, "w") as f:
                f.write(STAND_IN)
            os.chmod(path, 0o755)
        self.old_path = os.environ["PATH"]
        os.environ["PATH"] = self.bin + os.pathsep + self.old_path
        self.owner_file = os.path.join(self.tmp, "owner", "archivist_token")  # outside the engine's folder
        os.makedirs(os.path.dirname(self.owner_file))
        with open(self.owner_file, "w") as f:
            f.write(OWNER_TOKEN + "\n")
        self.home = os.path.join(self.tmp, "home")
        self.tmux = Tmux("manager-mem-test", tmpdir=self.tmp)
        self.s = Sessions(Store(os.path.join(self.home, "data", "sessions.sqlite3")), self.tmux, self.home)
        self.full = load_token(self.home)
        self.srv = serve(self.s, self.full, 0)
        self.s.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.arch = Archivist()
        self.s.memory = Memory(self.arch.url, self.owner_file, self.home, "propose_items", "memory")

    def tearDown(self):
        os.environ["PATH"] = self.old_path
        self.srv.shutdown()
        self.srv.server_close()
        self.arch.close()
        self.tmux.kill_server()  # this test's own socket
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ------------------------------------------------------------------ helpers
    def call(self, method, path, body=None, token=None):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.s.port}{path}", method=method, data=json.dumps(body).encode() if body is not None else None
        )
        req.add_header("Authorization", "Bearer " + (token or self.full))
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, json.loads(r.read() or b"{}")
        except HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def mcp_json(self, sid):
        with open(os.path.join(self.home, "sessions", sid, "mcp.json")) as f:
            return json.load(f)["mcpServers"]

    def relay(self, server, *messages):
        """Starts the memory server exactly as the session's MCP configuration names it, and talks to it."""
        lines = "".join(json.dumps(m) + "\n" for m in messages)
        env = {"PATH": "/usr/bin:/bin", "HOME": self.tmp}  # nothing of the engine's environment
        out = subprocess.run(
            [server["command"], *server["args"]], input=lines, capture_output=True, text=True, timeout=30, env=env
        )
        return [json.loads(x) for x in out.stdout.splitlines() if x.strip()]

    def access(self, sid):
        return self.s.store.get(sid)["brain_client"]

    # ------------------------------------------------------------------ tests
    def test_an_owners_session_gets_its_own_access_through_the_relay_and_no_token_in_its_configuration(self):
        d = self.s.create("Writer", "claude", self.work)
        cid = self.access(d["id"])
        self.assertTrue(cid)
        self.assertEqual(self.arch.clients[cid]["name"], "manager · Writer #" + d["id"][:6])
        self.assertEqual(self.arch.clients[cid]["level"], "propose_items")
        servers = self.mcp_json(d["id"])
        self.assertEqual(set(servers), {"manager", "memory"})
        self.assertEqual(servers["memory"]["args"][0], RELAY)
        token = self.arch.clients[cid]["token"]
        folder = os.path.join(self.home, "sessions", d["id"])
        for name in os.listdir(folder):
            with open(os.path.join(folder, name)) as f:
                text = f.read()
            self.assertNotIn(token, text, name)
            self.assertNotIn(OWNER_TOKEN, text, name)
        tf = self.s.memory.token_path(d["id"])
        self.assertEqual(stat.S_IMODE(os.stat(tf).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.dirname(tf)).st_mode), 0o700)
        answers = self.relay(
            servers["memory"],
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        )
        self.assertEqual([a["id"] for a in answers], [1, 2])
        self.assertEqual(answers[1]["result"]["client"], self.arch.clients[cid]["name"])
        self.assertEqual(self.s.get(d["id"])["memory"], {"given": True, "note": ""})

    def test_a_child_has_its_own_access_and_removing_the_parent_takes_back_the_parents_only(self):
        parent = self.s.create("Lead", "claude", self.work)
        tok = self.s.tokens.issue(parent["id"])
        code, child = self.call("POST", "/sessions", {"name": "Helper", "tool": "codex", "cwd": self.work}, token=tok)
        self.assertEqual(code, 201, child)
        self.assertEqual(child["parent"], parent["id"])
        pc, cc = self.access(parent["id"]), self.access(child["id"])
        self.assertTrue(cc)
        self.assertNotEqual(pc, cc)
        self.assertEqual(self.arch.clients[cc]["name"], "manager · Lead › Helper #" + child["id"][:6])
        # Codex is given the same relay through its own flags
        cmd = self.s.command_for(self.s.store.get(child["id"]))
        self.assertIn("mcp_servers.memory.command=" + json.dumps(sys.executable), cmd)
        self.assertNotIn(self.arch.clients[cc]["token"], " ".join(cmd))
        self.s.remove(parent["id"])
        self.assertEqual(self.arch.deleted(), [pc])
        self.assertTrue(self.arch.clients[pc]["revoked"])
        self.assertFalse(self.arch.clients[cc]["revoked"])
        self.assertTrue(os.path.isfile(self.s.memory.token_path(child["id"])))
        self.assertFalse(os.path.exists(self.s.memory.token_path(parent["id"])))

    def test_archive_takes_it_back_and_a_resume_gets_a_new_one_and_a_taken_back_relay_says_so(self):
        d = self.s.create("Archived", "claude", self.work)
        first = self.access(d["id"])
        server = self.mcp_json(d["id"])["memory"]
        self.s.archive(d["id"])
        self.assertEqual(self.arch.deleted(), [first])
        self.assertFalse(os.path.exists(self.s.memory.token_path(d["id"])))
        self.assertEqual(self.s.get(d["id"])["memory"], {"given": False, "note": "taken back"})
        answers = self.relay(server, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        self.assertIn("taken back", answers[0]["error"]["message"])
        self.s.resume(d["id"])
        second = self.access(d["id"])
        self.assertTrue(second)
        self.assertNotEqual(first, second)
        # a restart keeps the access it has
        self.s.restart(d["id"])
        self.assertEqual(self.access(d["id"]), second)

    def test_with_the_archivist_down_or_slow_the_session_starts_without_the_memory_and_says_why(self):
        self.arch.close()
        t = time.monotonic()
        d = self.s.create("Alone", "claude", self.work)
        self.assertEqual(d["state"], "running")
        self.assertEqual(set(self.mcp_json(d["id"])), {"manager"})
        self.assertFalse(d["memory"]["given"])
        self.assertIn("not given: the archivist did not answer", d["memory"]["note"])
        slow = Archivist(delay=3.0)
        try:
            self.s.memory = Memory(slow.url, self.owner_file, self.home, timeout=1.0)
            t = time.monotonic()
            d = self.s.create("Slow", "claude", self.work)
            self.assertLess(time.monotonic() - t, 2.8)
            self.assertEqual(set(self.mcp_json(d["id"])), {"manager"})
            self.assertIn("not given", d["memory"]["note"])
        finally:
            slow.close()
        self.arch = Archivist()  # for tearDown

    def test_a_wrong_owner_token_is_said_without_the_token(self):
        with open(self.owner_file, "w") as f:
            f.write("not-the-owners-token")
        d = self.s.create("Refused", "claude", self.work)
        self.assertEqual(d["memory"]["note"], "not given: the archivist answered 401 to POST /mcp/clients")

    def test_without_the_setting_nothing_changes(self):
        self.s.memory = None
        d = self.s.create("Plain", "claude", self.work)
        self.assertEqual(set(self.mcp_json(d["id"])), {"manager"})
        self.assertEqual(d["memory"], {"given": False, "note": ""})
        self.s.remove(d["id"])
        self.assertEqual(self.arch.calls, [])
        self.assertEqual(self.s.tree()["memory"], {"on": False})

    def test_the_owner_may_start_one_without_the_memory_and_its_children_follow(self):
        code, d = self.call("POST", "/sessions", {"name": "Quiet", "tool": "claude", "cwd": self.work, "memory": False})
        self.assertEqual(code, 201, d)
        self.assertFalse(d["memory"]["given"])
        self.assertIn("without the memory", d["memory"]["note"])
        child = self.s.create("Its child", "claude", self.work, parent=d["id"])
        self.assertFalse(child["memory"]["given"])
        self.assertEqual(self.arch.calls, [])
        shell = self.s.create("A shell", "shell", self.work)
        self.assertEqual(self.access(shell["id"]), "")
        self.assertEqual(self.arch.calls, [])

    def test_the_owner_token_reaches_no_session(self):
        d = self.s.create("Checked", "claude", self.work)
        child = self.s.create("Child", "claude", self.work, parent=d["id"])
        for sid in (d["id"], child["id"]):
            env = self.tmux.run("show-environment", "-t", self.s.tmux_name(sid))
            self.assertNotIn(OWNER_TOKEN, env)
            start = self.tmux.run("display-message", "-p", "-t", self.s.tmux_name(sid), "#{pane_start_command}")
            self.assertNotIn(OWNER_TOKEN, start)
            self.assertNotIn(self.owner_file, start)
        for root, _dirs, files in os.walk(self.home):
            for name in files:
                with open(os.path.join(root, name), "rb") as f:
                    self.assertNotIn(OWNER_TOKEN.encode(), f.read(), os.path.join(root, name))
        with open(os.path.join(self.home, "sessions", d["id"], "claude-settings.json")) as f:
            deny = json.load(f)["permissions"]["deny"]
        self.assertIn(f"Read(/{self.owner_file})", deny)
        self.assertIn(f"Read(/{os.path.join(self.home, 'memory')}/**)", deny)
        tree = self.s.tree()
        self.assertEqual(tree["memory"], {"on": True, "url": self.arch.url, "level": "propose_items", "name": "memory"})
        self.assertNotIn(OWNER_TOKEN, json.dumps(tree))

    def test_the_tree_says_the_family_limits(self):
        code, tree = self.call("GET", "/tree")
        self.assertEqual(code, 200)
        self.assertEqual(
            tree["limits"], {"children_running_under_one_session": MAX_RUNNING_CHILDREN, "depth": MAX_DEPTH, "client_running": 2}
        )

    def test_a_client_reads_the_memory_tokens_masked(self):
        d = self.s.create("Leaky", "claude", self.work)
        token = self.arch.clients[self.access(d["id"])]["token"]
        self.s.tmux.send_text(self.s.tmux_name(d["id"]), f"echo {token} {OWNER_TOKEN}")
        cl = self.s.mcp_clients.add("Outside", "read", "auto", [], {})
        known = self.s.known_secret_hashes()
        from manager.mcp_clients import mask

        self.assertEqual(mask(f"{token} {OWNER_TOKEN}", known), f"{MASK} {MASK}")
        self.assertTrue(cl["id"])


class MemoryConfigTest(unittest.TestCase):
    def test_defaults_and_values(self):
        cfg = config.load({"HOME": "/tmp/x"})
        self.assertEqual((cfg.memory_url, cfg.memory_level, cfg.memory_name), ("", "propose_items", "memory"))
        cfg = config.load(
            {
                "HOME": "/tmp/x",
                "MANAGER_MEMORY_URL": "http://10.0.0.5:8770/",
                "MANAGER_MEMORY_TOKEN_FILE": "/srv/lab/archivist_token",
                "MANAGER_MEMORY_LEVEL": "read",
                "MANAGER_MEMORY_NAME": "second-brain",
            }
        )
        self.assertEqual(
            (cfg.memory_url, cfg.memory_token_file, cfg.memory_level, cfg.memory_name),
            ("http://10.0.0.5:8770", "/srv/lab/archivist_token", "read", "second-brain"),
        )

    def test_wrong_values_name_their_variable(self):
        for env, var in (
            ({"MANAGER_MEMORY_URL": "ftp://x"}, "MANAGER_MEMORY_URL"),
            ({"MANAGER_MEMORY_URL": "http://127.0.0.1:8770"}, "MANAGER_MEMORY_TOKEN_FILE"),
            ({"MANAGER_MEMORY_URL": "http://127.0.0.1:8770", "MANAGER_MEMORY_TOKEN_FILE": "rel/t"}, "MANAGER_MEMORY_TOKEN_FILE"),
            ({"MANAGER_MEMORY_LEVEL": "write"}, "MANAGER_MEMORY_LEVEL"),
            ({"MANAGER_MEMORY_NAME": "manager"}, "MANAGER_MEMORY_NAME"),
        ):
            with self.assertRaises(config.ConfigError) as e:
                config.load({"HOME": "/tmp/x", **env})
            self.assertIn(var, str(e.exception))


if __name__ == "__main__":
    unittest.main()
