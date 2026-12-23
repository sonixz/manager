"""Per-session tokens: the engine checks who asks. Over real HTTP, on a real (isolated) tmux server."""

import json
import os
import shutil
import tempfile
import threading
import unittest

import manager
import urllib.request
from urllib.error import HTTPError

from manager.api import load_token, serve
from manager.sessions import Sessions
from manager.store import Store
from manager.tmux import Tmux

# stand-ins for the agent CLIs: nothing real is launched, the program only waits
FAKE = "#!/bin/sh\nexec sleep 600\n"


@unittest.skipUnless(shutil.which("tmux"), "tmux is needed")
class TokensTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="manager-tok-")
        bin_dir = os.path.join(self.tmp, "bin")
        os.makedirs(bin_dir)
        for tool in ("claude", "codex"):
            with open(os.path.join(bin_dir, tool), "w") as f:
                f.write(FAKE)
            os.chmod(os.path.join(bin_dir, tool), 0o755)
        self.old_path = os.environ["PATH"]
        os.environ["PATH"] = bin_dir + os.pathsep + self.old_path
        self.tmux = Tmux("manager-tok", tmpdir=self.tmp)
        self.s = Sessions(Store(os.path.join(self.tmp, "s.sqlite3")), self.tmux, self.tmp)
        self.full = load_token(self.tmp)
        self.srv = serve(self.s, self.full, 0)
        self.s.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.lead = self.s.create("Lead", "shell", self.tmp)
        self.stranger = self.s.create("Stranger", "shell", self.tmp)

    def tearDown(self):
        os.environ["PATH"] = self.old_path
        self.srv.shutdown()
        self.srv.server_close()
        self.tmux.kill_server()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def token_of(self, sid):
        """The token as the session's program sees it: in its tmux session's environment."""
        out = self.tmux.run("show-environment", "-t", self.s.tmux_name(sid), "MANAGER_SESSION_TOKEN")
        return out.strip().split("=", 1)[1]

    def call(self, method, path, body=None, token=None, auth=True):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.s.port}{path}",
            method=method,
            data=json.dumps(body).encode() if body is not None else None,
        )
        if auth:
            req.add_header("Authorization", "Bearer " + (self.full if token is None else token))
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def test_a_valid_a_wrong_and_a_missing_token(self):
        self.assertEqual(self.call("GET", "/sessions")[0], 200)
        self.assertEqual(self.call("GET", "/sessions", token="not-the-token")[0], 401)
        self.assertEqual(self.call("GET", "/sessions", token=self.full + "x")[0], 401)
        self.assertEqual(self.call("GET", "/sessions", token="")[0], 401)
        self.assertEqual(self.call("GET", "/sessions", auth=False)[0], 401)
        self.assertEqual(self.call("POST", f"/sessions/{self.lead['id']}/send", {"text": "x"}, auth=False)[0], 401)
        self.assertEqual(
            self.call("GET", "/health", auth=False), (200, {"ok": True, "version": manager.__version__, "instance": ""})
        )

    def test_a_session_token_writes_to_its_children_only(self):
        mine = self.token_of(self.lead["id"])
        code, child = self.call("POST", "/sessions", {"name": "Child", "tool": "shell", "cwd": self.tmp}, token=mine)
        self.assertEqual((code, child["parent"]), (201, self.lead["id"]))  # its own child, whatever it asked
        self.assertEqual(self.call("POST", f"/sessions/{child['id']}/send", {"text": "echo hi"}, token=mine), (200, {"ok": True}))
        code, refused = self.call("POST", f"/sessions/{self.stranger['id']}/send", {"text": "rm -rf ~"}, token=mine)
        self.assertEqual(code, 403)
        self.assertIn("only write to sessions you started", refused["error"])
        # a child cannot be made under someone else
        code, _ = self.call(
            "POST", "/sessions", {"name": "X", "tool": "shell", "cwd": self.tmp, "parent": self.stranger["id"]}, token=mine
        )
        self.assertEqual(code, 403)
        # the stranger's own token cannot write to the lead's child either
        theirs = self.token_of(self.stranger["id"])
        self.assertEqual(self.call("POST", f"/sessions/{child['id']}/send", {"text": "x"}, token=theirs)[0], 403)

    def test_a_session_token_does_not_open_the_owners_routes(self):
        mine = self.token_of(self.lead["id"])
        _, child = self.call("POST", "/sessions", {"name": "Child", "tool": "shell", "cwd": self.tmp}, token=mine)
        for method, path, body in [
            ("POST", f"/sessions/{child['id']}/keys", {"keys": ["Enter"]}),  # no approvals on someone's behalf
            ("POST", f"/sessions/{child['id']}/level", {"level": "full"}),
            ("POST", f"/sessions/{child['id']}/permissions", {"level": "full"}),
            ("POST", f"/sessions/{self.stranger['id']}/keys", {"keys": ["Enter"]}),
            ("POST", f"/sessions/{self.stranger['id']}/stop", {}),
            ("DELETE", f"/sessions/{self.stranger['id']}", None),
            ("GET", f"/sessions/{self.stranger['id']}/attach", None),
            ("GET", "/host", None),
            ("POST", "/groups", {"name": "Mine"}),
        ]:
            code, body_ = self.call(method, path, body, token=mine)
            self.assertEqual(code, 403, (method, path, body_))
        self.assertEqual(self.call("POST", f"/sessions/{child['id']}/keys", {"keys": ["Enter"]})[0], 200)  # the owner may

    def test_revive_is_asked_in_the_tokens_own_name(self):
        mine = self.token_of(self.lead["id"])
        self.s.stop(self.stranger["id"])
        code, err = self.call("POST", f"/sessions/{self.stranger['id']}/revive", {"by": "someone"}, token=mine)
        self.assertEqual(code, 403, err)
        code, back = self.call("POST", f"/sessions/{self.stranger['id']}/revive", {}, token=mine)
        self.assertEqual((code, back["revived"]["by"]), (200, self.lead["id"]))

    def test_stop_by_is_asked_in_the_tokens_own_name_and_on_its_descendants_only(self):
        """Loop 004 (finding M8): the agents' stop_session route."""
        mine = self.token_of(self.lead["id"])
        _, child = self.call("POST", "/sessions", {"name": "Child", "tool": "shell", "cwd": self.tmp}, token=mine)
        code, err = self.call("POST", f"/sessions/{child['id']}/stop-by", {"by": self.stranger["id"]}, token=mine)
        self.assertEqual(code, 403, err)
        code, err = self.call("POST", f"/sessions/{self.stranger['id']}/stop-by", {}, token=mine)
        self.assertEqual(code, 403, err)
        self.assertEqual(self.s.get(self.stranger["id"])["state"], "running")
        code, done = self.call("POST", f"/sessions/{child['id']}/stop-by", {"reason": "done"}, token=mine)
        self.assertEqual((code, done["stopped"][0]["by_name"]), (200, "Lead"))
        # a client's routes are not a session's
        self.assertEqual(self.call("GET", "/client/sessions", token=mine)[0], 401)
        self.assertEqual(self.call("POST", "/mcp-clients", {"name": "x"}, token=mine)[0], 403)

    def test_a_token_is_revoked_at_removal_and_archive_and_replaced_when_tmux_is_made_again(self):
        lead_token, stranger_token = self.token_of(self.lead["id"]), self.token_of(self.stranger["id"])
        self.s.remove(self.stranger["id"])
        self.assertEqual(self.call("GET", "/sessions", token=stranger_token)[0], 401)
        self.s.stop(self.lead["id"])
        self.s.restart(self.lead["id"])  # gone from tmux, made again: a new token
        self.assertEqual(self.call("GET", "/sessions", token=lead_token)[0], 401)
        fresh = self.token_of(self.lead["id"])
        self.assertEqual(self.call("GET", "/sessions", token=fresh)[0], 200)
        self.s.archive(self.lead["id"])
        self.assertEqual(self.call("GET", "/sessions", token=fresh)[0], 401)

    def test_the_full_token_is_in_no_sessions_environment_settings_or_mcp_config(self):
        agents = [self.s.create("Claude stand-in", "claude", self.tmp), self.s.create("Codex stand-in", "codex", self.tmp)]
        looked = 0
        for d in [self.lead, self.stranger] + agents:
            name = self.s.tmux_name(d["id"])
            env = self.tmux.run("show-environment", "-t", name)
            self.assertIn("MANAGER_SESSION_TOKEN=", env)
            self.assertNotIn(self.full, env)
            start = self.tmux.run("display-message", "-p", "-t", name, "#{pane_start_command}")
            self.assertNotIn(self.full, start)
            folder = os.path.join(self.tmp, "sessions", d["id"])
            for root, _, files in os.walk(folder):
                for f in files:
                    with open(os.path.join(root, f), encoding="utf-8", errors="replace") as fh:
                        self.assertNotIn(self.full, fh.read(), f)
                    looked += 1
        self.assertNotIn(self.full, self.tmux.run("show-environment", "-g"))
        self.assertGreaterEqual(looked, 2)  # Claude Code's settings and its MCP config were read
        with open(os.path.join(self.tmp, "sessions", agents[0]["id"], "mcp.json"), encoding="utf-8") as f:
            self.assertEqual(list(json.load(f)["mcpServers"]), ["manager"])


if __name__ == "__main__":
    unittest.main()
