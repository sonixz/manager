"""Local API on 127.0.0.1 with a bearer token (standard library HTTP server). JSON in, JSON out."""
from __future__ import annotations

import hmac
import json
import os
import secrets
import shlex
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

from . import __version__ as VERSION
from .secretgate import SecretsRefused
from .mcp_clients import mask
from .sessions import AGENTS_MCP, Sessions, tools_status


def load_token(home: str) -> str:
    path = os.path.join(home, "runtime", "api_token")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not os.path.exists(path):
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_urlsafe(32))
    with open(path, encoding="utf-8") as f:
        return f.read().strip()


def client_command(sessions: Sessions, cid: str) -> str:
    """Loop 004: what the owner gives the tunnel for a client: its MCP process, its id, where the engine is. No key:
    the process reads the client's token from <home>/mcp-clients/<id>.token."""
    return shlex.join([sys.executable or "python3", AGENTS_MCP, "--client", cid, "--home", os.path.abspath(sessions.home),
                       "--port", str(sessions.port)])


def masked(x, known: set):
    """Every string of an answer for a client, secrets masked (a gh message, a step's detail)."""
    if isinstance(x, str):
        return mask(x, known)
    if isinstance(x, dict):
        return {k: masked(v, known) for k, v in x.items()}
    if isinstance(x, list):
        return [masked(v, known) for v in x]
    return x


def make_handler(sessions: Sessions, token: str):
    class Handler(BaseHTTPRequestHandler):
        server_version = "manager/" + VERSION

        def log_message(self, fmt, *args):  # no request logs (paths only, never the token)
            pass

        def _reply(self, code: int, body) -> None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _caller(self) -> str | None:
            """None: no right at all; "": the owner (the engine's full token); a session id: that session's own token."""
            got = self.headers.get("Authorization", "")
            if hmac.compare_digest(got, "Bearer " + token):
                return ""
            if got.startswith("Bearer "):
                return sessions.tokens.session_of(got[len("Bearer "):]) or None
            return None

        def _create(self, b: dict, owner: bool = False) -> dict:
            return sessions.create(str(b.get("name", "")), str(b.get("tool", "shell")),
                                   str(b.get("cwd", "~")), str(b.get("group", "")),
                                   int(b.get("width", 160)), int(b.get("height", 48)),
                                   bool(b.get("worktree", False)),
                                   str(b.get("parent", "")), bool(b.get("brief", False)),
                                   (bool(b["remote"]) if "remote" in b else None),
                                   str(b.get("level", "")), str(b.get("model", "")), "",
                                   str(b.get("access", "")), b.get("extra_dirs") or [],
                                   bool(b.get("os_sandbox", False)), str(b.get("first", "")),
                                   memory=(bool(b["memory"]) if "memory" in b else None),
                                   repo=str(b.get("repo") or ""), secrets=b.get("secrets") if owner else None)

        def _as_session(self, method: str, parts: list, url, me: str) -> None:
            """What a session may do with its own token: look at every session, start sessions of its own (they become
            its children), write to its own children, bring back a session that has ended. The rule is checked here,
            in the engine, whatever the client. Everything else is the owner's (the full token)."""
            if parts == ["tools"] and method == "GET":
                return self._reply(200, tools_status())
            if parts == ["sessions"] and method == "GET":
                return self._reply(200, {"sessions": sessions.list()})
            if parts == ["sessions"] and method == "POST":
                b = self._body()
                if str(b.get("parent") or me) != me:
                    return self._reply(403, {"error": "a session starts sessions of its own only (they become its children)"})
                return self._reply(201, self._create({**b, "parent": me}))
            if len(parts) in (2, 3) and parts[0] == "sessions":
                sid, action = parts[1], (parts[2] if len(parts) == 3 else "")
                if method == "GET" and action == "":
                    return self._reply(200, sessions.get(sid))
                if method == "GET" and action == "preview":
                    q = parse_qs(url.query)
                    return self._reply(200, {"text": sessions.preview(sid, int(q.get("lines", ["30"])[0]))})
                if method == "POST" and action == "send":
                    target = sessions.store.get(sid)
                    if not target:
                        raise KeyError(sid)
                    if target.get("parent") != me:
                        return self._reply(403, {"error": "you may only write to sessions you started (start_session)"})
                    b = self._body()
                    sessions.send(sid, str(b.get("text", "")), bool(b.get("enter", True)))
                    return self._reply(200, {"ok": True})
                if method == "POST" and action == "revive":   # restart_session: who asks is the token's session
                    b = self._body()
                    if str(b.get("by") or me) != me:
                        return self._reply(403, {"error": "a session brings sessions back in its own name only"})
                    return self._reply(200, sessions.revive(sid, me, bool(b.get("fresh", False))))
                if method == "POST" and action == "stop-by":   # Loop 004 (M8): stop_session, in the token's own name
                    b = self._body()
                    if str(b.get("by") or me) != me:
                        return self._reply(403, {"error": "a session stops sessions in its own name only"})
                    return self._reply(200, sessions.stop_by(sid, str(b.get("mode", "stop")), str(b.get("reason", "")),
                                                             str(b.get("descendants", "refuse")), by=me))
            return self._reply(403, {"error": "the owner's only: a session's token does not open this route"})

        def _client(self, method: str, parts: list, url) -> None:
            """Loop 004 (the source's Loop 50): the routes a client from outside may call, by its level; nothing else of
            the API. Only a client's token opens them."""
            client = sessions.mcp_clients.authenticate(self.headers.get("Authorization", ""))
            if not client:
                return self._reply(401, {"error": "unauthorised"})
            drive = client["level"] == "drive"
            try:
                if parts == ["whoami"] and method == "GET":
                    return self._reply(200, sessions.client_profile(client))
                if parts[:1] == ["repos"]:   # Loop 006: its repositories, and new ones under the owner's policy
                    known = sessions.known_secret_hashes()
                    if parts == ["repos"] and method == "GET":
                        return self._reply(200, masked(sessions.client_list_repos(client), known))
                    if len(parts) == 2 and method == "GET":
                        return self._reply(200, masked(sessions.client_repo_status(client, unquote(parts[1])), known))
                    if parts in (["repos", "connect"], ["repos", "connect", "plan"]) and method == "POST":   # Loop 009
                        if not drive:
                            return self._reply(403, {"error": "this client may only read (level read)"})
                        b = self._body()
                        if parts[-1] == "plan":
                            return self._reply(200, masked(sessions.provisioner.plan_connect(client, b), known))
                        out = sessions.provisioner.connect(client, b)
                        code = 201 if out.get("state") == "done" else (409 if out.get("state") == "refused" else 200)
                        return self._reply(code, masked(out, known))
                    if parts in (["repos"], ["repos", "plan"]) and method == "POST":
                        if not drive:
                            return self._reply(403, {"error": "this client may only read (level read)"})
                        b = self._body()
                        if parts == ["repos", "plan"]:
                            return self._reply(200, masked(sessions.provisioner.plan(client, b), known))
                        out = sessions.provisioner.provision(client, b)
                        code = 201 if out.get("state") == "done" else (409 if out.get("state") == "refused" else 200)
                        return self._reply(code, masked(out, known))
                if parts == ["sessions"] and method == "GET":
                    return self._reply(200, {"sessions": [sessions.client_view(s) for s in sessions.list()]})
                if parts == ["sessions"] and method == "POST":
                    return self._reply(201, sessions.client_start(client, self._body()))
                if len(parts) in (2, 3) and parts[0] == "sessions":
                    sid, action = parts[1], (parts[2] if len(parts) == 3 else "")
                    if method == "GET" and action == "":
                        return self._reply(200, sessions.client_view(sessions.get(sid)))
                    if method == "GET" and action == "screen":
                        q = parse_qs(url.query)
                        return self._reply(200, {"text": sessions.client_screen(sid, int(q.get("lines", ["40"])[0]))})
                    if method == "GET" and action == "changes":   # Loop 010: what its session did (M24, reading only)
                        return self._reply(200, sessions.client_changes(client, sid))
                    if method == "GET" and action == "diff":
                        q = parse_qs(url.query)
                        lines = q.get("max_lines", ["0"])[0]
                        if not lines.isdigit():
                            raise ValueError("max_lines: a whole number")
                        return self._reply(200, sessions.client_diff(client, sid, q.get("path", [""])[0], int(lines)))
                    if method == "POST" and action == "stop":   # its sessions and theirs
                        b = self._body()
                        return self._reply(200, sessions.stop_by(sid, str(b.get("mode", "stop")), str(b.get("reason", "")),
                                                                 str(b.get("descendants", "refuse")), client=client))
                    if method == "POST" and action == "send":
                        sessions.client_owns(client, sid)
                        sessions.send(sid, sessions.client_text(str(self._body().get("text", ""))))
                        return self._reply(200, {"ok": True})
                return self._reply(404 if drive or method == "GET" else 403,
                                   {"error": "not found" if drive or method == "GET" else "this client may only read (level read)"})
            except KeyError:
                return self._reply(404, {"error": "no such session"})
            except PermissionError as e:
                return self._reply(403, {"error": str(e)})
            except (ValueError, json.JSONDecodeError) as e:
                return self._reply(400, {"error": str(e)})
            except SecretsRefused as e:   # Loop 008: the provider's sentence, nothing was made
                return self._reply(409, {"error": str(e)})
            except RuntimeError as e:
                return self._reply(500, {"error": str(e)})

        @staticmethod
        def _repo_ids(ids) -> None:
            """Repositories ticked for a client must be connected ones."""
            if ids is None:
                return
            if not isinstance(ids, list):
                raise ValueError("repos: a list of repository ids")
            for rid in ids:
                if not sessions.repos.row(str(rid)):
                    raise ValueError(f"repos: no such repository {rid}")

        def _owner_repos(self, method: str, parts: list, url) -> None:
            """Loop 006, the owner's: connected repositories, the GitHub CLI, the provisioning policy."""
            repos = sessions.repos
            if parts == ["github"] and method == "GET":
                fresh = parse_qs(url.query).get("fresh", [""])[0] in ("1", "true")
                st = dict(sessions.github.status(fresh=fresh))
                st["how"] = ("the owner types « login » in a terminal he sees (on the machine, as the engine's user); the "
                             "engine never types it and never reads the token")
                return self._reply(200, st)
            if parts == ["provision", "policy"]:
                if method == "GET":
                    return self._reply(200, sessions.provisioner.policy())
                if method == "POST":
                    return self._reply(200, sessions.provisioner.set_policy(self._body()))
            if parts == ["provisions"] and method == "GET":
                return self._reply(200, {"provisions": sessions.provisioner.all()})
            if parts in (["provisions"], ["provisions", "plan"]) and method == "POST":   # Loop 010: the owner's own route
                from .provision import OWNER
                b = self._body()
                if parts[-1] == "plan":
                    return self._reply(200, sessions.provisioner.plan(OWNER, b))
                out = sessions.provisioner.provision(OWNER, b)
                code = 201 if out.get("state") == "done" else (409 if out.get("state") == "refused" else 200)
                return self._reply(code, out)
            if parts == ["repos"] and method == "GET":
                return self._reply(200, {"repos": repos.all()})
            if parts == ["repos"] and method == "POST":
                b = self._body()
                return self._reply(201, repos.add(str(b.get("url", "")), str(b.get("path", "")), str(b.get("name", ""))))
            if len(parts) in (2, 3) and parts[0] == "repos":
                rid, act = parts[1], (parts[2] if len(parts) == 3 else "")
                try:
                    if method == "GET" and act == "":
                        return self._reply(200, repos.get(rid))
                    if method == "GET" and act == "branches":
                        return self._reply(200, repos.branches(rid))
                    if method == "DELETE" and act == "":
                        return self._reply(200, repos.disconnect(rid))
                    if method == "POST" and act == "check":
                        return self._reply(200, repos.check(rid))
                    if method == "POST" and act == "rotate":
                        return self._reply(200, repos.rotate(rid))
                    if method == "POST" and act == "clone":
                        return self._reply(200, repos.clone(rid, str(self._body().get("path", ""))))
                    if method == "POST" and act == "deploy-key":   # its public key on GitHub, with the owner's gh
                        r = repos.get(rid)
                        if r["host_kind"] != "github":
                            raise ValueError("a deploy key is GitHub's: add this key on the host yourself")
                        b = self._body()
                        got = sessions.github.add_deploy_key(r["owner_repo"], repos.key_path(rid) + ".pub",
                                                             f"manager · {r['name']}", bool(b.get("write", False)))
                        return self._reply(200, {**got, "repo": repos.get(rid)})
                except KeyError:
                    return self._reply(404, {"error": "no such repository"})
            return self._reply(404, {"error": "not found"})

        def _client_out(self, c: dict) -> dict:
            return {**c, "command": client_command(sessions, c["id"]), "applies": sessions.client_applies(c)}

        def _body(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 1_000_000:
                raise ValueError("request too large")
            raw = self.rfile.read(n) if n else b"{}"
            data = json.loads(raw.decode("utf-8") or "{}")
            if not isinstance(data, dict):
                raise ValueError("a JSON object")
            return data

        def _route(self, method: str) -> None:
            url = urlparse(self.path)
            parts = [p for p in url.path.split("/") if p]
            if parts == ["health"]:
                # the instance id tells this engine from another one on the same port (manager status, stop)
                return self._reply(200, {"ok": True, "version": VERSION, "instance": getattr(sessions, "instance", "")})
            if parts == ["secret-ticket"] and method == "POST":   # Loop 008: no token, the single-use ticket is the right
                try:
                    got = sessions.secretgate.redeem(str(self._body().get("ticket", "")))
                except ValueError:
                    got = None
                if not got:
                    return self._reply(403, {"error": "unknown, used or expired ticket"})
                return self._reply(200, got)
            if parts[:1] == ["client"]:   # Loop 004: a client's token, and only there
                return self._client(method, parts[1:], url)
            me = self._caller()
            if me is None:
                return self._reply(401, {"error": "unauthorised"})
            try:
                if me:   # a session's own token
                    return self._as_session(method, parts, url, me)
                if parts == ["tools"] and method == "GET":
                    return self._reply(200, tools_status())
                if parts == ["sessions"] and method == "GET":
                    return self._reply(200, {"sessions": sessions.list()})
                if parts == ["host"] and method == "GET":  # the engine room: memory, disk, what each session weighs
                    from . import host
                    rep = host.report(sessions.store.all(), sessions.tmux.sessions())
                    watch = getattr(sessions, "host_watch", None)
                    last = watch.last if watch else {}
                    # the processor shares come from the last two readings: one look cannot tell them
                    rep["cpu"] = last.get("cpu")
                    rep["engine"] = last.get("engine", {})
                    for x in rep["sessions"]:
                        x["cpu"] = last.get("sessions", {}).get(str(x["id"]))
                    rep["history"] = watch.about() if watch else {}
                    return self._reply(200, rep)
                if parts == ["host", "history"] and method == "GET":  # the same, over time (Loop 36, the dashboard)
                    watch = getattr(sessions, "host_watch", None)
                    if watch is None:
                        return self._reply(200, {"off": True})
                    q = parse_qs(url.query)
                    try:
                        seconds, points = int(q.get("seconds", ["3600"])[0]), int(q.get("points", ["60"])[0])
                    except ValueError:
                        return self._reply(400, {"error": "seconds and points are whole numbers"})
                    return self._reply(200, watch.series(seconds, max(1, min(points, 600))))
                if parts == ["usage"] and method == "GET":
                    from . import usage
                    return self._reply(200, usage.report(sessions.store.history(), sessions.home))
                if parts == ["summaries"] and method == "GET":
                    from .sessions import host_path
                    cwd = os.path.expanduser(host_path(parse_qs(url.query).get("cwd", [""])[0]))
                    return self._reply(200, {"summaries": sessions.store.summaries(cwd=cwd)[:5]})
                if parts == ["history"] and method == "GET":
                    q = parse_qs(url.query).get("q", [""])[0]
                    return self._reply(200, {"sessions": sessions.history(q)})
                if parts == ["permissions"] and method == "GET":   # Loop 31: the Agent Permissions view
                    return self._reply(200, sessions.permissions_overview())
                if parts == ["claude-sandbox"] and method == "GET":   # Loop 30: can Claude Code's own sandbox run here?
                    return self._reply(200, sessions.native_sandbox())
                if parts == ["tree"] and method == "GET":
                    return self._reply(200, sessions.tree())
                if parts == ["groups"] and method == "POST":
                    name = str(self._body().get("name", "")).strip()
                    if not name or len(name) > 60:
                        raise ValueError("a group name of 1 to 60 characters")
                    sessions.store.add_group(name)
                    return self._reply(201, sessions.tree())
                if parts == ["groups", "order"] and method == "POST":
                    sessions.store.order_groups([str(n) for n in self._body().get("names", [])])
                    return self._reply(200, sessions.tree())
                if len(parts) == 3 and parts[0] == "groups" and method == "POST":
                    g, act, b = parts[1], parts[2], self._body()
                    g = unquote(g)
                    if act == "rename":
                        new = str(b.get("name", "")).strip()
                        if not new or len(new) > 60:
                            raise ValueError("a group name of 1 to 60 characters")
                        sessions.store.rename_group(g, new)
                    elif act == "level":
                        lv = str(b.get("level", ""))
                        if lv and lv not in ("ask", "edits", "auto", "full", "config"):
                            raise ValueError("level must be ask, edits, auto, full or config")
                        sessions.store.set_group_level(g, lv)
                    elif act == "access":
                        ac = str(b.get("access", ""))
                        if ac and ac not in ("open", "contained", "readonly"):
                            raise ValueError("access must be open, contained or readonly")
                        sessions.store.set_group_access(g, ac)
                    elif act == "fold":
                        sessions.store.fold_group(g, bool(b.get("folded", True)))
                    elif act == "delete":
                        sessions.store.delete_group(g)
                    else:
                        return self._reply(404, {"error": "not found"})
                    return self._reply(200, sessions.tree())
                if parts == ["sessions"] and method == "POST":
                    return self._reply(201, self._create(self._body(), owner=True))
                if parts == ["secrets"] and method == "GET":   # Loop 008: the provider and the journal, never a value
                    return self._reply(200, sessions.secretgate.describe())
                if parts == ["mcp-clients"] and method == "GET":   # Loop 004: clients from outside, the owner's
                    if parse_qs(url.query).get("revoked", [""])[0] in ("1", "true", "yes"):   # Loop 006 (M12)
                        return self._reply(200, {"revoked": sessions.mcp_clients.all(revoked=True)})
                    return self._reply(200, {"clients": [self._client_out(c) for c in sessions.mcp_clients.all()]})
                if parts == ["mcp-clients"] and method == "POST":
                    b = self._body()
                    self._repo_ids(b.get("repos"))
                    c = sessions.mcp_clients.add(str(b.get("name", "")), str(b.get("level", "read")), str(b.get("cap", "edits")),
                                                 b.get("places") or [], b.get("profile") or {}, b.get("repos") or [])
                    return self._reply(201, self._client_out(c))
                if len(parts) == 2 and parts[0] == "mcp-clients" and method == "GET":   # Loop 007: one client (M13)
                    try:
                        return self._reply(200, self._client_out(sessions.mcp_clients.get(parts[1])))
                    except KeyError:
                        return self._reply(404, {"error": "no such client"})
                if len(parts) == 2 and parts[0] == "mcp-clients" and method == "DELETE":   # Loop 006: finding M12
                    try:
                        return self._reply(200, sessions.mcp_clients.remove(parts[1]))
                    except KeyError:
                        return self._reply(404, {"error": "no such client"})
                if parts[:1] in (["repos"], ["github"], ["provision"], ["provisions"]):   # Loop 006
                    return self._owner_repos(method, parts, url)
                if len(parts) == 3 and parts[0] == "mcp-clients" and method == "POST":
                    cid, act, b = parts[1], parts[2], self._body()
                    try:
                        if act == "set":
                            self._repo_ids(b.get("repos"))
                            return self._reply(200, self._client_out(sessions.mcp_clients.set(
                                cid, b.get("level"), b.get("cap"), b.get("places"), b.get("profile"), b.get("name"),
                                b.get("repos"))))
                        if act == "revoke":
                            return self._reply(200, sessions.mcp_clients.revoke(cid))
                    except KeyError:
                        return self._reply(404, {"error": "no such client"})
                    return self._reply(404, {"error": "not found"})
                if len(parts) >= 2 and parts[0] == "sessions":
                    sid = parts[1]
                    action = parts[2] if len(parts) > 2 else ""
                    if method == "GET" and action == "":
                        return self._reply(200, sessions.get(sid))
                    if method == "GET" and action == "attach":
                        return self._reply(200, {"command": sessions.attach_command(sid)})
                    if method == "GET" and action == "preview":
                        q = parse_qs(url.query)
                        return self._reply(200, {"text": sessions.preview(sid, int(q.get("lines", ["30"])[0]))})
                    if method == "POST" and action == "send":
                        b = self._body()
                        sessions.send(sid, str(b.get("text", "")), bool(b.get("enter", True)))
                        return self._reply(200, {"ok": True})
                    if method == "POST" and action == "keys":
                        sessions.keys(sid, [str(k) for k in self._body().get("keys", [])])
                        return self._reply(200, {"ok": True})
                    if method == "POST" and action == "level":   # Loop 27: the owner, from the app
                        b = self._body()
                        return self._reply(200, sessions.set_level(sid, str(b.get("level", "")), str(b.get("when", "turn"))))
                    if method == "POST" and action == "secrets":   # Loop 008: names, from its next start
                        return self._reply(200, sessions.set_secrets(sid, self._body().get("names")))
                    if method == "POST" and action == "permissions":   # Loop 28: level and git rights at once
                        b = self._body()
                        opt = lambda k: bool(b[k]) if k in b else None  # noqa: E731
                        return self._reply(200, sessions.set_permissions(sid, str(b.get("level", "")), opt("git_push"),
                                                                         opt("git_merge"), str(b.get("when", "turn")),
                                                                         str(b.get("access", "")),
                                                                         b["extra_dirs"] if isinstance(b.get("extra_dirs"), list) else None,
                                                                         opt("os_sandbox")))
                    if method == "GET" and action == "level":
                        return self._reply(200, {"log": sessions.level_log(sid)})
                    if method == "POST" and action == "revive":   # restart_session (MCP): checks in Sessions.revive
                        b = self._body()
                        return self._reply(200, sessions.revive(sid, str(b.get("by", "")), bool(b.get("fresh", False))))
                    if method == "POST" and action == "resume":
                        return self._reply(200, sessions.resume(sid, str(self._body().get("conversation", ""))))
                    if method == "POST" and action == "fork":
                        b = self._body()
                        return self._reply(201, sessions.fork(sid, str(b.get("name", "")), str(b.get("conversation", ""))))
                    if method == "GET" and action == "diff":
                        q = parse_qs(url.query)
                        return self._reply(200, sessions.diff(sid, q.get("mode", ["uncommitted"])[0]))
                    if method == "GET" and action == "comments":
                        return self._reply(200, {"comments": sessions.store.comments(sid)})
                    if method == "POST" and action == "comments":
                        b = self._body()
                        sessions.get(sid)
                        text = str(b.get("text", "")).strip()
                        if not text or len(text) > 4000:
                            raise ValueError("a comment of 1 to 4000 characters")
                        cid = sessions.store.add_comment(sid, str(b.get("path", ""))[:500], int(b.get("line", 0)),
                                                         str(b.get("code", ""))[:500], text)
                        return self._reply(201, {"id": cid, "comments": sessions.store.comments(sid)})
                    if method == "POST" and action == "comment":
                        b = self._body()
                        cid = int(b.get("id", 0))
                        if b.get("delete"):
                            sessions.store.delete_comment(cid)
                        else:
                            st = str(b.get("status", ""))
                            if st and st not in ("open", "sent", "handled"):
                                raise ValueError("status: open, sent or handled")
                            sessions.store.set_comment(cid, status=st, text=str(b.get("text", "")))
                        return self._reply(200, {"comments": sessions.store.comments(sid)})
                    if method == "POST" and action == "review":
                        return self._reply(200, sessions.send_review(sid))
                    if method == "POST" and action == "wrapup":
                        return self._reply(200, sessions.wrap_up(sid, bool(self._body().get("archive", True))))
                    if method == "GET" and action == "summaries":
                        return self._reply(200, {"summaries": sessions.store.summaries(sid=sid)})
                    if method == "POST" and action == "archive":
                        return self._reply(200, sessions.archive(sid))
                    if method == "GET" and action == "conversations":
                        return self._reply(200, {"conversations": sessions.store.conversations(sid)})
                    if method == "GET" and action == "worktree":
                        return self._reply(200, sessions.worktree_status(sid))
                    if method == "POST" and action == "finish":
                        b = self._body()
                        return self._reply(200, sessions.finish(sid, bool(b.get("merge", False)), bool(b.get("delete_branch", False))))
                    if method == "POST" and action == "restart":
                        return self._reply(200, sessions.restart(sid))
                    if method == "POST" and action == "stop":   # Loop 004: recorded, by « owner »
                        b = self._body()
                        return self._reply(200, sessions.stop(sid, str(b.get("reason", "")), str(b.get("descendants", "leave"))))
                    if method == "GET" and action == "final":   # what it was doing when it was stopped, its last screen
                        return self._reply(200, sessions.final_state(sid))
                    if method == "POST" and action == "move":
                        b = self._body()
                        sessions.move(sid, str(b.get("group", "")), int(b.get("index", 0)))
                        return self._reply(200, sessions.tree())
                    if method == "POST" and action == "rename":
                        return self._reply(200, sessions.rename(sid, str(self._body().get("name", ""))))
                    if method == "DELETE" and action == "":
                        sessions.remove(sid)
                        return self._reply(200, {"ok": True})
                return self._reply(404, {"error": "not found"})
            except KeyError:
                return self._reply(404, {"error": "no such session"})
            except PermissionError as e:
                return self._reply(403, {"error": str(e)})
            except (ValueError, json.JSONDecodeError) as e:
                return self._reply(400, {"error": str(e)})
            except SecretsRefused as e:   # Loop 008: the provider's sentence, nothing was made
                return self._reply(409, {"error": str(e)})
            except RuntimeError as e:
                return self._reply(500, {"error": str(e)})

        def do_GET(self):
            self._route("GET")

        def do_POST(self):
            self._route("POST")

        def do_DELETE(self):
            self._route("DELETE")

    return Handler


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def serve(sessions: Sessions, token: str, port: int) -> Server:
    srv = Server(("127.0.0.1", port), make_handler(sessions, token))
    return srv


def port_free(port: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0
