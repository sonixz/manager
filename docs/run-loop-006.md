# Loop 006 · The real run: repositories and GitHub

Run on 2026-12-23 on the workstation (WSL, Python 3.12, tmux 3.4, git 2.43). The engine of this branch was started
exactly as the owner starts it, `python3 -m manager serve`, in an empty environment (`env -i`) with its own port
(8743), its own tmux socket (`mgr-loop006`, its own `TMUX_TMPDIR`) and its own data folder (`$RUN/mgr-data`). No
real key and no real GitHub: the stand-ins of `tests/python/standins/` were first in its PATH (`ssh-keygen`, `ssh`)
and named by `MANAGER_GH` (`gh`); « GitHub » is a JSON file and bare repositories under `$RUN/github`. A stand-in
`claude` (it prints its name and waits) took the place of Claude Code.

The driver (a scratch script, not part of the repository) sent real HTTP requests to the running engine with the
owner's token, and ran the client's MCP process with the command the owner's listing gives, over stdio, in an
environment with no `MANAGER_` variable, as a tunnel would. Paths are shortened: `$REPO` is this repository, `$RUN`
the run's scratch folder. The shells' greeting lines are left out of the screens.

After the run: the two private keys made and the token the stand-in gh prints in `gh auth status` were searched for
in this transcript, the engine's log, a dump of its database and the driver's errors: **0 matches, no
« PRIVATE KEY » marker**. Then the engine was stopped (`manager stop`) and the run's own tmux server ended.

```text
## 1 · The owner's GitHub CLI: its state, never its token
$ GET /github?fresh=1
→ 200 {"installed": true, "version": "2.99.0-standin", "logged_in": true, "account": "owner1", "storage": "file", "scopes": ["admin:public_key", "repo"], "note": "gh keeps its token in a plain file of the owner's home folder (no keyring on this machine): every program run as this user, an agent's included, can read it. Claude Code sessions are denied that folder; other programs are not.", "login": "$REPO/tests/python/standins/gh auth login --hostname github.com --web --git-protocol ssh"}

## 2 · Connect a repository: its own key, checked with it only
$ POST /repos {"url": "git@github.com:owner1/shop.git"}
→ 201 {"id": "87e9a05b", "name": "shop", "status": "waiting", "key_type": "ed25519", "key_scope": "repository", "fingerprint": "SHA256:ce2099860caac9f85aecfd863b5666bde690d04b747", "public_key": "ssh-ed25519 STANDINPUBfe5c11b6bbfdcc29da65558d2c30eed34056e8aa manager:shop", "key_page": "https://github.com/owner1/shop/settings/keys/new"}

$ POST /repos/87e9a05b/check   # not a deploy key yet
→ 200 {"status": "failed", "message": "the key is not on the repository yet: add it as a deploy key, then check again"}

$ POST /repos/87e9a05b/deploy-key {"write": false}   # the owner's gh adds the public key
→ 200 {"found": true, "write": false, "title": "manager · shop"}

$ POST /repos/87e9a05b/check
→ 200 {"status": "connected", "message": ""}

$ POST /repos/87e9a05b/clone {"path": "$RUN/projects/shop"}
→ 200 {"cloned": true, "folder": {"path": "$RUN/projects/shop", "exists": true, "git": true, "origin": "git@github.com:owner1/shop.git", "origin_state": "same", "branch": "main", "upstream": "origin/main", "ahead": 0, "behind": 0, "changed": 0}}

$ GET /repos/87e9a05b/branches
→ 200 {"read": true, "base": {"name": "main", "tip": "366f316", "date": 1798056019.0, "upstream": "origin/main", "subject": "first", "worktree": "$RUN/projects/shop"}, "branches": [{"name": "feature-x", "tip": "366f316", "date": 1798056019.0, "upstream": "origin/feature-x", "subject": "first", "behind": 0, "ahead": 0, "merged": true, "worktree": ""}], "worktrees": 1, "more": 0}

## 3 · A session in the repository: git uses that key, and no other
$ POST /sessions {"name": "in shop", "tool": "shell", "repo": "87e9a05b"}
→ 201 {"id": "7dbf1530", "cwd": "$RUN/projects/shop", "repo": {"id": "87e9a05b", "name": "shop", "status": "connected"}}

$ GET /sessions/<id>/preview   # after: git fetch origin
  user@host:$RUN/projects/shop$ echo "key: ${GIT_SSH_COMMAND#*-i }" | cut -c1-200; git fetch origin && echo FETCH-$((40+2))
  key: $RUN/mgr-data/keys/87e9a05b/id_ed25519 -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=…
  FETCH-42
  user@host:$RUN/projects/shop$ 

$ POST /sessions {"name": "elsewhere", "tool": "shell", "cwd": "$RUN"}
→ 201 {"id": "da736122", "cwd": "$RUN", "repo": null}

$ GET /sessions/<id>/preview   # a session outside any repository
  user@host:$RUN$ echo "GIT_SSH_COMMAND=[${GIT_SSH_COMMAND}]"
  GIT_SSH_COMMAND=[]
  user@host:$RUN$ 

## 4 · The owner's policy, then a client that may create a repository
$ GET /provision/policy
→ 200 {"roots": [], "public": false, "write": false, "accounts": []}

$ POST /provision/policy {"roots": ["$RUN/projects"]}
→ 200 {"roots": ["$RUN/projects"], "public": false, "write": false, "accounts": []}

$ POST /mcp-clients {"name": "Assistant", "level": "drive", "cap": "edits", "profile": {"provision": true}}
→ 201 {"id": "090231fd4e", "name": "Assistant", "level": "drive", "profile": {"level": "", "remote": false, "provision": true}, "repos": []}

(the stand-in GitHub will refuse the next deploy key once)

## 5 · Through the client's MCP process, started with the command the owner's listing gives
$ python3 $REPO/manager/mcp_agents.py --client 090231fd4e --home $RUN/mgr-data --port 8743
tools/list → list_sessions, session_status, read_screen, list_repos, repo_status, my_profile, start_session, send_to_session, wait_for_session, stop_session, plan_repo, create_repo

list_repos {}
→ {
 "repos": [],
 "provision": {
  "allowed": true,
  "permission": true,
  "roots": [
   "projects"
  ],
  "public_allowed": false,
  "write_keys": false,
  "accounts": [],
  "note": ""
 },
 "provisions": []
}

plan_repo {"name": "newapp", "visibility": "public"}
→ {
 "ready": false,
 "failed": [
  {
   "check": "visibility",
   "ok": false,
   "detail": "public",
   "action": "the owner allows public repositories in the provisioning policy"
  }
 ],
 "owner_repo": "owner1/newapp",
 "folder": "projects/newapp"
}

plan_repo {"name": "newapp"}
→ {
 "ready": true,
 "failed": [],
 "owner_repo": "owner1/newapp",
 "folder": "projects/newapp"
}

create_repo {"name": "newapp", "description": "made through MCP"}
→ {
 "state": "partial",
 "error": "stopped at « deploy_key »: gh could not add the deploy key: HTTP 502: stand-in GitHub refused deploy_key this time",
 "steps": {
  "create": "done — owner1/newapp made, private",
  "folder": "done — projects/newapp",
  "connect": "done — connected with its own ed25519 key (SHA256:eb3b200285af9c72ef7a304cdd0245a1f785eedcda0)",
  "host_key": "done — 1 host keys GitHub publishes added to the engine's known_hosts",
  "deploy_key": "failed — gh could not add the deploy key: HTTP 502: stand-in GitHub refused deploy_key this time",
  "clone": "to do",
  "check": "to do",
  "give": "to do"
 }
}

repo_status {"name": "newapp"}
→ {
 "state": "partial",
 "error": null,
 "steps": {
  "create": "done — owner1/newapp made, private",
  "folder": "done — projects/newapp",
  "connect": "done — connected with its own ed25519 key (SHA256:eb3b200285af9c72ef7a304cdd0245a1f785eedcda0)",
  "host_key": "done — 1 host keys GitHub publishes added to the engine's known_hosts",
  "deploy_key": "failed — gh could not add the deploy key: HTTP 502: stand-in GitHub refused deploy_key this time",
  "clone": "to do",
  "check": "to do",
  "give": "to do"
 }
}

create_repo {"name": "newapp"}
→ {
 "state": "done",
 "error": null,
 "steps": {
  "create": "done — owner1/newapp made, private",
  "folder": "done — projects/newapp",
  "connect": "done — connected with its own ed25519 key (SHA256:eb3b200285af9c72ef7a304cdd0245a1f785eedcda0)",
  "host_key": "done — 1 host keys GitHub publishes added to the engine's known_hosts",
  "deploy_key": "done — its public key added as its deploy key, read only",
  "clone": "done — empty: no branch yet, its first push makes « main »",
  "check": "done — git reaches it with its own key",
  "give": "done — ticked for Assistant: start_session may use it (repo newapp)"
 }
}

start_session {"name": "build newapp", "tool": "claude", "repo": "newapp"}
→ {
 "id": "676a3ed2",
 "name": "build newapp",
 "tool": "claude",
 "state": "running",
 "repo": {
  "id": "9ec7e6f3",
  "name": "newapp",
  "status": "connected"
 },
 "profile": {
  "level": "edits",
  "remote": false,
  "place": "repo:newapp"
 },
 "notes": [],
 "error": null
}

list_repos {}
→ {
 "repos": [
  {
   "id": "9ec7e6f3",
   "name": "newapp",
   "url": "git@github.com:owner1/newapp.git",
   "host_kind": "github",
   "status": "connected",
   "message": "",
   "fingerprint": "SHA256:eb3b200285af9c72ef7a304cdd0245a1f785eedcda0",
   "cloned": true
  }
 ],
 "provision": {
  "allowed": true,
  "permission": true,
  "roots": [
   "projects"
  ],
  "public_allowed": false,
  "write_keys": false,
  "accounts": [],
  "note": ""
 },
 "provisions": [
  {
   "owner_repo": "owner1/newapp",
   "name": "newapp",
   "visibility": "private",
   "write": false,
   "repo_id": "9ec7e6f3",
   "state": "done",
   "steps": {
    "create": {
     "state": "done",
     "at": 1798056026.1259818,
     "detail": "owner1/newapp made, private"
    },
    "folder": {
     "state": "done",
     "at": 1798056026.4383957,
     "detail": "projects/newapp"
    },
    "connect": {
     "state": "done",
     "at": 1798056026.4525857,
     "detail": "connected with its own ed25519 key (SHA256:eb3b200285af9c72ef7a304cdd0245a1f785eedcda0)"
    },
    "host_key": {
     "state": "done",
     "at": 1798056026.79245,
     "detail": "1 host keys GitHub publishes added to the engine's known_hosts"
    },
    "deploy_key": {
     "state": "done",
     "at": 1798056027.9543066,
     "detail": "its public key added as its deploy key, read only"
    },
    "clone": {
     "state": "done",
     "at": 1798056028.296448,
     "empty": true,
     "branch": "",
     "detail": "empty: no branch yet, its first push makes « main »"
    },
    "check": {
     "state": "done",
     "at": 1798056028.4602327,
     "detail": "git reaches it with its own key"
    },
    "give": {
     "state": "done",
     "at": 1798056028.6460006,
     "detail": "ticked for Assistant: start_session may use it (repo newapp)"
    }
   },
   "provision": "06f6525d",
   "folder": "projects/newapp",
   "repo": {
    "id": "9ec7e6f3",
    "status": "connected",
    "url": "git@github.com:owner1/newapp.git",
    "fingerprint": "SHA256:eb3b200285af9c72ef7a304cdd0245a1f785eedcda0"
   }
  }
 ]
}

## 6 · What GitHub (the stand-in) holds now
{"owner1/shop": {"visibility": "private", "deploy_keys": [{"title": "manager · shop", "read_only": true}]}, "owner1/newapp": {"visibility": "private", "deploy_keys": [{"title": "manager · newapp", "read_only": true}]}}
repo create calls: 1

## 7 · A revoked client: listed on demand, then removed (M12)
$ DELETE /mcp-clients/090231fd4e   # not revoked: refused
→ 403 {"error": "this client is not revoked: revoke it first (POST /mcp-clients/<id>/revoke)"}

$ POST /mcp-clients/090231fd4e/revoke
→ 200 {"ok": true}

$ GET /mcp-clients?revoked=1
→ 200 [{"id": "090231fd4e", "name": "Assistant", "revoked": 1798056028.9764252}]

$ DELETE /mcp-clients/090231fd4e
→ 200 {"removed": "090231fd4e", "clients": [], "revoked": []}

token file left: False
```
