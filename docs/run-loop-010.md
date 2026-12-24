# Loop 010 · the run: a client reads what its session did; the owner creates a repository; trust recorded

2026-12-24. An engine of its own (`python3 -m manager serve`, version 0.10.0, port 8747, tmux socket `mgr-loop010`, its
own data folder under a scratch folder `$RUN`; `$REPO` is this repository), started with an empty environment and
stand-ins first in `PATH`: the GitHub CLI (`tests/python/standins/gh`, « GitHub » being bare repositories in
`$RUN/github`), `ssh`, `ssh-keygen`, and the agents `claude` and `codex` (a script that prints its name and waits). Its
`HOME` is `$RUN/home`, which holds a state file of the tool made for the run (`$RUN/home/.claude.json`, with an entry
of another folder and a counter): the engine's trust record is seen there, never in the machine's own file. No real
key, no real repository, no GitHub, no real agent. The client's calls go through its own MCP process, started with the
command the owner's listing gives. The session's work (a commit, a file not committed) is played by the driver in the
clone. What the driver printed:

```text
## 1 · The owner's policy, and the owner's own route to create a repository (for the lab's console)
$ POST /provision/policy {"roots": ["$RUN/projects"]}
→ 200 {"roots": ["$RUN/projects"], "public": false, "write": false}

$ POST /provisions/plan {"name": "owner-notes"}
→ 200 {"ready": true, "owner_repo": "owner1/owner-notes", "folder": "projects/owner-notes", "steps": {"create": {"state": "to do"}, "folder": {"state": "to do"}, "connect": {"state": "to do"}, "host_key": {"state": "to do"}, "deploy_key": {"state": "to do"}, "clone": {"state": "to do"}, "check": {"state": "to do"}, "give": {"state": "to do"}}}

$ POST /provisions {"name": "owner-notes"}
→ 201 {
 "state": "done",
 "client": "owner",
 "steps": {
  "create": "done — owner1/owner-notes made, private",
  "folder": "done — projects/owner-notes",
  "connect": "done — connected with its own ed25519 key (SHA256:e166b60fed95a4c8692624df8a60110369bee6c9101)",
  "host_key": "done — 1 host keys GitHub publishes added to the engine's known_hosts",
  "deploy_key": "done — its public key added as its deploy key, read only",
  "clone": "done — empty: no branch yet, its first push makes « main »",
  "check": "done — git reaches it with its own key",
  "give": "done — kept for the owner, ticked for no caller (repo owner-notes, id ea6091f6)"
 }
}

## 2 · A caller from outside, through its MCP process
$ POST /mcp-clients {"name": "Assistant", "level": "drive", "cap": "edits", "profile": {"provision": true}}
→ 201 {"id": "329480102d", "name": "Assistant", "level": "drive"}

### create a repository, a worktree refused before a first commit (M30), a session in the clone
$ python3 $REPO/manager/mcp_agents.py --client 329480102d --home $RUN/mgr-data --port 8747
tools/list → 16 tools: list_sessions, session_status, read_screen, list_repos, repo_status, my_profile, start_session, send_to_session, wait_for_session, stop_session, session_changes, session_diff, plan_repo, plan_connect_repo, connect_repo, create_repo
a tool that pushes, merges, tags or opens a pull request: none

tools/call my_profile {}
→ {
 "git": {
  "push_and_merge": false,
  "how": "git in a repository's folder uses that repository's own key and GitHub's host keys, given to git alone (GIT_SSH_COMMAND): git fetch, pull and push work there. A bare « ssh -T git@github.com » uses neither and says the host is unknown: that proves nothing about git",
  "publishing": "no tool of yours pushes, merges, tags or opens a pull request: a session of yours does it from its clone, when its push right allows it (git in my_profile)"
 },
 "notes": [
  "« contained » keeps a Claude Code session's reads in its folder; the tool then asks the person before a shell command it cannot read through, at every level, full too: the session may stop on a question (wait_for_session shows approval) until the owner answers it"
 ]
}

tools/call create_repo {"name": "lab-app"}
→ {
 "state": "done",
 "folder": "projects/lab-app",
 "steps": {
  "create": "done — owner1/lab-app made, private",
  "folder": "done — projects/lab-app",
  "connect": "done — connected with its own ed25519 key (SHA256:e3c504988f069eb4674cd5f8d57c779333dd1819589)",
  "host_key": "done — github.com's host key is known here and matches what GitHub publishes",
  "deploy_key": "done — its public key added as its deploy key, read only",
  "clone": "done — empty: no branch yet, its first push makes « main »",
  "check": "done — git reaches it with its own key",
  "give": "done — ticked for Assistant: start_session may use it (repo lab-app)"
 }
}

tools/call start_session {"name": "own branch", "repo": "lab-app", "worktree": true}
→ {
 "error": "this repository has no commit yet, and a branch of its own needs one: start the session without a worktree, have it make the first commit, then ask for a worktree"
}

tools/call start_session {"name": "build it", "repo": "lab-app", "prompt": "Write the app"}
→ {
 "id": "54c3ad6f",
 "name": "build it",
 "state": "running",
 "repo": {
  "id": "e50873a5",
  "name": "lab-app",
  "status": "connected"
 },
 "notes": [
  "git in a repository's folder uses that repository's own key and GitHub's host keys, given to git alone (GIT_SSH_COMMAND): git fetch, pull and push work there. A bare « ssh -T git@github.com » uses neither and says the host is unknown: that proves nothing about git",
  "this session may not push (the owner's MANAGER_CLIENT_GIT, or his setting for it)",
  "« contained » keeps a Claude Code session's reads in its folder; the tool then asks the person before a shell command it cannot read through, at every level, full too: the session may stop on a question (wait_for_session shows approval) until the owner answers it",
  "the tool's trust for this folder: recorded as trusted"
 ]
}

### the tool's state file of this run, after the start (M32): $RUN/home/.claude.json
{
 "numStartups": 3,
 "projects": {
  "/elsewhere": {
   "allowedTools": []
  },
  "$RUN/projects/lab-app": {
   "hasTrustDialogAccepted": true
  }
 }
}

## 3 · What the session does (played here: a commit, a file not committed, a summary)
app.py committed (« First version of the app »), TODO.md left uncommitted

## 4 · The caller reads what its session did (M24, reading only)
$ python3 $REPO/manager/mcp_agents.py --client 329480102d --home $RUN/mgr-data --port 8747
tools/call session_changes {"id": "54c3ad6f"}
→ {
 "id": "54c3ad6f",
 "name": "build it",
 "state": "running",
 "activity": "working",
 "summary": null,
 "last_message": "sleep",
 "git": true,
 "branch": "main",
 "since": "its folder had no commit when it started",
 "commits": [
  {
   "commit": "846cb5f",
   "subject": "First version of the app"
  }
 ],
 "uncommitted": 1,
 "files": [
  {
   "path": "TODO.md",
   "status": "added",
   "additions": 1,
   "deletions": 0,
   "binary": false
  },
  {
   "path": "app.py",
   "status": "added",
   "additions": 5,
   "deletions": 0,
   "binary": false
  }
 ],
 "files_left_out": 0,
 "additions": 6,
 "deletions": 0,
 "next": "session_diff gives the changes themselves, one file or all, cut where you ask"
}

tools/call session_diff {"id": "54c3ad6f", "path": "app.py"}
→ {
 "id": "54c3ad6f",
 "text": "--- a/app.py\n+++ b/app.py  (added, +5 -0)\n@@ -0,0 +1,5 @@\n+def hello():\n+    return 'hello'\n+\n+# the caller's own token, written by mistake:\n+TOKEN = '••••'",
 "files": [
  "app.py"
 ],
 "files_not_shown": [],
 "cut": false,
 "max_lines": 400
}

tools/call session_diff {"id": "54c3ad6f", "max_lines": 20}
→ {
 "id": "54c3ad6f",
 "text": "--- a/TODO.md\n+++ b/TODO.md  (added, +1 -0)\n@@ -0,0 +1,1 @@ new file\n+- tests\n--- a/app.py\n+++ b/app.py  (added, +5 -0)\n@@ -0,0 +1,5 @@\n+def hello():\n+    return 'hello'\n+\n+# the caller's own token, written by mistake:\n+TOKEN = '••••'",
 "files": [
  "TODO.md",
  "app.py"
 ],
 "files_not_shown": [],
 "cut": false,
 "max_lines": 20
}

## 5 · Another caller may not read it
$ POST /mcp-clients {"name": "Other", "level": "drive", "cap": "edits", "profile": {"provision": false}}
→ 201 {"id": "d7996511d0", "name": "Other", "level": "drive"}

### Other's MCP process
$ python3 $REPO/manager/mcp_agents.py --client d7996511d0 --home $RUN/mgr-data --port 8747
tools/call session_changes {"id": "54c3ad6f"}
→ {
 "error": "you may read what a session did only for sessions you started and the sessions they started; the owner reads the others"
}

tools/call session_diff {"id": "54c3ad6f"}
→ {
 "error": "you may read what a session did only for sessions you started and the sessions they started; the owner reads the others"
}

```

A first run of the same driver showed `"branch": ""` in `session_changes`: the engine reads a folder's branch at most
every 15 seconds, and had read it before the first commit. The reading tools now read it at the call; the run above is
the second, in a fresh folder, after that change. The client's two tokens appear nowhere in its output (searched). The
engine was stopped by its process id, and its own tmux socket's server ended; port 8747 is free.
