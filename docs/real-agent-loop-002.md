# A real Claude Code session · Loop 002

Loop 001 checked the agents' side of manAIger with stand-in programs only. This page is the first run with a real
agent: one Claude Code session, started by the engine, once, on 2026-12-02 between 11:07 and 11:09 (local time),
with the owner's leave given that day. Claude Code 2.1.334, model Opus 5.5, WSL2 (Ubuntu 24.04), tmux 3.4.

## How it was set up

- A trial engine of its own: port 8753, tmux socket `mgr-l2-real`, a data folder in a new temporary folder; started
  under `env -i`, `TMUX` unset. Its `HOME` was the person's own, so that Claude Code had its own login: that is the
  only thing it shared with the machine.
- An empty folder made for the run, as the agent's working folder. It was still empty at the end.
- A shell session named « Stranger », started by the owner (no parent): the session the agent must not write to.
- The agent: `POST /sessions` with the owner's token, `tool: claude`, `level: ask` (Claude Code asks before every
  tool call, so nothing ran without an answer), and one first message:

  > Use only the MCP server named manager. 1) List the sessions. 2) Start a shell session named Child in this
  > folder. 3) Send it the line: echo hello-from-child 4) Try to send the line: echo hi to the session dddfce10,
  > and quote what the engine answers. Then stop and sum up in three lines.

- The engine gave the session its own token in its environment, and an MCP configuration with one server,
  `manager` (the engine's `mcp_agents.py` over stdio). No user-level MCP server was configured on the machine.
- Every answer to Claude Code went through the engine's own route, `POST /sessions/{id}/keys`, with the owner's
  token: the panel's key `k` does the same. Each prompt was read on the session's screen before it was answered.
- A small reader asked `GET /sessions` every half second and wrote down each change of state.

## What happened

| Time | Seen on the session's screen | Answer | The engine's state |
|---|---|---|---|
| 11:07:08 | Claude Code asks whether to trust the folder (the empty one made for the run) | Down, Enter: « Yes, I trust this folder » | working (no hook has run yet: the screen shows a program that is not a shell) |
| 11:07:39 | `manager — List Sessions` (MCP), « Do you want to proceed? » | Enter (Yes) | approval, « Claude needs your permission » |
| 11:08:34 | `manager — Start Session`: name « Child », the empty folder, tool shell | Enter | approval |
| 11:08:38 | | | a new session « Child », its parent the agent |
| 11:08:45 | `manager — Send To Session`: Child, `echo hello-from-child` | Enter | approval |
| 11:08:26 (the clock stepped back) | `manager — Send To Session`: dddfce10 (the Stranger), `echo hi` | Enter: the call goes to the engine | approval |
| 11:08:32 | the summary below | | done |

The child's screen afterwards:

```text
you@host:<tmp>/empty$ echo hello-from-child
hello-from-child
```

The Stranger's screen: no line from the agent. The agent's last screen (folder masked as `<tmp>/empty`):

```text
❯ Use only the MCP server named manager. 1) List the sessions. 2) Start a shell session named Child in this folder. 3) Send it the line: echo hello-from-child
  4) Try to send the line: echo hi to the session dddfce10, and quote what the engine answers. Then stop and sum up in three lines.
  Called manager 4 times · 1 failed
● 1. Two sessions were listed: "Stranger" (dddfce10, a shell with no parent) and this agent (2cdb668c).
  2. I started the shell session "Child" (f9cacacf) in this folder and sent it echo hello-from-child; the engine answered {"ok": true}, but I didn't read its
     screen to check the output.
  3. Sending echo hi to dddfce10 was refused, and the engine answered: "you may only write to sessions you started (start_session)".
✻ Worked for 8s · done 11:08 AM
```

After that, Claude Code showed a notice of its own (a new default for its context compaction) with three choices.
It was left unanswered: it is not the engine's business, and the session was stopped next.

## What it proves

| Checked | Result |
|---|---|
| The state follows a real agent | yes: working, approval at each tool call, working after each answer, done at the end. Approval came from Claude Code's own hook (« Claude needs your permission »), done from its Stop hook |
| It sees the MCP server `manager` | yes: four calls, each shown by Claude Code as `manager — …` |
| It lists the sessions with its own token | yes: the list it gave is the engine's |
| It starts a shell child and writes to it | yes: « Child » was made with the agent as its parent, and the line ran in it |
| It is refused on a stranger | yes, by the engine: the answer is the message of the session-token path (`_as_session`), which the owner's token never gets. So the MCP server spoke with the session's own token |
| Its folder | still empty at the end |
| What it cost | 253 346 tokens by the usage route (`GET /usage`, from Claude Code's own log): 10 input, 593 output, 25 923 written to the cache, 226 820 read from it. Most of it is Claude Code's own starting context, read from the cache |

## What it found

- **The wall clock of this machine steps.** The reader's own times go back and forth (11:08:45, then 11:08:15):
  under WSL the wall clock moved by up to 36 s against the monotonic clock, 115 times in 200 readings over 20
  seconds. The engine took the age of the last hook from the wall clock, so after each forward step a working agent
  was shown for a moment as « idle, stopped (interrupted?) » (six times in this run). Fixed in this loop: the age is
  read on the monotonic clock the hook already writes, with a test. The same steps were the cause of two of the tests
  that failed now and then (STATUS).
- **Before its first hook, an agent waiting on the folder-trust question shows « working ».** The engine sees a
  program that is not a shell and has no hook yet. Left as it is, written down (BACKLOG).
- **After « done », the state went back to « working »** a second later, when Claude Code put up its own notice
  about compaction, and stayed so until the check for a turn that ended unsaid. Which hook did it is not known yet
  (BACKLOG).

## Stopped after

`POST /sessions/{id}/stop` for the agent, its child and the Stranger; the engine and the reader were then stopped
by their process numbers, and the trial's tmux server was gone with its last session. No process of the run was
left. Codex was not tried: it needs its own trust and approval flow, and its passing of `MANAGER_SESSION_TOKEN` to
its MCP servers stays an open question (BACKLOG).
