# Loop 012: Gemini CLI as a session

2026-12-28. **No real Gemini CLI session was run**: no sign-in, no prompt, no model call. The real program was run for its
version and its help only (0.74.1, from its npm package, no network, an empty home). What it does with what the engine gives it
was read in that package, whose code and documentation are open (Apache 2.0), and copied into a stand-in for the tests.

## Read in the package

| What | Consequence here |
|---|---|
| The per-launch settings file (`GEMINI_CLI_SYSTEM_SETTINGS_PATH`) is ignored unless root owns it and every folder above it | it is the administrator's; the engine does not get around it: each session has a home of its own (`GEMINI_CLI_HOME`) |
| A setting's `${NAME}` is replaced from the environment when the file is read | a key is a name in the file, never a value |
| A program of an MCP server does not get the variables whose name says token, key, secret… unless the server's own entry names them | the engine's server names the ones it needs |
| MCP programs are refused in a folder that is not trusted; trust also loads the repository's own settings and hooks | trust is skipped only in a folder the engine made (`MANAGER_TOOL_TRUST`), as for Claude Code; elsewhere the tool asks, and the answers are kept for all sessions |
| `--admin-policy` takes a policy file; it is ignored when `/etc/gemini-cli/policies` has one | the refusal paths, git rights, read only; the record says it when the machine has its own |
| A policy pattern with a group followed by a repeat sign is dropped, with a warning | the patterns have none; a test makes the same check |
| Searches open files without naming them | the same names go in an ignore file the settings name |
| Hooks: a session's start and end, a prompt, a tool, a permission asked, the end of a turn | the states, an approval included |
| An Enter within 30 ms of the last key is a new line, in a terminal without the extended keyboard protocol | the engine waits 0.15 s before Enter |
| `--session-id` chooses the conversation's id, `--resume` goes back to it, nothing continues a copy | resume works; a fork is refused, with the reason |
| Conversation files hold each answer again as it grows, under one id; « input » includes what the cache gave | usage counts the last record of each answer, the cache apart |

## The launch

```text
gemini --approval-mode auto_edit --admin-policy <data>/sessions/<id>/gemini/policy.toml
       [--include-directories <folder>] [--skip-trust] [--model <name>]
       --session-id <uuid> | --resume <uuid>   [--prompt-interactive=<first message>]
```

Files of a session, folder 0700, files 0600, written again at each launch: `.gemini/settings.json`, `policy.toml`, `ignore`.

## With the stand-in

It reads its settings as the tool does, hides from its servers the variables the tool hides, calls the hooks it was given and
writes a conversation file. In a real tmux, against a real engine: the engine's MCP server answered `list_sessions` in the
session's name; the states went to « approval » with the question; a resume came back to the same conversation; no token was
found in the three files. The policy's patterns were checked with Python's expressions, written so that RE2 reads them the same.

## Not run

A real session, a sign-in, a model call: the owner's. So these are not known: that the real tool accepts the policy file as
written, the exact order of its hooks, its trust question's place at start. A real session is the next proof.
