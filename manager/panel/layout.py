"""The panel's two panes, in tmux (Loop 003).

`manager panel` makes a session of its own on the engine's tmux server, named `panel-<pid>` (never `am_`, so the engine
never lists it): on the left a narrow pane runs the tree (Textual), on the right a pane runs `manager.panel.pane`, which
attaches to the selected session, a nested tmux client of the same server. The person's terminal attaches to the panel
session. Its key table is the panel's own: Ctrl+Space moves the focus between the panes, every other key reaches the
pane in focus, so in the session pane everything typed reaches the agent.

Every tmux command here goes through `Tmux.run` (which always names the engine's socket, `-L`) or `tmux_argv` (the
same, for a client that attaches); a test records them all. Standard library only.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from typing import Any

from .. import engine
from ..tmux import CONF, Tmux

PANEL_PREFIX = "panel-"
TABLE = "mgrpanel"  # the panel session's key table: no prefix, Ctrl+Space and the mouse, nothing else
TREE_WIDTH = 30
FOCUS_KEY = "C-Space"
FOCUS_WORDS = "Ctrl+Space"
SCHEMES = ("http://", "https://")  # the only links opened (as agent-manager by wainmann does)
URL = re.compile(r"https?://[^\s<>\"'`│┃|]+")
URL_CHARS = re.compile(r"^[A-Za-z0-9\-._~:/?#\[\]@!$&()*+,;=%]+")

# the status line of the panel session: always the focus key, where the focus is, and what the tree said
STATUS_LEFT = " manAIger "
STATUS_RIGHT = (
    "#{@mgr_status}  #[reverse] " + FOCUS_WORDS + " #[noreverse] "
    "#{?#{==:#{pane_index},0},to the session,to the tree} · #{?#{==:#{pane_index},0},? keys · q quits,Ctrl+B is tmux's} "
)
BORDER = "#{?#{==:#{pane_index},0}, Sessions , #{?#{@mgr_label},#{@mgr_label},no session} }"


def tmux_argv(tmux: Tmux, *args: str) -> list[str]:
    """A tmux command line on the engine's server: its socket and its configuration, always."""
    return [tmux.binary, "-L", tmux.socket, "-f", CONF, *args]


def engine_tmux(home: str, socket: str) -> Tmux:
    """The engine's tmux server, as its record says (the socket and TMUX_TMPDIR it started with); else the settings."""
    rec = engine.read_record(home) or {}
    return Tmux(str(rec.get("tmux_socket") or socket), tmpdir=str(rec.get("tmux_tmpdir") or "") or None)


def _q(s: str) -> str:
    return "'" + s.replace("'", "'\\''") + "'"


class Layout:
    """One panel session: what the tree pane asks of tmux."""

    def __init__(self, tmux: Tmux, name: str) -> None:
        if not name.startswith(PANEL_PREFIX):
            raise ValueError("a panel session is named panel-…")
        self.tmux, self.name = tmux, name
        self.tree_pane, self.session_pane = f"={name}:0.0", f"={name}:0.1"
        self.target = f"={name}:"  # the session as a target of set-option, show-options, display (exact name)

    # ------------------------------------------------------------------ making it
    def build(self, tree: list[str], pane: list[str], env: dict[str, str], width: int = 160, height: int = 48) -> None:
        t = self.target
        e: list[str] = []
        for k, v in env.items():
            e += ["-e", f"{k}={v}"]
        cmd = " ".join(_q(c) for c in tree)
        options = {
            "key-table": TABLE,
            "prefix": "None",
            "prefix2": "None",
            "mouse": "on",
            "status": "on",
            "status-position": "bottom",
            "status-style": "bg=colour238,fg=colour252",
            "status-left": STATUS_LEFT,
            "status-left-length": "12",
            "window-status-format": "",
            "window-status-current-format": "",
            "status-right": STATUS_RIGHT,
            "status-right-length": "160",
            "pane-border-status": "top",
            "pane-border-format": BORDER,
            "pane-active-border-style": "fg=colour114",
            "@mgr_nudge": "0",
        }
        chain: list[str] = ["start-server", ";", "set-option", "-g", "remain-on-exit", "on", ";",
                            "new-session", "-d", "-s", self.name, "-x", str(width), "-y", str(height), *e, cmd]  # fmt: skip
        for k, v in options.items():
            chain += [";", "set-option", "-t", t, k, v]
        chain += [";", "split-window", "-h", "-d", "-t", self.tree_pane, "-l", str(max(10, width - TREE_WIDTH - 1)), *e,
                  " ".join(_q(c) for c in pane)]  # fmt: skip
        # the tree keeps its width when the terminal is resized (unless the session pane is shown alone)
        chain += [";", "set-hook", "-t", t, "client-resized",
                  f"if-shell -F '#{{window_zoomed_flag}}' '' 'resize-pane -t {self.tree_pane} -x {TREE_WIDTH}'"]  # fmt: skip
        self.tmux.run(*chain, path=env.get("PATH"))
        self.bind_keys()

    def bind_keys(self) -> None:
        """The panel's key table (server-wide, but only a client whose session uses it reads it: the engine's sessions
        keep tmux's own). Ctrl+Space: the other pane, or the tree back when the session pane is shown alone."""
        chain = ["bind-key", "-T", TABLE, FOCUS_KEY, "if-shell", "-F", "#{window_zoomed_flag}",
                 "resize-pane -Z ; select-pane -t :.0", "select-pane -t :.+"]  # fmt: skip
        mouse = [("MouseDown1Pane", "select-pane -t = ; send-keys -M -t ="), ("MouseDown1Border", "select-pane -t =")]
        for k in ("MouseDrag1Pane", "MouseDragEnd1Pane", "MouseUp1Pane", "WheelUpPane", "WheelDownPane",
                  "MouseDown2Pane", "MouseDown3Pane", "DoubleClick1Pane", "TripleClick1Pane"):  # fmt: skip
            mouse.append((k, "send-keys -M -t ="))
        for key, command in mouse:
            chain += [";", "bind-key", "-T", TABLE, key, command]
        self.tmux.run(*chain)

    def attach_argv(self) -> list[str]:
        """What the person's terminal runs: attach, and from then on the panel session ends when its last client goes
        (the terminal closed). Set at attach: set before, a session nobody attached yet would end at once."""
        return tmux_argv(self.tmux, "attach-session", "-t", f"={self.name}", ";", "set-option", "-t", self.target,
                         "destroy-unattached", "on")  # fmt: skip

    def ok(self, *args: str) -> bool:
        """A tmux command on the engine's server, and whether it worked."""
        out = subprocess.run(tmux_argv(self.tmux, *args), env=self.tmux.env, capture_output=True, timeout=10)
        return out.returncode == 0

    def exists(self) -> bool:
        return self.ok("has-session", "-t", f"={self.name}")

    def destroy(self) -> None:
        """Ends the panel session only (its two panes); the engine's sessions are not touched."""
        self.tmux.run("kill-session", "-t", f"={self.name}", check=False)

    # ------------------------------------------------------------------ what the tree does
    def show(self, tmux_name: str, label: str) -> None:
        """The session pane shows `tmux_name`: the nested client moves to it at once when it is attached; otherwise the
        pane's program sees the new target and attaches."""
        t = self.target
        nudge = self.option("@mgr_nudge")
        n = str(int(nudge) + 1) if nudge.isdigit() else "1"
        self.tmux.run("set-option", "-t", t, "@mgr_target", tmux_name, ";", "set-option", "-t", t, "@mgr_label", label,
                      ";", "set-option", "-t", t, "@mgr_nudge", n)  # fmt: skip
        tty = self.tmux.run("display-message", "-p", "-t", self.session_pane, "#{pane_tty}", check=False).strip()
        if not tty or not tmux_name:
            return
        clients = self.tmux.run("list-clients", "-F", "#{client_tty}", check=False).split()
        if tty in clients:
            self.tmux.run("switch-client", "-c", tty, "-t", f"={tmux_name}", check=False)

    def option(self, key: str) -> str:
        return self.tmux.run("show-options", "-v", "-q", "-t", self.target, key, check=False).strip()

    def set_status(self, text: str) -> None:
        self.tmux.run("set-option", "-t", self.target, "@mgr_status", text.replace("#", "##"), check=False)

    def zoomed(self) -> bool:
        return self.tmux.run("display-message", "-p", "-t", self.tree_pane, "#{window_zoomed_flag}", check=False).strip() == "1"

    def focused(self) -> str:
        """« tree » or « session »: the pane in focus."""
        out = self.tmux.run("display-message", "-p", "-t", self.target, "#{pane_index}", check=False).strip()
        return "session" if out == "1" else "tree"

    def focus_session(self) -> None:
        if self.zoomed():
            self.tmux.run("resize-pane", "-Z", "-t", self.tree_pane, check=False)
        self.tmux.run("select-pane", "-t", self.session_pane, check=False)

    def focus_tree(self) -> None:
        if self.zoomed():
            self.tmux.run("resize-pane", "-Z", "-t", self.tree_pane, check=False)
        self.tmux.run("select-pane", "-t", self.tree_pane, check=False)

    def hide_tree(self) -> None:
        """The session pane alone, the whole width (a narrow terminal); Ctrl+Space brings the tree back."""
        self.tmux.run("select-pane", "-t", self.session_pane, ";", "resize-pane", "-Z", "-t", self.session_pane, check=False)

    def tree_wide(self, on: bool) -> None:
        """A dialog of the tree takes the whole window while it is open."""
        if on and not self.zoomed():
            self.tmux.run("select-pane", "-t", self.tree_pane, ";", "resize-pane", "-Z", "-t", self.tree_pane, check=False)
        elif not on and self.zoomed():
            self.tmux.run("resize-pane", "-Z", "-t", self.tree_pane, check=False)

    # ------------------------------------------------------------------ links
    def links(self, tmux_name: str) -> list[str]:
        """The links on a session's screen and its recent history, the newest first."""
        width = self.tmux.run("display-message", "-p", "-t", f"={tmux_name}:", "#{pane_width}", check=False).strip()
        text = self.tmux.run("capture-pane", "-p", "-J", "-S", "-300", "-t", f"={tmux_name}:", check=False)
        return find_links(text, int(width) if width.isdigit() else 0)

    def copy(self, url: str, home: str) -> list[str]:
        """Copies a link every way there is here; says which worked."""
        done = []
        if self.ok("set-buffer", "-w", "--", url):
            done.append("the tmux buffer and the terminal's clipboard (OSC 52)")
        clip = shutil.which("clip.exe")
        if clip:
            try:
                subprocess.run([clip], input=url.encode("utf-16-le"), timeout=5, check=True, capture_output=True)
                done.append("the Windows clipboard")
            except (OSError, subprocess.SubprocessError):
                pass
        path = link_file(home)
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(url + "\n")
            done.append("runtime/link.txt in the data folder")
        except OSError:
            pass
        return done


def link_file(home: str) -> str:
    return os.path.join(home, "runtime", "link.txt")


def find_links(text: str, width: int = 0) -> list[str]:
    """Links in a screen's text: tmux joins the lines it wrapped itself (-J); a link that a program cut at the right
    edge (its own wrap) is followed onto the next line. Only http and https; the newest first, each once."""
    lines = text.splitlines()
    found: list[str] = []
    for i, line in enumerate(lines):
        for m in URL.finditer(line):
            url, j, cur, end = m.group(0), i, line, m.end()
            # cut at the right edge: the line is full up to the link's end, and the next line goes on with URL text
            # (a line tmux joined is longer than the width: what counts is where its last row ends)
            while (
                width and end == len(cur.rstrip()) and end >= width - 1 and end % width in (0, width - 1) and j + 1 < len(lines)
            ):
                nxt = lines[j + 1]
                rest = nxt.lstrip()
                more = URL_CHARS.match(rest)
                if not more:
                    break
                url += more.group(0)
                j, cur, end = j + 1, nxt, len(nxt) - len(rest) + more.end()
            url = url.rstrip(".,;:!?'\"")
            while url.endswith(")") and url.count(")") > url.count("("):
                url = url[:-1]
            if url.startswith(SCHEMES) and len(url) > len("https://"):
                found.append(url)
    out: list[str] = []
    for url in reversed(found):
        if url not in out:
            out.append(url)
    return out


def opener() -> list[str] | None:
    """How this system opens a link in a browser, if it has a way: wslview (WSL), xdg-open (Linux desktop)."""
    for prog in ("wslview", "xdg-open"):
        found = shutil.which(prog)
        if found:
            return [found]
    return None


def open_link(url: str) -> bool:
    if not url.startswith(SCHEMES) or any(c in url for c in " \t\r\n\x1b"):
        return False
    how = opener()
    if not how:
        return False
    subprocess.Popen([*how, url], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)  # fmt: skip
    return True


def panel_env(home: str, port: int, tmux: Tmux, name: str) -> dict[str, str]:
    """The environment of the panel's two panes: the panel's own data folder, port and tmux server."""
    env = {
        "MANAGER_HOME": home,
        "MANAGER_PORT": str(port),
        "MANAGER_TMUX_SOCKET": tmux.socket,
        "MANAGER_PANEL_SESSION": name,
        "PYTHONPATH": engine.PACKAGE_PARENT + (os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else ""),
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
    }
    if tmux.env.get("TMUX_TMPDIR"):
        env["TMUX_TMPDIR"] = tmux.env["TMUX_TMPDIR"]
    for k in ("LANG", "LC_ALL", "COLORTERM"):
        if os.environ.get(k):
            env[k] = os.environ[k]
    return env


def commands() -> tuple[list[str], list[str]]:
    """The programs of the two panes: the tree, and the session pane's attach loop."""
    return [sys.executable, "-m", "manager", "panel"], [sys.executable, "-m", "manager.panel.pane"]


def describe(layout: Layout) -> dict[str, Any]:
    """What the panel session looks like now (the tests and `manager panel` read it)."""
    return {"focused": layout.focused(), "zoomed": layout.zoomed(), "target": layout.option("@mgr_target")}
