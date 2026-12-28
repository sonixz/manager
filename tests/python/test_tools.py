"""Loop 011: the coding tools described in one place, and what a Codex session was missing. Stand-ins only: no real tool
runs. The stand-in Codex starts its MCP servers as Codex 0.169.0's source does: with its short list of variables, and those
its options name."""

import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest

from manager import mcp_agents, servers, tools, usage
from manager.api import load_token, serve
from manager.memory import Memory
from manager.panel import view
from manager.sessions import LEVEL_FLAGS, TOOLS, Sessions, tools_status
from manager.store import Store
from manager.tmux import Tmux

# rmcp-client/src/utils.rs, DEFAULT_ENV_VARS (Linux), at the tag of 0.169.0
CODEX_PASSES = ("HOME", "LOGNAME", "PATH", "SHELL", "USER", "__CF_USER_TEXT_ENCODING", "LANG", "LC_ALL", "TERM", "TMPDIR", "TZ")

STAND_IN_CODEX = f"""#!{sys.executable}
import json, os, subprocess, sys, time, tomllib
args, options = sys.argv[1:], {{}}
for flag, value in zip(args, args[1:]):
    if flag == "-c":
        path, _, raw = value.partition("=")
        node = tomllib.loads("v = " + raw)["v"]
        where = options
        keys = path.split(".")
        for k in keys[:-1]:
            where = where.setdefault(k, {{}})
        where[keys[-1]] = node
out = {{"options": options, "args": args, "answers": {{}}}}
ask = [{{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {{}}}},
       {{"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {{"name": "list_sessions", "arguments": {{}}}}}}]
for name, s in options.get("mcp_servers", {{}}).items():
    if "command" not in s:
        continue
    names = {list(CODEX_PASSES)!r} + s.get("env_vars", [])
    env = {{n: os.environ[n] for n in names if n in os.environ}}
    r = subprocess.run([s["command"], *s["args"]], input="".join(json.dumps(m) + "\\n" for m in ask), text=True,
                       capture_output=True, env=env, timeout=30)
    out["answers"][name] = [json.loads(x) for x in r.stdout.splitlines()]
tmp = os.environ["CODEX_HOME"] + "/seen.tmp"
with open(tmp, "w") as f:
    json.dump(out, f)
os.replace(tmp, os.environ["CODEX_HOME"] + "/seen.json")
time.sleep(60)
"""

BOX = """
  Would you like to run the following command?

  Reason: it writes outside the folder

  $ make install

› 1. Yes, proceed (y)
  2. No, and tell Codex what to do differently (esc)

  Press enter to confirm or esc to cancel
"""


class DescribedOnceTest(unittest.TestCase):
    def test_every_list_of_tools_follows_the_one_description(self):
        self.assertEqual(set(TOOLS), set(tools.REGISTRY))
        self.assertEqual(set(LEVEL_FLAGS), set(tools.AGENTS))
        self.assertEqual(set(view.TOOL_LABELS), set(tools.REGISTRY))
        self.assertEqual(set(view.TOOL_GLYPHS), set(tools.REGISTRY))
        enum = {
            t["name"]: t["inputSchema"]["properties"]["tool"]["enum"] for t in mcp_agents.TOOLS if t["name"] == "start_session"
        }
        self.assertEqual(set(enum["start_session"]), set(tools.REGISTRY))
        client = [t for t in mcp_agents.CLIENT_DRIVE if t["name"] == "start_session"][0]
        self.assertEqual(set(client["inputSchema"]["properties"]["tool"]["enum"]), set(tools.AGENTS))
        for t in tools.REGISTRY.values():
            if t.agent:
                self.assertEqual(set(t.flags), {"ask", "edits", "auto", "full", "config"}, t.key)

    def test_no_protocol_in_the_place_of_a_terminal(self):
        for t in tools.REGISTRY.values():
            words = " ".join([*t.command, *(f for flags in t.flags.values() for f in flags)])
            self.assertNotIn("acp", words.lower())
            self.assertNotIn("--worktree", words)  # a session's branch is always one the engine made


class HomesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="mgr-homes-")
        self.names = ("HOME", "CODEX_HOME", "CLAUDE_CONFIG_DIR", "MANAGER_CODEX_DIR", "MANAGER_CLAUDE_DIR",
                      "ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN")  # fmt: skip
        self.saved = {k: os.environ.pop(k, None) for k in self.names}
        os.environ["HOME"] = self.tmp

    def tearDown(self):
        for k, v in self.saved.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_usage_is_looked_for_in_the_home_the_tool_is_started_with(self):
        self.assertEqual(usage._codex_dir(), self.tmp + "/.codex/sessions")
        self.assertEqual(usage._claude_dir(), self.tmp + "/.claude/projects")
        os.environ["CODEX_HOME"], os.environ["CLAUDE_CONFIG_DIR"] = self.tmp + "/cx", self.tmp + "/cl"
        folder = os.path.join(self.tmp, "cx", "sessions", "2026", "12")
        os.makedirs(folder)
        count = {"type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": {"input_tokens": 9, "output_tokens": 2}}}}  # fmt: skip
        with open(os.path.join(folder, "rollout-x-th-1.jsonl"), "w") as f:
            f.write(json.dumps(count) + "\n")
        found = usage.conversation_usage("codex", "th-1")
        self.assertEqual(usage.total(found["days"][""]), 11)
        self.assertEqual(usage._claude_dir(), self.tmp + "/cl/projects")
        os.environ["MANAGER_CODEX_DIR"] = "/elsewhere"  # a setting still wins
        self.assertEqual(usage._codex_dir(), "/elsewhere")

    def test_a_sign_in_is_seen_by_its_file_which_is_never_opened(self):
        self.assertEqual(tools.sign_in("codex"), {"seen": False, "how": ""})
        os.makedirs(self.tmp + "/.codex")
        with open(self.tmp + "/.codex/auth.json", "w") as f:
            f.write("a value")
        os.chmod(self.tmp + "/.codex/auth.json", 0)  # unreadable: its presence is enough
        self.assertEqual(tools.sign_in("codex"), {"seen": True, "how": "file"})
        os.environ["ANTHROPIC_API_KEY"] = "a value"
        said = tools_status()
        self.assertEqual(said["claude"]["sign_in"], {"seen": True, "how": "variable"})
        self.assertEqual(said["shell"]["sign_in"], {"seen": None, "how": ""})
        self.assertNotIn("a value", json.dumps(said))


class CodexWordsTest(unittest.TestCase):
    def tearDown(self):
        os.environ.pop("MANAGER_CODEX_NETWORK", None)

    def test_its_question_is_its_box_and_not_a_word_of_an_answer(self):
        self.assertEqual(tools.codex_question(BOX), "Would you like to run the following command?")
        host = BOX.replace(
            "Would you like to run the following command?", 'Do you want to approve network access to "example.org"?'
        )
        self.assertEqual(tools.codex_question(host), 'Do you want to approve network access to "example.org"?')
        for words in (
            "",
            "• The header is named allow; I approve of it.\n\n› Ask Codex to do anything\n",
            "• Would you like to run the tests?\n  1. Yes\n  2. No\n\n› Ask Codex to do anything\n",
            BOX + "\n• Done.\n\n› Ask Codex to do anything\n",  # answered: the box is no longer the end of the screen
        ):
            self.assertEqual(tools.codex_question(words), "", words)

    def test_its_options_by_level_and_access(self):
        self.assertEqual(tools.codex_flags("auto", "open", [], []), ["-a", "never", "-s", "workspace-write"])
        self.assertEqual(tools.codex_flags("ask", "readonly", ["/w"], []), ["-a", "on-request", "-s", "read-only"])
        self.assertEqual(tools.codex_flags("auto", "open", ["/w"], ["/r"])[4:], ["--add-dir", "/w"])
        self.assertEqual(tools.codex_flags("full", "open", ["/w"], []), ["--dangerously-bypass-approvals-and-sandbox"])
        net = "sandbox_workspace_write.network_access=true"
        os.environ["MANAGER_CODEX_NETWORK"] = "auto"
        self.assertIn(net, tools.codex_flags("auto", "open", [], []))
        self.assertNotIn(net, tools.codex_flags("ask", "open", [], []))
        self.assertNotIn(net, tools.codex_flags("full", "open", [], []))

    @unittest.skipIf(sys.version_info < (3, 11), "tomllib is Python 3.11's")
    def test_contained_is_a_profile_at_every_level_full_too(self):
        import tomllib

        for level in ("ask", "edits", "auto", "full", "config"):
            flags = tools.codex_flags(level, "contained", ['/w "x"'], ["/r"])
            self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", flags)
            self.assertNotIn("-s", flags)  # a sandbox option would win over the profile
            key, _, raw = flags[3].partition("=")
            self.assertEqual((key, flags[5]), ("permissions.manager", 'default_permissions="manager"'))
            profile = tomllib.loads("v = " + raw)["v"]
            self.assertEqual(profile["filesystem"][":workspace_roots"], {".": "write"})
            self.assertEqual((profile["filesystem"]['/w "x"'], profile["filesystem"]["/r"]), ("write", "read"))
            self.assertNotIn(":root", profile["filesystem"])
            self.assertFalse(profile["network"]["enabled"])

    def test_contained_reads_the_codex_program_and_never_the_folder_it_is_kept_in(self):
        home = os.path.realpath(tempfile.mkdtemp(prefix="mgr-prog-"))
        self.addCleanup(shutil.rmtree, home, ignore_errors=True)
        data = home + "/data"  # the engine's: a session's folder may be under it
        places = {
            "a release's folder": "/releases/1/bin/codex",
            "the home itself": "/codex",
            "the tool's own home, beside its sign-in": "/.codex/codex",
            "above the engine's data and a session's folder": "/data/codex",
        }
        for where, at in places.items():
            os.makedirs(os.path.dirname(home + at), exist_ok=True)
            with open(home + at, "wb") as f:
                f.write(b"\x7fELF")
            os.symlink(home + at, home + "/link")
            named, enough = tools.codex_program(home + "/link")
            os.unlink(home + "/link")
            self.assertEqual((named, enough), (home + at, True), where)
            for kept in (home, home + "/.codex", data):
                self.assertFalse((kept + "/").startswith(named + "/"), where)
        npm = home + "/lib/node_modules/@vendor/codex/bin/codex.js"
        os.makedirs(os.path.dirname(npm))
        with open(npm, "w") as f:
            f.write("#!/usr/bin/env node")
        self.assertEqual(tools.codex_program(npm), (home + "/lib/node_modules/@vendor", True))
        with open(home + "/codex", "w") as f:
            f.write("#!/bin/sh")
        self.assertEqual(tools.codex_program(home + "/codex"), (home + "/codex", False))

    def test_what_does_not_apply_is_said(self):
        self.assertEqual(tools.not_applied("claude", "auto", "open", False), [])
        said = " ".join(tools.not_applied("codex", "auto", "open", False))
        for words in (
            "refusal rules",
            "git rights are not enforced",
            "edits and auto are the same",
            ".git read only",
            "network is off",
        ):
            self.assertIn(words, said)
        os.environ["MANAGER_CODEX_NETWORK"] = "auto"
        said = " ".join(tools.not_applied("codex", "auto", "open", True))
        self.assertNotIn("network is off", said)
        self.assertNotIn("git rights", said)
        self.assertIn("no sandbox at all", " ".join(tools.not_applied("codex", "full", "open", True)))


class ServersFileTest(unittest.TestCase):
    def test_names_and_addresses_pass_and_a_value_does_not(self):
        good = {
            "docs": {"url": "https://example.org/mcp"},
            "issues": {"url": "https://example.org/issues", "bearer_env": "ISSUES_TOKEN"},
            "files": {"command": "/usr/bin/files", "args": ["--read"], "env_vars": ["FILES_ROOT"]},
        }
        out = servers.parse(json.dumps({"mcpServers": good}), ("manager", "memory"))
        self.assertEqual(servers.for_claude(out["issues"])["headers"], {"Authorization": "Bearer ${ISSUES_TOKEN}"})
        self.assertEqual(servers.for_codex("issues", out["issues"])[3], 'mcp_servers.issues.bearer_token_env_var="ISSUES_TOKEN"')
        self.assertIn('mcp_servers.files.env_vars=["FILES_ROOT"]', servers.for_codex("files", out["files"]))
        key = "ghp_" + "a1B2" * 9
        for bad in (
            {"x": {"url": "https://example.org", "headers": {"Authorization": "Bearer " + key}}},
            {"x": {"command": "/x", "env": {"TOKEN": key}}},
            {"x": {"command": "/x", "args": ["--token", key]}},
            {"x": {"url": "https://user:word@example.org/"}},
            {"x": {"url": "https://example.org/?key=abc"}},
            {"x": {"url": "https://example.org/", "bearer_env": "not a name"}},
            {"x": {"url": "https://example.org/", "command": "/x"}},
            {"x": {"url": "file:///etc/passwd"}},
            {"manager": {"url": "https://example.org/"}},
            {"a.b": {"url": "https://example.org/"}},
            {"x": "https://example.org/"},
        ):
            with self.assertRaises(servers.ServersError, msg=str(bad)) as said:
                servers.parse(json.dumps({"mcpServers": bad}), ("manager", "memory"))
            self.assertNotIn(key, str(said.exception))


@unittest.skipUnless(shutil.which("tmux"), "tmux is needed")
class CodexSessionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="mgr-cx-", dir="/tmp")
        self.bin, self.work, self.cx = (os.path.join(self.tmp, d) for d in ("bin", "work", "cx"))
        for d in (self.bin, self.work, self.cx):
            os.makedirs(d)
        for name, text in (("codex", STAND_IN_CODEX), ("claude", "#!/bin/sh\nexec sleep 60\n")):
            with open(os.path.join(self.bin, name), "w") as f:
                f.write(text)
            os.chmod(os.path.join(self.bin, name), 0o755)
        self.saved = {k: os.environ.get(k) for k in ("PATH", "CODEX_HOME")}
        os.environ["PATH"] = self.bin + os.pathsep + os.environ["PATH"]
        os.environ["CODEX_HOME"] = self.cx
        self.tmux = Tmux("manager-cx-test", tmpdir=self.tmp)
        self.s = Sessions(Store(os.path.join(self.tmp, "s.sqlite3")), self.tmux, os.path.join(self.tmp, "home"))
        self.s.servers_file = os.path.join(self.tmp, "servers.json")
        self.name_servers({"docs": {"url": "https://example.org/mcp"}})
        self.srv = serve(self.s, load_token(self.s.home), 0)
        self.s.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.tmux.kill_server()  # this test's own socket
        for k, v in self.saved.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v
        shutil.rmtree(self.tmp, ignore_errors=True)

    def name_servers(self, them):
        with open(self.s.servers_file, "w") as f:
            json.dump({"mcpServers": them}, f)

    def seen(self):
        path, end = os.path.join(self.cx, "seen.json"), time.monotonic() + 20
        while not os.path.exists(path) and time.monotonic() < end:
            time.sleep(0.1)
        with open(path) as f:
            return json.load(f)

    @unittest.skipIf(sys.version_info < (3, 11), "the stand-in reads TOML with Python 3.11's tomllib")
    def test_the_engines_server_answers_inside_codex_and_the_owners_servers_are_there(self):
        d = self.s.create("Agent", "codex", self.work, access="contained")
        seen = self.seen()
        answer = seen["answers"]["manager"][1]["result"]
        self.assertFalse(answer.get("isError"), answer)
        self.assertIn(d["id"], answer["content"][0]["text"])  # it speaks in the session's name, with its own token
        self.assertEqual(seen["options"]["mcp_servers"]["docs"], {"url": "https://example.org/mcp"})
        self.assertIs(seen["options"]["check_for_update_on_startup"], False)
        self.assertEqual(seen["options"]["default_permissions"], "manager")
        self.assertEqual(seen["options"]["permissions"]["manager"]["filesystem"][os.path.realpath(self.bin + "/codex")], "read")
        self.assertNotIn(os.path.realpath(self.bin), seen["options"]["permissions"]["manager"]["filesystem"])
        self.assertIn("is a script", " ".join(self.s.describe(self.s.store.get(d["id"]))["not_applied"]))
        self.assertNotIn("sbmcp_", " ".join(seen["args"]))
        self.assertFalse([a for a in seen["args"] if "MANAGER_SESSION_TOKEN=" in a])
        self.assertTrue(any("refusal rules" in n for n in self.s.get(d["id"])["not_applied"]))
        self.assertIn(self.s.get(d["id"])["not_applied"][0], self.s.start_notes(d["id"]))

    def test_claude_code_gets_the_same_servers_and_a_wrong_file_gives_none_and_says_so(self):
        d = self.s.create("One", "claude", self.work)
        path = os.path.join(self.s.home, "sessions", d["id"], "mcp.json")
        with open(path) as f:
            given = json.load(f)["mcpServers"]
        self.assertEqual(given["docs"], {"type": "http", "url": "https://example.org/mcp"})
        # as 0.10.0 wrote them, key for key: the engine's own entry and the memory's relay
        self.assertEqual(given["manager"], {"type": "stdio", "command": sys.executable, "args": [mcp_agents.__file__]})
        relay = Memory("http://127.0.0.1:1", "/none", self.s.home, "read", "memory").server("abc")
        self.assertEqual(set(relay), {"type", "command", "args"})
        self.assertEqual(servers.for_claude(relay), relay)
        self.assertEqual(self.s.get(d["id"])["not_applied"], [])
        self.name_servers({"docs": {"url": "https://example.org/mcp", "headers": {"X": "opens-it"}}, "b": {"url": "http://b/"}})
        two = self.s.create("Two", "claude", self.work)
        with open(os.path.join(self.s.home, "sessions", two["id"], "mcp.json")) as f:
            self.assertEqual(set(json.load(f)["mcpServers"]), {"manager"})
        (said,) = self.s.get(two["id"])["not_applied"]
        self.assertIn("not given", said)
        self.assertNotIn("opens-it", said)

    def test_an_approval_is_codexs_box_on_the_screen_and_its_question_is_the_message(self):
        box, words = os.path.join(self.tmp, "box"), os.path.join(self.tmp, "words")
        for path, text in ((box, BOX), (words, "The header is named allow; would you like to approve it?\n")):
            with open(path, "w") as f:
                f.write(text)
        for path, want in ((words, ("idle", "")), (box, ("approval", "Would you like to run the following command?"))):
            d = self.s.create("Screen", "shell", self.work)
            self.tmux.run("respawn-pane", "-k", "-t", self.s.tmux_name(d["id"]), f"cat {path}; exec sleep 60")
            rec, end = {**self.s.store.get(d["id"]), "tool": "codex"}, time.monotonic() + 15
            while time.monotonic() < end:
                got = self.s.describe(rec)
                if (got["activity"], got["message"]) == want and "would you" in self.s.preview(d["id"]).lower():
                    break
                time.sleep(0.2)
            self.assertEqual((got["activity"], got["message"]), want)


if __name__ == "__main__":
    unittest.main()
