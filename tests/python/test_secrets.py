"""Loop 008: secrets given to a session, by name. A stand-in provider (a vault that can be open or closed) and a
stand-in tool that prints what it was given; never the real tool. The test's own tmux socket, port and data folder."""

import json
import os
import shutil
import subprocess
import sys
import time
import unittest

from manager.config import ConfigError, load
from manager.secretgate import SecretGate, clean_names
from manager.sessions import SECRET_LAUNCH
from tests.python import test_clients as tc

VALUE = "vault-" + "s3cr3t-Value-0042-xyz"  # what the stand-in vault holds for DEMO_TOKEN
SHOWS = '#!/bin/sh\necho "given: [$DEMO_TOKEN] names: [$MANAGER_SECRETS]"\nexec sleep 600\n'
PROVIDER = """#!{py}
import json, sys
state = json.load(open({state!r}))
ask = json.load(sys.stdin)
with open({calls!r}, "a") as f:
    f.write(json.dumps(ask["names"]) + "\\n")
if not state["open"]:
    print(json.dumps({{"error": "the vault is closed: the owner opens it with his password"}}))
else:
    print(json.dumps({{"values": {{n: state["values"][n] for n in ask["names"] if n in state["values"]}}}}))
"""


@unittest.skipUnless(shutil.which("tmux"), "tmux is needed")
class SecretsTest(unittest.TestCase):
    call = tc.ClientsTest.call
    make = tc.ClientsTest.make
    token = tc.ClientsTest.token
    mcp = tc.ClientsTest.mcp

    def setUp(self):
        tc.ClientsTest.setUp(self)
        with open(os.path.join(self.bin, "claude"), "w") as f:
            f.write(SHOWS)
        self.state = os.path.join(self.tmp, "vault.json")
        self.calls = os.path.join(self.tmp, "provider-calls")
        self.vault(True)
        self.provider = os.path.join(self.tmp, "provider")
        with open(self.provider, "w") as f:
            f.write(PROVIDER.format(py=sys.executable, state=self.state, calls=self.calls))
        os.chmod(self.provider, 0o755)
        self.s.secretgate.command = self.provider

    def tearDown(self):
        tc.ClientsTest.tearDown(self)

    def vault(self, is_open, values=None):
        with open(self.state, "w") as f:
            json.dump({"open": is_open, "values": {"DEMO_TOKEN": VALUE} if values is None else values}, f)

    def screen(self, sid):
        return self.s.preview(sid)

    def start(self, **b):
        return self.call("POST", "/sessions", {"name": "w", "tool": "claude", "cwd": self.place, **b})

    def value_nowhere(self):
        """The value in no file of the engine's folder, not in tmux's environment, no process's command line."""
        for root, _, files in os.walk(self.home):
            for name in files:
                with open(os.path.join(root, name), "rb") as f:
                    self.assertNotIn(VALUE.encode(), f.read(), os.path.join(root, name))
        out = self.tmux.run("show-environment", "-g")
        self.assertNotIn(VALUE, out)
        for sid in self.s.tmux.sessions():
            self.assertNotIn(VALUE, self.tmux.run("show-environment", "-t", sid))
        for pid in os.listdir("/proc"):
            if pid.isdigit():
                try:
                    with open(f"/proc/{pid}/cmdline", "rb") as f:
                        self.assertNotIn(VALUE.encode(), f.read())
                except OSError:
                    pass

    # ------------------------------------------------------------------ given at the start
    def test_a_session_gets_its_values_in_its_environment_and_nowhere_else(self):
        code, s = self.start(secrets=["DEMO_TOKEN"])
        self.assertEqual(code, 201, s)
        self.assertEqual(s["secrets"], ["DEMO_TOKEN"])
        self.assertTrue(tc.wait_until(lambda: f"given: [{VALUE}] names: [DEMO_TOKEN]" in self.screen(s["id"])))
        self.value_nowhere()
        self.assertNotIn(VALUE, json.dumps(self.call("GET", f"/sessions/{s['id']}")[1]))
        self.assertNotIn(VALUE, json.dumps(self.call("GET", "/sessions")[1]))
        code, j = self.call("GET", "/secrets")
        self.assertTrue(j["provider"])
        self.assertEqual(
            (j["journal"][0]["session"], j["journal"][0]["names"], j["journal"][0]["what"]), (s["id"], ["DEMO_TOKEN"], "given")
        )
        self.assertNotIn(VALUE, json.dumps(j))

    def test_a_closed_vault_refuses_the_start_with_its_sentence_and_makes_nothing(self):
        self.vault(False)
        before = len(self.s.store.all())
        code, err = self.start(secrets=["DEMO_TOKEN"])
        self.assertEqual(code, 409)
        self.assertIn("the vault is closed", err["error"])
        self.assertEqual(len(self.s.store.all()), before)
        self.vault(True, values={})
        code, err = self.start(secrets=["DEMO_TOKEN"])
        self.assertEqual((code, err["error"]), (409, "the provider has no value for DEMO_TOKEN"))
        self.s.secretgate.command = ""
        code, err = self.start(secrets=["DEMO_TOKEN"])
        self.assertEqual(code, 409)
        self.assertIn("MANAGER_SECRETS_COMMAND", err["error"])
        self.assertEqual(len(self.s.store.all()), before)
        self.assertEqual([x["what"] for x in self.call("GET", "/secrets")[1]["journal"]], ["refused"] * 3)

    def test_a_shell_given_a_secret_has_it_and_keeps_running(self):
        """The lab's finding on 0.8.0: a shell's command is empty, and the launcher was given no program."""
        code, s = self.start(tool="shell", secrets=["DEMO_TOKEN"])
        self.assertEqual(code, 201, s)
        time.sleep(1.5)
        self.assertEqual(self.call("GET", f"/sessions/{s['id']}")[1]["state"], "running")
        self.tmux.run(
            "send-keys", "-t", self.s.tmux_name(s["id"]), 'echo "has:${DEMO_TOKEN:+yes} names:$MANAGER_SECRETS"', "Enter"
        )
        self.assertTrue(tc.wait_until(lambda: "has:yes names:DEMO_TOKEN" in self.screen(s["id"])), self.screen(s["id"]))
        self.assertNotIn(VALUE, self.screen(s["id"]))
        self.assertEqual(self.call("GET", "/secrets")[1]["journal"][0]["what"], "given")
        self.value_nowhere()

    def test_without_secrets_there_is_no_launcher_and_no_call(self):
        code, s = self.start()
        self.assertEqual(code, 201)
        self.assertNotIn("secret_launch", " ".join(self.s.command_for(self.s.store.get(s["id"]))))
        self.assertTrue(tc.wait_until(lambda: "given: [] names: []" in self.screen(s["id"])))
        self.assertFalse(os.path.exists(self.calls))

    # ------------------------------------------------------------------ from its next start
    def test_names_set_later_apply_from_the_next_start_and_a_closed_vault_changes_nothing(self):
        code, s = self.start()
        code, got = self.call("POST", f"/sessions/{s['id']}/secrets", {"names": ["DEMO_TOKEN"]})
        self.assertEqual((code, got["secrets"]), (200, ["DEMO_TOKEN"]))
        self.assertIn("next start", got["applies"])
        self.vault(False)
        code, err = self.call("POST", f"/sessions/{s['id']}/restart")
        self.assertEqual(code, 409)
        self.assertIn("vault is closed", err["error"])
        self.assertIn("given: [] names: []", self.screen(s["id"]))  # still the first start, untouched
        self.vault(True)
        code, _ = self.call("POST", f"/sessions/{s['id']}/restart")
        self.assertEqual(code, 200)
        self.assertTrue(tc.wait_until(lambda: f"given: [{VALUE}]" in self.screen(s["id"])))
        code, err = self.call("POST", f"/sessions/{s['id']}/secrets", {"names": ["PATH"]})
        self.assertEqual(code, 400)

    # ------------------------------------------------------------------ the ticket and the launcher
    def test_a_ticket_works_once_and_not_after_its_life(self):
        gate = SecretGate(os.path.join(self.tmp, "gate.sqlite3"))
        t = gate.issue("abc", {"DEMO_TOKEN": VALUE})
        self.assertEqual(gate.redeem(t)["env"], {"DEMO_TOKEN": VALUE})
        self.assertIsNone(gate.redeem(t))
        t2 = gate.issue("abc", {"DEMO_TOKEN": VALUE})
        sid, env, _ = gate._tickets[t2]
        gate._tickets[t2] = (sid, env, time.monotonic() - 1)
        self.assertIsNone(gate.redeem(t2))
        self.assertEqual([x["what"] for x in gate.lines()], ["expired", "given"])
        self.assertNotIn(VALUE, json.dumps(gate.lines()))

    def test_the_launcher_refuses_to_start_the_program_without_its_secrets(self):
        out = subprocess.run(
            [sys.executable, SECRET_LAUNCH, str(self.s.port), "not-a-ticket", "--", "echo", "STARTED"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(out.returncode, 3)
        self.assertNotIn("STARTED", out.stdout)
        self.assertIn("already used or has expired", out.stderr)
        self.assertEqual(self.call("POST", "/secret-ticket", {"ticket": "x"}, token=False)[0], 403)

    def test_names_are_checked(self):
        self.assertEqual(clean_names(["DEMO_TOKEN", "DEMO_TOKEN"]), ["DEMO_TOKEN"])
        for bad in (["PATH"], ["lower"], ["MANAGER_X"], ["LD_PRELOAD"], [f"N{i:02d}X" for i in range(33)], "DEMO"):
            with self.assertRaises(ValueError):
                clean_names(bad)

    # ------------------------------------------------------------------ a client from outside
    def test_a_client_gets_only_names_its_profile_holds_and_reads_values_masked(self):
        self.s.client_max_running = 0
        c = self.make(cap="auto", profile={"secrets": ["DEMO_TOKEN"]})
        self.assertEqual(c["applies"]["secrets"], ["DEMO_TOKEN"])
        tok = self.token(c)
        code, err = self.call("POST", "/client/sessions", {"name": "x", "secrets": ["OTHER_KEY"]}, token=tok)
        self.assertEqual(code, 403)
        self.assertIn("OTHER_KEY", err["error"])
        code, plain = self.call("POST", "/client/sessions", {"name": "plain"}, token=tok)
        self.assertEqual((code, plain["profile"]["secrets"]), (201, []))  # none unless asked
        code, s = self.call("POST", "/client/sessions", {"name": "with", "secrets": ["DEMO_TOKEN"]}, token=tok)
        self.assertEqual((code, s["profile"]["secrets"]), (201, ["DEMO_TOKEN"]))
        self.assertTrue(tc.wait_until(lambda: f"given: [{VALUE}]" in self.screen(s["id"])))
        _, read = self.call("GET", f"/client/sessions/{s['id']}/screen", token=tok)
        self.assertNotIn(VALUE, json.dumps(read))
        # a client without names in its profile gets none
        other = self.make(name="Other", cap="auto")
        code, _ = self.call("POST", "/client/sessions", {"name": "y", "secrets": ["DEMO_TOKEN"]}, token=self.token(other))
        self.assertEqual(code, 403)

    def test_an_agents_child_gets_no_secret(self):
        code, s = self.start(secrets=["DEMO_TOKEN"])
        tok = self.s.tokens.issue(s["id"]) if hasattr(self.s.tokens, "issue") else None
        if tok is None:
            self.skipTest("no session token helper")
        code, child = self.call(
            "POST", "/sessions", {"name": "kid", "tool": "claude", "cwd": self.place, "secrets": ["DEMO_TOKEN"]}, token=tok
        )
        self.assertEqual(code, 201, child)
        self.assertEqual(child["secrets"], [])


class SecretsSettingTest(unittest.TestCase):
    def test_an_absolute_path_or_nothing(self):
        self.assertEqual(load({"HOME": "/home/you"}).secrets_command, "")
        self.assertEqual(
            load({"HOME": "/home/you", "MANAGER_SECRETS_COMMAND": "/opt/vault/give"}).secrets_command, "/opt/vault/give"
        )
        with self.assertRaises(ConfigError) as e:
            load({"HOME": "/home/you", "MANAGER_SECRETS_COMMAND": "give"})
        self.assertIn("MANAGER_SECRETS_COMMAND", str(e.exception))


if __name__ == "__main__":
    unittest.main()
