# Loop 015: OpenCode's note, the tools' sign-ins, and Antigravity CLI tried once

2026-12-28.

## OpenCode reads the person's note

A session has a settings folder of its own, so the person's `AGENTS.md` for OpenCode was not read. It is now linked there, as Gemini
CLI's `GEMINI.md` is. The person's folder is `OPENCODE_CONFIG_DIR` of the engine's environment, else `~/.config/opencode`. Tested with
a stand-in. That the tool reads a file of that name there is read in its source (`core/src/config/plugin/instruction.ts`), not seen.

## No agent opens a sign-in

The files the tools keep their sign-ins in (Claude Code's `.credentials.json`, Codex's `auth.json`, OpenCode's database) are now among
the paths no agent reads or changes. The rule holds the file tools of Claude Code, Gemini CLI and OpenCode. It does not hold a shell
command, nor Codex, which takes no such rule. The real OpenCode 2.6.7 started with these rules, network cut.

## Antigravity CLI 1.6.4, the real program, once

**Verdict: not compatible yet.** By a Gemini key given by its name it may become so; by a Google account it needs a keyring.

Loopback only, a throwaway home, no key, no sign-in, nothing typed but the keys that quit. `/run` was an empty folder, no socket was in
reach, and the trial checked it from inside before the start.

| What | Result |
|---|---|
| Started as it is | **run**: « You are currently not signed in », with two ways: Google, or an enterprise SSO. It says nothing of the missing keyring at that screen |
| `login --status` | **run**: exit 1, « not signed in » |
| Started with `modelProvider: gemini` in `--settings` | **run**: it stops and asks for `GEMINI_API_KEY`: the per-session settings are read, and no account is asked for |
| Files of the home, `~/.gemini/config` | **run**: the MCP server started before any sign-in; one hooks file loaded |
| Files of the project, `.agents/` | **run**: its server did not start and its hooks were not loaded before the sign-in |
| A hook that fires, a turn, a key that works | **not run** |

What stands in the way of an adapter, beside the sign-in: hooks and servers are read in one folder for all the sessions of a user, with
no variable to move it (none is documented, none was found in the program); no event says a permission is asked; the engine cannot
choose the conversation's id. A shared hooks file that finds its session in the environment may do: not tried.

## Tests

268 tests: all passed without Textual (30 skipped) and with it (7 skipped).
