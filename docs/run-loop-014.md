# Loop 014: a session's branch is one the engine made

2026-12-28. **Stand-ins only**, in a real git repository and a real tmux: no real tool was started.

## What was already true

The engine makes the worktree and its branch (`am/<name>`), beside the repository. It has no field through which a caller could give
a tool more options, so there was nothing to refuse there. This loop adds the test for the four tools.

## What was wrong

A model's name is a word of the caller, and it sat bare on the launch line of Claude Code, Codex and Gemini CLI. It could start with
a dash: `--yolo` or `--worktree` was accepted, and a tool may read it as an option of its own, around the level the owner set. It
was found by reading, not tried with a real tool. It now starts with a letter or a digit, and is checked before anything is made. It
may also hold `/`, `:` and `@`: OpenCode names its models `provider/model`, which the engine refused until now.

The other words of a caller were read again: a first message is behind `--`, or behind `=`; a folder is an absolute path; a
conversation is one of the session's own.

## Run

| What | Result, for Claude Code, Codex, Gemini CLI and OpenCode |
|---|---|
| The folder and the branch the tool sees | the ones the engine made |
| Files the engine leaves in the branch before the tool works | none |
| The commit the stand-in makes | counted by the engine: one ahead, nothing uncommitted |
| The session ended without a merge | the worktree removed, the branch kept with its commit |
| Every level, new and resumed | no `--worktree`, no `--approve-for-me`, no `--dangerously-bypass-hook-trust` |
| Seven bad model names, with a worktree asked | refused; no record, no branch |

An agent can still run `git worktree` itself in a shell command: the engine does not know those.

## Tests

267 tests. Without Textual all passed (30 skipped). With Textual one failed (7 skipped): a timing test of the panel, the session made from the tree; run again it passed 11 times in 12, and it already failed 6 times in 12 on 0.10.0. The Codex timing test that failed now and then is corrected: it asked the state twice and judged the second answer; 20 passes in 20.
