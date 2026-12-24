"""Loop 006: repositories and GitHub. A repository connected with a key of its own, checked, cloned, its branches; a
session in its folder uses that key and no other; a client creates a repository in recorded steps that are taken up
again, under the owner's policy; a revoked client is removed (M12).

Never a real key, never the real GitHub tool: stand-ins (tests/python/standins) for ssh-keygen, gh and ssh (the host,
serving local bare repositories to deploy keys only). The test's own tmux socket, port and data folder."""

import json
import os
import shlex
import shutil
import sqlite3
import stat
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.request
from urllib.error import HTTPError

from manager import config
from manager.api import load_token, serve
from manager.gh import GitHub, parse_status
from manager.sessions import Sessions
from manager.store import Store
from manager.tmux import Tmux

STANDINS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "standins")
STAND_IN_AGENT = '#!/bin/sh\necho "stand-in $(basename $0)"\nexec sleep 600\n'
GH_TOKEN_SHOWN = "gho" + "_StandInTokenNeverKept0123456789abcdef"[:37]  # what the stand-in gh prints


def wait_until(pred, timeout=10.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.1)
    return pred()


@unittest.skipUnless(shutil.which("tmux") and shutil.which("git"), "tmux and git are needed")
class ReposTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="mgr-rep-", dir="/tmp")  # short: tmux's socket path has a limit
        self.bin = os.path.join(self.tmp, "bin")
        self.git_root = os.path.join(self.tmp, "github")
        self.root = os.path.join(self.tmp, "projects")
        self.elsewhere = os.path.join(self.tmp, "elsewhere")
        for d in (self.bin, self.git_root, self.root, self.elsewhere):
            os.makedirs(d)
        for tool in ("claude", "codex"):
            with open(os.path.join(self.bin, tool), "w") as f:
                f.write(STAND_IN_AGENT)
            os.chmod(os.path.join(self.bin, tool), 0o755)
        self.state = os.path.join(self.tmp, "gh-state.json")
        self.ssh_log = os.path.join(self.tmp, "ssh.log")
        self.write_state({"account": "owner1", "logged_in": True, "storage": "file", "repos": {}, "fail": {}})
        self.old_env = {
            k: os.environ.get(k)
            for k in (
                "PATH",
                "STANDIN_GH_STATE",
                "STANDIN_GIT_ROOT",
                "STANDIN_SSH_LOG",
                "GIT_CONFIG_GLOBAL",
                "GIT_CONFIG_NOSYSTEM",
            )
        }
        gitconfig = os.path.join(self.tmp, "gitconfig")
        with open(gitconfig, "w") as f:
            f.write("[user]\n\tname = Test\n\temail = test@example.invalid\n[init]\n\tdefaultBranch = main\n")
        os.environ.update(
            PATH=STANDINS + os.pathsep + self.bin + os.pathsep + os.environ["PATH"],
            STANDIN_GH_STATE=self.state,
            STANDIN_GIT_ROOT=self.git_root,
            STANDIN_SSH_LOG=self.ssh_log,
            GIT_CONFIG_GLOBAL=gitconfig,
            GIT_CONFIG_NOSYSTEM="1",
        )
        self.home = os.path.join(self.tmp, "home")
        self.tmux = Tmux("manager-rep-test", tmpdir=self.tmp)
        self.s = Sessions(Store(os.path.join(self.home, "data", "sessions.sqlite3")), self.tmux, self.home)
        self.s.github = GitHub(os.path.join(STANDINS, "gh"), home=self.home)
        self.full = load_token(self.home)
        self.srv = serve(self.s, self.full, 0)
        self.s.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.answers = []

    def tearDown(self):
        for k, v in self.old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self.srv.shutdown()
        self.srv.server_close()
        self.tmux.kill_server()  # this test's own socket
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ------------------------------------------------------------------ helpers
    def write_state(self, s):
        with open(self.state, "w") as f:
            json.dump(s, f)

    def read_state(self):
        with open(self.state) as f:
            return json.load(f)

    def call(self, method, path, body=None, token=None):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.s.port}{path}", method=method, data=json.dumps(body).encode() if body is not None else None
        )
        req.add_header("Authorization", "Bearer " + (self.full if token is None else token))
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                code, out = r.status, json.loads(r.read())
        except HTTPError as e:
            code, out = e.code, json.loads(e.read() or b"{}")
        self.answers.append(json.dumps(out))
        return code, out

    def github_repo(self, full, visibility="private", commits=True, branch=None):
        """A repository « on GitHub »: a bare one, with a commit on main (and a branch) when asked."""
        bare = os.path.join(self.git_root, full + ".git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", bare], check=True)
        st = self.read_state()
        st["repos"][full] = {"visibility": visibility, "keys": []}
        self.write_state(st)
        if commits:
            work = os.path.join(self.tmp, "seed-" + full.replace("/", "-"))
            subprocess.run(["git", "init", "-q", "-b", "main", work], check=True)
            with open(os.path.join(work, "README.md"), "w") as f:
                f.write("seed\n")
            subprocess.run(["git", "-C", work, "add", "."], check=True)
            subprocess.run(["git", "-C", work, "commit", "-q", "-m", "first"], check=True)
            if branch:
                subprocess.run(["git", "-C", work, "branch", branch], check=True)
            subprocess.run(["git", "-C", work, "push", "-q", bare, "--all"], check=True)
        return bare

    def connect(self, full="owner1/shop"):
        code, r = self.call("POST", "/repos", {"url": f"git@github.com:{full}.git"})
        self.assertEqual(code, 201, r)
        return r

    def client(self, name="ChatGPT", provision=False, repos=None, places=None):
        code, c = self.call(
            "POST",
            "/mcp-clients",
            {
                "name": name,
                "level": "drive",
                "cap": "edits",
                "places": places or [],
                "profile": {"provision": provision},
                "repos": repos or [],
            },
        )
        self.assertEqual(code, 201, c)
        with open(os.path.join(self.home, "mcp-clients", c["id"] + ".token")) as f:
            c["token"] = f.read().strip()
        return c

    def private_keys(self):
        out = []
        for d, _, files in os.walk(os.path.join(self.home, "keys")):
            for f in files:
                if f.startswith("id_") and not f.endswith(".pub"):
                    with open(os.path.join(d, f)) as fh:
                        out.append(fh.read().splitlines()[1])  # the secret line between the markers
        return out

    def screen_has(self, sid, text, timeout=20):
        return wait_until(lambda: text in self.s.preview(sid, 40), timeout)

    def assert_no_secret_anywhere(self):
        secrets_ = self.private_keys() + [GH_TOKEN_SHOWN]
        with sqlite3.connect(self.s.store.path) as db:
            dump = "\n".join(db.iterdump())
        blob = "\n".join(self.answers) + dump
        for x in secrets_:
            self.assertNotIn(x, blob)
        self.assertNotIn("PRIVATE KEY", blob)

    # ------------------------------------------------------------------ connect, check, clone, branches
    def test_a_connected_repository_has_its_own_key_and_is_checked_with_it_only(self):
        self.github_repo("owner1/shop")
        r = self.connect()
        folder = os.path.join(self.home, "keys", r["id"])
        self.assertEqual(stat.S_IMODE(os.stat(folder).st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(folder, "id_ed25519")).st_mode), 0o600)
        self.assertTrue(r["public_key"].startswith("ssh-ed25519 STANDINPUB"))
        self.assertEqual((r["status"], r["key_scope"], r["owner_repo"]), ("waiting", "repository", "owner1/shop"))
        # not a deploy key yet: the check says what to do
        code, r2 = self.call("POST", f"/repos/{r['id']}/check")
        self.assertEqual((code, r2["status"]), (200, "failed"))
        self.assertIn("add it as a deploy key", r2["message"])
        # the owner's gh adds it (read only), GitHub lists it, the check passes with that key only
        code, got = self.call("POST", f"/repos/{r['id']}/deploy-key", {"write": False})
        self.assertEqual((code, got["found"], got["write"]), (200, True, False), got)
        code, r3 = self.call("POST", f"/repos/{r['id']}/check")
        self.assertEqual(r3["status"], "connected", r3)
        with open(self.ssh_log) as f:
            used = {json.loads(line)["key"] for line in f}
        self.assertEqual(used, {os.path.join(folder, "id_ed25519")})
        # the same address again is refused; an https address says the SSH one
        self.assertEqual(self.call("POST", "/repos", {"url": "git@github.com:owner1/shop.git"})[0], 400)
        code, e = self.call("POST", "/repos", {"url": "https://github.com/owner1/other"})
        self.assertIn("git@github.com:owner1/other.git", e["error"])
        # another SSH host gets the same kind of key; what it opens is its own business
        code, other = self.call("POST", "/repos", {"url": "git@git.example.org:team/app.git"})
        self.assertEqual((code, other["key_type"], other["key_scope"]), (201, "ed25519", "unknown"))
        self.assert_no_secret_anywhere()

    def test_clone_and_branches_and_disconnect(self):
        self.github_repo("owner1/shop", branch="feature-x")
        r = self.connect()
        self.call("POST", f"/repos/{r['id']}/deploy-key", {})
        code, c = self.call("POST", f"/repos/{r['id']}/clone", {"path": os.path.join(self.root, "shop")})
        self.assertEqual(code, 200, c)
        self.assertTrue(c["cloned"])
        self.assertEqual((c["folder"]["branch"], c["folder"]["origin_state"]), ("main", "same"))
        subprocess.run(
            ["git", "-C", os.path.join(self.root, "shop"), "branch", "feature-x", "origin/feature-x"],
            check=True,
            capture_output=True,
        )
        code, br = self.call("GET", f"/repos/{r['id']}/branches")
        self.assertEqual(br["base"]["name"], "main")
        self.assertEqual([b["name"] for b in br["branches"]], ["feature-x"])
        # a folder that is not empty is never written over
        busy = os.path.join(self.root, "busy")
        os.makedirs(busy)
        open(os.path.join(busy, "x"), "w").close()
        code, r2 = self.call("POST", "/repos", {"url": "git@github.com:owner1/other.git"})
        self.assertEqual(self.call("POST", f"/repos/{r2['id']}/clone", {"path": busy})[0], 400)
        # disconnecting removes the key, keeps the folder, and reminds the owner of the deploy key
        code, d = self.call("DELETE", f"/repos/{r['id']}")
        self.assertIn("delete the key", d["reminder"])
        self.assertFalse(os.path.exists(os.path.join(self.home, "keys", r["id"])))
        self.assertTrue(os.path.isdir(os.path.join(self.root, "shop", ".git")))

    # ------------------------------------------------------------------ a session in a repository
    def test_a_session_in_the_clone_uses_that_key_and_no_other(self):
        self.github_repo("owner1/shop")
        r = self.connect()
        self.call("POST", f"/repos/{r['id']}/deploy-key", {})
        self.call("POST", f"/repos/{r['id']}/clone", {"path": os.path.join(self.root, "shop")})
        code, inside = self.call("POST", "/sessions", {"name": "in shop", "tool": "shell", "repo": r["id"]})
        self.assertEqual(code, 201, inside)
        self.assertEqual(inside["cwd"], os.path.join(self.root, "shop"))
        self.assertEqual(inside["repo"]["name"], "shop")
        env = self.s.session_env(inside["id"])
        self.assertIn(shlex.quote(os.path.join(self.home, "keys", r["id"], "id_ed25519")), env["GIT_SSH_COMMAND"])
        self.assertIn("IdentitiesOnly=yes", env["GIT_SSH_COMMAND"])
        # git in that session reaches the repository through the host with that key
        self.s.send(inside["id"], "git fetch origin && echo FETCH-$((40+2))")
        self.assertTrue(self.screen_has(inside["id"], "FETCH-42"), self.s.preview(inside["id"], 30))
        # a worktree of the clone gets the same key; a folder elsewhere gets none
        code, wt = self.call("POST", "/sessions", {"name": "wt", "tool": "shell", "repo": r["id"], "worktree": True})
        self.assertEqual(code, 201, wt)
        self.assertEqual(wt["repo"]["id"], r["id"])
        code, out = self.call("POST", "/sessions", {"name": "out", "tool": "shell", "cwd": self.elsewhere})
        self.assertIsNone(out["repo"])
        self.assertNotIn("GIT_SSH_COMMAND", self.s.session_env(out["id"]))
        # a folder that is not the repository's, with the repository named, is refused
        self.assertEqual(
            self.call("POST", "/sessions", {"name": "x", "tool": "shell", "repo": r["id"], "cwd": self.elsewhere})[0], 400
        )
        self.assert_no_secret_anywhere()

    def test_a_clients_session_gets_only_a_key_ticked_for_it(self):
        self.github_repo("owner1/shop")
        self.github_repo("owner1/secret")
        shop, secret = self.connect("owner1/shop"), self.connect("owner1/secret")
        for r, name in ((shop, "shop"), (secret, "secret")):
            self.call("POST", f"/repos/{r['id']}/deploy-key", {})
            self.call("POST", f"/repos/{r['id']}/clone", {"path": os.path.join(self.root, name)})
        c = self.client(repos=[shop["id"]], places=[os.path.join(self.root, "secret")])
        code, s1 = self.call("POST", "/client/sessions", {"name": "work", "repo": "shop"}, token=c["token"])
        self.assertEqual(code, 201, s1)
        self.assertEqual(s1["repo"]["name"], "shop")
        self.assertIn("GIT_SSH_COMMAND", self.s.session_env(s1["id"]))
        # a repository not ticked for it is refused by name
        self.assertEqual(self.call("POST", "/client/sessions", {"name": "w2", "repo": "secret"}, token=c["token"])[0], 403)
        # a place that happens to be another repository's clone: the session starts, without that key
        code, s2 = self.call("POST", "/client/sessions", {"name": "w3", "place": "secret"}, token=c["token"])
        self.assertEqual(code, 201, s2)
        self.assertNotIn("GIT_SSH_COMMAND", self.s.session_env(s2["id"]))
        # its list: no path, no key
        code, lst = self.call("GET", "/client/repos", token=c["token"])
        self.assertEqual([x["name"] for x in lst["repos"]], ["shop"])
        self.assertNotIn(self.root, json.dumps(lst))
        self.assertNotIn("public_key", json.dumps(lst))

    # ------------------------------------------------------------------ a client creates a repository
    def test_provisioning_is_off_until_the_owner_allows_it(self):
        c = self.client(provision=False)
        code, pl = self.call("POST", "/client/repos/plan", {"name": "newapp"}, token=c["token"])
        failed = {x["check"]: x for x in pl["checks"] if not x["ok"]}
        self.assertFalse(pl["ready"])
        self.assertIn("provision: true", failed["permission"]["action"])
        self.assertIn("root", failed)
        code, out = self.call("POST", "/client/repos", {"name": "newapp"}, token=c["token"])
        self.assertEqual(code, 409, out)
        self.assertEqual(self.read_state()["repos"], {})
        # a read client may not plan at all
        code, rc = self.call("POST", "/mcp-clients", {"name": "Reader", "level": "read"})
        with open(os.path.join(self.home, "mcp-clients", rc["id"] + ".token")) as f:
            self.assertEqual(self.call("POST", "/client/repos/plan", {"name": "x"}, token=f.read().strip())[0], 403)

    def test_a_client_creates_a_repository_in_recorded_steps(self):
        code, pol = self.call("POST", "/provision/policy", {"roots": [self.root]})
        self.assertEqual((pol["public"], pol["write"]), (False, False))
        c = self.client(provision=True)
        code, pl = self.call("POST", "/client/repos/plan", {"name": "newapp"}, token=c["token"])
        self.assertTrue(pl["ready"], pl)
        self.assertEqual(self.read_state()["repos"], {})  # the plan made nothing
        code, out = self.call("POST", "/client/repos", {"name": "newapp", "description": "a test"}, token=c["token"])
        self.assertEqual((code, out["state"]), (201, "done"), out)
        self.assertEqual(
            [k for k, v in out["steps"].items() if v["state"] == "done"],
            ["create", "folder", "connect", "host_key", "deploy_key", "clone", "check", "give"],
        )
        self.assertIn("empty", out["steps"]["clone"]["detail"])
        st = self.read_state()
        self.assertEqual(st["repos"]["owner1/newapp"]["visibility"], "private")
        self.assertEqual([k["read_only"] for k in st["repos"]["owner1/newapp"]["keys"]], [True])
        self.assertTrue(os.path.isdir(os.path.join(self.root, "newapp", ".git")))
        with open(os.path.join(self.home, "keys", "known_hosts")) as f:
            self.assertIn("github.com ssh-ed25519 STANDINHOSTKEY0001", f.read())
        self.assertEqual(out["folder"], "projects/newapp")
        self.assertNotIn(self.tmp, json.dumps(out))
        # it is ticked for the client, which may start a session there
        code, lst = self.call("GET", "/client/repos", token=c["token"])
        self.assertEqual([x["name"] for x in lst["repos"]], ["newapp"])
        code, sess = self.call("POST", "/client/sessions", {"name": "build it", "repo": "newapp"}, token=c["token"])
        self.assertEqual(code, 201, sess)
        code, status = self.call("GET", "/client/repos/newapp", token=c["token"])
        self.assertEqual(status["provision"]["state"], "done")
        # the same call again makes nothing more: every step is done
        code, again = self.call("POST", "/client/repos", {"name": "newapp"}, token=c["token"])
        self.assertEqual(again["state"], "done", again)
        self.assertEqual(len([x for x in self.read_state()["calls"] if x == ["repo", "create"]]), 1)
        self.assert_no_secret_anywhere()

    def test_a_provisioning_stopped_at_a_step_is_taken_up_again(self):
        self.call("POST", "/provision/policy", {"roots": [self.root]})
        c = self.client(provision=True)
        st = self.read_state()
        st["fail"] = {"deploy_key": 1}
        self.write_state(st)
        code, out = self.call("POST", "/client/repos", {"name": "resumed"}, token=c["token"])
        self.assertEqual((code, out["state"]), (200, "partial"), out)
        self.assertEqual(out["steps"]["deploy_key"]["state"], "failed")
        self.assertIn("call create_repo again", out["steps"]["deploy_key"]["action"])
        self.assertEqual(out["steps"]["clone"]["state"], "to do")
        code, status = self.call("GET", "/client/repos/resumed", token=c["token"])
        self.assertEqual(status["provision"]["state"], "partial")
        code, out2 = self.call("POST", "/client/repos", {"name": "resumed"}, token=c["token"])
        self.assertEqual((code, out2["state"]), (201, "done"), out2)
        creates = [x for x in self.read_state()["calls"] if x == ["repo", "create"]]
        self.assertEqual(len(creates), 1)  # the repository was made once
        self.assertEqual(len(self.read_state()["repos"]["owner1/resumed"]["keys"]), 1)

    # ------------------------------------------------------------------ Loop 009: an existing repository (M23)
    def test_connecting_an_existing_repository_is_off_until_the_policy_says_so(self):
        self.github_repo("owner1/shop")
        self.call("POST", "/provision/policy", {"roots": [self.root]})
        c = self.client(provision=True)
        code, lst = self.call("GET", "/client/repos", token=c["token"])
        self.assertEqual(lst["provision"]["connect"], "off")
        code, pl = self.call("POST", "/client/repos/connect/plan", {"repo": "owner1/shop"}, token=c["token"])
        failed = {x["check"]: x for x in pl["checks"] if not x["ok"]}
        self.assertEqual((pl["ready"], list(failed)), (False, ["connect"]), pl)
        self.assertIn("connect: off", failed["connect"]["detail"])
        self.assertIn("listed or any", failed["connect"]["action"])
        code, out = self.call("POST", "/client/repos/connect", {"repo": "owner1/shop"}, token=c["token"])
        self.assertEqual((code, out["state"]), (409, "refused"), out)
        self.assertIn("connect: off", out["error"])
        self.assertEqual((self.s.repos.all(), self.s.provisioner.all()), ([], []))
        self.assertEqual(self.read_state()["repos"]["owner1/shop"]["keys"], [])
        self.assertNotIn("github", {x["check"] for x in out["checks"]})   # GitHub was not asked
        self.assertFalse(os.path.exists(os.path.join(self.root, "shop")))
        # the policy line is checked: three modes, owner/name in its list
        self.assertEqual(self.call("POST", "/provision/policy", {"connect": "all"})[0], 400)
        self.assertEqual(self.call("POST", "/provision/policy", {"connect_repos": ["not a repo"]})[0], 400)
        code, pol = self.call("POST", "/provision/policy", {"connect": "listed",
                                                           "connect_repos": ["git@github.com:owner1/shop.git"]})
        self.assertEqual((code, pol["connect_repos"]), (200, ["owner1/shop"]))

    def test_a_client_connects_an_existing_repository_in_recorded_steps(self):
        self.github_repo("owner1/shop", branch="feature-x")
        self.call("POST", "/provision/policy", {"roots": [self.root], "connect": "any"})
        c = self.client(provision=True)
        code, pl = self.call("POST", "/client/repos/connect/plan", {"repo": "https://github.com/owner1/shop"},
                             token=c["token"])
        self.assertTrue(pl["ready"], pl)
        self.assertEqual(list(pl["steps"]), ["folder", "connect", "host_key", "deploy_key", "clone", "check", "give"])
        self.assertEqual((pl["owner_repo"], pl["folder"], pl["visibility"]), ("owner1/shop", "projects/shop", "private"))
        self.assertEqual(self.s.repos.all(), [])   # the plan made nothing
        code, out = self.call("POST", "/client/repos/connect", {"repo": "owner1/shop"}, token=c["token"])
        self.assertEqual((code, out["state"], out["kind"]), (201, "done", "connect"), out)
        self.assertEqual(out["steps"]["clone"]["branch"], "main")
        st = self.read_state()
        self.assertEqual([k["read_only"] for k in st["repos"]["owner1/shop"]["keys"]], [True])
        self.assertNotIn(["repo", "create"], st["calls"])   # nothing made on GitHub but the key
        self.assertTrue(os.path.isfile(os.path.join(self.root, "shop", "README.md")))
        code, lst = self.call("GET", "/client/repos", token=c["token"])
        self.assertEqual([x["name"] for x in lst["repos"]], ["shop"])
        code, status = self.call("GET", "/client/repos/owner1%2Fshop", token=c["token"])
        self.assertEqual(status["provision"]["kind"], "connect")
        code, sess = self.call("POST", "/client/sessions", {"name": "work on it", "repo": "shop"}, token=c["token"])
        self.assertEqual(code, 201, sess)
        self.assertNotIn(self.tmp, json.dumps(out) + json.dumps(pl) + json.dumps(lst))
        self.assert_no_secret_anywhere()
        # the owner sees who brought it in, when and how
        code, provs = self.call("GET", "/provisions")
        self.assertEqual([(p["owner_repo"], p["kind"], p["client"]) for p in provs["provisions"]],
                         [("owner1/shop", "connect", c["id"])])

    def test_a_connection_stopped_at_a_step_is_taken_up_again(self):
        self.github_repo("owner1/shop")
        self.call("POST", "/provision/policy", {"roots": [self.root], "connect": "listed", "connect_repos": ["owner1/shop"]})
        c = self.client(provision=True)
        st = self.read_state()
        st["fail"] = {"deploy_key": 1}
        self.write_state(st)
        code, out = self.call("POST", "/client/repos/connect", {"repo": "owner1/shop", "name": "shop-here"},
                              token=c["token"])
        self.assertEqual((code, out["state"]), (200, "partial"), out)
        self.assertEqual(out["steps"]["deploy_key"]["state"], "failed")
        self.assertIn("call connect_repo again", out["steps"]["deploy_key"]["action"])
        code, out2 = self.call("POST", "/client/repos/connect", {"repo": "owner1/shop"}, token=c["token"])
        self.assertEqual((code, out2["state"], out2["folder"]), (201, "done", "projects/shop-here"), out2)
        self.assertEqual(len(self.read_state()["repos"]["owner1/shop"]["keys"]), 1)

    def test_what_a_connection_may_not_do_is_refused_before_anything_is_made(self):
        self.github_repo("owner1/shop")
        self.github_repo("owner1/other")
        self.github_repo("owner1/theirs")
        st = self.read_state()
        st["repos"]["owner1/theirs"]["permission"] = "WRITE"
        self.write_state(st)
        self.github_repo("owner1/mine")
        self.connect("owner1/mine")   # the owner connected it himself
        os.makedirs(os.path.join(self.root, "busy"))
        open(os.path.join(self.root, "busy", "notes.txt"), "w").close()
        self.call("POST", "/provision/policy", {"roots": [self.root], "connect": "listed",
                                                "connect_repos": ["owner1/shop", "owner1/ghost", "owner1/theirs",
                                                                  "owner1/mine"]})
        c = self.client(provision=True)
        cases = [
            ({"repo": "owner1/ghost"}, "github", "does not exist"),
            ({"repo": "owner1/theirs"}, "github", "not an admin"),
            ({"repo": "owner1/mine"}, "connection", "connected in the engine already"),
            ({"repo": "owner1/shop", "name": "busy"}, "folder", "not empty"),
            ({"repo": "owner1/shop", "write": True}, "write", "may push"),
            ({"repo": "../x"}, "repo", "owner/name"),
        ]
        # the lab's M26: a name off the list is refused the same way whether it exists or not, GitHub not asked
        answers = []
        for name in ("owner1/other", "owner1/nowhere"):
            calls = len(self.read_state().get("calls", []))
            code, out = self.call("POST", "/client/repos/connect/plan", {"repo": name}, token=c["token"])
            failed = [(x["check"], x["detail"].replace(name, "<repo>")) for x in out["checks"] if not x["ok"]]
            self.assertEqual([f[0] for f in failed], ["connect"], out)
            self.assertIn("connect_repos", failed[0][1])
            self.assertEqual(self.read_state().get("calls", [])[calls:], [], "GitHub was asked")
            answers.append((failed, out["folder"], out["visibility"]))
        self.assertEqual(answers[0], answers[1])
        for body, check, words in cases:
            code, out = self.call("POST", "/client/repos/connect", body, token=c["token"])
            self.assertEqual(code, 409, (body, out))
            failed = {x["check"]: x for x in out["checks"] if not x["ok"]}
            self.assertIn(check, failed, (body, out))
            self.assertIn(words, failed[check]["detail"], (body, failed[check]))
            self.assertTrue(failed[check].get("action"), (body, failed[check]))
        self.assertEqual([r["name"] for r in self.s.repos.all()], ["mine"])
        self.assertEqual(self.s.provisioner.all(), [])
        self.assertEqual(self.read_state()["repos"]["owner1/shop"]["keys"], [])
        # a client without the right, or at level read, is refused too
        c2 = self.client(name="Other", provision=False)
        code, pl = self.call("POST", "/client/repos/connect/plan", {"repo": "owner1/shop"}, token=c2["token"])
        self.assertIn("permission", {x["check"] for x in pl["checks"] if not x["ok"]})
        code, rc = self.call("POST", "/mcp-clients", {"name": "Reader", "level": "read"})
        with open(os.path.join(self.home, "mcp-clients", rc["id"] + ".token")) as f:
            self.assertEqual(self.call("POST", "/client/repos/connect", {"repo": "owner1/shop"},
                                       token=f.read().strip())[0], 403)

    def test_a_store_made_before_loop_009_gains_the_kind_of_each_record(self):
        db = os.path.join(self.tmp, "old.sqlite3")
        with sqlite3.connect(db) as c:
            c.execute("CREATE TABLE provisions (id TEXT PRIMARY KEY, client_id TEXT NOT NULL, owner_repo TEXT NOT NULL "
                      "UNIQUE, name TEXT NOT NULL, visibility TEXT NOT NULL, write INTEGER NOT NULL, local_path TEXT NOT "
                      "NULL, repo_id TEXT NOT NULL DEFAULT '', steps TEXT NOT NULL DEFAULT '{}', state TEXT NOT NULL "
                      "DEFAULT 'planned', created REAL NOT NULL, updated REAL NOT NULL)")
            c.execute("INSERT INTO provisions VALUES ('p1','c1','owner1/old','old','private',0,'/x/old','','{}','done',1,1)")
        old_path = self.s.store.path
        self.s.store.path = db
        try:
            from manager.provision import Provisioner
            pv = Provisioner(self.s)
            self.assertEqual(pv.record("owner1/old")["kind"], "create")
        finally:
            self.s.store.path = old_path

    def test_what_exists_and_what_the_policy_refuses_are_refused_before_anything_is_made(self):
        self.call("POST", "/provision/policy", {"roots": [self.root]})
        c = self.client(provision=True)
        self.github_repo("owner1/taken")
        os.makedirs(os.path.join(self.root, "busy"))
        open(os.path.join(self.root, "busy", "notes.txt"), "w").close()
        cases = {
            "taken": ("github", {}),
            "busy": ("folder", {}),
            "open": ("visibility", {"visibility": "public"}),
            "pushy": ("write", {"write": True}),
        }
        for name, (check, extra) in cases.items():
            code, out = self.call("POST", "/client/repos", {"name": name, **extra}, token=c["token"])
            self.assertEqual(code, 409, out)
            self.assertIn(check, {x["check"] for x in out["checks"] if not x["ok"]}, (name, out))
        self.assertEqual(sorted(self.read_state()["repos"]), ["owner1/taken"])
        self.assertEqual(self.s.repos.all(), [])
        self.assertEqual(self.s.provisioner.all(), [])
        # the owner allows public and writing: then they pass the plan
        self.call("POST", "/provision/policy", {"public": True, "write": True})
        code, pl = self.call(
            "POST", "/client/repos/plan", {"name": "open", "visibility": "public", "write": True}, token=c["token"]
        )
        self.assertTrue(pl["ready"], pl)
        # a root that is the engine's own folder, or a link, is refused
        self.assertEqual(self.call("POST", "/provision/policy", {"roots": [self.home]})[0], 400)
        os.symlink(self.root, os.path.join(self.tmp, "link"))
        self.assertEqual(self.call("POST", "/provision/policy", {"roots": [os.path.join(self.tmp, "link")]})[0], 400)

    # ------------------------------------------------------------------ gh, never its token
    def test_gh_state_says_where_the_token_is_and_never_keeps_it(self):
        code, st = self.call("GET", "/github?fresh=1")
        self.assertEqual((st["logged_in"], st["account"], st["storage"]), (True, "owner1", "file"))
        self.assertIn("plain file", st["note"])
        self.assertTrue(st["login"].endswith("auth login --hostname github.com --web --git-protocol ssh"))
        self.assertNotIn(GH_TOKEN_SHOWN, json.dumps(st))
        parsed = parse_status("✓ Logged in to github.com account a (keyring)\n  - Token: gho_x\n")
        self.assertEqual(parsed["storage"], "keyring")
        self.assertNotIn("gho_x", json.dumps(parsed))
        # signed out: the plan says the owner signs in, in a terminal he sees
        self.write_state({**self.read_state(), "logged_in": False})
        self.s.github.forget()
        self.call("POST", "/provision/policy", {"roots": [self.root]})
        c = self.client(provision=True)
        code, pl = self.call("POST", "/client/repos/plan", {"name": "x"}, token=c["token"])
        gh = next(x for x in pl["checks"] if x["check"] == "gh")
        self.assertFalse(gh["ok"])
        self.assertIn("terminal he sees", gh["action"])

    def test_a_key_of_the_engines_user_is_named_never_read(self):
        # the hosted lab's finding M22 (2026-12-23): gh made and uploaded a key of the account into the home of the user
        # every session runs as, on the owner's answer. The sign-in line is his and unchanged; the key is named.
        code, st = self.call("GET", "/github?fresh=1")
        self.assertNotIn("--skip-ssh-key", st["login"])
        self.assertEqual((st["account_keys"], st["account_key_note"]), ([], ""))
        ssh = os.path.join(self.home, ".ssh")
        os.makedirs(ssh, exist_ok=True)
        for n, body in (("id_ed25519", "PRIVATE-HALF-NEVER-READ"), ("id_ed25519.pub", "ssh-ed25519 AAAA x"),
                        ("known_hosts", ""), ("config", "")):
            with open(os.path.join(ssh, n), "w") as f:
                f.write(body)
        code, st = self.call("GET", "/github")   # gh's state is kept a minute; the keys are read each time
        self.assertEqual(st["account_keys"], ["~/.ssh/id_ed25519"])
        self.assertIn("every repository of the account", st["account_key_note"])
        self.assertNotIn("PRIVATE-HALF", json.dumps(st))
        self.assertEqual(st["account_key_halves"], [{"name": "~/.ssh/id_ed25519", "private_half": True}])
        # M25: its private half set aside (not this user's to open): the note says sessions cannot use it
        os.chmod(os.path.join(ssh, "id_ed25519"), 0)
        try:
            code, st = self.call("GET", "/github")
        finally:
            os.chmod(os.path.join(ssh, "id_ed25519"), 0o600)
        self.assertEqual(st["account_key_halves"], [{"name": "~/.ssh/id_ed25519", "private_half": False}])
        self.assertNotIn("every repository", st["account_key_note"])
        self.assertIn("cannot open its private half", st["account_key_note"])
        os.remove(os.path.join(ssh, "id_ed25519"))
        code, st = self.call("GET", "/github")
        self.assertEqual(st["account_key_halves"], [{"name": "~/.ssh/id_ed25519", "private_half": None}])

    def test_the_gh_setting(self):
        self.assertEqual(config.load({"HOME": self.tmp}).gh, "gh")
        self.assertEqual(config.load({"HOME": self.tmp, "MANAGER_GH": "/opt/gh/bin/gh"}).gh, "/opt/gh/bin/gh")
        with self.assertRaises(config.ConfigError):
            config.load({"HOME": self.tmp, "MANAGER_GH": "bin/gh"})
        with self.assertRaises(config.ConfigError):
            config.load({"HOME": self.tmp, "MANAGER_GH": "gh; rm"})

    # ------------------------------------------------------------------ M12, and the client's MCP
    def test_a_revoked_client_is_removed_with_its_token_file(self):
        c = self.client()
        path = os.path.join(self.home, "mcp-clients", c["id"] + ".token")
        self.assertEqual(self.call("DELETE", f"/mcp-clients/{c['id']}")[0], 403)
        self.assertTrue(os.path.exists(path))
        self.call("POST", f"/mcp-clients/{c['id']}/revoke", {})
        code, rv = self.call("GET", "/mcp-clients?revoked=1")
        self.assertEqual([x["id"] for x in rv["revoked"]], [c["id"]])
        code, out = self.call("DELETE", f"/mcp-clients/{c['id']}")
        self.assertEqual((code, out["removed"], out["revoked"]), (200, c["id"], []))
        self.assertFalse(os.path.exists(path))
        self.assertEqual(self.call("DELETE", f"/mcp-clients/{c['id']}")[0], 404)

    def test_the_clients_mcp_process_lists_plans_and_creates(self):
        self.call("POST", "/provision/policy", {"roots": [self.root]})
        c = self.client(provision=True)
        code, listed = self.call("GET", "/mcp-clients")
        command = next(x for x in listed["clients"] if x["id"] == c["id"])["command"]
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MANAGER_", "AGMGD_"))}
        calls = [
            ("list_repos", {}),
            ("plan_repo", {"name": "viamcp"}),
            ("create_repo", {"name": "viamcp"}),
            ("repo_status", {"name": "viamcp"}),
            ("start_session", {"name": "go", "repo": "viamcp"}),
        ]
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
            shlex.split(command),
            input="\n".join(json.dumps(m) for m in msgs) + "\n",
            capture_output=True,
            text=True,
            env=env,
            timeout=180,
        )
        replies = {r["id"]: r for r in map(json.loads, out.stdout.splitlines())}
        tools = {t["name"] for t in replies[1]["result"]["tools"]}
        self.assertLessEqual({"list_repos", "repo_status", "plan_repo", "create_repo"}, tools)
        res = [json.loads(replies[i + 2]["result"]["content"][0]["text"]) for i in range(len(calls))]
        self.assertTrue(res[0]["provision"]["allowed"])
        self.assertTrue(res[1]["ready"], res[1])
        self.assertEqual(res[2]["state"], "done", res[2])
        self.assertEqual(res[3]["provision"]["state"], "done")
        self.assertEqual(res[4]["repo"]["name"], "viamcp", res[4])
        self.answers += [json.dumps(x) for x in res]
        self.assert_no_secret_anywhere()

    # ------------------------------------------------------------------ Loop 010: what a session did (M24, reading only)
    def shop_for(self):
        """owner1/shop with a commit, connected and cloned by the owner."""
        self.github_repo("owner1/shop")
        r = self.connect()
        self.call("POST", f"/repos/{r['id']}/deploy-key", {})
        self.call("POST", f"/repos/{r['id']}/clone", {"path": os.path.join(self.root, "shop")})
        return r

    def test_a_caller_reads_what_its_session_did_and_nothing_of_others(self):
        r = self.shop_for()
        c = self.client(repos=[r["id"]])
        other = self.client(name="Other", repos=[r["id"]])
        code, s1 = self.call("POST", "/client/sessions", {"name": "work", "repo": "shop"}, token=c["token"])
        self.assertEqual(code, 201, s1)
        clone = os.path.join(self.root, "shop")
        # what the session does: a commit that holds the caller's own token, and a file not committed
        with open(os.path.join(clone, "app.py"), "w") as f:
            f.write("print('hello')\n" + f"TOKEN = '{c['token']}'\n" + "".join(f"x{i} = {i}\n" for i in range(60)))
        subprocess.run(["git", "-C", clone, "add", "app.py"], check=True)
        subprocess.run(["git", "-C", clone, "commit", "-q", "-m", "the app"], check=True)
        with open(os.path.join(clone, "notes.txt"), "w") as f:
            f.write("not committed\n")
        self.s.store.add_summary(s1["id"], "", clone, os.path.join(self.home, "s.md"), "Made the app. Its token: " + c["token"])
        code, ch = self.call("GET", f"/client/sessions/{s1['id']}/changes", token=c["token"])
        self.assertEqual(code, 200, ch)
        self.assertIn("Made the app", ch["summary"]["text"])
        self.assertEqual([x["subject"] for x in ch["commits"]], ["the app"])
        self.assertEqual({f["path"]: f["status"] for f in ch["files"]}, {"app.py": "added", "notes.txt": "added"})
        self.assertEqual(ch["uncommitted"], 1)
        self.assertEqual(ch["branch"], "main")
        self.assertNotIn(c["token"], json.dumps(ch))
        self.assertNotIn(self.tmp, json.dumps(ch))
        # one file, then all of it cut where the caller asks
        code, d1 = self.call("GET", f"/client/sessions/{s1['id']}/diff?path=app.py", token=c["token"])
        self.assertEqual(code, 200, d1)
        self.assertIn("+print('hello')", d1["text"])
        self.assertIn("TOKEN = '••••'", d1["text"])
        self.assertNotIn(c["token"], d1["text"])
        self.assertFalse(d1["cut"])
        code, d2 = self.call("GET", f"/client/sessions/{s1['id']}/diff?max_lines=20", token=c["token"])
        self.assertTrue(d2["cut"])
        self.assertLessEqual(len(d2["text"].splitlines()), 21)
        self.assertEqual((d2["files"], d2["files_not_shown"]), (["app.py"], ["notes.txt"]))
        self.assertEqual(self.call("GET", f"/client/sessions/{s1['id']}/diff?max_lines=5", token=c["token"])[0], 400)
        self.assertEqual(self.call("GET", f"/client/sessions/{s1['id']}/diff?path=none.py", token=c["token"])[0], 400)
        # another caller's session, and the owner's, are refused; nothing was changed in the folder
        self.assertEqual(self.call("GET", f"/client/sessions/{s1['id']}/changes", token=other["token"])[0], 403)
        self.assertEqual(self.call("GET", f"/client/sessions/{s1['id']}/diff", token=other["token"])[0], 403)
        code, mine = self.call("POST", "/sessions", {"name": "owner's", "tool": "shell", "repo": r["id"]})
        self.assertEqual(self.call("GET", f"/client/sessions/{mine['id']}/changes", token=c["token"])[0], 403)
        self.assertEqual(self.call("GET", "/client/sessions/nosuch/changes", token=c["token"])[0], 404)
        st = subprocess.run(["git", "-C", clone, "status", "--porcelain"], capture_output=True, text=True).stdout
        self.assertEqual(st.strip(), "?? notes.txt")

    def test_a_session_started_in_a_folder_with_no_commit_reads_everything_as_new(self):
        self.call("POST", "/provision/policy", {"roots": [self.root]})
        c = self.client(provision=True)
        self.assertEqual(self.call("POST", "/client/repos", {"name": "fresh"}, token=c["token"])[0], 201)
        code, s1 = self.call("POST", "/client/sessions", {"name": "first", "repo": "fresh"}, token=c["token"])
        self.assertEqual(code, 201, s1)
        clone = os.path.join(self.root, "fresh")
        self.assertEqual(self.s.store.get(s1["id"])["start_commit"], "")   # no commit then: nothing recorded
        code, ch = self.call("GET", f"/client/sessions/{s1['id']}/changes", token=c["token"])
        self.assertEqual((ch["commits"], ch["files"]), ([], []), ch)
        with open(os.path.join(clone, "README.md"), "w") as f:
            f.write("# fresh\n")
        subprocess.run(["git", "-C", clone, "add", "."], check=True)
        subprocess.run(["git", "-C", clone, "commit", "-q", "-m", "first commit"], check=True)
        code, ch = self.call("GET", f"/client/sessions/{s1['id']}/changes", token=c["token"])
        self.assertEqual([x["subject"] for x in ch["commits"]], ["first commit"])
        self.assertEqual([f["path"] for f in ch["files"]], ["README.md"])
        self.assertIn("no commit", ch["since"])

    def test_no_tool_or_route_of_a_caller_publishes_work(self):
        from manager import mcp_agents
        names = [t["name"] for t in mcp_agents.CLIENT_READ + mcp_agents.CLIENT_DRIVE]
        self.assertLessEqual({"session_changes", "session_diff"}, set(names))
        for n in names:
            for word in ("push", "merge", "tag", "pull", "release", "rebase", "finish"):
                self.assertNotIn(word, n)
        r = self.shop_for()
        c = self.client(repos=[r["id"]])
        code, s1 = self.call("POST", "/client/sessions", {"name": "work", "repo": "shop"}, token=c["token"])
        for action in ("push", "merge", "finish", "tag", "pull-request", "permissions"):
            self.assertIn(self.call("POST", f"/client/sessions/{s1['id']}/{action}", {}, token=c["token"])[0], (403, 404))
        self.assertIn("pushes, merges, tags or opens a pull request", mcp_agents.CLIENT_INSTRUCTIONS)

    # ------------------------------------------------------------------ Loop 010: the tool's trust (M32)
    def trust_entries(self):
        with open(self.trust, encoding="utf-8") as f:
            return json.load(f)

    def test_the_tools_trust_is_recorded_only_for_folders_the_engine_made(self):
        self.trust = os.path.join(self.tmp, "tool-state.json")   # never the machine's own: a file of this test
        with open(self.trust, "w") as f:
            json.dump({"numStartups": 7, "projects": {"/somewhere": {"allowedTools": ["x"]}}}, f)
        os.chmod(self.trust, 0o600)
        self.s.trust_file = self.trust
        self.s.client_max_running = 0   # this test starts more sessions than a caller's default limit
        self.call("POST", "/provision/policy", {"roots": [self.root]})
        c = self.client(provision=True)
        self.assertEqual(self.call("POST", "/client/repos", {"name": "made"}, token=c["token"])[0], 201)
        made = os.path.realpath(os.path.join(self.root, "made"))
        # a worktree before a first commit: refused before anything is made (M30)
        before = len(self.s.store.all())
        code, wt = self.call("POST", "/client/sessions", {"name": "wt", "repo": "made", "worktree": True}, token=c["token"])
        self.assertEqual(code, 400, wt)
        self.assertIn("no commit yet", wt["error"])
        self.assertEqual(len(self.s.store.all()), before)
        self.assertNotIn(made, self.trust_entries()["projects"])
        # Claude Code in the clone a provisioning made: recorded before it starts, the rest of the file kept
        code, s1 = self.call("POST", "/client/sessions", {"name": "in it", "repo": "made"}, token=c["token"])
        self.assertEqual(code, 201, s1)
        data = self.trust_entries()
        self.assertEqual(data["projects"][made], {"hasTrustDialogAccepted": True})
        self.assertEqual((data["numStartups"], data["projects"]["/somewhere"]), (7, {"allowedTools": ["x"]}))
        self.assertEqual(stat.S_IMODE(os.stat(self.trust).st_mode), 0o600)
        self.assertTrue(any("recorded as trusted" in n for n in s1["notes"]), s1["notes"])
        # a worktree the engine makes beside it, once there is a commit
        subprocess.run(["git", "-C", made, "commit", "-q", "--allow-empty", "-m", "first"], check=True)
        code, s2 = self.call("POST", "/client/sessions", {"name": "branch", "repo": "made", "worktree": True}, token=c["token"])
        self.assertEqual(code, 201, s2)
        wt_path = os.path.realpath(self.s.get(s2["id"])["cwd"])
        self.assertTrue(self.trust_entries()["projects"][wt_path]["hasTrustDialogAccepted"])
        # Codex, a clone the owner made by hand, a missing file, the setting off: the file is left as it was
        snapshot = self.trust_entries()
        code, s3 = self.call("POST", "/client/sessions", {"name": "codex", "tool": "codex", "repo": "made",
                                                          "worktree": True}, token=c["token"])
        self.assertEqual(code, 201, s3)
        self.assertEqual(self.trust_entries(), snapshot)
        r = self.shop_for()
        c2 = self.client(name="Two", repos=[r["id"]])
        code, s4 = self.call("POST", "/client/sessions", {"name": "shop", "repo": "shop"}, token=c2["token"])
        self.assertEqual(code, 201, s4)
        self.assertEqual(self.trust_entries(), snapshot)
        os.unlink(self.trust)
        self.assertEqual(self.s.record_trust(made), "the tool has no state file yet: left alone")
        self.assertFalse(os.path.exists(self.trust))
        self.s.trust_file = ""
        self.assertEqual(self.s.record_trust(made), "off")

    # ------------------------------------------------------------------ Loop 010: the owner's own route to create
    def test_the_owner_creates_a_repository_through_his_own_route(self):
        self.call("POST", "/provision/policy", {"roots": [self.root]})
        c = self.client(provision=True)
        code, pl = self.call("POST", "/provisions/plan", {"name": "ownapp"})
        self.assertEqual(code, 200, pl)
        self.assertTrue(pl["ready"], pl)
        self.assertEqual(self.read_state()["repos"], {})
        st = self.read_state()
        st["fail"] = {"deploy_key": 1}
        self.write_state(st)
        code, out = self.call("POST", "/provisions", {"name": "ownapp"})
        self.assertEqual((code, out["state"]), (200, "partial"), out)
        code, out = self.call("POST", "/provisions", {"name": "ownapp"})
        self.assertEqual((code, out["state"]), (201, "done"), out)
        self.assertEqual(list(out["steps"]), ["create", "folder", "connect", "host_key", "deploy_key", "clone", "check", "give"])
        self.assertIn("ticked for no caller", out["steps"]["give"]["detail"])
        self.assertEqual(out["client"], "owner")
        self.assertEqual(len([x for x in self.read_state()["calls"] if x == ["repo", "create"]]), 1)
        # no caller has it; a caller cannot call the owner's route, nor take over his record
        self.assertEqual(self.call("GET", "/client/repos", token=c["token"])[1]["repos"], [])
        self.assertEqual(self.call("POST", "/provisions", {"name": "x"}, token=c["token"])[0], 401)
        code, theirs = self.call("POST", "/client/repos/plan", {"name": "ownapp"}, token=c["token"])
        self.assertFalse(theirs["ready"])
        self.assertIn("owner1/ownapp", [p["owner_repo"] for p in self.call("GET", "/provisions")[1]["provisions"]])
        self.assertTrue(os.path.isdir(os.path.join(self.root, "ownapp", ".git")))
        self.assert_no_secret_anywhere()

    # ------------------------------------------------------------------ Loop 010: what a session is told (M28, M29, M31)
    def test_a_start_says_how_git_reaches_the_repository_who_commits_and_what_contained_does(self):
        r = self.shop_for()
        c = self.client(repos=[r["id"]])
        code, prof = self.call("GET", "/client/whoami", token=c["token"])
        self.assertIn("bare", prof["git"]["how"])
        self.assertIn("pull request", prof["applies"]["git"]["publishing"])
        self.assertTrue(any("contained" in n and "question" in n for n in prof["applies"]["notes"]), prof["applies"]["notes"])
        code, s1 = self.call("POST", "/client/sessions", {"name": "work", "repo": "shop"}, token=c["token"])
        notes = " | ".join(s1["notes"])
        self.assertIn("ssh -T git@github.com", notes)
        self.assertIn("may not push", notes)
        self.assertIn("question", notes)
        self.assertNotIn("no identity", notes)   # the test's git configuration has one
        self.assertTrue(self.call("GET", "/client/repos/shop", token=c["token"])[1]["git"]["identity"])
        # no identity anywhere: the start and repo_status say it
        empty = os.path.join(self.tmp, "empty-gitconfig")
        open(empty, "w").close()
        os.environ["GIT_CONFIG_GLOBAL"] = empty
        code, s2 = self.call("POST", "/client/sessions", {"name": "work2", "repo": "shop", "tool": "codex"}, token=c["token"])
        self.assertEqual(code, 201, s2)
        notes = " | ".join(s2["notes"])
        self.assertIn("no identity", notes)
        self.assertNotIn("question", notes)   # Codex: Claude Code's read block is not there
        code, rs = self.call("GET", "/client/repos/shop", token=c["token"])
        self.assertFalse(rs["git"]["identity"])
        self.assertIn("no git identity", rs["git"]["note"])

if __name__ == "__main__":
    unittest.main()
