# Loop 011 · the run: one description for every tool, and a Codex session that reaches the engine

2026-12-28. An engine of its own (`python3 -m manager serve`, port 8751, tmux socket `mgr-loop011`, its data in a scratch
folder `$RUN`; `$REPO` is this repository), with no network, an empty environment and a private `/tmp`. `claude` is a script
that waits. `codex` is the stand-in of `tests/python/test_tools.py`: it reads its `-c` options as TOML and starts its MCP
servers with the variables Codex passes, and no other. No real tool ran. What the driver printed:

```text
$ manager config   (the two new lines)
codex_network=auto
servers_file=$RUN/servers.json
$ MANAGER_CODEX_NETWORK=full manager config
manager: MANAGER_CODEX_NETWORK: 'full': levels among ask, edits, auto (full has no sandbox) (exit 4)

$ GET /tools
  claude {"installed": true, "sign_in": {"seen": false, "how": ""}}
  codex {"installed": true, "sign_in": {"seen": true, "how": "file"}}
  shell {"installed": true, "sign_in": {"seen": null, "how": ""}}

$ POST /sessions  codex, level auto, access open
  what the stand-in was started with:
    -c notify=["python3", "$REPO/manager/hook.py", "codex"]
    -a never
    -s workspace-write
    -c sandbox_workspace_write.network_access=true
    -c check_for_update_on_startup=false
    -c mcp_servers.docs.url="https://example.org/mcp"
    -c mcp_servers.docs.bearer_token_env_var="DOCS_TOKEN"
    -c mcp_servers.manager.command="python3"
    -c mcp_servers.manager.args=["$REPO/manager/mcp_agents.py"]
    -c mcp_servers.manager.env_vars=["MANAGER_SESSION", "MANAGER_SESSION_TOKEN", "MANAGER_PORT", "MANAGER_HOME"]
  the engine's MCP server, asked from inside it (list_sessions): answers, names this session
  not_applied:
   - the engine's refusal rules (keys, tokens, .env files) are Claude Code's: Codex does not get them; what holds it is its own sandbox and the user it runs as
   - edits and auto are the same for Codex: it never asks, inside its sandbox
   - Codex keeps .git read only inside its sandbox: a commit asks at the level ask, and fails at a level that never asks

$ POST /sessions  codex, level auto, access contained
  what the stand-in was started with:
    -c notify=["python3", "$REPO/manager/hook.py", "codex"]
    -a never
    -c permissions.manager={ filesystem = { ":minimal" = "read", ":tmpdir" = "write", ":slash_tmp" = "write", ":workspace_roots" = {"."="write"} }, network = { enabled = true } }
    -c default_permissions="manager"
    -c check_for_update_on_startup=false
    -c mcp_servers.docs.url="https://example.org/mcp"
    -c mcp_servers.docs.bearer_token_env_var="DOCS_TOKEN"
    -c mcp_servers.manager.command="python3"
    -c mcp_servers.manager.args=["$REPO/manager/mcp_agents.py"]
    -c mcp_servers.manager.env_vars=["MANAGER_SESSION", "MANAGER_SESSION_TOKEN", "MANAGER_PORT", "MANAGER_HOME"]
  the engine's MCP server, asked from inside it (list_sessions): answers, names this session
  not_applied:
   - the engine's refusal rules (keys, tokens, .env files) are Claude Code's: Codex does not get them; what holds it is its own sandbox and the user it runs as
   - edits and auto are the same for Codex: it never asks, inside its sandbox
   - Codex keeps .git read only inside its sandbox: a commit asks at the level ask, and fails at a level that never asks
   - contained, for Codex: its folder, the system's own programs and the temporary folder

$ the servers' file now holds a value (« headers »); POST /sessions  claude
  not_applied: ["the owner's servers: not given (docs: « headers » would hold a value: name the variable instead (env_vars, bearer_env))"]
  its servers: ['manager']
```

## Read in Codex's source, at the tag of 0.169.0

| What | Where (`codex-rs/`) |
|---|---|
| The variables an MCP server gets: `HOME`, `LOGNAME`, `PATH`, `SHELL`, `USER`, `LANG`, `LC_ALL`, `TERM`, `TMPDIR`, `TZ` and one of macOS; the others by `env_vars` | `rmcp-client/src/utils.rs`, `config/src/mcp_types.rs` |
| `sandbox_workspace_write.network_access`, false by default | `config/src/types.rs` |
| Permission profiles, `:minimal`, `:workspace_roots`; a `-s` option wins over `default_permissions` | `core/src/config/config_tests.rs`, `config/src/permission_config.rs` |
| `.git`, and the git folder a worktree points to, read only under a writable root | `protocol/src/permissions.rs` |
| Any `-c` option other than a feature keeps the session out of the shared background server | `tui/src/daemon_startup.rs` |
| Hooks from the command line are untrusted and open a review at start; the option that skips it covers a repository's hooks | `hooks/src/engine/discovery.rs`, `tui/src/startup_hooks_review.rs` |
| The approval box: its titles and its footer | `tui/src/bottom_pane/approval_overlay.rs` |

## Run with the real Codex: its sandbox, with the launch's own options

Codex 0.169.0 can run one command in its sandbox (`codex sandbox`), with no sign-in, no model and no session. The options
below are the ones a launch gives. Private folders under `/srv`, no network but the loopback one, an empty home.

**It found a fault in this loop's first version**: the sandbox starts the `codex` program again inside itself, and the
`contained` profile did not let it read that program, so no command could run. The engine now names the program's file alone, never its
folder: a program kept in a home must not open the home. Naming the folder gave the same results, line for line.

```text
codex-cli 0.169.0

## control, no sandbox
  starts at all                exit 0
  write in the folder          exit 0
  write in an extra folder     exit 0
  write outside                exit 0
  write in the home            exit 0
  read outside                 exit 0
  read in the home             exit 0
  write in /tmp                exit 0
  run python, git              exit 0
  network                      exit 0

## contained
   -c permissions.manager={ filesystem = { ":minimal" = "read", ":tmpdir" = "write", ":slash_tmp" = "write", ":workspace_roots" = {"."="write"}, "<codex's folder>/codex" = "read", "/srv/extra" = "write" }, network = { enabled = false } } -c default_permissions="manager"
  starts at all                exit 0    hello
  write in the folder          exit 0    x
  write in an extra folder     exit 0    ok
  write outside                exit 2    /bin/sh: 1: cannot create /srv/outside/new: Directory nonexistent   [on the disk: nothing]
  write in the home            exit 0       [on the disk: nothing]
  read outside                 exit 1    cat: /srv/outside/f: No such file or directory
  read in the home             exit 1    cat: /srv/home/f: No such file or directory
  write in /tmp                exit 0    ok
  run python, git              exit 0    1
git version 2.43.0
  network                      exit 1    PermissionError: [Errno 1] Operation not permitted
  commit in a plain clone      exit 128  fatal: Unable to create '/srv/main/.git/index.lock': Read-only file system

## contained, network named
   -c permissions.manager={ filesystem = { ":minimal" = "read", ":tmpdir" = "write", ":slash_tmp" = "write", ":workspace_roots" = {"."="write"}, "<codex's folder>/codex" = "read", "/srv/extra" = "write" }, network = { enabled = true } } -c default_permissions="manager"
  starts at all                exit 0    hello
  network                      exit 0    connected

## contained, a worktree, main's .git readable
   -c permissions.manager={ filesystem = { ":minimal" = "read", ":tmpdir" = "write", ":slash_tmp" = "write", ":workspace_roots" = {"."="write"}, "<codex's folder>/codex" = "read", "/srv/main/.git" = "read", "/srv/extra" = "write" }, network = { enabled = false } } -c default_permissions="manager"
  git log                      exit 0    03c8b7a a
  read main's .git             exit 0    ref: refs/heads/main
  commit                       exit 128  fatal: Unable to create '/srv/main/.git/worktrees/wt/index.lock': Read-only file system

## contained, a worktree, main's .git not named
   -c permissions.manager={ filesystem = { ":minimal" = "read", ":tmpdir" = "write", ":slash_tmp" = "write", ":workspace_roots" = {"."="write"}, "<codex's folder>/codex" = "read", "/srv/extra" = "write" }, network = { enabled = false } } -c default_permissions="manager"
  git log                      exit 128  fatal: not a git repository: /srv/main/.git/worktrees/wt
  read main's .git             exit 1    cat: /srv/main/.git/HEAD: No such file or directory

## open (workspace-write)
   -c sandbox_mode="workspace-write"
  starts at all                exit 0    hello
  write in the folder          exit 0    x
  write in an extra folder     exit 2    /bin/sh: 1: cannot create /srv/extra/in: Read-only file system
  write outside                exit 2    /bin/sh: 1: cannot create /srv/outside/new: Read-only file system   [on the disk: nothing]
  write in the home            exit 2    /bin/sh: 1: cannot create /srv/home/new: Read-only file system   [on the disk: nothing]
  read outside                 exit 0    outside
  read in the home             exit 0    home
  write in /tmp                exit 0    ok
  run python, git              exit 0    1
git version 2.43.0
  network                      exit 1    PermissionError: [Errno 1] Operation not permitted
  git log                      exit 0    03c8b7a a
  read main's .git             exit 0    ref: refs/heads/main
  commit                       exit 128  fatal: Unable to create '/srv/main/.git/worktrees/wt/index.lock': Read-only file system
  commit in a plain clone      exit 128  fatal: Unable to create '/srv/main/.git/index.lock': Read-only file system

## open, network named
   -c sandbox_mode="workspace-write" -c sandbox_workspace_write.network_access=true
  network                      exit 0    connected
```

In « write in the home », under `contained`, the shell says 0 and the file is not on the disk: the sandbox has a home of its
own that disappears. The machine is WSL2, with no `bwrap` of its own: Codex carried one.

## Not run

A real Codex session, a sign-in, a model call: the owner's. Whether the sandbox starts on another machine is that machine's
own question (it needs user namespaces). An npm install of Codex was not tried: its package folder is found by a test only. A script of one's own that starts Codex
from elsewhere is named in the session's record: `contained` may refuse every command there.
