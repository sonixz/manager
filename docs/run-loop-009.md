# Loop 009 · the run: a client connects a repository that exists

2026-12-24. An engine of its own (`python3 -m manager serve`, version 0.9.0, port 8746, tmux socket `mgr-loop009`, its
own data folder under a scratch folder `$RUN`; `$REPO` is this repository), started with an empty environment and stand-ins first in `PATH`: the
GitHub CLI (`tests/python/standins/gh`, « GitHub » being bare repositories in `$RUN/github`), `ssh`, `ssh-keygen` and
the agent. No real key, no real repository, no GitHub. The client's calls go through its own MCP process, started with
the command the owner's listing gives. The driver is a script of the session's scratch folder; what it printed:

```text
## 1 · The owner's policy: a root, connect off (the default)
$ POST /provision/policy {"roots": ["$RUN/projects"]}
→ 200 {"connect": "off", "connect_repos": [], "write": false}

$ POST /mcp-clients {"name": "Assistant", "level": "drive", "cap": "edits", "profile": {"provision": true}}
→ 201 {"id": "8c9b3f02de", "name": "Assistant", "level": "drive"}

## 2 · Through the client's MCP process: connect is off
$ python3 $REPO/manager/mcp_agents.py --client 8c9b3f02de --home $RUN/mgr-data --port 8746
tools/list → 14 tools, among them: list_repos, repo_status, plan_repo, plan_connect_repo, connect_repo, create_repo

plan_connect_repo {"repo": "owner1/shop"}
→ {
 "ready": false,
 "failed": [
  {
   "check": "connect",
   "ok": false,
   "detail": "connecting a repository is off in the owner's provisioning policy (connect: off)",
   "action": "the owner sets connect to listed or any in the provisioning policy"
  }
 ],
 "owner_repo": "owner1/shop",
 "folder": "projects/shop",
 "steps": [
  "folder",
  "connect",
  "host_key",
  "deploy_key",
  "clone",
  "check",
  "give"
 ]
}

connect_repo {"repo": "owner1/shop"}
→ {
 "state": null,
 "kind": null,
 "folder": null,
 "error": "not connected: connect: connecting a repository is off in the owner's provisioning policy (connect: off)",
 "steps": {}
}

## 3 · The owner lists one repository (connect: listed)
$ POST /provision/policy {"connect": "listed", "connect_repos": ["owner1/shop", "owner1/theirs"]}
→ 200 {"connect": "listed", "connect_repos": ["owner1/shop", "owner1/theirs"]}

## 4 · Through MCP: refusals, then a connection stopped once by GitHub (the stand-in) and taken up again
$ python3 $REPO/manager/mcp_agents.py --client 8c9b3f02de --home $RUN/mgr-data --port 8746
tools/list → 14 tools, among them: list_repos, repo_status, plan_repo, plan_connect_repo, connect_repo, create_repo

list_repos {}
→ {
 "repos": [],
 "connect": "listed",
 "connect_repos": [
  "owner1/shop",
  "owner1/theirs"
 ]
}

plan_connect_repo {"repo": "git@github.com:owner1/other.git"}
→ {
 "ready": false,
 "failed": [
  {
   "check": "connect",
   "ok": false,
   "detail": "owner1/other is not among the repositories the owner listed (connect_repos)",
   "action": "the owner adds it to connect_repos in the provisioning policy"
  },
  {
   "check": "github",
   "ok": false,
   "detail": "owner1/other does not exist on GitHub, or the owner's sign-in cannot see it",
   "action": "check the name, or make it (create_repo)"
  }
 ],
 "owner_repo": "owner1/other",
 "folder": "projects/other",
 "steps": [
  "folder",
  "connect",
  "host_key",
  "deploy_key",
  "clone",
  "check",
  "give"
 ]
}

plan_connect_repo {"repo": "owner1/theirs"}
→ {
 "ready": false,
 "failed": [
  {
   "check": "github",
   "ok": false,
   "detail": "the owner's sign-in is not an admin of owner1/theirs (write): a deploy key cannot be added",
   "action": "the owner connects it himself, or gives admin to the account"
  }
 ],
 "owner_repo": "owner1/theirs",
 "folder": "projects/theirs",
 "steps": [
  "folder",
  "connect",
  "host_key",
  "deploy_key",
  "clone",
  "check",
  "give"
 ]
}

plan_connect_repo {"repo": "https://github.com/owner1/shop"}
→ {
 "ready": true,
 "failed": [],
 "owner_repo": "owner1/shop",
 "folder": "projects/shop",
 "steps": [
  "folder",
  "connect",
  "host_key",
  "deploy_key",
  "clone",
  "check",
  "give"
 ]
}

connect_repo {"repo": "owner1/shop"}
→ {
 "state": "partial",
 "kind": "connect",
 "folder": "projects/shop",
 "error": "stopped at « deploy_key »: gh could not add the deploy key: HTTP 502: stand-in GitHub refused deploy_key this time",
 "steps": {
  "folder": "done — projects/shop",
  "connect": "done — connected with its own ed25519 key (SHA256:4d586988841c5af0f5d0cac53cd7adc4a67a005130a)",
  "host_key": "done — 1 host keys GitHub publishes added to the engine's known_hosts",
  "deploy_key": "failed — gh could not add the deploy key: HTTP 502: stand-in GitHub refused deploy_key this time",
  "clone": "to do",
  "check": "to do",
  "give": "to do"
 }
}

connect_repo {"repo": "owner1/shop"}
→ {
 "state": "done",
 "kind": "connect",
 "folder": "projects/shop",
 "error": null,
 "steps": {
  "folder": "done — projects/shop",
  "connect": "done — connected with its own ed25519 key (SHA256:4d586988841c5af0f5d0cac53cd7adc4a67a005130a)",
  "host_key": "done — 1 host keys GitHub publishes added to the engine's known_hosts",
  "deploy_key": "done — its public key added as its deploy key, read only",
  "clone": "done — on main",
  "check": "done — git reaches it with its own key",
  "give": "done — ticked for Assistant: start_session may use it (repo shop)"
 }
}

start_session {"name": "read the shop", "repo": "shop", "tool": "claude"}
→ {
 "id": "b5dad081",
 "name": "read the shop",
 "tool": "claude",
 "state": "running",
 "repo": {
  "id": "5bab58e7",
  "name": "shop",
  "status": "connected"
 },
 "error": null
}

## 5 · What GitHub (the stand-in) holds now, and what the owner sees
{"owner1/shop": [{"title": "manager \u00b7 shop", "read_only": true}], "owner1/theirs": []}
repo create calls: 0
$ GET /provisions
→ 200 {"provisions": [{"owner_repo": "owner1/shop", "name": "shop", "visibility": "private", "write": false, "repo_id": "5bab58e7", "state": "done", "steps": {"folder": {"state": "done", "at": 1798087554.8100553, "detail": "projects/shop"}, "connect": {"state": "done", "at": 1798087554.824873, "detail": "connected with its own ed25519 key (SHA256:4d586988841c5af0f5d0cac53cd7adc4a67a005130a)"}, "host_key": {"state": "done", "at": 1798087555.1912751, "detail": "1 host keys GitHub publishes added to the engine's known_hosts"}, "deploy_key": {"state": "done", "at": 1798087556.2530127, "detail": "its public key added as its deploy key, read only"}, "clone": {"state": "done", "at": 1798087556.5719018, "empty": false, "branch": "main", "detail": "on main"}, "check": {"state": "done", "at": 1798087556.780053, "detail": "git reaches it with its own key"}, "give": {"state": "done", "at": 1798087556.973661, "detail": "ticked for Assistant: start_session may use it (repo shop)"}}, "kind": "connect", "client": "8c9b3f02de", "provision": "0ad5ce8c", "folder": "projects/shop", "repo": {"id": "5bab58e7", "status": "connected", "url": "git@github.com:owner1/shop.git", "fingerprint": "SHA256:4d586988841c5af0f5d0cac53cd7adc4a67a005130a"}}]}

full paths of the run in the client's answers: 1
```

The only full path above is in the owner's own call (his policy's root); the client's answers name folders by their
root's name. Then the note on a key of the engine's user (M25), with two made-up files named like a key in that
user's home:

```text
$ GET /github   # a key whose private half this user may open
{"account_keys": ["~/.ssh/id_ed25519"], "account_key_halves": [{"name": "~/.ssh/id_ed25519", "private_half": true}], "account_key_note": "the engine's user has an SSH key of its own (~/.ssh/id_ed25519): if it is on the GitHub account (gh offers to make and upload one at sign-in), every session run as this user can reach every repository of the account with it, beside the repositories' own deploy keys."}
content in answer: False
$ GET /github   # the same, its private half set aside (mode 000)
{"account_keys": ["~/.ssh/id_ed25519"], "account_key_halves": [{"name": "~/.ssh/id_ed25519", "private_half": false}], "account_key_note": "the engine's user holds the name of an SSH key (~/.ssh/id_ed25519) but cannot open its private half: sessions run as this user cannot use it."}
content in answer: False
```

The engine was stopped by its process id, and its own tmux socket's server ended.
