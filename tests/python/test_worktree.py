"""Loop 014: a session's branch is one the engine made, whatever the tool. Stand-ins only, in a real git repository and a real
tmux: they write what they were started with, and make one commit."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

from manager import tools
from manager.sessions import Sessions
from manager.store import Store
from manager.tmux import Tmux

STAND_IN = f"""#!{sys.executable}
import json, os, subprocess, sys, time
def git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True).stdout.strip()
seen = {{"args": sys.argv[1:], "top": git("rev-parse", "--show-toplevel"), "branch": git("branch", "--show-current"),
        "status": git("status", "--porcelain", "--ignored")}}
open("work.md", "w").write("done")
git("add", "work.md")
git("-c", "user.name=t", "-c", "user.email=t@t.example", "commit", "-qm", "work")
path = os.path.join(os.environ["OUT"], os.path.basename(sys.argv[0]))
with open(path + ".tmp", "w") as f:
    json.dump(seen, f)
os.replace(path + ".tmp", path)
time.sleep(60)
"""

# each tool's own way to make a branch, or to go around what a level says
NEVER = ("--worktree", "-w", "--approve-for-me", "--dangerously-bypass-hook-trust")


@unittest.skipUnless(shutil.which("tmux") and shutil.which("git"), "tmux and git are needed")
class WorktreeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="mgr-wt-", dir="/tmp"))
        self.repo, self.out = self.tmp + "/repo", self.tmp + "/out"
        for d in (self.tmp + "/bin", self.tmp + "/home", self.tmp + "/data", self.repo, self.out):
            os.makedirs(d)
        self.agents = [k for k in tools.REGISTRY if tools.is_agent(k)]
        for name in self.agents:
            with open(f"{self.tmp}/bin/{name}", "w") as f:
                f.write(STAND_IN)
            os.chmod(f"{self.tmp}/bin/{name}", 0o755)
        given = {
            "PATH": f"{self.tmp}/bin:{os.environ['PATH']}",
            "HOME": self.tmp + "/home",
            "TMUX_TMPDIR": self.tmp,
            "OUT": self.out,
        }
        self.saved = {k: os.environ.get(k) for k in (*given, "TMUX")}
        os.environ.update(given)
        os.environ.pop("TMUX", None)
        self.git("init", "-q", "-b", "main")
        self.git("-c", "user.name=t", "-c", "user.email=t@t.example", "commit", "-q", "--allow-empty", "-m", "first")
        self.tmux = Tmux("manager-wt-test")
        self.s = Sessions(Store(self.tmp + "/data/t.sqlite"), self.tmux, self.tmp + "/data")

    def tearDown(self):
        self.tmux.kill_server()  # this test's own socket
        for k, v in self.saved.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v
        shutil.rmtree(self.tmp, ignore_errors=True)

    def git(self, *args: str) -> str:
        return subprocess.run(["git", "-C", self.repo, *args], capture_output=True, text=True, check=True).stdout.strip()

    def test_every_tool_works_on_the_branch_the_engine_made_and_the_engine_cleans_it(self):
        self.assertEqual(self.agents, ["claude", "codex", "gemini", "opencode"])
        made = {t: self.s.create("On " + t, t, self.repo, worktree=True, first="hello") for t in self.agents}
        for tool, d in made.items():
            with self.subTest(tool):
                path, end = f"{self.out}/{tool}", time.monotonic() + 30
                while not os.path.exists(path):
                    self.assertLess(time.monotonic(), end, self.tmux.capture(self.s.tmux_name(d["id"])))
                    time.sleep(0.05)
                with open(path) as f:
                    seen = json.load(f)
                self.assertEqual((seen["top"], seen["branch"]), (f"{self.repo}-worktrees/on-{tool}", f"am/on-{tool}"))
                self.assertEqual(seen["status"], "", "the engine left a file in the session's branch")
                st = self.s.worktree_status(d["id"])
                self.assertEqual((st["uncommitted"], st["commits_ahead"]), (0, 1))
                done = self.s.finish(d["id"], merge=False, delete_branch=True)
                self.assertFalse(done["branch_deleted"])  # its commit is not merged: the branch stays
                self.assertFalse(os.path.exists(d["worktree"]))
                self.assertEqual(self.git("rev-list", "--count", f"main..am/on-{tool}"), "1")

    def test_no_launch_line_uses_a_tools_own_way(self):
        for tool in self.agents:
            for level in tools.REGISTRY[tool].flags:
                d = self.s.store.add("x", tool, self.repo, "")
                self.s.store.update(d["id"], level=level, model="a/b-1:free")
                for mode in ("new", "resume"):
                    line = self.s.command_for(self.s.store.get(d["id"]), mode, self.s.last_conversation(d["id"]))
                    found = [a for a in line if a.split("=")[0] in NEVER]
                    self.assertEqual(found, [], f"{tool} {level} {mode}")

    def test_a_model_is_never_an_option_and_a_refusal_leaves_no_branch(self):
        for bad in ("--yolo", "--worktree", "-w", "a b", "a\n", "$(id)", "x" * 101):
            with self.assertRaisesRegex(ValueError, "a model name"):
                self.s.create("Bad", "gemini", self.repo, worktree=True, model=bad)
        self.assertEqual(self.s.store.all(), [])
        self.assertEqual(self.git("branch", "--list", "am/*"), "")
        for good in ("opus", "claude-opus-5-6[1m]", "anthropic/claude-opus-5-6", "a/b:free"):
            self.assertTrue(tools.MODEL_OK.fullmatch(good), good)
