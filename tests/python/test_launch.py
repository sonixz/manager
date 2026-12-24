"""Loop 007: launch parameters for a client's sessions — the cap full only where the engine allows it, a file access
and the operating system's sandbox as the profile's floor, and what applies to a client in the owner's API (M13).
Stand-ins for the tools, never the real one; the test's own tmux socket, port and data folder."""

import json
import os
import shutil
import sqlite3
import unittest

from manager.config import ConfigError, load
from tests.python import test_clients as tc


@unittest.skipUnless(shutil.which("tmux"), "tmux is needed")
class LaunchTest(unittest.TestCase):
    setUp = tc.ClientsTest.setUp
    tearDown = tc.ClientsTest.tearDown
    call = tc.ClientsTest.call
    make = tc.ClientsTest.make
    token = tc.ClientsTest.token
    mcp = tc.ClientsTest.mcp

    def settings(self, sid):
        with open(os.path.join(self.home, "sessions", sid, "claude-settings.json"), encoding="utf-8") as f:
            return json.load(f)

    def start(self, c, **body):
        return self.call("POST", "/client/sessions", {"name": "s", **body}, token=self.token(c))

    # ------------------------------------------------------------------ the cap full
    def test_full_is_refused_unless_the_engine_allows_it(self):
        code, err = self.call("POST", "/mcp-clients", {"name": "Out", "level": "drive", "cap": "full", "places": [self.place]})
        self.assertEqual(code, 400)
        self.assertIn("MANAGER_CLIENT_FULL", err["error"])
        c = self.make(cap="auto")
        code, _ = self.call("POST", f"/mcp-clients/{c['id']}/set", {"cap": "full"})
        self.assertEqual(code, 400)
        code, err = self.call("POST", f"/mcp-clients/{c['id']}/set", {"profile": {"level": "full"}})
        self.assertEqual(code, 400)
        code, s = self.start(c, level="full")
        self.assertEqual((code, s["level"]), (201, "auto"))
        self.assertIn("« full » asked", s["notes"][0])

    def test_with_the_engine_allowing_it_a_client_at_cap_full_starts_at_full(self):
        self.s.mcp_clients.allow_full = True
        self.s.runs_as_root = lambda: False
        c = self.make(cap="full")
        self.assertEqual(c["applies"]["levels"], ["ask", "edits", "auto", "full"])
        code, s = self.start(c, level="full")
        self.assertEqual((code, s["level"]), (201, "full"), s)
        self.assertIn("--dangerously-skip-permissions", self.s.command_for(self.s.store.get(s["id"])))
        # deny rules and the containment keys are written at full too
        perms = self.settings(s["id"])["permissions"]
        self.assertTrue(any("mcp-clients" in r for r in perms["deny"]))
        self.assertTrue(perms["blockReadsOutsideWorkingDirectories"])
        # a client at cap auto asking full gets auto
        other = self.make(name="Other", cap="auto")
        code, s2 = self.start(other, level="full")
        self.assertEqual((code, s2["level"]), (201, "auto"))
        self.assertIn("your cap", s2["notes"][0])

    def test_as_root_a_claude_code_session_gets_auto_and_says_why(self):
        self.s.client_max_running = 0
        self.s.mcp_clients.allow_full = True
        self.s.runs_as_root = lambda: True
        c = self.make(cap="full")
        self.assertIn("root", " ".join(c["applies"]["notes"]))
        code, s = self.start(c, level="full")
        self.assertEqual((code, s["level"]), (201, "auto"))
        self.assertTrue(any("root" in n for n in s["notes"]), s["notes"])   # Loop 010 adds notes after it
        code, s = self.start(c, level="full", tool="codex", name="cx")
        self.assertEqual((code, s["level"]), (201, "full"))  # Codex has no such refusal

    def test_a_stored_full_acts_as_auto_when_the_engine_stops_allowing_it_and_is_kept(self):
        self.s.mcp_clients.allow_full = True
        c = self.make(cap="full", profile={"level": "full"})
        self.s.mcp_clients.allow_full = False
        code, got = self.call("GET", f"/mcp-clients/{c['id']}")
        self.assertEqual((code, got["cap"], got["profile"]["level"]), (200, "auto", ""))
        self.assertIn("MANAGER_CLIENT_FULL", got["cap_note"])
        self.assertNotIn("full", got["applies"]["levels"])
        code, s = self.start(c, level="full")
        self.assertEqual(s["level"], "auto")
        code, _ = self.call("POST", f"/mcp-clients/{c['id']}/set", {"name": "Renamed"})  # an edit keeps it stored
        self.assertEqual(code, 200)
        with sqlite3.connect(self.s.store.path) as db:
            self.assertEqual(db.execute("SELECT cap FROM mcp_clients WHERE id = ?", (c["id"],)).fetchone()[0], "full")
        self.s.mcp_clients.allow_full = True
        self.assertEqual(self.call("GET", f"/mcp-clients/{c['id']}")[1]["cap"], "full")

    # ------------------------------------------------------------------ file access
    def test_access_is_contained_by_default_and_never_less_than_the_profile(self):
        self.s.client_max_running = 0  # several sessions here
        c = self.make(cap="auto")
        self.assertEqual(c["profile"]["access"], "contained")
        code, s = self.start(c)
        self.assertEqual((code, s["profile"]["access"]), (201, "contained"))
        perms = self.settings(s["id"])["permissions"]
        self.assertTrue(perms["blockReadsOutsideWorkingDirectories"] and perms["blockWritesOutsideWorkingDirectories"])
        code, s = self.start(c, name="o", access="open")
        self.assertEqual((code, s["profile"]["access"]), (201, "contained"))
        self.assertIn("« open » asked: « contained » given", s["notes"][0])
        code, s = self.start(c, name="r", access="readonly")
        self.assertEqual(s["profile"]["access"], "readonly")
        self.assertIn(f"Edit(/{self.place}/**)", self.settings(s["id"])["permissions"]["deny"])
        # a child of a contained session is never open
        self.assertEqual(self.s.access_for("open", parent=s["id"]), "readonly")
        code, err = self.start(c, name="x", access="everywhere")
        self.assertEqual(code, 400)
        # the owner opens it
        code, c2 = self.call("POST", f"/mcp-clients/{c['id']}/set", {"profile": {"access": "open"}})
        self.assertEqual(c2["applies"]["access"], {"default": "open", "allowed": ["open", "contained", "readonly"]})
        code, s = self.start(c, name="op", access="open")
        self.assertNotIn("blockReadsOutsideWorkingDirectories", self.settings(s["id"])["permissions"])
        code, err = self.call("POST", f"/mcp-clients/{c['id']}/set", {"profile": {"access": "nowhere"}})
        self.assertEqual(code, 400)

    # ------------------------------------------------------------------ the operating system's sandbox
    def test_a_profile_with_the_sandbox_refuses_a_start_where_it_cannot_run(self):
        self.s.native_sandbox = lambda: {"available": False, "missing": ["bwrap", "socat"], "install": "x"}
        c = self.make(cap="auto", profile={"sandbox": True})
        self.assertIn("cannot start here", " ".join(c["applies"]["notes"]))
        before = len(self.s.store.all())
        code, err = self.start(c)
        self.assertEqual(code, 400)
        self.assertIn("bwrap", err["error"])
        self.assertEqual(len(self.s.store.all()), before)  # nothing made

    def test_where_it_runs_every_session_of_that_client_has_it(self):
        self.s.client_max_running = 0
        self.s.native_sandbox = lambda: {"available": True, "missing": [], "install": ""}
        c = self.make(cap="auto", profile={"sandbox": True})
        code, s = self.start(c, sandbox=False)
        self.assertEqual((code, s["profile"]["sandbox"]), (201, True))
        self.assertIn("always has it", s["notes"][0])
        sb = self.settings(s["id"])["sandbox"]
        self.assertTrue(sb["enabled"] and sb["failIfUnavailable"] and not sb["allowUnsandboxedCommands"])
        code, err = self.start(c, name="cx", tool="codex")
        self.assertEqual(code, 400)
        plain = self.make(name="Plain", cap="auto")
        code, s = self.start(plain, name="asks", sandbox=True)  # a call may add it
        self.assertEqual((code, s["profile"]["sandbox"]), (201, True))

    # ------------------------------------------------------------------ what applies (M13)
    def test_the_owners_api_and_my_profile_say_what_applies(self):
        c = self.make(cap="edits", profile={"access": "readonly", "remote": True})
        code, listed = self.call("GET", "/mcp-clients")
        a = next(x for x in listed["clients"] if x["id"] == c["id"])["applies"]
        for key in (
            "cap",
            "full_allowed_here",
            "levels",
            "access",
            "sandbox",
            "limits",
            "git",
            "places",
            "repos",
            "remote_control",
        ):
            self.assertIn(key, a)
        self.assertEqual((a["cap"], a["levels"], a["full_allowed_here"]), ("edits", ["ask", "edits"], False))
        self.assertEqual(a["access"]["allowed"], ["readonly"])
        self.assertEqual(a["limits"]["running"], 2)
        self.assertEqual((a["git"]["push"], a["git"]["merge_and_rebase"]), (False, False))
        self.assertEqual(a["places"], ["shop"])
        self.assertNotIn(self.place, json.dumps(a))  # names, never paths
        tools, (prof,) = self.mcp(c, [("my_profile", {})])
        self.assertEqual(
            {k: v for k, v in prof["applies"].items() if k != "limits"}, {k: v for k, v in a.items() if k != "limits"}
        )
        self.assertEqual(self.call("GET", "/mcp-clients/nope")[0], 404)


class FullSettingTest(unittest.TestCase):
    def test_off_by_default_on_and_off_read_a_wrong_value_named(self):
        self.assertFalse(load({"HOME": "/home/you"}).client_full)
        self.assertTrue(load({"HOME": "/home/you", "MANAGER_CLIENT_FULL": "on"}).client_full)
        with self.assertRaises(ConfigError) as e:
            load({"HOME": "/home/you", "MANAGER_CLIENT_FULL": "maybe"})
        self.assertIn("MANAGER_CLIENT_FULL", str(e.exception))


if __name__ == "__main__":
    unittest.main()
