"""Loop 013: OpenCode as a session. A stand-in only: no real tool runs here. It reads the settings where 2.6.7 reads them,
starts their servers with its whole environment, and calls the engine's hook with what the plugin sends. The plugin itself is
run by node when there is one, with events in the tool's form."""

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest

from manager import hook, opencode, usage
from manager.api import load_token, serve
from manager.sessions import Sessions
from manager.store import Store
from manager.tmux import Tmux

STAND_IN = f"""#!{sys.executable}
import json, os, re, subprocess, sys, time
folder = os.environ["OPENCODE_CONFIG_DIR"]
base = json.load(open(folder + "/opencode.json"))
above = json.loads(os.environ["OPENCODE_CONFIG_CONTENT"])
plugin = open(folder + "/plugins/manager.js").read()
hook = json.loads(re.search(r"^const HOOK = (.*)$", plugin, re.M)[1])
args = sys.argv[1:]
sid = args[args.index("--session") + 1]
def say(event, **more):
    subprocess.run(hook, input=json.dumps({{"event": event, **more}}), text=True, stdout=subprocess.DEVNULL)
ask = [{{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {{}}}},
       {{"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {{"name": "list_sessions", "arguments": {{}}}}}}]
answers = {{}}
for name, s in above["mcp"]["servers"].items():
    if s["type"] == "local":
        r = subprocess.run(s["command"], input="".join(json.dumps(m) + "\\n" for m in ask), text=True, capture_output=True, timeout=30)
        answers[name] = [json.loads(x) for x in r.stdout.splitlines()]
say("ready")
if [a for a in args if a.startswith("--prompt=")]:
    say("session.execution.started", session_id=sid)
    say("permission.asked", session_id=sid, message="shell: make install")
env = {{k: v for k, v in os.environ.items() if k.startswith("OPENCODE_")}}
with open(folder + "/seen.tmp", "w") as f:
    json.dump({{"args": args, "env": env, "base": base, "above": above, "answers": answers}}, f)
os.replace(folder + "/seen.tmp", folder + "/seen.json")
time.sleep(60)
"""

DENIED = ["~/.ssh/**", "**/.env", "//srv/data/runtime/**", "//srv/one.json"]


def matches(text: str, pattern: str) -> bool:
    """The tool's own wildcard (util/wildcard.ts): * is anything, a slash too, and a last « * » may be nothing."""
    p = re.escape(pattern).replace(r"\*", ".*").replace(r"\?", ".")
    p = p[:-4] + r"(\ .*)?" if p.endswith(r"\ .*") else p
    return re.fullmatch(p, text, re.S) is not None


class RulesTest(unittest.TestCase):
    def said(self, rules, action: str, resource: str) -> str:
        found = [r for r in rules if r["action"] == action and matches(resource, r["resource"])]
        return found[-1]["effect"] if found else ""

    def test_the_engines_paths_are_refused(self):
        rules = opencode.policies(DENIED, ["git push"], "open", [], [])
        for path in (
            "/h/a/.ssh/id",
            ".ssh/id",
            ".ssh",
            ".env",
            "sub/.env",
            "/w/.env",
            "/srv/data/runtime/token",
            "/srv/one.json",
        ):
            for action in ("read", "edit"):
                self.assertEqual(self.said(rules, "tool.use", f"{action}:{path}"), "deny", path)
        self.assertEqual(self.said(rules, "tool.use", "external_directory:/h/a/.ssh/*"), "deny")
        for path in ("a.md", ".env.example", "my.env", "ssh/id", "/srv/data/run", "/other/srv/one.json"):
            self.assertEqual(self.said(rules, "tool.use", f"read:{path}"), "", path)
        self.assertEqual(self.said(rules, "tool.use", "shell:git push origin"), "deny")
        self.assertEqual(self.said(rules, "tool.use", "shell:git push"), "deny")
        self.assertEqual(self.said(rules, "tool.use", "shell:git pushx"), "")

    def test_contained_read_only_and_the_extra_folders(self):
        extra = [{"path": "/x/lib", "write": False}, {"path": "/x/out", "write": True}, {"path": "/x/od*d", "write": True}]
        rules = opencode.policies(DENIED, [], "contained", extra, [])
        for folder, said in (("/etc/*", "deny"), ("*", "deny"), ("/x/lib/*", "allow"), ("/x/lib/sub/*", "allow"), ("/x/odd/*", "deny"),
                             (tempfile.gettempdir() + "/*", "allow"), ("/x/out/.ssh/*", "deny")):  # fmt: skip
            self.assertEqual(self.said(rules, "tool.use", f"external_directory:{folder}"), said, folder)
        self.assertEqual(self.said(rules, "tool.use", "edit:/x/lib/a"), "deny")
        self.assertEqual(self.said(rules, "tool.use", "edit:/x/out/a"), "")
        rules = opencode.policies([], [], "readonly", [], [])
        self.assertEqual(self.said(rules, "tool.use", "edit:a.md"), "deny")
        self.assertEqual(self.said(rules, "experimental.tool.auto", "shell:ls"), "deny")  # asked each time, never saved

    def test_the_levels(self):
        expected = {
            "ask": ("allow", "ask", "ask"),
            "edits": ("allow", "allow", "ask"),
            "auto": ("allow", "allow", "ask"),
            "full": ("allow", "allow", "allow"),
        }
        for level, wanted in expected.items():
            rules = opencode.level_rules(level, [{"path": "/x/lib", "write": False}])
            got = []
            for action in ("read", "edit", "shell"):
                got.append([r for r in rules if r["action"] in ("*", action) and matches("a.md", r["resource"])][-1]["effect"])
            self.assertEqual(tuple(got), wanted, level)
        ask = opencode.level_rules("ask", [])
        env = [r for r in ask if r["action"] in ("*", "read") and matches(".env.production", r["resource"])]
        self.assertEqual(env[-1]["effect"], "ask")
        self.assertEqual(opencode.level_rules("config", []), [])

    def test_the_vendors_free_model_is_refused_unless_its_key_is_named(self):
        free = {"action": "integration.use", "resource": "opencode", "effect": "deny"}
        self.assertIn(free, opencode.policies([], [], "open", [], ["OTHER_KEY"]))
        self.assertNotIn(free, opencode.policies([], [], "open", [], ["OPENCODE_API_KEY"]))

    def test_a_key_is_a_name(self):
        web = {"type": "http", "url": "https://x.example/mcp", "bearer_env": "X_TOKEN"}
        self.assertEqual(opencode.for_opencode(web)["headers"], {"Authorization": "Bearer {env:X_TOKEN}"})
        self.assertRegex(opencode.new_id(), r"^ses_[0-9a-f]{26}$")


class WordsTest(unittest.TestCase):
    def test_its_events(self):
        for event, state in (("ready", "idle"), ("session.execution.started", "working"), ("permission.asked", "approval"),
                             ("form.created", "waiting"), ("session.execution.succeeded", "done"), ("session.other", "")):  # fmt: skip
            got = hook.state_for("opencode", {"event": event, "session_id": "ses_1", "message": "m"})
            self.assertEqual(got, (state, "m", "ses_1"), event)

    @unittest.skipUnless(shutil.which("node"), "node runs the plugin")
    def test_the_plugin_says_the_state_and_notes_the_usage(self):
        home = tempfile.mkdtemp(prefix="mgr-oc-")
        self.addCleanup(shutil.rmtree, home, ignore_errors=True)
        got, sid, child = home + "/got", "ses_00000000aaaa", "ses_00000000bbbb"
        opencode.prepare(home, "one", ["/bin/sh", "-c", f"cat >> {got}; echo >> {got}"], [])
        tokens = {"input": 10, "output": 3, "reasoning": 2, "cache": {"read": 40, "write": 5}}
        at = 1_798_452_000_000  # 2026-12-28, UTC

        def step(who, n):
            model = {"providerID": "p", "id": "m"}
            return [
                {
                    "type": "session.step.started",
                    "created": at,
                    "data": {"sessionID": who, "assistantMessageID": n, "model": model},
                },
                {
                    "type": "session.step.ended",
                    "created": at,
                    "data": {"sessionID": who, "assistantMessageID": n, "tokens": tokens},
                },
            ]

        events = [
            {"type": "session.execution.started", "data": {"sessionID": sid}},
            {"type": "session.created", "data": {"sessionID": child, "parentID": sid}},
            {"type": "session.execution.started", "data": {"sessionID": child}},
            {"type": "permission.asked", "data": {"sessionID": child, "action": "shell", "resources": ["make install"]}},
            *step(child, "a"),
            {"type": "session.execution.succeeded", "data": {"sessionID": child}},
            *step(sid, "b"),
            {"type": "session.text.ended", "data": {"sessionID": sid, "text": "all good"}},
            {"type": "session.execution.succeeded", "data": {"sessionID": sid}},
        ]
        with open(home + "/run.mjs", "w") as f:
            f.write(f"""
import {{ pathToFileURL }} from "node:url"
const text = (await import("node:fs")).readFileSync({json.dumps(opencode.folder(home, "one") + "/config/plugins/manager.js")}, "utf8")
const plugin = (await import("data:text/javascript," + encodeURIComponent(text))).default
if (plugin.id !== "manager") throw new Error("id")
async function* subscribe() {{ for (const e of {json.dumps(events)}) yield e }}
plugin.setup({{ event: {{ subscribe }} }})
""")
        r = subprocess.run(["node", home + "/run.mjs"], capture_output=True, text=True, timeout=30)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        with open(got) as f:
            said = [json.loads(x) for x in f if x.strip()]
        self.assertEqual([x["event"].split(".")[-1] for x in said], ["ready", "started", "asked", "succeeded"])
        self.assertEqual({x["session_id"] for x in said[1:]}, {sid})  # a sub-agent's question is its session's
        self.assertEqual((said[2]["message"], said[3]["message"]), ("shell: make install", "all good"))
        found = usage.conversation_usage("opencode", sid, home)
        self.assertEqual(found["days"], {"2026-12-28": {"input": 20, "output": 10, "cache_write": 10, "cache_read": 80}})
        self.assertEqual(found["models"], {"p/m": 10})
        self.assertIsNone(usage.conversation_usage("opencode", child, home))


@unittest.skipUnless(shutil.which("tmux"), "tmux is needed")
class OpenCodeSessionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="mgr-ocs-", dir="/tmp")
        self.bin, self.home = self.tmp + "/bin", self.tmp + "/person"
        for d in (self.bin, self.home + "/.config/opencode", self.tmp + "/work", self.tmp + "/data"):
            os.makedirs(d)
        with open(self.home + "/.config/opencode/opencode.json", "w") as f:
            f.write("{}")
        with open(self.home + "/.config/opencode/AGENTS.md", "w") as f:
            f.write("what I tell every session")
        with open(self.bin + "/opencode", "w") as f:
            f.write(STAND_IN)
        os.chmod(self.bin + "/opencode", 0o755)
        given = {"PATH": self.bin + ":" + os.environ["PATH"], "HOME": self.home, "TMUX_TMPDIR": self.tmp}
        gone = (
            "XDG_CONFIG_HOME",
            "XDG_DATA_HOME",
            "OPENCODE_CONFIG_DIR",
            "CLAUDE_CONFIG_DIR",
            "CODEX_HOME",
            "OPENCODE_API_KEY",
            "TMUX",
        )
        self.saved = {k: os.environ.get(k) for k in (*given, *gone)}
        os.environ.update(given)
        for k in gone:
            os.environ.pop(k, None)
        self.tmux = Tmux("manager-oc-test")
        self.s = Sessions(Store(self.tmp + "/data/t.sqlite"), self.tmux, self.tmp + "/data")
        self.httpd = serve(self.s, load_token(self.tmp + "/data"), 0)
        self.s.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmux.kill_server()  # this test's own socket
        for k, v in self.saved.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v
        shutil.rmtree(self.tmp, ignore_errors=True)

    def seen(self, sid: str) -> dict:
        path = opencode.folder(self.s.home, sid) + "/config/seen.json"
        end = time.monotonic() + 30
        while not os.path.exists(path):
            self.assertLess(time.monotonic(), end, self.tmux.capture(self.s.tmux_name(sid)))
            time.sleep(0.05)
        with open(path) as f:
            out = json.load(f)
        os.unlink(path)
        return out

    def test_a_session_from_its_first_message_to_its_restart(self):
        d = self.s.create("Open", "opencode", self.tmp + "/work", first="-look at /this", level="edits")
        sid, base = d["id"], opencode.folder(self.s.home, d["id"])
        seen = self.seen(sid)
        args = seen["args"]
        self.assertEqual((args[0], args[-1]), ("--standalone", "--prompt=-look at /this"))
        self.assertNotIn("--auto", args)
        self.assertNotIn("acp", args)
        self.assertIn("Open", json.dumps(seen["answers"]["manager"][-1]), "the engine's server did not answer")
        self.assertNotIn("error", seen["answers"]["manager"][-1])
        rec = self.s.describe(self.s.store.get(sid))
        self.assertEqual((rec["activity"], rec["message"]), ("approval", "shell: make install"))
        conversation = args[args.index("--session") + 1]
        self.assertEqual(self.s.hook_state(sid)["conversation"], conversation)
        self.assertEqual(seen["base"]["update"], "disable")
        self.assertEqual(seen["env"]["OPENCODE_CONFIG_PROJECT_DISABLE"], "1")  # the engine did not make this folder
        self.assertEqual(seen["env"]["OPENCODE_CONFIG"], self.home + "/.config/opencode/opencode.json")
        with open(base + "/config/AGENTS.md") as f:
            self.assertEqual(f.read(), "what I tell every session")
        refused = [p["resource"] for p in seen["base"]["policies"]]
        for path in (
            ".local/share/opencode/opencode.db",
            ".claude/.credentials.json",
            ".codex/auth.json",
        ):  # every tool's sign-in
            self.assertIn(f"read:{self.home}/{path}", refused)
        self.assertIn("no sandbox", rec["not_applied"][0])
        self.assertIn("password OpenCode makes", rec["not_applied"][1])
        self.assertIn("plugins are not loaded", " ".join(rec["not_applied"]))
        # its files: private, names only
        token = self.s.session_env(sid)["MANAGER_SESSION_TOKEN"]
        for name in ("config/opencode.json", "config/plugins/manager.js"):
            with open(f"{base}/{name}") as f:
                self.assertNotIn(token, f.read())
            self.assertEqual(stat.S_IMODE(os.stat(f"{base}/{name}").st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(base).st_mode), 0o700)
        self.assertNotIn("TOKEN", json.dumps(seen["env"]))
        # started again in the same terminal, with a new level: the same conversation, the new settings
        self.s.store.update(sid, level="full")
        self.s.resume(sid)
        seen = self.seen(sid)
        self.assertEqual(seen["args"][seen["args"].index("--session") + 1], conversation)
        self.assertIn("--auto", seen["args"])
        self.assertEqual(seen["above"]["permissions"], [{"action": "*", "resource": "*", "effect": "allow"}])
        self.assertFalse([a for a in seen["args"] if a.startswith("--prompt")])

    def test_a_folder_the_engine_made_loads_its_own_settings_and_the_record_says_so(self):
        self.s.trust_file, self.s.engine_made = self.tmp + "/none.json", lambda *a: True
        d = self.s.create("Open", "opencode", self.tmp + "/work")
        self.assertNotIn("OPENCODE_CONFIG_PROJECT_DISABLE", self.seen(d["id"])["env"])
        self.assertIn("a plugin is a program", self.s.describe(self.s.store.get(d["id"]))["not_applied"][-1])

    def test_the_persons_folder_may_be_elsewhere(self):
        os.makedirs(self.tmp + "/theirs")
        with open(self.tmp + "/theirs/opencode.jsonc", "w") as f:
            f.write("{}")
        os.environ["OPENCODE_CONFIG_DIR"] = self.tmp + "/theirs"
        self.addCleanup(os.environ.pop, "OPENCODE_CONFIG_DIR", None)
        d = self.s.create("Open", "opencode", self.tmp + "/work")
        env = self.seen(d["id"])["env"]
        self.assertEqual(env["OPENCODE_CONFIG"], self.tmp + "/theirs/opencode.jsonc")
        self.assertEqual(env["OPENCODE_CONFIG_DIR"], opencode.folder(self.s.home, d["id"]) + "/config")

    def test_a_copy_of_a_conversation_is_refused_and_leaves_nothing(self):
        d = self.s.create("Open", "opencode", self.tmp + "/work")
        self.seen(d["id"])
        with self.assertRaisesRegex(ValueError, "OpenCode cannot continue a copy"):
            self.s.fork(d["id"])
        self.assertEqual(len(self.s.store.all()), 1)
