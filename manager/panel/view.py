"""What the panel shows, as plain data: the rows of the tree, the words for a state, a folder that fits. No interface
library here, so that this part is tested without the panel's extra."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

# The words of each state, short enough for a column of 11; the detail line says more.
STATE_MARKS = {
    "working": "● working",
    "approval": "◆ approval",
    "waiting": "◆ waiting",
    "wrapping": "◐ wrapping",
    "done": "✓ done",
    "idle": "○ idle",
    "exited": "✕ ended",
    "missing": "✕ missing",
    "archived": "· archived",
}
STATE_WORDS = {
    "working": "working",
    "approval": "waits for your OK (Enter approves it here; to refuse, k then Escape)",
    "waiting": "asks you something (type a line: key t)",
    "wrapping": "writing its summary",
    "done": "done: its turn is over",
    "idle": "ready",
    "exited": "its program has ended (r restarts it)",
    "missing": "its tmux session is gone (r makes it again)",
    "archived": "archived",
}
TOOL_LABELS = {"shell": "Shell", "claude": "Claude Code", "codex": "Codex", "gemini": "Gemini CLI", "opencode": "OpenCode"}


def tool_info(raw: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """GET /tools as {tool: {label, installed, install}}; an engine before 0.2.1 answered {tool: label} only."""
    out: dict[str, dict[str, Any]] = {}
    for key, v in raw.items():
        if isinstance(v, dict):
            out[str(key)] = {"label": str(v.get("label") or key), "installed": bool(v.get("installed", True)),
                             "install": str(v.get("install") or "")}  # fmt: skip
        else:
            out[str(key)] = {"label": str(v), "installed": True, "install": ""}
    return out


def tool_option(info: dict[str, Any]) -> str:
    return info["label"] + ("" if info["installed"] else " · not installed")


def state_mark(state: str, session: dict[str, Any] | None = None) -> str:
    """The state's mark in the list; an ended program shows its exit status when tmux kept it."""
    status = (session or {}).get("exit_status")
    if state == "exited" and isinstance(status, int):
        return f"✕ ended {status}"
    return STATE_MARKS.get(state, state)


# What the engine accepts (manager/sessions.py): the panel offers these, the engine still checks them.
LEVELS = [
    ("", "the group's level, or auto"),
    ("ask", "ask: asks before every change"),
    ("edits", "edits: edits files, asks for commands"),
    ("auto", "auto: the tool's own judgement"),
    ("full", "full: no question at all"),
    ("config", "config: your own settings of the tool"),
]
ACCESS = [
    ("", "the group's access, or open"),
    ("open", "open: any folder"),
    ("contained", "contained: its folder only"),
    ("readonly", "readonly: reads, never writes"),
]
KEYS = [
    ("Enter", "Enter: approve, confirm"),
    ("Escape", "Escape: refuse, interrupt"),
    ("Up", "Up"),
    ("Down", "Down"),
    ("Left", "Left"),
    ("Right", "Right"),
    ("Tab", "Tab"),
    ("BTab", "Shift+Tab: Claude Code's next mode"),
    ("y", "y"),
    ("n", "n"),
    ("1", "1"),
    ("2", "2"),
    ("3", "3"),
]

# Loop 002a: on a session's screen, these keys go straight to the session (Textual's name, the engine's name). All are
# in the engine's allowed list; Escape is not here (it goes back): k sends it.
PASSED_KEYS = [
    ("up", "Up"),
    ("down", "Down"),
    ("left", "Left"),
    ("right", "Right"),
    ("enter", "Enter"),
    ("tab", "Tab"),
    ("shift+tab", "BTab"),
    ("1", "1"),
    ("2", "2"),
    ("3", "3"),
]
VIEW_NOTE = (
    "A view, not its terminal: a attaches (Ctrl+B, D comes back) · t types a line",
    "Passed to it: ↑ ↓ ← → Enter Tab Shift+Tab 1 2 3 · k: Escape and other keys",
)
VIEW_NOTE_ENDED = ("A view of its last screen: its program has ended · r starts it again", "")

NAME_ROOM, STATE_ROOM, TOOL_ROOM = 26, 11, 11


@dataclass
class Row:
    key: str  # « g:<group> » or « s:<id> »
    depth: int
    group: str
    session: dict[str, Any] | None = None
    count: int = 0  # for a group row: how many sessions it holds


def tree_rows(tree: dict[str, Any]) -> list[Row]:
    """The tree as rows: the sessions without a group first, then each group with its sessions; inside a group, each
    session is followed by its children (a child whose parent is elsewhere starts a branch of its own)."""
    rows: list[Row] = []
    for g in tree.get("groups", []):
        name = str(g.get("name", ""))
        items = list(g.get("sessions", []))
        if name:
            rows.append(Row("g:" + name, 0, name, None, len(items)))
        rows.extend(_branches(name, items, 1 if name else 0))
    return rows


def _branches(group: str, items: list[dict[str, Any]], base: int) -> list[Row]:
    ids = {s["id"] for s in items}
    children: dict[str, list[dict[str, Any]]] = {}
    roots = []
    for s in items:
        parent = str(s.get("parent") or "")
        if parent and parent in ids and parent != s["id"]:
            children.setdefault(parent, []).append(s)
        else:
            roots.append(s)
    rows: list[Row] = []
    seen: set[str] = set()

    def walk(s: dict[str, Any], depth: int) -> None:
        if s["id"] in seen:  # a loop in the records: show each session once
            return
        seen.add(s["id"])
        rows.append(Row("s:" + s["id"], depth, group, s))
        for c in children.get(s["id"], []):
            walk(c, depth + 1)

    for s in roots:
        walk(s, base)
    for s in items:  # what a loop of parents left out
        if s["id"] not in seen:
            walk(s, base)
    return rows


def cut(text: str, room: int) -> str:
    return text if len(text) <= room else text[: max(0, room - 1)] + "…"


def name_cell(row: Row, room: int = NAME_ROOM) -> str:
    if row.session is None:
        return cut(f"▾ {row.group} ({row.count})", room)
    indent = "  " * row.depth
    mark = "└ " if row.depth > (1 if row.group else 0) else ""
    return cut(indent + mark + str(row.session.get("name", "")), room)


def folder(path: str, home: str | None = None) -> str:
    """A folder as a person reads it: the home folder as ~."""
    home = home if home is not None else os.path.expanduser("~")
    if home and home != "/" and (path == home or path.startswith(home.rstrip("/") + "/")):
        return "~" + path[len(home.rstrip("/")) :]
    return path


def shortened(path: str, room: int) -> str:
    """A path that fits in `room` characters: whole when it can, otherwise « … » and its end (the end is what tells one
    folder from another)."""
    if len(path) <= room:
        return path
    if room <= 1:
        return "…"[:room]
    return "…" + path[-(room - 1) :]


def whole_path(typed: str, here: str) -> str:
    """A folder typed in the new-session dialog: « ~ » and absolute paths as they are, a relative one taken from the
    folder the panel was opened in."""
    typed = typed.strip()
    if not typed:
        return here
    if typed.startswith("~") or os.path.isabs(typed):
        return typed
    return os.path.normpath(os.path.join(here, typed))


def number(n: float) -> str:
    return f"{int(n):,}".replace(",", " ")


def size(n: float) -> str:
    for unit, step in (("GB", 1 << 30), ("MB", 1 << 20), ("kB", 1 << 10)):
        if n >= step:
            return f"{n / step:.1f} {unit}"
    return f"{int(n)} B"


def host_line(host: dict[str, Any] | None, usage: dict[str, Any] | None, today: str) -> str:
    """One line of figures: memory in use, processor, what the sessions weigh, and tokens today when the agents'
    logs tell them. Empty parts are left out."""
    parts = []
    if host:
        m = host.get("memory") or {}
        if m.get("total"):
            parts.append(f"memory {size(m.get('used', 0))} of {size(m['total'])}")
        if isinstance(host.get("cpu"), (int, float)):
            parts.append(f"processor {host['cpu'] * 100:.0f} %")  # the engine gives a share, 0 to 1
        if host.get("sessions"):
            parts.append(f"sessions {size(host.get('sessions_bytes', 0))}")
    if usage is not None:
        day = next((d for d in usage.get("days", []) if d.get("day") == today), None)
        parts.append(f"tokens today {number(day['total'])}" if day else "tokens today 0")
    return " · ".join(parts)


# ---------------------------------------------------------------------- Loop 003: the narrow tree of the two panes
GLYPHS = {
    "working": "●",
    "approval": "◆",
    "waiting": "◆",
    "wrapping": "◐",
    "done": "✓",
    "idle": "○",
    "exited": "✕",
    "missing": "✕",
    "archived": "·",
}
TOOL_GLYPHS = {"claude": "✻", "codex": "◎", "gemini": "✦", "opencode": "▣", "shell": "❯"}  # as in Agent Manager GD (session_card.gd)
LEVEL_MARKS = {"ask": "?", "full": "!"}  # the two levels worth a glance: asks before every change, never asks
WAITING = ("approval", "waiting")


def session_state(s: dict[str, Any]) -> str:
    return str(s.get("activity") or s.get("state") or "")


def waiting_count(rows: list[Row]) -> int:
    return sum(1 for r in rows if r.session is not None and session_state(r.session) in WAITING)


def visible_rows(rows: list[Row], folded: set[str]) -> list[Row]:
    """The rows shown: a folded group keeps its own row and hides its sessions."""
    return [r for r in rows if r.session is None or not r.group or r.group not in folded]


def tree_line(row: Row, room: int, folded: bool = False, waiting: int = 0) -> str:
    """One row of the narrow tree: « ▾ Group 3 · 1⚑ » or « ● ✻ name ? »."""
    if row.session is None:
        tail = f" {row.count}" + (f" · {waiting}⚑" if waiting else "")
        return cut(f"{'▸' if folded else '▾'} {row.group}", max(4, room - len(tail))) + tail
    s = row.session
    depth = row.depth - (1 if row.group else 0)
    indent = "  " * (1 if row.group else 0) + ("  " * max(0, depth - 1) + "└ " if depth > 0 else "")
    head = f"{indent}{GLYPHS.get(session_state(s), '?')} {TOOL_GLYPHS.get(str(s.get('tool')), '·')} "
    mark = LEVEL_MARKS.get(str(s.get("level") or ""), "")
    tail = f" {mark}" if mark else ""
    return head + cut(str(s.get("name", "")), max(3, room - len(head) - len(tail))) + tail


def status_text(s: dict[str, Any] | None, waiting: int) -> str:
    """What the panel's tmux status line says beside the focus key."""
    out = []
    if s is not None:
        out.append(f"« {cut(str(s.get('name', '')), 24)} » {state_mark(session_state(s), s)}")
    if waiting:
        out.append(f"{waiting} waiting for you")
    return " · ".join(out)


def restart_question(s: dict[str, Any]) -> str:
    """Restart ends a running program: asked first (a stray r in the tree must not end an agent at work)."""
    return f"Restart « {s.get('name')} »? Its program ends and starts again, on a fresh conversation (u resumes one). y: restart · n: no"


def typing_note(name: str) -> str:
    """The status line, for a few seconds, when the panel itself gives a session the keys."""
    return f"Keys go to « {cut(name, 16)} » now"  # the line goes on with « Ctrl+Space to the tree »; 80 columns fit


def start_choice(rows: list[Row], last: str) -> dict[str, Any] | None:
    """The session that gets the keys when the panel opens, or None (the tree keeps them).

    The rule: someone who starts typing is never surprised. In a session, a stray key shows where it was typed and
    can be wiped out; in the tree, a letter is a command. So the keys go to a session when there is an obvious one: the
    one shown when the panel was last closed, else the only session there is; in both cases only when its program
    runs. With several sessions and none remembered, the tree keeps them, and says so."""
    sessions = [r.session for r in rows if r.session is not None]
    runs = [x for x in sessions if x.get("state") == "running" and x.get("activity") != "exited"]
    by_id = {str(x.get("id")): x for x in runs}
    if last in by_id:
        return by_id[last]
    if len(sessions) == 1 and runs:
        return runs[0]
    return None
