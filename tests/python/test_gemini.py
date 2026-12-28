"""Loop 012: Gemini CLI as a session. A stand-in only: no real tool runs. It does what 0.74.1's own code does with what the
engine gives it: reads its settings in its home, replaces names from its environment, hides from a server the variables whose
name says token or key unless the server's entry names them, calls its hooks, and writes its conversation file."""

import json
import os
import re
import shutil
import stat
import sys
import tempfile
import threading
import time
import tomllib
import unittest

from manager import gemini, hook, usage
from manager.api import load_token, serve
from manager.sessions import Sessions
from manager.store import Store
from manager.tmux import Tmux

STAND_IN = f"""#!{sys.executable}
import json, os, re, subprocess, sys, time
home = os.environ["GEMINI_CLI_HOME"]
hidden = re.compile("TOKEN|SECRET|PASSWORD|PASSWD|KEY|AUTH|CREDENTIAL|CREDS|PRIVATE|CERT", re.I)
fill = lambda v: re.sub(r"\\$\\{{(\\w+)\\}}", lambda m: os.environ.get(m[1], m[0]), v)
with open(home + "/.gemini/settings.json") as f:
    settings = json.load(f)
args = sys.argv[1:]
sid = args[args.index("--session-id" if "--session-id" in args else "--resume") + 1]
def fire(event, **more):
    for h in settings["hooks"][event][0]["hooks"]:
        subprocess.run(h["command"], shell=True, text=True, stdout=subprocess.DEVNULL,
                       input=json.dumps({{"session_id": sid, "hook_event_name": event, **more}}))
out = {{"args": args, "answers": {{}}, "trust": os.environ.get("GEMINI_CLI_TRUSTED_FOLDERS_PATH")}}
ask = [{{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {{}}}},
       {{"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {{"name": "list_sessions", "arguments": {{}}}}}}]
for name, s in settings["mcpServers"].items():
    if "command" in s:
        env = {{k: v for k, v in os.environ.items() if not hidden.search(k)}}
        env.update({{k: fill(v) for k, v in s.get("env", {{}}).items()}})
        r = subprocess.run([s["command"], *s["args"]], input="".join(json.dumps(m) + "\\n" for m in ask), text=True,
                           capture_output=True, env=env, timeout=30)
        out["answers"][name] = [json.loads(x) for x in r.stdout.splitlines()]
fire("SessionStart", source="startup")
said = [a.split("=", 1)[1] for a in args if a.startswith("--prompt-interactive=")]
if said:
    fire("BeforeAgent", prompt=said[0])
    folder = home + "/.gemini/tmp/work/chats"
    os.makedirs(folder, exist_ok=True)
    with open(folder + "/session-2026-12-28T10-00-" + sid[:8] + ".jsonl", "w") as f:
        for d in ({{"sessionId": sid}}, {{"id": "u", "type": "user"}}):
            f.write(json.dumps(d) + "\\n")
    fire("Notification", notification_type="ToolPermission", message="Tool Shell requires execution")
tmp = home + "/seen.tmp"
with open(tmp, "w") as f:
    json.dump(out, f)
os.replace(tmp, home + "/seen.json")
time.sleep(60)
"""

DENIED = ["~/.ssh/**", "~/.config/gh/**", "**/.env", "//srv/da ta/(k)+/runtime/**", "//srv/é.json"]


def as_the_tool_writes(args: dict) -> str:
    """policy-engine: the call's arguments, keys sorted, a zero byte around each pair."""
    return "{" + ",".join(f"\0{json.dumps(k)}:{json.dumps(args[k], ensure_ascii=False, separators=(',', ':'))}\0" for k in sorted(args)) + "}"  # fmt: skip


class PolicyTest(unittest.TestCase):
    def decide(self, rules: str, tool: str, **args) -> str:
        found = [
            r
            for r in tomllib.loads(rules)["rule"]
            if tool in (r["toolName"] if isinstance(r["toolName"], list) else [r["toolName"]])
            and re.search(r.get("argsPattern", ""), as_the_tool_writes(args))
            and (
                "commandPrefix" not in r or any(re.match(re.escape(p) + r'(\s|"|$)', args["command"]) for p in r["commandPrefix"])
            )
        ]
        return max(found, key=lambda r: r["priority"])["decision"] if found else ""

    def test_the_engines_paths_are_refused_whatever_names_them(self):
        rules = gemini.policy(DENIED, [], False, [])
        for path in ("/h/a/.ssh/id", ".ssh/id", "../.ssh", ".env", "sub/.env", "/w/.env", ".config/gh/hosts.yml",
                     "/srv/da ta/(k)+/runtime/token", "/srv/é.json"):  # fmt: skip
            self.assertEqual(self.decide(rules, "read_file", file_path=path), "deny", path)
            self.assertEqual(self.decide(rules, "write_file", content="x", file_path=path), "deny", path)
            self.assertEqual(self.decide(rules, "grep_search", dir_path=path, pattern="x"), "deny", path)
            self.assertEqual(self.decide(rules, "read_many_files", include=["a.md", path]), "deny", path)
        for path in ("a.md", ".env.example", "my.env", "ssh/id", "/srv/da ta/k/runtime", "/other/srv/é.json"):
            self.assertEqual(self.decide(rules, "read_file", file_path=path), "", path)
            self.assertEqual(self.decide(rules, "read_many_files", include=[path]), "", path)
        self.assertEqual(self.decide(rules, "write_file", content='"file_path":".env"', file_path="a.md"), "")

    def test_the_rights_read_only_and_the_locked_folders(self):
        rules = gemini.policy([], ["git push"], True, ["/x/lib"])
        self.assertEqual(self.decide(rules, "run_shell_command", command="git push origin"), "deny")
        self.assertEqual(self.decide(rules, "run_shell_command", command="git pushx"), "ask_user")
        self.assertEqual(self.decide(rules, "replace", file_path="a.md"), "deny")
        rules = gemini.policy([], [], False, ["/x/lib"])
        for path, said in (
            ("/x/lib/a", "deny"),
            ("../lib/a", "deny"),
            ("a/../../lib/a", "deny"),
            ("/x/library/a", ""),
            ("a", ""),
        ):
            self.assertEqual(self.decide(rules, "write_file", file_path=path), said, path)
        self.assertEqual(self.decide(rules, "read_file", file_path="/x/lib/a"), "")
        self.assertEqual(self.decide(rules, "run_shell_command", command="git push"), "")

    def test_the_tool_would_drop_none_of_the_patterns(self):
        nested = re.compile(r"\([^)]*[*+?{][^\n\r\u2028\u2029]*\)[*+?{]")  # its own check of a pattern (NESTED_QUANTIFIER)
        self.assertTrue(nested.search('"(?:[^"]*/)?x'))
        for r in tomllib.loads(gemini.policy(DENIED, ["git push"], True, ["/x/(a)*/li b"]))["rule"]:
            pattern = r.get("argsPattern", "")
            self.assertIsNone(nested.search(pattern), pattern)
            self.assertLess(len(pattern), 2048)
            self.assertIsNone(re.search(r"\\[ \w]|\(\?[^:]", pattern), pattern)  # RE2: only signs are escaped, no look-around

    def test_its_searches_pass_over_the_same_names(self):
        self.assertEqual(gemini.ignored(DENIED), "**/.ssh/\n**/.config/gh/\n.env\n")


class WordsTest(unittest.TestCase):
    def test_its_events_and_its_question(self):
        for event, state in (
            ("SessionStart", "idle"),
            ("BeforeAgent", "working"),
            ("AfterAgent", "done"),
            ("SessionEnd", "ended"),
        ):
            self.assertEqual(hook.state_for("gemini", {"hook_event_name": event, "session_id": "s"})[::2], (state, "s"))
        asked = {"hook_event_name": "Notification", "notification_type": "ToolPermission", "message": "Tool X", "session_id": "s"}
        self.assertEqual(hook.state_for("gemini", asked), ("approval", "Tool X", "s"))
        self.assertEqual(hook.state_for("gemini", {**asked, "notification_type": "Other"})[0], "")

    def test_its_questions_before_a_turn(self):
        trust = "\n".join(["╭────╮", "│ Do you trust the files in this folder?   │", "│ ● 1. Trust folder (w)  │", "╰────╯", ""])
        self.assertEqual(gemini.start_question(trust), "Do you trust the files in this folder?")
        self.assertEqual(gemini.start_question(trust + "\n> an answer after it"), "")
        self.assertEqual(gemini.start_question("│ it asked: Do you trust the files in this folder? then went on │\n╰──╯"), "")
        self.assertEqual(gemini.start_question(""), "")

    def test_a_key_is_a_name_and_chooses_the_sign_in(self):
        web = {"type": "http", "url": "https://x.example/mcp", "bearer_env": "X_TOKEN"}
        self.assertEqual(gemini.for_gemini(web), {"httpUrl": web["url"], "headers": {"Authorization": "Bearer ${X_TOKEN}"}})
        kind = {
            n: gemini.settings("h", {}, [n], "i").get("security")
            for n in ("GEMINI_API_KEY", "GOOGLE_GENAI_USE_VERTEXAI", "OTHER")
        }
        self.assertEqual(kind["GEMINI_API_KEY"], {"auth": {"selectedType": "gemini-api-key"}})
        self.assertEqual(kind["GOOGLE_GENAI_USE_VERTEXAI"], {"auth": {"selectedType": "vertex-ai"}})
        self.assertIsNone(kind["OTHER"])

    def test_usage_counts_the_last_record_of_each_answer(self):
        home = tempfile.mkdtemp(prefix="mgr-gu-")
        self.addCleanup(shutil.rmtree, home, ignore_errors=True)
        sid = "0a1b2c3d-1111-4222-8333-444455556666"
        folder = os.path.join(gemini.session_home(home, "one"), ".gemini", "tmp", "w", "chats")
        os.makedirs(folder)

        def answer(n, out):
            tokens = {"input": 100, "cached": 40, "output": out, "thoughts": 5, "tool": 1, "total": 0}
            return {"id": n, "type": "gemini", "timestamp": "2026-12-28T10:00:00Z", "model": "m", "tokens": tokens}

        with open(os.path.join(folder, f"session-2026-12-28T10-00-{sid[:8]}.jsonl"), "w") as f:
            for d in (
                {"sessionId": sid},
                {"id": "u", "type": "user"},
                answer("a", 1),
                {"$set": {}},
                answer("a", 10),
                answer("b", 20),
            ):
                f.write(json.dumps(d) + "\n")
            f.write("{half a line")
        found = usage.conversation_usage("gemini", sid, home)
        self.assertEqual(found["days"], {"2026-12-28": {"input": 122, "output": 40, "cache_write": 0, "cache_read": 80}})
        self.assertEqual(found["models"], {"m": 40})
        self.assertIsNone(
            usage.conversation_usage("gemini", "0a1b2c3d-9999-4222-8333-444455556666", home)
        )  # the same eight signs
        self.assertIsNone(usage.conversation_usage("gemini", "*", home))
        self.assertTrue(gemini.can_resume(home, sid))


@unittest.skipUnless(shutil.which("tmux"), "tmux is needed")
class GeminiSessionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="mgr-gem-", dir="/tmp")
        self.bin, self.home = self.tmp + "/bin", self.tmp + "/person"
        for d in (self.bin, self.home + "/.gemini", self.tmp + "/work"):
            os.makedirs(d)
        with open(self.home + "/.gemini/GEMINI.md", "w") as f:
            f.write("a note of the person's")
        with open(self.bin + "/gemini", "w") as f:
            f.write(STAND_IN)
        os.chmod(self.bin + "/gemini", 0o755)
        given = {"PATH": self.bin + ":" + os.environ["PATH"], "HOME": self.home, "TMUX_TMPDIR": self.tmp}
        gone = (*gemini.KEY_VARS, "GEMINI_CLI_HOME", "TMUX")
        self.saved = {k: os.environ.get(k) for k in (*given, *gone)}
        os.environ.update(given)
        for k in gone:
            os.environ.pop(k, None)
        self.tmux = Tmux("manager-gem-test")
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
        path = gemini.session_home(self.s.home, sid) + "/seen.json"
        end = time.monotonic() + 30
        while not os.path.exists(path):
            self.assertLess(time.monotonic(), end, self.tmux.capture(self.s.tmux_name(sid)))
            time.sleep(0.05)
        with open(path) as f:
            out = json.load(f)
        os.unlink(path)
        return out

    def test_a_session_from_its_first_message_to_its_resume(self):
        d = self.s.create("Gem", "gemini", self.tmp + "/work", first="-look at /this", level="edits")
        sid, home = d["id"], gemini.session_home(self.s.home, d["id"])
        seen = self.seen(sid)
        args = seen["args"]
        self.assertEqual(args[:2], ["--approval-mode", "auto_edit"])
        self.assertEqual(args[-1], "--prompt-interactive=-look at /this")
        self.assertNotIn("--skip-trust", args)  # the engine did not make this folder
        answers = seen["answers"]["manager"]
        self.assertIn("Gem", json.dumps(answers[-1]), "the engine's server did not answer")
        self.assertNotIn("error", answers[-1])
        rec = self.s.describe(self.s.store.get(sid))
        self.assertEqual((rec["activity"], rec["message"]), ("approval", "Tool Shell requires execution"))
        conversation = args[args.index("--session-id") + 1]
        self.assertEqual(self.s.hook_state(sid)["conversation"], conversation)
        # its files: private, names only
        token = self.s.session_env(sid)["MANAGER_SESSION_TOKEN"]
        for name in (".gemini/settings.json", "policy.toml", "ignore"):
            with open(f"{home}/{name}") as f:
                self.assertNotIn(token, f.read())
            self.assertEqual(stat.S_IMODE(os.stat(f"{home}/{name}").st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(home).st_mode), 0o700)
        with open(home + "/.gemini/GEMINI.md") as f:
            self.assertEqual(f.read(), "a note of the person's")
        with open(home + "/.gemini/settings.json") as f:
            ignore = json.load(f)["context"]["fileFiltering"]["customIgnoreFilePaths"][0]
        self.assertTrue(os.path.samefile(os.path.normpath(os.path.realpath(self.tmp + "/work") + "/" + ignore), home + "/ignore"))
        self.assertEqual(seen["trust"], gemini.trust_file(self.s.home))
        self.assertIn("no sandbox", " ".join(rec["not_applied"]))
        # again, on the same conversation, without the first message
        self.s.resume(sid)
        args = self.seen(sid)["args"]
        self.assertEqual(args[args.index("--resume") + 1], conversation)
        self.assertNotIn("--session-id", args)
        self.assertFalse([a for a in args if a.startswith("--prompt")])

    def test_a_folder_the_engine_made_is_trusted_and_the_record_says_what_that_opens(self):
        self.s.trust_file, self.s.engine_made = self.tmp + "/none.json", lambda *a: True
        d = self.s.create("Gem", "gemini", self.tmp + "/work")
        self.assertIn("--skip-trust", self.seen(d["id"])["args"])
        said = self.s.describe(self.s.store.get(d["id"]))["not_applied"]
        self.assertIn("a shell command can read and write", said[0])
        self.assertTrue([x for x in said if "its hooks apply" in x])
        self.s.trust_file = ""
        self.assertFalse([x for x in self.s.describe(self.s.store.get(d["id"]))["not_applied"] if "its hooks apply" in x])

    def test_a_copy_of_a_conversation_is_refused_and_leaves_nothing(self):
        d = self.s.create("Gem", "gemini", self.tmp + "/work")
        self.seen(d["id"])
        with self.assertRaisesRegex(ValueError, "Gemini CLI cannot continue a copy"):
            self.s.fork(d["id"])
        self.assertEqual(len(self.s.store.all()), 1)

    def test_enter_comes_after_the_text(self):
        d = self.s.create("Gem", "gemini", self.tmp + "/work")
        self.seen(d["id"])
        sent, real = [], self.tmux.run
        self.tmux.run = lambda *a, **k: (sent.append((time.monotonic(), a)), real(*a, **k))[1]
        self.s.send(d["id"], "hello")
        keys = [(at, a) for at, a in sent if a[0] == "send-keys"]
        self.assertEqual([a[-1] for _, a in keys], ["hello", "Enter"])
        self.assertGreater(keys[1][0] - keys[0][0], 0.1)

    def test_the_level_that_never_asks(self):
        d = self.s.create("Gem", "gemini", self.tmp + "/work", level="full")
        args = " ".join(self.seen(d["id"])["args"])
        self.assertIn("--approval-mode yolo", args)
        self.assertNotIn("acp", args)
