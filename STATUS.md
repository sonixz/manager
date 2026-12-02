# STATUS · manAIger

Where the project stands, verified. Updated at the end of each loop. Last update: Loop 001, 2026-12-02.

## In one line

A first version: the engine of Agent Manager GD runs on its own from a fresh clone, with sessions in a tmux server
of its own, the local API, the agents' MCP server, and per-session tokens checked by the engine. No window yet: a
terminal panel is the next loop.

## Verified in Loop 001

| What | How it was verified |
|---|---|
| Clone to a running engine and a first session, from the README | [docs/validation-loop-001.md](docs/validation-loop-001.md): a fresh clone in a clean shell |
| `/health` without a token; 401 with a wrong or missing token | the validation run, and `tests/python/test_tokens.py` |
| A shell session started through the API runs in the engine's own tmux server; `tmux -L <socket> ls` and `attach` | the validation run |
| An agent stand-in lists, starts a child, writes to it, and is refused by the engine on a stranger | `tests/python/test_agents_mcp.py` (a real MCP process over stdio), `test_tokens.py` over HTTP, and the validation run with a session's own token |
| The full token is in no session's environment, start command, settings or MCP config | `test_tokens.py` reads them, for shell, Claude Code and Codex stand-ins |
| A session's token does not open the owner's routes (keys, level, permissions, stop, remove, attach, host, groups) | `test_tokens.py` |
| A `sessions.sqlite3` made by the source's own code at `bbd88a0` opens | `tests/python/test_store_compat.py` (SQL dump made by that code) |
| No default equals 8790, `agmgd` or `agent-manager-gd`; the default port is outside 8765 to 8789 | `tests/python/test_config.py` |
| A wrong setting, missing tmux or busy port stops the start with one line | `tests/python/test_cli.py` |
| No left-out module, Windows program, Fly.io or model API in the package | `tests/python/test_boundaries.py` | <!-- check-public: ok -->
| Nothing private in the tracked files, and in the public tree | `tools/check_public.py`, `tools/make_public.py` and their tests |

Tests: 100, offline, all pass on Python 3.12.3 and 3.13.15 (1 skipped: a real Claude Code run, only with
`MANAGER_TEST_CLAUDE_DIR`). Python 3.10 and 3.11 were not run on a machine of ours; CI has the four versions in its
matrix, and its first run will be the first proof for those two. Lint (`ruff check`), format check of the files
written here, `mypy`: clean.

## Tests carried from the source

225 tests in agent-manager-gd at `bbd88a0`; 70 of them cover the kept parts; 66 kept (some adapted to the cut, the
rename and the tokens), 4 left out; 155 not carried because their module was not carried.

| Left out | Reason |
|---|---|
| `test_engine`: `test_a_question_clears_when_the_agent_works_again` | covers the orchestrator's questions (ask_owner), left out |
| `test_agents_mcp`: the three tests of the orchestrator's MCP tools | the orchestrator is left out |
| `test_brain` (7) | the Brain link; rewritten with the Brain in a later loop (proposed: Loop 003) |
| `test_repos` (25), `test_experts` (13), `test_mcp_catalog` (7), `test_keys_voice` (7), `test_vault` (6), `test_github` (5) | parts kept for later loops, not in this cut |
| `test_sandboxes` (40), `test_sandbox_carrier` (20), `test_relay` (17), `test_setup_install` (5), `test_voice_commands` (3) | parts that stay in Agent Manager GD |

## Known limits

- A session's program runs as the same user and could still read `runtime/api_token` from the data folder; Claude
  Code sessions get deny rules on it, Codex and shell sessions get none.
- Whether Codex passes the session's environment (and so `MANAGER_SESSION_TOKEN`) to the MCP servers it starts was
  not tried: no real agent ran in this loop.
- One carried test (`test_host_history`, real history) depends on the clock: it failed once in six runs on our
  machine, and once in four runs on Python 3.13 in a second check, and passed on the next run each time. It is not
  fixed yet.
- Another carried test, `test_engine`'s `test_a_conversation_is_marked_seen_once_a_minute_not_at_every_refresh`,
  failed once in eight runs of the whole suite on Python 3.12, and passed alone twelve times in a row. Its cause is
  not known yet; it measures time too.
- A third test failed once in a full run on Python 3.13 during the piloting session's check (`test_cli`: the engine
  starts and answers `/health`); it passed six times alone. Its wait now uses a monotonic clock; the cause is not proven.
- The carried modules are not type-checked (`mypy` ignores them for now).
