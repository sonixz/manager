# Loop 012: Gemini CLI as a session

2026-12-28. **No real conversation was run**: no sign-in, no key, no prompt, no model call. The real program (0.74.1, from its npm
package) was started by the engine's own launch, with the network cut, up to its first question. The rest was read in that
package, whose code and documentation are open (Apache 2.0), and copied into a stand-in for the tests.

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

## With the real program, 0.74.1

Started in tmux by the engine, loopback only, a throwaway home, no key in the environment, nothing typed.

| What | Result |
|---|---|
| The policy file as the engine writes it | **run**: loaded, no message |
| The same file with one rule in the first version's form | **run**: « [ADMIN] Policy file error in policy.toml: Unsafe regex pattern (potential ReDoS) » on the screen, twice. So the silence above means something |
| The settings and the linked `GEMINI.md` | **run**: no message; the conversation's file is made in the session's own home |
| The start hook | **run**: the engine received it, with the conversation's id the engine had chosen |
| A folder it has not seen | **run**: it asks « Do you trust the files in this folder? » and calls no hook; the engine now says the session waits, with the question |
| `--skip-trust`, no key | **run**: it asks how to sign in; the engine says so too |
| `gemini mcp list` in the session's home, folder trusted | **run**: « manager … Connected »; untrusted: « Disabled » |
| The other hooks, a refusal really refused, the ignore file, resume, usage | **not run**: they need a turn |

A trusted folder: the repository's own `.gemini/settings.json` and its hooks apply, above the session's settings; only the policy
file stays above them. There is no setting that keeps a project's hooks off: `hooksConfig.disabled` takes them by name, one by
one. The session's record says it.

## Not run

A sign-in, a key, a prompt, a model call: the owner's. A whole turn with the real tool is the next proof.
