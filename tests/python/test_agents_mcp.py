"""Loop 6C: an agent pilots its own child sessions through manager's MCP server (manager/mcp_agents.py)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest

from manager.api import load_token, serve
from manager.sessions import AGENTS_MCP, Sessions
from manager.store import Store
from manager.tmux import Tmux


@unittest.skipUnless(shutil.which("tmux"), "tmux is needed")
class AgentsMcpTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="manager-amcp-")
        self.tmux = Tmux("manager-amcp", tmpdir=self.tmp)
        self.s = Sessions(Store(os.path.join(self.tmp, "s.sqlite3")), self.tmux, self.tmp)
        self.srv = serve(self.s, load_token(self.tmp), 0)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.parent = self.s.create("Lead", "shell", self.tmp)
        self.other = self.s.create("Someone else", "shell", self.tmp)

    def tearDown(self):
        self.srv.shutdown()
        self.tmux.kill_server()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def token_of(self, sid):
        """The session's own token, as its program gets it: from its tmux session's environment."""
        out = self.tmux.run("show-environment", "-t", self.s.tmux_name(sid), "MANAGER_SESSION_TOKEN")
        return out.strip().split("=", 1)[1]

    def mcp(self, calls, me=None):
        me = self.parent["id"] if me is None else me
        # no MANAGER_HOME: the server must not need the data folder (where the engine's full token is)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MANAGER_", "AGMGD_"))}
        env.update({"MANAGER_SESSION": me, "MANAGER_SESSION_TOKEN": self.token_of(me) if me else "",
                    "MANAGER_PORT": str(self.srv.server_address[1])})
        msgs = [{"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"}]
        msgs += [{"jsonrpc": "2.0", "id": i + 1, "method": "tools/call", "params": {"name": n, "arguments": a}}
                 for i, (n, a) in enumerate(calls)]
        out = subprocess.run([sys.executable, AGENTS_MCP], input="\n".join(json.dumps(m) for m in msgs) + "\n",
                             capture_output=True, text=True, env=env, timeout=120)
        replies = {r["id"]: r for r in map(json.loads, out.stdout.splitlines())}
        self.assertEqual(replies[0]["result"]["serverInfo"]["name"], "manager")
        return [json.loads(replies[i + 1]["result"]["content"][0]["text"]) for i in range(len(calls))]

    def test_an_agent_starts_a_child_writes_to_it_and_reads_the_result(self):
        listed, child = self.mcp([("list_sessions", {}), ("start_session", {"name": "Helper", "tool": "shell"})])
        self.assertEqual(listed["me"], self.parent["id"])
        self.assertEqual(child["parent"], self.parent["id"])
        self.assertEqual(child["cwd"], self.parent["cwd"])             # the parent's folder by default
        sent, waited = self.mcp([("send_to_session", {"id": child["id"], "text": "echo déjà-fini"}),
                                 ("wait_for_session", {"id": child["id"], "timeout_s": 20})])
        self.assertEqual(sent, {"ok": True})
        self.assertFalse(waited["timed_out"])
        self.assertIn("déjà-fini", waited["screen"])

    def test_an_agent_cannot_write_to_a_session_it_did_not_start(self):
        (refused,) = self.mcp([("send_to_session", {"id": self.other["id"], "text": "rm -rf ~"})])
        self.assertIn("only write to sessions you started", refused["error"])   # the engine's answer (403)
        self.assertNotIn("rm -rf", self.s.preview(self.other["id"]))

    def test_restart_session_brings_back_an_ended_session_but_never_cuts_one_that_runs(self):
        # any ended session may be brought back, the owner's too; the owner keeps control of the rest
        busy, = self.mcp([("restart_session", {"id": self.other["id"]})])
        self.assertIn("running", busy["error"])                                 # running: never touched
        self.s.stop(self.other["id"])
        self.assertEqual(self.s.get(self.other["id"])["state"], "missing")
        back, = self.mcp([("restart_session", {"id": self.other["id"]})])        # not its child: the owner's too
        self.assertEqual(back["state"], "running")
        seen = self.s.get(self.other["id"])["revived"]
        self.assertEqual((seen["by"], seen["by_name"]), (self.parent["id"], "Lead"))   # it says who brought it back
        self.s.stop(self.other["id"])
        outside, = self.mcp([("restart_session", {"id": self.other["id"]})], me="")
        self.assertIn("only a session of manager", outside["error"])
        self.assertEqual(self.s.get(self.other["id"])["state"], "missing")
        self.s.store.update(self.other["id"], archived=1)
        archived, = self.mcp([("restart_session", {"id": self.other["id"]})])
        self.assertIn("archived", archived["error"])
        self.s.store.update(self.other["id"], archived=0)
        self.s.restart(self.other["id"])                                        # the owner starts it: the mark goes
        self.assertIsNone(self.s.get(self.other["id"])["revived"])

    def test_without_a_session_token_the_server_gets_nothing(self):
        # before, an outside tool read the engine's full token from the data folder: it looked and started sessions.
        # Now the server holds only a session's own token, so outside a session it can do nothing.
        before = len(self.s.list())
        listed, started, sent = self.mcp([("list_sessions", {}),
                                          ("start_session", {"name": "From outside", "tool": "shell", "cwd": self.tmp}),
                                          ("send_to_session", {"id": self.other["id"], "text": "ls"})], me="")
        for r in (listed, started, sent):
            self.assertIn("no session token", r["error"])
        self.assertEqual(len(self.s.list()), before)

    def test_an_agent_stops_its_child_recorded_and_nothing_else(self):
        """Loop 004 (finding M8): stop_session, in the agent's own name, on its descendants only."""
        child, = self.mcp([("start_session", {"name": "Helper", "tool": "shell"})])
        for sid, words in ((self.parent["id"], "does not stop itself"), (self.other["id"], "only stop sessions you started")):
            refused, = self.mcp([("stop_session", {"id": sid})])
            self.assertIn(words, refused["error"])
            self.assertEqual(self.s.get(sid)["state"], "running")
        up, = self.mcp([("stop_session", {"id": self.parent["id"]})], me=child["id"])   # its parent: never
        self.assertIn("only stop sessions you started", up["error"])
        stopped, = self.mcp([("stop_session", {"id": child["id"], "reason": "its part is done"})])
        self.assertEqual([x["id"] for x in stopped["stopped"]], [child["id"]])
        seen = self.s.get(child["id"])["stopped"]
        self.assertEqual((seen["by"], seen["by_name"], seen["reason"]), (self.parent["id"], "Lead", "its part is done"))
        self.assertIsNotNone(self.s.store.get(child["id"]))                       # nothing deleted
        self.mcp([("restart_session", {"id": child["id"]})])
        self.assertIsNone(self.s.get(child["id"])["stopped"])                   # running again: the mark goes

    def test_an_agents_first_message_reaches_its_child(self):
        """Loop 004 (finding M8): start_session takes a first message (prompt); the route already did."""
        bin_dir = os.path.join(self.tmp, "bin")
        os.makedirs(bin_dir)
        with open(os.path.join(bin_dir, "claude"), "w") as f:
            f.write('#!/bin/sh\necho "stand-in last: $(eval echo \\${$#})"\nexec sleep 600\n')
        os.chmod(os.path.join(bin_dir, "claude"), 0o755)
        old = os.environ["PATH"]
        os.environ["PATH"] = bin_dir + os.pathsep + old
        try:
            child, = self.mcp([("start_session", {"name": "Writer", "tool": "claude", "prompt": "Write the notes"})])
        finally:
            os.environ["PATH"] = old
        self.assertNotIn("error", child)
        end = time.monotonic() + 10
        while time.monotonic() < end and "last: Write the notes" not in self.s.preview(child["id"]):
            time.sleep(0.1)
        self.assertIn("last: Write the notes", self.s.preview(child["id"]))

    def test_every_agent_session_is_offered_the_server(self):
        cmd = self.s.command_for({"id": "x1", "tool": "claude", "name": "x"})
        with open(cmd[cmd.index("--mcp-config") + 1]) as f:
            servers = json.load(f)["mcpServers"]
        self.assertEqual(servers["manager"]["args"], [AGENTS_MCP])


if __name__ == "__main__":
    unittest.main()
