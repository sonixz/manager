"""The panel: the sessions as a tree, one session's screen, a dialog to start a session.

Rules of this file:
- the panel talks to the engine over its local API only (manager/client.py), with the owner's token; it imports no
  module of the engine and opens no database. Every call runs in a worker thread; the screen shows what a worker
  brought back. An engine that does not answer is said once, and the last rows stay;
- keyboard only; the footer of every screen lists its keys, and « ? » lists them all for a narrow terminal;
- Escape goes back and changes nothing; stop and archive ask once, in one line that says what will happen;
- a session's screen is its terminal's last lines as plain text, refreshed; attach (key a) is the real terminal:
  the panel steps aside, runs the engine's own attach command with TMUX unset for that program only, and comes back
  at detach;
- the token is never shown: not on a screen, not in a notification. An error names the route, not the request;
- colours come from the theme's variables (Ctrl+T switches between the dark and the light one; the choice is kept
  in the data folder, in panel.json).
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import time
from datetime import datetime, timezone
from typing import Any, Callable

from rich.console import Console
from rich.text import Text
from textual import actions, work
from textual.app import App, ComposeResult, SuspendNotSupported
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.widgets import DataTable, Footer, Input, OptionList, Select, Static
from textual.widgets.option_list import Option

from .. import __version__
from ..client import LOOPBACK, Client, EngineError
from . import view

THEMES = ("textual-dark", "textual-light")
STATE_COLOURS = {
    "working": "text-primary",
    "approval": "text-warning",
    "waiting": "text-warning",
    "wrapping": "text-primary",
    "done": "text-success",
    "exited": "text-error",
    "missing": "text-error",
}

CSS = """
Screen { background: $surface; color: $text; }
#top { height: 1; background: $primary; color: $text; }
#top-left { width: 1fr; padding: 0 1; text-style: bold; }
#top-right { width: auto; padding: 0 1; }
#figures { height: 1; margin: 0 1; color: $text-muted; }
DataTable { height: 1fr; margin: 0 1; background: $surface; }
#detail { height: 4; margin: 0 1; padding: 0 1; border-top: solid $foreground 35%; color: $text-muted; }
#empty { margin: 1 3; height: auto; display: none; }
#empty.shown { display: block; }
#head { height: auto; margin: 0 1; padding: 0 1; }
#said { height: auto; margin: 0 1; padding: 0 1; color: $text; background: $warning-muted; display: none; }
#said.shown { display: block; }
#screen-box { height: 1fr; margin: 0 1; border: round $foreground 35%; padding: 0 1; }
#screen { height: auto; }
#view-note { height: auto; margin: 0 1; padding: 0 1; color: $text-muted; }
#line { margin: 0 1; display: none; }
#line.shown { display: block; }
ModalScreen { align: center middle; background: $background 60%; }
.dialog { width: 76; max-width: 96%; height: auto; max-height: 96%; border: round $primary; background: $panel;
          padding: 0 2; }
.dialog-title { text-style: bold; margin: 1 0 0 0; }
.dialog .row { height: 1; margin: 1 0 0 0; }
.dialog .row.tight { margin: 0; }
.dialog .label { width: 9; color: $text-muted; }
.dialog .hint { height: auto; margin: 0 0 0 9; color: $text-muted; }
.dialog Input { border: none; height: 1; padding: 0 1; width: 1fr; background: $boost; }
.dialog Input:focus { background: $primary 30%; }
.dialog Select { height: 1; width: 1fr; }
.dialog SelectCurrent { border: none; height: 1; padding: 0 1; background: $boost; }
.dialog Select:focus > SelectCurrent { background: $primary 30%; }
.dialog SelectOverlay { max-height: 8; }
.dialog OptionList { height: auto; max-height: 16; margin: 1 0; }
.dialog .keys { color: $text-muted; margin: 1 0; }
#confirm { width: 100%; height: auto; border: round $warning; background: $panel; padding: 0 1; }
#keys-list { height: auto; margin: 1 0; }
"""


def screen_text(app: App) -> str:
    """The characters of the current screen, as the terminal shows them (for the tests and the transcripts)."""
    width, height = app.size
    console = Console(
        width=width,
        height=height,
        file=io.StringIO(),
        force_terminal=True,
        color_system="truecolor",
        record=True,
        legacy_windows=False,
        safe_box=False,
    )
    console.print(app.screen._compositor.render_update(full=True, screen_stack=app._background_screens, simplify=False))
    return "\n".join(console.export_text().split("\n")[:height]) + "\n"


def kept(home: str) -> dict[str, Any]:
    """What the panel kept for its next opening (panel.json in the data folder): the theme, the session shown last."""
    try:
        with open(os.path.join(home, "panel.json"), encoding="utf-8") as f:
            out = json.load(f)
    except (OSError, ValueError):
        return {}
    return out if isinstance(out, dict) else {}


def keep(home: str, **values: str) -> str:
    """Keeps these values beside the others; says why when it cannot ('' when they were kept)."""
    if not home:
        return ""
    try:
        with open(os.path.join(home, "panel.json"), "w", encoding="utf-8") as f:
            json.dump({**kept(home), **values}, f)
    except OSError as exc:
        return f"The panel's choices could not be kept: {exc.strerror}"
    return ""


def kept_theme(home: str) -> str:
    """The theme chosen the last time, else the dark one."""
    theme = str(kept(home).get("theme", ""))
    return theme if theme in THEMES else THEMES[0]


def keep_theme(home: str, theme: str) -> str:
    """Keeps the theme for the next opening; says why when it cannot ('' when it was kept)."""
    return keep(home, theme=theme)


def run_attach(command: list[str], env: dict[str, str]) -> int:
    """The real terminal: tmux attach, in the terminal the panel gave back."""
    return subprocess.run(command, env=env, check=False).returncode


# ---------------------------------------------------------------------- dialogs
class Confirm(ModalScreen[bool]):
    """One question, one line: y does it, n or Escape does nothing."""

    BINDINGS = [Binding("y", "yes", "Yes, do it"), Binding("n", "no", "No"), Binding("escape", "no", "Cancel")]

    def __init__(self, question: str) -> None:
        super().__init__()
        self.question = question

    def compose(self) -> ComposeResult:
        yield Static(self.question, id="confirm")
        yield Footer()

    def action_yes(self) -> None:
        self.dismiss(True)

    def action_no(self) -> None:
        self.dismiss(False)


class Choose(ModalScreen["str | None"]):
    BINDINGS = [Binding("escape", "cancel", "Cancel")]

    def __init__(self, title: str, options: list[tuple[str, str]], note: str = "") -> None:
        super().__init__()
        self.title_text, self.options, self.note = title, options, note

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog"):
            yield Static(self.title_text, classes="dialog-title")
            yield OptionList(*[Option(label, id=value) for value, label in self.options])
            if self.note:
                yield Static(self.note, classes="keys")
        yield Footer()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self.dismiss(event.option.id)

    def action_cancel(self) -> None:
        self.dismiss(None)


class Keys(ModalScreen[None]):
    """Every key of the screen underneath, for a terminal too narrow to show them all at the bottom."""

    BINDINGS = [
        Binding("escape", "close", "Close"),
        Binding("question_mark", "close", "Close", key_display="?"),
        Binding("enter", "close", show=False),
    ]

    def __init__(self, name: str, keys: list[tuple[str, str]]) -> None:
        super().__init__()
        self.screen_name, self.keys = name, keys

    def compose(self) -> ComposeResult:
        text = Text()
        for key, what in self.keys:
            text.append(f"{key:>8}  ", style="bold")
            text.append(f"{what}\n")
        with VerticalScroll(classes="dialog"):
            yield Static(f"Keys · {self.screen_name}", classes="dialog-title")
            yield Static(text, id="keys-list")
        yield Footer()

    def action_close(self) -> None:
        self.dismiss(None)


class NewSession(ModalScreen["dict[str, Any] | None"]):
    """Tool, name, folder, level, access, group, parent. Enter in a text field starts it; the rest has defaults."""

    BINDINGS = [Binding("escape", "cancel", "Cancel"), Binding("ctrl+s", "create", "Start it")]

    def __init__(
        self,
        here: str,
        tools: dict[str, dict[str, Any]],
        groups: list[str],
        parents: list[tuple[str, str]],
        group: str = "",
        parent: str = "",
    ) -> None:
        super().__init__()
        self.here, self.tools, self.groups, self.parents = here, tools, groups, parents
        self.group_name, self.parent_id = group, parent

    def compose(self) -> ComposeResult:
        tools = [(view.tool_option(info), key) for key, info in self.tools.items()] or [("Shell", "shell")]
        default_tool = "shell" if "shell" in self.tools else tools[0][1]
        with VerticalScroll(classes="dialog"):
            yield Static("Start a session", classes="dialog-title")
            with Horizontal(classes="row"):
                yield Static("Name", classes="label")
                yield Input(placeholder="1 to 60 characters", id="name", max_length=60)
            with Horizontal(classes="row tight"):
                yield Static("Tool", classes="label")
                yield Select(tools, value=default_tool, allow_blank=False, id="tool")
            yield Static("", classes="hint", id="tool-hint")
            with Horizontal(classes="row tight"):
                yield Static("Folder", classes="label")
                yield Input(value=view.folder(self.here), id="folder")
            yield Static(Text(f"the panel is in {view.folder(self.here)}: a relative folder is taken from there"), classes="hint")
            with Horizontal(classes="row tight"):
                yield Static("Level", classes="label")
                yield Select([(label, value or "-") for value, label in view.LEVELS], value="-", allow_blank=False, id="level")
            with Horizontal(classes="row tight"):
                yield Static("Access", classes="label")
                yield Select([(label, value or "-") for value, label in view.ACCESS], value="-", allow_blank=False, id="access")
            yield Static("level and access: Claude Code and Codex only", classes="hint")
            hint = ("none; now: " + ", ".join(self.groups)) if self.groups else "none (a new name makes a group)"
            with Horizontal(classes="row tight"):
                yield Static("Group", classes="label")
                yield Input(value=self.group_name, placeholder=view.cut(hint, 60), id="group", max_length=60)
            with Horizontal(classes="row tight"):
                yield Static("Parent", classes="label")
                options = [("none: a session of your own", "-")] + [(label, sid) for sid, label in self.parents]
                yield Select(options, value=self.parent_id or "-", allow_blank=False, id="parent")
            yield Static("Enter in a text field or Ctrl+S starts it · Tab moves · Escape changes nothing", classes="keys")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#name", Input).focus()
        self.show_tool_hint()
        self.read_tools()

    @work(thread=True)
    def read_tools(self) -> None:
        """Asked again at each opening: a tool installed since the panel opened is offered at once."""
        try:
            tools = view.tool_info(self.app.client.tools())  # type: ignore[attr-defined]
        except EngineError:
            return
        self.app.call_from_thread(self.set_tools, tools)

    def set_tools(self, tools: dict[str, dict[str, Any]]) -> None:
        if not tools or tools == self.tools:
            return
        self.tools = tools
        select = self.query_one("#tool", Select)
        chosen = select.value
        select.set_options([(view.tool_option(info), key) for key, info in tools.items()])
        if chosen in tools:
            select.value = chosen
        self.show_tool_hint()

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "tool":
            self.show_tool_hint()

    def show_tool_hint(self) -> None:
        """Under the tool: how to get it, when it is not installed where the engine looks."""
        info = self.tools.get(str(self.query_one("#tool", Select).value)) or {}
        hint = self.query_one("#tool-hint", Static)
        missing = bool(info) and not info.get("installed", True)
        hint.update(Text(view.cut(f"not installed: {info.get('install', '')}", 200) if missing else ""))
        hint.display = missing

    def on_input_submitted(self, _event: Input.Submitted) -> None:
        self.action_create()

    def action_create(self) -> None:
        name = self.query_one("#name", Input).value.strip()
        if not name:
            self.notify("A name first (1 to 60 characters).", severity="warning")
            self.query_one("#name", Input).focus()
            return

        def value(wid: str) -> str:
            v = self.query_one(f"#{wid}", Select).value
            return "" if v in ("-", Select.BLANK) else str(v)

        fields: dict[str, Any] = {
            "name": name,
            "tool": value("tool") or "shell",
            "cwd": view.whole_path(self.query_one("#folder", Input).value, self.here),
            "group": self.query_one("#group", Input).value.strip(),
        }
        for key in ("level", "access", "parent"):
            if value(key):
                fields[key] = value(key)
        self.dismiss(fields)

    def action_cancel(self) -> None:
        self.dismiss(None)


# ---------------------------------------------------------------------- the base of every screen
class PanelScreen(Screen):
    """A top line, a body, the keys at the bottom; data brought by a worker thread, on a timer."""

    NAME = ""

    def __init__(self) -> None:
        super().__init__()
        self._loading = False
        self._timer: Any = None
        self._last_error, self._last_error_at = "", 0.0
        self._keys: tuple[Any, ...] | None = None

    @property
    def client(self) -> Client:
        return self.app.client  # type: ignore[attr-defined, no-any-return]

    def top(self) -> ComposeResult:
        with Horizontal(id="top"):
            yield Static(f"manAIger {__version__} · {self.NAME}", id="top-left")
            yield Static(f"local only · {LOOPBACK}:{self.client.port}", id="top-right")

    def on_mount(self) -> None:
        self._timer = self.set_interval(self.app.refresh_s, self.reload)  # type: ignore[attr-defined]
        self.reload()

    def on_screen_resume(self) -> None:
        if self._timer is not None:
            self._timer.resume()
        self.reload()

    def on_screen_suspend(self) -> None:
        if self._timer is not None:
            self._timer.pause()

    def reload(self) -> None:
        if self._loading:  # the last read is still under way: do not pile another on it
            return
        self._loading = True
        self._read()

    @work(thread=True, group="read")
    def _read(self) -> None:
        data: Any = None
        error: Exception | None = None
        try:
            data = self.fetch()
        except Exception as exc:  # said on the screen, whatever it is: a read never ends the panel
            error = exc
        finally:
            self._loading = False
        if error is None:
            self.from_thread(self.show, data)
        else:
            self.from_thread(self.failed, error)

    def from_thread(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        try:
            self.app.call_from_thread(fn, *args, **kwargs)
        except Exception:  # the panel is closing
            pass

    def fetch(self) -> Any:
        raise NotImplementedError

    def show(self, data: Any) -> None:
        raise NotImplementedError

    def failed(self, error: Exception) -> None:
        said = str(error) if isinstance(error, EngineError) else f"unexpected: {error!r}"
        if said != self._last_error or time.monotonic() - self._last_error_at > 30:  # once, not at every refresh
            self._last_error, self._last_error_at = said, time.monotonic()
            self.notify(said, severity="error", timeout=8)

    @work(thread=True, group="action")
    def act(self, fn: Callable[[], Any], done: Callable[[Any], None] | None = None, doing: str = "") -> None:
        """Runs one call to the engine off the screen's thread; says why when it cannot be done."""
        try:
            out = fn()
        except EngineError as exc:
            said = "the engine did not answer in time: try again in a moment" if exc.kind == "timeout" else str(exc)
            self.from_thread(self.notify, (f"{doing}: " if doing else "") + said, severity="error", timeout=10)
        else:
            if done is not None:
                self.from_thread(done, out)
        self.from_thread(self.reload)

    def sync_keys(self) -> None:
        """Redraws the keys at the bottom only when the set offered has changed (a rebuild at every refresh blinks)."""
        offered = tuple(self.check_action(*actions.parse(b.action)[1:]) for b in self.BINDINGS if isinstance(b, Binding))
        if offered != self._keys:
            self._keys = offered
            self.refresh_bindings()

    def state_cell(self, state: str, session: dict[str, Any] | None = None) -> Text:
        colour = self.app.get_css_variables().get(STATE_COLOURS.get(state, ""), "")
        return Text(
            view.state_mark(state, session),
            style=colour if colour.startswith("#") else ("dim" if state in ("idle", "archived") else ""),
        )

    def action_keys(self) -> None:
        """All the keys this screen answers right now, in a window: the line at the bottom shows what fits."""
        keys = []
        for active in self.active_bindings.values():
            b = active.binding
            if b.show and b.action != "keys":
                keys.append((b.key_display or self.app.get_key_display(b), b.description))
        self.app.push_screen(Keys(self.NAME, keys))

    # -------------------------------------------------------------- what both screens do to one session
    def selected_session(self) -> dict[str, Any] | None:
        raise NotImplementedError

    def ask_then(self, question: str, fn: Callable[[], Any], doing: str, done: Callable[[Any], None] | None = None) -> None:
        def answered(yes: bool | None) -> None:
            if yes:
                self.act(fn, done, doing)

        self.app.push_screen(Confirm(question), answered)

    def action_stop(self) -> None:
        s = self.selected_session()
        if s:
            self.ask_then(
                f"Stop « {s['name']} »? Its tmux session ends and its program with it; the record stays, and "
                "r starts it again. y: stop it · n: no",
                lambda: self.client.stop(s["id"]),
                "stop",
            )

    def action_archive(self) -> None:
        s = self.selected_session()
        if s:
            self.ask_then(
                f"Archive « {s['name']} »? Its tmux session ends, its token stops working, and it leaves the "
                "list; its record and conversations stay. y: archive it · n: no",
                lambda: self.client.archive(s["id"]),
                "archive",
                self.archived,
            )

    def archived(self, _out: Any) -> None:
        self.notify("Archived.", timeout=8)

    def action_restart(self) -> None:
        s = self.selected_session()
        if not s:
            return
        fn, done = (lambda: self.client.restart(s["id"])), (lambda _o: self.notify(f"« {s['name']} » started again."))
        if s.get("state") == "running":  # its program runs: a fresh start ends it, and its conversation goes on elsewhere
            self.ask_then(view.restart_question(s), fn, "restart", done)
        else:
            self.act(fn, done, "restart")

    def action_attach(self) -> None:
        s = self.selected_session()
        if s:
            self.act(lambda: self.client.attach_command(s["id"]), self.app.attach, "attach")  # type: ignore[attr-defined]


ALL_KEYS = Binding("question_mark", "keys", "Keys", key_display="?")
SESSION_ACTIONS = ("attach", "stop", "restart", "archive", "open")


# ---------------------------------------------------------------------- the list: the home screen
class SessionsScreen(PanelScreen):
    NAME = "Sessions"
    BINDINGS = [
        ALL_KEYS,
        Binding("n", "new", "New"),
        Binding("enter", "open", "Open", priority=True),
        Binding("a", "attach", "Attach"),
        Binding("s", "stop", "Stop"),
        Binding("r", "restart", "Restart"),
        Binding("x", "archive", "Archive"),
        Binding("q", "quit", "Quit"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[view.Row] = []
        self.by_key: dict[str, view.Row] = {}
        self._cells: dict[str, list[Any]] = {}
        self._room = 0
        self.rebuilds = 0  # how many times the table was emptied and filled again (a test reads it)
        self._figures_at = (-1e9, -1e9)
        self.host: dict[str, Any] | None = None
        self.usage: dict[str, Any] | None = None
        self._select_after: str | None = None

    def compose(self) -> ComposeResult:
        yield from self.top()
        yield Static("", id="figures")
        yield Static("No session yet. n starts one: a shell, Claude Code or Codex, in the folder you choose.", id="empty")
        yield DataTable(id="sessions", cursor_type="row", zebra_stripes=False)
        yield Static("", id="detail")
        yield Footer()

    @property
    def table(self) -> DataTable:
        return self.query_one("#sessions", DataTable)

    def on_mount(self) -> None:
        self.columns()
        super().on_mount()

    def folder_room(self) -> int:
        return max(8, self.app.size.width - 2 - 8 - view.NAME_ROOM - view.STATE_ROOM - view.TOOL_ROOM)

    def columns(self) -> None:
        self._room = self.folder_room()
        t = self.table
        t.clear(columns=True)
        self._cells = {}
        for key, label, width in (
            ("name", "Session", view.NAME_ROOM),
            ("state", "State", view.STATE_ROOM),
            ("tool", "Tool", view.TOOL_ROOM),
            ("folder", "Folder", self._room),
        ):
            t.add_column(label, width=width, key=key)

    def on_resize(self) -> None:
        if self.is_mounted and self.folder_room() != self._room:
            self.columns()
            self.show_rows()

    def fetch(self) -> dict[str, Any]:
        out: dict[str, Any] = {"tree": self.client.tree()}
        now = time.monotonic()
        host_at, usage_at = self._figures_at
        if now - host_at > 10:  # the figures change slowly; reading them costs the engine more than the tree
            try:
                out["host"] = self.client.host()
            except EngineError:
                out["host"] = None
            host_at = now
        if now - usage_at > 60:
            try:
                out["usage"] = self.client.usage()
            except EngineError:
                out["usage"] = None
            usage_at = now
        self._figures_at = (host_at, usage_at)
        return out

    def show(self, data: dict[str, Any]) -> None:
        self._last_error = ""
        if "host" in data:
            self.host = data["host"]
        if "usage" in data:
            self.usage = data["usage"]
        today = datetime.now(timezone.utc).date().isoformat()
        self.query_one("#figures", Static).update(Text(view.host_line(self.host, self.usage, today)))
        self.rows = view.tree_rows(data["tree"])
        self.by_key = {r.key: r for r in self.rows}
        self.show_rows()

    def row_cells(self, r: view.Row) -> list[Any]:
        if r.session is None:
            return [Text(view.name_cell(r), style="bold"), Text(""), Text(""), Text("")]
        s = r.session
        state = str(s.get("activity") or s.get("state") or "")
        tool = view.TOOL_LABELS.get(str(s.get("tool")), str(s.get("tool_label") or s.get("tool")))
        return [
            Text(view.name_cell(r)),
            self.state_cell(state, s),
            Text(view.cut(tool, view.TOOL_ROOM)),
            Text(view.shortened(view.folder(str(s.get("cwd", ""))), self._room), style="dim"),
        ]

    def show_rows(self) -> None:
        rows = [(r.key, self.row_cells(r)) for r in self.rows]
        t = self.table
        keys = [k for k, _ in rows]
        self.query_one("#empty").set_class(not rows, "shown")
        if keys == [r.value for r in t.rows]:  # the same rows: change only the cells that changed
            for key, cells in rows:
                old = self._cells.get(key)
                for i, (column, cell) in enumerate(zip(("name", "state", "tool", "folder"), cells, strict=True)):
                    if old is None or old[i] != cell:
                        t.update_cell(key, column, cell)
                self._cells[key] = cells
        else:
            selected = self._select_after or self.current_key()
            was = t.cursor_row
            t.clear()
            self.rebuilds += 1
            for key, cells in rows:
                t.add_row(*cells, key=key)
                self._cells[key] = cells
            if selected in keys:
                t.move_cursor(row=keys.index(selected), animate=False)
                if selected == self._select_after:
                    self._select_after = None
            elif keys and self._select_after is None:
                # the row selected is gone (archived, removed): the nearest session, below it first
                at = min(max(was, 0), len(keys) - 1)
                order = list(range(at, len(keys))) + list(range(at - 1, -1, -1))
                t.move_cursor(row=next((i for i in order if keys[i].startswith("s:")), at), animate=False)
        self.show_detail()
        self.sync_keys()

    def current_key(self) -> str | None:
        t = self.table
        if not t.row_count:
            return None
        try:
            return str(t.coordinate_to_cell_key(t.cursor_coordinate).row_key.value)
        except Exception:
            return None

    def selected_session(self) -> dict[str, Any] | None:
        row = self.by_key.get(self.current_key() or "")
        return row.session if row else None

    def show_detail(self) -> None:
        s = self.selected_session()
        d = self.query_one("#detail", Static)
        if not s:
            row = self.by_key.get(self.current_key() or "")
            d.update(Text(f"Group « {row.group} »: n starts a session in it." if row else ""))
            return
        state = str(s.get("activity") or s.get("state") or "")
        words = view.STATE_WORDS.get(state, state)
        message = str(s.get("message") or "")
        parent = self.by_key.get("s:" + str(s.get("parent") or ""))
        line1 = f"{s['name']} · {words}" + (f" · {message}" if message and message not in words else "")
        line2 = " · ".join(
            x
            for x in (
                f"id {s['id']}",
                f"level {s.get('level', '')}" if s.get("tool") != "shell" else "",
                f"access {s.get('access', '')}" if s.get("tool") != "shell" else "",
                f"child of {parent.session['name']}" if parent and parent.session else "",
                f"branch {s['branch']}" if s.get("branch") else "",
            )
            if x
        )
        line3 = view.folder(str(s.get("cwd", "")))
        room = max(20, self.app.size.width - 6)  # one line each: a long message is cut, never wrapped
        d.update(Text(f"{view.cut(line1, room)}\n{view.cut(line2, room)}\n{view.shortened(line3, room)}"))

    def on_data_table_row_highlighted(self, _event: DataTable.RowHighlighted) -> None:
        self.show_detail()
        self.sync_keys()

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if action in SESSION_ACTIONS:
            s = self.selected_session()
            if not s:
                return False
            if action == "stop" and s.get("state") != "running":
                return False
            if action == "attach" and s.get("state") != "running":
                return False
        return True

    def action_open(self) -> None:
        s = self.selected_session()
        if s:
            self.app.push_screen(SessionScreen(s["id"], s["name"]))

    def action_new(self) -> None:
        row = self.by_key.get(self.current_key() or "")
        groups = [r.group for r in self.rows if r.session is None]
        parents = [(r.session["id"], f"{r.session['name']} · {r.session['id']}") for r in self.rows if r.session]

        def made(fields: dict[str, Any] | None) -> None:
            if fields:
                self.act(lambda: self.client.create(**fields), self.created, "start")

        app: Any = self.app
        self.app.push_screen(NewSession(app.here, app.tools, groups, parents, group=row.group if row else ""), made)

    def created(self, s: dict[str, Any]) -> None:
        self._select_after = "s:" + str(s.get("id", ""))
        self.notify(f"« {s.get('name')} » started ({view.TOOL_LABELS.get(str(s.get('tool')), s.get('tool'))}). Enter opens it.")

    def action_quit(self) -> None:
        self.app.exit()


# ---------------------------------------------------------------------- one session
class SessionScreen(PanelScreen):
    NAME = "Session"
    AUTO_FOCUS = None  # nothing takes the keys: the arrows go to the session, not to a scroll
    BINDINGS = [
        ALL_KEYS,
        # Loop 002a: these go straight to the session, through the engine's keys route (only keys it allows), so that
        # an agent's menu is answered without attaching. Escape stays « back » here: k sends one to the session.
        *[Binding(key, f"pass_key('{sent}')", sent, show=False) for key, sent in view.PASSED_KEYS],
        Binding("escape", "back", "Back"),
        Binding("t", "type", "Type a line"),
        Binding("k", "key", "Send a key"),
        Binding("a", "attach", "Attach"),
        Binding("s", "stop", "Stop"),
        Binding("r", "restart", "Restart"),
        Binding("x", "archive", "Archive"),
    ]

    def __init__(self, sid: str, name: str) -> None:
        super().__init__()
        self.sid, self.session_name = sid, name
        self.session: dict[str, Any] | None = None
        self.lines = 40

    def compose(self) -> ComposeResult:
        yield from self.top()
        yield Static(Text(self.session_name), id="head")
        yield Static("", id="said")
        with VerticalScroll(id="screen-box"):
            yield Static("", id="screen")
        yield Static("", id="view-note")
        yield Input(placeholder="a line for the session; Enter sends it, Escape closes this field", id="line")
        yield Footer()

    def fetch(self) -> tuple[dict[str, Any], str]:
        s = self.client.session(self.sid)
        return s, (self.client.preview(self.sid, self.lines) if s.get("state") != "missing" else "")

    def show(self, data: tuple[dict[str, Any], str]) -> None:
        s, text = data
        self.session = s
        state = str(s.get("activity") or s.get("state") or "")
        head = Text()
        head.append(str(s.get("name", "")), style="bold")
        head.append("  ")
        head.append_text(self.state_cell(state, s))
        tool = view.TOOL_LABELS.get(str(s.get("tool")), str(s.get("tool")))
        head.append(f"  {tool} · {view.folder(str(s.get('cwd', '')))} · tmux {s.get('tmux', '')}")
        self.query_one("#head", Static).update(head)
        said = self.query_one("#said", Static)
        message = str(s.get("message") or "")
        if state in ("approval", "waiting", "exited", "missing"):
            said.update(Text(view.STATE_WORDS[state] + (f" · {message}" if message else "")))
        said.set_class(state in ("approval", "waiting", "exited", "missing"), "shown")
        box = self.query_one("#screen-box")
        room = max(5, box.content_size.height or 20)
        self.lines = max(40, room)
        shown = text.rstrip("\n").split("\n")
        while shown and not shown[-1].strip():
            shown.pop()
        self.query_one("#screen", Static).update(Text("\n".join(shown[-room:]) if shown else "(an empty screen)"))
        note = view.VIEW_NOTE if s.get("state") == "running" else view.VIEW_NOTE_ENDED
        width = max(20, self.app.size.width - 6)
        self.query_one("#view-note", Static).update(Text("\n".join(view.cut(n, width) for n in note).rstrip("\n")))
        self.sync_keys()

    def on_mount(self) -> None:
        self.query_one("#screen-box").can_focus = False
        super().on_mount()

    def failed(self, error: Exception) -> None:
        if isinstance(error, EngineError) and error.status == 404:
            self.notify(f"« {self.session_name} » is no longer there.", severity="warning")
            self.app.pop_screen()
            return
        super().failed(error)

    def selected_session(self) -> dict[str, Any] | None:
        return self.session

    def archived(self, _out: Any) -> None:
        self.notify(f"« {self.session_name} » archived.")
        self.app.pop_screen()

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        s = self.session
        if action == "pass_key":  # never while a line is being typed: its letters and Enter are the field's
            return bool(s and s.get("state") == "running") and not self.query_one("#line", Input).has_focus
        if action in ("type", "key", "attach", "stop"):
            return bool(s and s.get("state") == "running")
        if action in ("restart", "archive"):
            return s is not None
        return True

    def action_back(self) -> None:
        line = self.query_one("#line", Input)
        if line.has_class("shown"):  # Escape first closes the field, then goes back
            line.remove_class("shown")
            line.value = ""
            self.set_focus(None)
            return
        self.app.pop_screen()

    def action_type(self) -> None:
        line = self.query_one("#line", Input)
        line.add_class("shown")
        line.focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        text = event.value
        event.input.value = ""
        if text:
            self.act(lambda: self.client.send(self.sid, text), lambda _o: self.notify("Sent."), "send")

    def action_pass_key(self, key: str) -> None:
        self.act(lambda: self.client.keys(self.sid, [key]), lambda _o: self.reload(), "key")

    def action_key(self) -> None:
        def chosen(key: str | None) -> None:
            if key:
                self.act(lambda: self.client.keys(self.sid, [key]), lambda _o: self.notify(f"Key {key} sent."), "key")

        self.app.push_screen(Choose("Send one key", view.KEYS, "Only these keys: the engine refuses any other."), chosen)


# ---------------------------------------------------------------------- the application
class Panel(App):
    TITLE = "manAIger"
    CSS = CSS
    ENABLE_COMMAND_PALETTE = False
    BINDINGS = [Binding("ctrl+t", "theme", "Theme")]

    def __init__(
        self,
        client: Client,
        home: str = "",
        here: str = "",
        refresh_s: float = 2.0,
        light: bool | None = None,
        attach_runner: Callable[[list[str], dict[str, str]], Any] | None = None,
        said: str = "",
    ) -> None:
        """`light` forces a theme for this opening (the pictures); without it the panel opens with the theme chosen
        the last time. `attach_runner` replaces the program that attaches (the tests)."""
        super().__init__()
        self.client, self.home, self.here, self.refresh_s = client, home, here or os.getcwd(), refresh_s
        self._light, self.attach_runner = light, attach_runner
        self.tools: dict[str, dict[str, Any]] = view.tool_info(dict(view.TOOL_LABELS))
        self.said = said

    @property
    def preferences_path(self) -> str:
        return os.path.join(self.home, "panel.json") if self.home else ""

    def on_mount(self) -> None:
        if self._light is None:
            self.theme = kept_theme(self.home) if self.home else THEMES[0]
        else:
            self.theme = THEMES[1] if self._light else THEMES[0]
        self.push_screen(SessionsScreen())
        self.read_tools()
        if self.said:
            self.notify(self.said[:1].upper() + self.said[1:] + ".", timeout=8)

    @work(thread=True)
    def read_tools(self) -> None:
        try:
            tools = view.tool_info(self.client.tools())
        except EngineError:
            return
        self.call_from_thread(setattr, self, "tools", tools)

    def action_theme(self) -> None:
        self.theme = THEMES[1] if self.theme == THEMES[0] else THEMES[0]
        said = keep_theme(self.home, self.theme)
        if said:
            self.notify(said, severity="warning")

    def attach(self, command: list[str]) -> None:
        """Steps aside for tmux attach, then comes back: the person detaches with Ctrl+B, D. The command is the engine's
        own (its tmux, its socket); TMUX is taken out of that program's environment only, so that it also works from
        a terminal that is itself inside tmux."""
        if not command:
            self.notify("The engine gave no attach command.", severity="error")
            return
        env = {k: v for k, v in os.environ.items() if k != "TMUX"}
        if self.attach_runner is not None:
            self.attach_runner(command, env)
        else:
            try:
                with self.suspend():
                    run_attach(command, env)
            except SuspendNotSupported:
                self.notify(
                    "This terminal cannot hand itself over: run " + " ".join(command[:3] + ["attach", "-t", command[-1]]),
                    severity="warning",
                    timeout=15,
                )
                return
        self.refresh()
        self.screen.reload()  # type: ignore[attr-defined]
