"""Loop 004: clients from outside (an assistant through a tunnel). Their token, their two levels, the /client routes,
the MCP process's outside face (mcp_agents.py --client <id>), what they are shown, where they may start sessions,
how many, their git rights, and the stop that is recorded. Stand-ins for claude and codex; the test's own tmux socket,
port and data folder; never a real agent, never a real key."""

import json
import os
import shlex
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from urllib.error import HTTPError

from manager.api import load_token, serve
from manager.mcp_clients import MASK
from manager.sessions import GIT_PUSH_RULES, Sessions
from manager.store import Store
from manager.tmux import Tmux

# prints what it was started with (its first message is its last argument), then waits
STAND_IN = '#!/bin/sh\necho "stand-in $(basename $0) last: $(eval echo \\${$#})"\nexec sleep 600\n'
KEY_SHAPED = "sk-" + "a1B2c3D4e5F6g7H8i9J0k"


def wait_until(pred, timeout=10.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.1)
    return pred()


@unittest.skipUnless(shutil.which("tmux"), "tmux is needed")
class ClientsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="mgr-cli-", dir="/tmp")  # short: tmux's socket path has a limit
        self.bin = os.path.join(self.tmp, "bin")
        self.place = os.path.join(self.tmp, "places", "shop")
        self.other_place = os.path.join(self.tmp, "places", "garden")
        for d in (self.bin, self.place, self.other_place):
            os.makedirs(d)
        for tool in ("claude", "codex"):
            path = os.path.join(self.bin, tool)
            with open(path, "w") as f:
                f.write(STAND_IN)
            os.chmod(path, 0o755)
        self.old_path = os.environ["PATH"]
        os.environ["PATH"] = self.bin + os.pathsep + self.old_path
        self.home = os.path.join(self.tmp, "home")
        self.tmux = Tmux("manager-cli-test", tmpdir=self.tmp)
        self.s = Sessions(Store(os.path.join(self.home, "data", "sessions.sqlite3")), self.tmux, self.home)
        self.full = load_token(self.home)
        self.srv = serve(self.s, self.full, 0)
        self.s.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.owners = self.s.create("Owner's", "shell", self.tmp)

    def tearDown(self):
        os.environ["PATH"] = self.old_path
        self.srv.shutdown()
        self.srv.server_close()
        self.tmux.kill_server()  # this test's own socket
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ------------------------------------------------------------------ helpers
    def call(self, method, path, body=None, token=None):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.s.port}{path}", method=method, data=json.dumps(body).encode() if body is not None else None
        )
        if token is not False:
            req.add_header("Authorization", "Bearer " + (self.full if token is None else token))
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def make(self, name="ChatGPT", level="drive", cap="edits", places=None, profile=None):
        code, c = self.call(
            "POST",
            "/mcp-clients",
            {
                "name": name,
                "level": level,
                "cap": cap,
                "places": [self.place] if places is None else places,
                "profile": profile or {},
            },
        )
        self.assertEqual(code, 201, c)
        return c

    def token(self, c):
        with open(os.path.join(self.home, "mcp-clients", c["id"] + ".token"), encoding="utf-8") as f:
            return f.read().strip()

    def mcp(self, c, calls):
        """The client's command, exactly as the owner's listing gives it, run as a tunnel runs it: stdio, and an
        environment with no MANAGER_ or AGMGD_ variable (the token comes from its file only)."""
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MANAGER_", "AGMGD_"))}
        msgs = [
            {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        ]
        msgs += [
            {"jsonrpc": "2.0", "id": i + 2, "method": "tools/call", "params": {"name": n, "arguments": a}}
            for i, (n, a) in enumerate(calls)
        ]
        out = subprocess.run(
            shlex.split(c["command"]),
            input="\n".join(json.dumps(m) for m in msgs) + "\n",
            capture_output=True,
            text=True,
            env=env,
            timeout=120,
        )
        replies = {r["id"]: r for r in map(json.loads, out.stdout.splitlines())}
        self.assertEqual(replies[0]["result"]["serverInfo"]["name"], "manager")
        tools = [t["name"] for t in replies[1]["result"]["tools"]]
        return tools, [json.loads(replies[i + 2]["result"]["content"][0]["text"]) for i in range(len(calls))]

    def count(self):
        return len(self.s.store.all())

    # ------------------------------------------------------------------ the client, its token, its command
    def test_a_client_gets_a_token_file_only_and_a_command_without_a_key(self):
        c = self.make(level="read")
        token = self.token(c)
        path = os.path.join(self.home, "mcp-clients", c["id"] + ".token")
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.dirname(path)).st_mode), 0o700)
        self.assertNotIn(token, json.dumps(c))
        self.assertEqual(shlex.split(c["command"])[2:4], ["--client", c["id"]])
        self.assertNotIn(token, c["command"])
        code, listed = self.call("GET", "/mcp-clients")
        self.assertEqual([x["id"] for x in listed["clients"]], [c["id"]])
        self.assertNotIn(token, json.dumps(listed))
        with sqlite3.connect(self.s.store.path) as db:
            dump = "\n".join(db.iterdump())
        self.assertNotIn(token, dump)  # only its digest is kept
        # its token opens /client only; the owner's and a session's do not open /client
        self.assertEqual(self.call("GET", "/sessions", token=token)[0], 401)
        self.assertEqual(self.call("GET", "/mcp-clients", token=token)[0], 401)
        self.assertEqual(self.call("GET", "/client/sessions")[0], 401)
        sess_tok = (
            self.tmux.run("show-environment", "-t", self.s.tmux_name(self.owners["id"]), "MANAGER_SESSION_TOKEN")
            .strip()
            .split("=", 1)[1]
        )
        self.assertEqual(self.call("GET", "/client/sessions", token=sess_tok)[0], 401)
        self.assertEqual(self.call("GET", "/mcp-clients", token=sess_tok)[0], 403)

    def test_the_command_lists_tools_by_level_and_none_once_revoked(self):
        c = self.make(level="read")
        tools, (listed,) = self.mcp(c, [("list_sessions", {})])
        self.assertEqual(tools, ["list_sessions", "session_status", "read_screen", "list_repos", "repo_status"])
        self.assertEqual(listed["me"], c["id"])
        self.call("POST", f"/mcp-clients/{c['id']}/set", {"level": "drive"})
        tools, _ = self.mcp(c, [])
        self.assertEqual(len(tools), 16)   # Loop 009: plan_connect_repo, connect_repo; Loop 010: session_changes, session_diff
        self.assertEqual(
            set(tools),
            {
                "list_sessions",
                "session_status",
                "read_screen",
                "my_profile",
                "start_session",
                "send_to_session",
                "wait_for_session",
                "stop_session",
                "list_repos",
                "repo_status",
                "plan_repo",
                "create_repo",
                "plan_connect_repo",
                "connect_repo",
                "session_changes",
                "session_diff",
            },
        )
        token = self.token(c)
        self.call("POST", f"/mcp-clients/{c['id']}/revoke", {})
        self.assertFalse(os.path.exists(os.path.join(self.home, "mcp-clients", c["id"] + ".token")))
        self.assertEqual(self.call("GET", "/client/whoami", token=token)[0], 401)
        tools, (said,) = self.mcp(c, [("list_sessions", {})])
        self.assertEqual(tools, [])
        self.assertIn("revoked or is unknown", said["error"])

    # ------------------------------------------------------------------ what a read client sees and may not do
    def test_a_read_client_reads_masked_and_cannot_drive(self):
        c = self.make(level="read")
        token = self.token(c)
        self.s.send(self.owners["id"], f"echo {self.full} {KEY_SHAPED} {token}")
        self.assertTrue(wait_until(lambda: KEY_SHAPED in self.s.preview(self.owners["id"])))
        code, listed = self.call("GET", "/client/sessions", token=token)
        self.assertEqual(code, 200)
        one = next(x for x in listed["sessions"] if x["id"] == self.owners["id"])
        self.assertNotIn("cwd", one)  # no folder path
        self.assertNotIn("tmux", one)
        self.assertNotIn("command", one)
        _, screen = self.call("GET", f"/client/sessions/{self.owners['id']}/screen?lines=20", token=token)
        for secret in (self.full, KEY_SHAPED, token):
            self.assertNotIn(secret, screen["text"])
        self.assertIn(MASK, screen["text"])
        before = self.count()
        for method, path, body in (
            ("POST", "/client/sessions", {"name": "x", "tool": "claude"}),
            ("POST", f"/client/sessions/{self.owners['id']}/send", {"text": "hello"}),
            ("POST", f"/client/sessions/{self.owners['id']}/stop", {}),
        ):
            code, said = self.call(method, path, body, token=token)
            self.assertEqual(code, 403, said)
            self.assertIn("level read", said["error"])
        self.assertEqual(self.count(), before)
        self.assertEqual(self.s.get(self.owners["id"])["state"], "running")

    # ------------------------------------------------------------------ a drive client starts in its place
    def test_a_drive_client_starts_in_its_place_with_a_first_message_and_its_cap(self):
        c = self.make(cap="edits")
        tools, (prof, started) = self.mcp(
            c, [("my_profile", {}), ("start_session", {"name": "Fix", "prompt": "Fix the cart, then say done", "level": "auto"})]
        )
        self.assertEqual(prof["places"], ["shop"])
        self.assertNotIn(self.place, json.dumps(prof))  # a place by its name, never its path
        self.assertEqual(prof["limits"]["running"], 2)
        self.assertNotIn("error", started)
        self.assertEqual((started["client"], started["level"], started["tool"]), (c["id"], "edits", "claude"))
        self.assertIn("« auto » asked: « edits » given (your cap)", started["notes"][0])
        rec = self.s.store.get(started["id"])
        self.assertEqual(rec["cwd"], self.place)
        self.assertEqual(rec["grp"], "ChatGPT")
        self.assertTrue(wait_until(lambda: "last: Fix the cart, then say done" in self.s.preview(started["id"])))

    def test_what_a_client_may_not_start_makes_nothing(self):
        c = self.make()
        token = self.token(c)
        before = self.count()
        cases = [
            ({"name": "a", "cwd": "/"}, 403, "no folder from a client"),
            ({"name": "a", "tool": "shell"}, 400, "never a shell"),
            ({"name": "a", "place": "garden"}, 403, "not one of your places: shop"),
            ({"name": "a", "prompt": "/help"}, 400, "no slash command"),
            ({"name": "a", "prompt": "look\n  !rm -rf ~"}, 400, "« ! »"),
            ({"name": "a", "prompt": "x" * 4001}, 400, "at most 4000"),
        ]
        for body, code, words in cases:
            got, said = self.call("POST", "/client/sessions", body, token=token)
            self.assertEqual(got, code, (body, said))
            self.assertIn(words, said["error"])
        nowhere = self.make(name="Nowhere", places=[])
        got, said = self.call("POST", "/client/sessions", {"name": "a"}, token=self.token(nowhere))
        self.assertEqual(got, 403)
        self.assertIn("no place for this client", said["error"])
        self.assertEqual(self.count(), before)

    def test_the_owner_sets_places_profile_and_cap_checked(self):
        c = self.make(places=[self.place, self.other_place], profile={"remote": True})
        self.assertEqual(c["profile"], {"level": "", "remote": True, "provision": False, "access": "contained", "sandbox": False, "secrets": []})
        for body, words in (
            ({"places": ["relative/folder"]}, "absolute folder"),
            ({"places": [self.place, os.path.join(self.tmp, "shop")]}, "absolute folder"),
            ({"profile": {"level": "auto"}}, "above its cap"),
            ({"profile": {"brain": True}}, "unknown brain"),
            ({"cap": "full"}, "MANAGER_CLIENT_FULL"),
            ({"cap": "config"}, "cap must be"),
        ):
            code, said = self.call("POST", f"/mcp-clients/{c['id']}/set", body)
            self.assertEqual(code, 400, body)
            self.assertIn(words, said["error"])
        code, lowered = self.call("POST", f"/mcp-clients/{c['id']}/set", {"cap": "ask"})
        self.assertEqual(lowered["cap"], "ask")

    # ------------------------------------------------------------------ writing and stopping: its own only
    def test_a_client_writes_to_and_stops_its_own_family_only(self):
        c = self.make(profile={})
        other = self.make(name="Another")
        _, (mine,) = self.mcp(c, [("start_session", {"name": "Mine"})])
        _, (theirs,) = self.mcp(other, [("start_session", {"name": "Theirs"})])
        helper = self.s.create("Helper", "shell", self.tmp, parent=mine["id"])  # started by its agent
        token = self.token(c)
        self.assertEqual(self.call("POST", f"/client/sessions/{mine['id']}/send", {"text": "hello"}, token=token)[0], 200)
        for sid in (self.owners["id"], theirs["id"], helper["id"]):
            code, said = self.call("POST", f"/client/sessions/{sid}/send", {"text": "hello"}, token=token)
            self.assertEqual(code, 403)
            self.assertIn("only write to sessions you started", said["error"])
        for sid in (self.owners["id"], theirs["id"]):
            code, said = self.call("POST", f"/client/sessions/{sid}/stop", {"reason": "mine now"}, token=token)
            self.assertEqual(code, 403)
            self.assertIn("only stop sessions you started", said["error"])
            self.assertEqual(self.s.get(sid)["state"], "running")
        # its own, with one still running under it: refused and listed, then cascade
        code, said = self.call("POST", f"/client/sessions/{mine['id']}/stop", {}, token=token)
        self.assertEqual(code, 400)
        self.assertIn("« Helper »", said["error"])
        _, (stopped,) = self.mcp(c, [("stop_session", {"id": mine["id"], "reason": "done for today", "descendants": "cascade"})])
        self.assertEqual([x["id"] for x in stopped["stopped"]], [helper["id"], mine["id"]])  # the deepest first
        seen = self.s.get(mine["id"])
        self.assertEqual(seen["state"], "missing")
        self.assertEqual(
            (seen["stopped"]["by"], seen["stopped"]["by_name"], seen["stopped"]["reason"]),
            ("client:" + c["id"], "ChatGPT", "done for today"),
        )
        self.assertIsNotNone(self.s.store.get(mine["id"]))  # nothing deleted
        self.assertEqual(self.s.get(theirs["id"])["state"], "running")

    def test_a_client_interrupt_keeps_its_session_running(self):
        c = self.make()
        _, (mine,) = self.mcp(c, [("start_session", {"name": "Mine"})])
        _, (said,) = self.mcp(c, [("stop_session", {"id": mine["id"], "mode": "interrupt", "reason": "wait"})])
        self.assertEqual(said["interrupted"], mine["id"])
        self.assertEqual(self.s.get(mine["id"])["state"], "running")
        self.assertIsNone(self.s.get(mine["id"])["stopped"])

    def test_wait_for_session_answers_masked(self):
        c = self.make()
        _, (mine,) = self.mcp(c, [("start_session", {"name": "Mine", "prompt": f"use {KEY_SHAPED}"})])
        _, (waited,) = self.mcp(c, [("wait_for_session", {"id": mine["id"], "timeout_s": 5})])
        self.assertIn("screen", waited)
        self.assertNotIn(KEY_SHAPED, waited["screen"])
        self.assertIn(MASK, waited["screen"])

    # ------------------------------------------------------------------ the running limit and git rights
    def test_the_running_limit(self):
        c = self.make()
        token = self.token(c)
        self.s.client_max_running = 2
        for n in ("one", "two"):
            self.assertEqual(self.call("POST", "/client/sessions", {"name": n}, token=token)[0], 201)
        before = self.count()
        code, said = self.call("POST", "/client/sessions", {"name": "three"}, token=token)
        self.assertEqual(code, 400)
        self.assertIn("already 2 sessions of this client running (the limit is 2", said["error"])
        self.assertEqual(self.count(), before)
        # an agent of a client's session counts too
        first = next(r for r in self.s.store.all() if r["name"] == "one")
        with self.assertRaises(ValueError):
            self.s.create("Helper", "shell", self.tmp, parent=first["id"])
        self.s.client_max_running = 0
        self.assertEqual(self.call("POST", "/client/sessions", {"name": "three"}, token=token)[0], 201)

    def deny(self, sid):
        with open(os.path.join(self.home, "sessions", sid, "claude-settings.json"), encoding="utf-8") as f:
            return json.load(f)["permissions"]["deny"]

    def test_a_clients_sessions_may_not_push_by_default(self):
        c = self.make()
        token = self.token(c)
        _, a = self.call("POST", "/client/sessions", {"name": "a"}, token=token)
        self.assertTrue(set(GIT_PUSH_RULES) <= set(self.deny(a["id"])))
        self.assertTrue(any("mcp-clients" in r for r in self.deny(a["id"])))  # its token folder too
        self.assertFalse(self.s.get(a["id"])["git_rights"]["push"])
        owners_claude = self.s.create("Owner's agent", "claude", self.tmp)
        self.assertTrue(self.s.get(owners_claude["id"])["git_rights"]["push"])  # the owner's: unchanged
        self.s.set_permissions(a["id"], git_push=True, when="next")  # the owner's checkbox wins
        self.assertTrue(self.s.get(a["id"])["git_rights"]["push"])
        self.s.client_git = True
        _, b = self.call("POST", "/client/sessions", {"name": "b"}, token=token)
        self.assertFalse(set(GIT_PUSH_RULES) & set(self.deny(b["id"])))

    # ------------------------------------------------------------------ the owner's stop, recorded
    def test_the_owners_stop_is_recorded_and_cleared_on_resume_and_restart(self):
        child = self.s.create("Child", "shell", self.tmp, parent=self.owners["id"])
        code, said = self.call("POST", f"/sessions/{self.owners['id']}/stop", {"descendants": "refuse"})
        self.assertEqual(code, 400)
        self.assertIn("« Child »", said["error"])
        code, d = self.call("POST", f"/sessions/{self.owners['id']}/stop", {"reason": "lunch"})  # leave: as before
        self.assertEqual(code, 200)
        self.assertEqual((d["state"], d["stopped"]["by"], d["stopped"]["reason"]), ("missing", "owner", "lunch"))
        self.assertEqual(self.s.get(child["id"])["state"], "running")
        _, final = self.call("GET", f"/sessions/{self.owners['id']}/final")
        self.assertIn("screen", final)
        self.assertIsNone(self.s.restart(self.owners["id"])["stopped"])
        self.call("POST", f"/sessions/{self.owners['id']}/stop", {"descendants": "cascade", "reason": "home"})
        self.assertEqual(self.s.get(child["id"])["stopped"]["reason"], "home")
        self.assertIsNone(self.s.resume(child["id"])["stopped"])


@unittest.skipUnless(shutil.which("tmux"), "tmux is needed")
class ClientStoreTest(unittest.TestCase):
    def test_a_source_database_with_its_clients_table_opens(self):
        """A database where Agent Manager GD (a268bea) made a client: no place; a repository that is not an id of this
        engine's shape is ignored (Loop 006: a client's repositories are ids of the engine's own)."""
        tmp = tempfile.mkdtemp(prefix="mgr-cst-", dir="/tmp")
        self.addCleanup(shutil.rmtree, tmp, True)
        path = os.path.join(tmp, "data", "sessions.sqlite3")
        os.makedirs(os.path.dirname(path))
        with sqlite3.connect(path) as db:
            db.executescript("""
                CREATE TABLE mcp_clients (id TEXT PRIMARY KEY, name TEXT NOT NULL, level TEXT NOT NULL DEFAULT 'read',
                    cap TEXT NOT NULL DEFAULT 'edits', repos TEXT NOT NULL DEFAULT '[]', token_sha256 TEXT NOT NULL,
                    created REAL NOT NULL, revoked REAL NOT NULL DEFAULT 0, last_call REAL NOT NULL DEFAULT 0,
                    calls INTEGER NOT NULL DEFAULT 0, profile TEXT NOT NULL DEFAULT '');
                INSERT INTO mcp_clients (id, name, level, cap, repos, token_sha256, created, profile) VALUES
                    ('abcde12345', 'ChatGPT', 'drive', 'auto', '["r1"]', 'x', 1.0,
                     '{"level": "", "brain": true, "document": true, "remote": true, "mcps": [], "experts": [], "provision": false}');
            """)
        s = Sessions(Store(path), Tmux("manager-cst", tmpdir=tmp), tmp)
        (c,) = s.mcp_clients.all()
        self.assertEqual(
            (c["name"], c["level"], c["places"], c["profile"]),
            ("ChatGPT", "drive", [], {"level": "", "remote": True, "provision": False, "access": "contained", "sandbox": False, "secrets": []}),
        )
        self.assertEqual(c["repos"], [])
        cols = {r[1] for r in sqlite3.connect(path).execute("PRAGMA table_info(sessions)")}
        self.assertTrue({"client", "stopped_at", "stopped_by", "stopped_by_name", "stop_reason", "final_state"} <= cols)


if __name__ == "__main__":
    unittest.main()
