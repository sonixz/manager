# Loop 013: OpenCode as a session

2026-12-28. **No real conversation was run**: no sign-in, no key, no prompt, no model call. The real program (2.6.7, from its npm
package) was started by the engine's own launch, with the network cut, up to its first screen. The rest was read in its source at
the tag `v2.6.7` (MIT), and copied into a stand-in for the tests.

## Read in the source

| What | Where (`packages/`) | Consequence here |
|---|---|---|
| Without `--standalone`, sessions share one background server | `cli/src/services/server-connection.ts` | each session has its own server |
| `OPENCODE_CONFIG_DIR` replaces the person's configuration folder; `OPENCODE_CONFIG` adds one file; `OPENCODE_CONFIG_CONTENT` comes above a repository's settings | `core/src/config.ts` | a folder for each session; the person's own file read below; the level in the last one |
| « Policies » go the other way: the first file loaded wins | `core/src/managed-policy.ts` | the engine's refusals are policies of the session's folder: a repository cannot lift one |
| A denied `experimental.tool.auto` asks each time, `--auto` or not | same | read only: a shell command is always asked |
| It asks no question about trusting a folder, and a repository's plugin is a program run at start | `core/src/config/plugin/source.ts` | a repository's settings are loaded only in a folder the engine made (`MANAGER_TOOL_TRUST`) |
| With no sign-in it offers its vendor's free hosted model | `core/src/plugin/provider/opencode.ts` | refused by a policy, unless `OPENCODE_API_KEY` is named for the session |
| An MCP program gets the whole environment; `{env:NAME}` is replaced when the settings are read | `core/src/mcp/stdio.ts`, `core/src/config/variable.ts` | names only, no value in a file |
| `--session <id>` goes back to a conversation, or makes it under that id | `cli/src/commands/handlers/default.ts` | one id for the life of the session |
| A repository's `AGENTS.md` is found apart from its settings | `cli/src/server-process.ts`, `core/src/config/plugin/instruction.ts` | it is read in every folder; the person's own `AGENTS.md` for OpenCode is not |
| Its events reach a plugin: a turn, a permission, a question, what an answer used | `schema/src/session-event.ts` | a small plugin written by the engine calls the hook and notes the usage |

## The launch

```text
env OPENCODE_CONFIG_DIR=<data>/sessions/<id>/opencode/config OPENCODE_CONFIG_CONTENT={…} OPENCODE_DISABLE_AUTOUPDATE=1
    [OPENCODE_CONFIG=<the person's own file>] [OPENCODE_CONFIG_PROJECT_DISABLE=1]
    opencode --standalone [--auto] --session ses_<id> [--prompt=<first message>]
```

The variables are on the command, not in tmux's own: a restart in the same terminal takes the new level.

## With the real program, 2.6.7

Started in tmux by the engine, loopback only, a throwaway home, no key, nothing typed, in a repository that tries to open
everything (its settings allow all, its policies too, and it brings a plugin).

| What | Result |
|---|---|
| The settings, as `opencode debug config` prints them | **run**: the engine's policies first, then the repository's (only in a folder the engine made), then the level |
| The default agent's permissions (`debug agents`) | **run**: the level comes after the repository's « allow all » |
| The repository's plugin | **run**: not executed in a folder the engine did not make; executed in one it made and trusts |
| The engine's plugin | **run**: loaded; the engine received « ready » |
| The engine's MCP server | **run**: the screen counts one server connected |
| The free model | **run**: before the refusal the screen offered « Big Pickle »; after it, « No provider selected » |
| A turn, a refusal really refused, a permission asked, resume, usage | **not run**: they need a model |

`opencode mcp list` answered « No MCP servers configured » with the same settings, in a server just started: not understood; the
screen of the session itself shows the server.

## Tests

264 tests: all passed without Textual (30 skipped). With Textual (7 skipped), one failed, the panel's narrow terminal test; run again alone it passed. It failed 5 times in 12 on 0.10.0 too. `test_codex_notify_and_terminal_activity` failed in two earlier runs: 3 times in 20 here, 3 in 20 on 0.10.0.

## Not run

A sign-in, a key, a prompt, a model call: the owner's.
