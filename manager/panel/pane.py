"""The session pane of the panel (Loop 003): `python -m manager.panel.pane`, run by tmux in the right pane.

It attaches to the session the tree selected (a nested client of the engine's tmux server, TMUX unset for it only), so
the pane is that session's real terminal. When the attach ends (the session was stopped or removed, or the person
detached with Ctrl+B D) it says so and waits: a new selection in the tree, or Enter here, attaches again. It ends when
the panel session is gone. Standard library only; every tmux command names the engine's socket (layout.tmux_argv).
"""

from __future__ import annotations

import os
import select
import subprocess
import sys
import time

from ..tmux import Tmux
from .layout import FOCUS_WORDS, Layout, tmux_argv

POLL_S = 0.15


def say(*lines: str) -> None:
    out = "\x1b[2J\x1b[H\x1b[?25l" + "\r\n".join(lines) + "\r\n"
    sys.stdout.write(out)
    sys.stdout.flush()


def quiet(fd: int) -> list | None:
    """No echo, no line editing, while the pane waits (a key typed then must not show)."""
    try:
        import termios

        old = termios.tcgetattr(fd)
        new = termios.tcgetattr(fd)
        new[3] &= ~(termios.ECHO | termios.ICANON)
        termios.tcsetattr(fd, termios.TCSANOW, new)
        return old
    except Exception:
        return None


def restore(fd: int, old: list | None) -> None:
    if old is not None:
        import termios

        termios.tcsetattr(fd, termios.TCSANOW, old)


def read_keys(fd: int, wait: float) -> bytes:
    try:
        ready, _, _ = select.select([fd], [], [], wait)
        return os.read(fd, 1024) if ready else b""
    except (OSError, ValueError):
        time.sleep(wait)
        return b""


def waiting_words(label: str, gone: bool) -> tuple[str, ...]:
    if not label:
        return ("", "  No session shown.", "", f"  {FOCUS_WORDS}: to the tree, then choose one with ↑ ↓.")
    if gone:
        return ("", f"  « {label} » has stopped: its tmux session is gone.", "",
                f"  {FOCUS_WORDS}: to the tree (r starts it again there).")  # fmt: skip
    return ("", f"  « {label} » is no longer shown here (detached).", "",
            f"  Enter: show it again · {FOCUS_WORDS}: to the tree.")  # fmt: skip


def run(layout: Layout) -> int:
    tmux = layout.tmux
    fd = sys.stdin.fileno()
    old = quiet(fd)
    env = {k: v for k, v in tmux.env.items() if k != "TMUX"}
    last: tuple[str, str] | None = None
    again = False
    try:
        while True:
            if not layout.exists():
                return 0
            target, label, nudge = layout.option("@mgr_target"), layout.option("@mgr_label"), layout.option("@mgr_nudge")
            if (target, nudge) != last or again:
                last, again = (target, nudge), False
                if target and layout.ok("has-session", "-t", f"={target}"):
                    restore(fd, old)
                    subprocess.run(tmux_argv(tmux, "attach-session", "-t", f"={target}"), env=env, check=False)
                    old = quiet(fd)
                    if not layout.exists():
                        return 0
                    # what was shown at the end (the tree may have moved the client meanwhile)
                    target, label = layout.option("@mgr_target"), layout.option("@mgr_label")
                    last = (target, layout.option("@mgr_nudge"))
                    say(*waiting_words(label or target, not layout.ok("has-session", "-t", f"={target}")))
                else:
                    say(*waiting_words(label or target, bool(target)))
            keys = read_keys(fd, POLL_S)
            if b"\r" in keys or b"\n" in keys:  # Enter: attach again
                again = True
    finally:
        restore(fd, old)


def main() -> int:
    name = os.environ.get("MANAGER_PANEL_SESSION", "")
    socket = os.environ.get("MANAGER_TMUX_SOCKET", "")
    if not name or not socket:
        print("manager.panel.pane: run by `manager panel`, not by hand")
        return 2
    return run(Layout(Tmux(socket), name))


if __name__ == "__main__":
    sys.exit(main())
