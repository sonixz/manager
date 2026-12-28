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

## Not run

A real Codex session, a sign-in, a model call: the owner's. So what the real program does with the `contained` profile, and
whether its sandbox starts on a given machine, are not known from this loop.
