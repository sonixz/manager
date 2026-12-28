"""The tree of the two-pane panel (Loop 003): the left pane of the panel session, a narrow list of sessions.

Moving through it shows the session under the cursor in the right pane at once (a real terminal: tmux). Enter puts
the focus there, so what is typed reaches the agent; Ctrl+Space comes back. The tree talks to the engine over its local
API only, and to tmux through `layout.Layout` only (the engine's socket, always). Dialogs take the whole window while
they are open, and give it back.
"""

from __future__ import annotations

import threading
from typing import Any, Callable

from rich.text import Text
from textual import work
from textual import events
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen, Screen
from textual.widgets import DataTable, Input, OptionList, Static
from textual.widgets.option_list import Option

from ..client import Client, EngineError
from . import view
from .app import CSS, STATE_COLOURS, THEMES, Choose, Confirm, Keys, NewSession, keep, keep_theme, kept, kept_theme
from .layout import FOCUS_WORDS, Layout, open_link, opener

TREE_CSS = """
#tree { height: 1fr; margin: 0; background: $surface; scrollbar-size-vertical: 1; }
#tree-detail { height: auto; max-height: 5; padding: 0 1; color: $text-muted; border-top: solid $foreground 30%; }
#tree-hint { height: 1; padding: 0 1; color: $text-muted; background: $boost; }
#tree-empty { height: auto; padding: 1 1; color: $text-muted; display: none; }
#tree-empty.shown { display: block; }
ToastRack { align: left bottom; }
Toast { width: 100%; max-width: 100%; margin: 0; }
"""
SHOW_DELAY_S = 0.12  # the right pane follows the cursor once it rests a moment (holding ↓ does not switch at each row)
NOTE_S = 6.0  # how long the status line says where the keys went, when the panel moved them itself


class AskText(ModalScreen["str | None"]):
    """One line to type: a name."""

    BINDINGS = [Binding("escape", "cancel", "Cancel")]

    def __init__(self, title: str, value: str = "", note: str = "") -> None:
        super().__init__()
        self.title_text, self.value, self.note = title, value, note

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog"):
            yield Static(self.title_text, classes="dialog-title")
            yield Input(value=self.value, id="ask")
            yield Static(self.note or "Enter: done · Escape: cancel", classes="keys")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.dismiss(event.value.strip() or None)

    def action_cancel(self) -> None:
        self.dismiss(None)


class Links(ModalScreen[None]):
    """The links on the session's screen, the newest first: Enter copies one, o opens it."""

    BINDINGS = [Binding("escape", "close", "Close"), Binding("o", "open", "Open")]

    def __init__(self, layout: Layout, home: str, name: str, links: list[str]) -> None:
        super().__init__()
        self.panes, self.home, self.name_, self.links = layout, home, name, links

    def compose(self) -> ComposeResult:
        with Vertical(classes="dialog"):
            yield Static(f"Links on « {self.name_} »'s screen, the newest first", classes="dialog-title")
            yield OptionList(*[Option(u, id=str(i)) for i, u in enumerate(self.links)], id="links")
            how = "o opens it in your browser · " if opener() else "no browser opener here (wslview, xdg-open) · "
            yield Static(f"Enter copies it · {how}Escape: back", classes="keys")

    def chosen(self) -> str:
        ol = self.query_one("#links", OptionList)
        return self.links[ol.highlighted or 0] if self.links else ""

    def on_option_list_option_selected(self, _event: OptionList.OptionSelected) -> None:
        url = self.chosen()
        done = self.panes.copy(url, self.home)
        self.app.notify("Copied: " + " · ".join(done) + "." if done else "Nothing could take it.", timeout=8)
        self.dismiss(None)

    def action_open(self) -> None:
        url = self.chosen()
        if open_link(url):
            self.app.notify("Opened in your browser.")
            self.dismiss(None)
        else:
            self.app.notify("No way to open a link here: Enter copies it instead.", severity="warning")

    def action_close(self) -> None:
        self.dismiss(None)


class TreeScreen(Screen):
    BINDINGS = [
        Binding("enter", "enter", "Type in it", priority=True),
        Binding("n", "new", "New"),
        Binding("l", "links", "Links"),
        Binding("e", "rename", "Rename"),
        Binding("g", "move", "Group"),
        Binding("u", "resume", "Resume"),
        Binding("f", "fork", "Fork"),
        Binding("w", "wrap_up", "Wrap up"),
        Binding("s", "stop", "Stop"),
        Binding("r", "restart", "Restart"),
        Binding("x", "archive", "Archive"),
        Binding("d", "remove", "Remove"),
        Binding("left", "fold(True)", "Fold", show=False),
        Binding("right", "fold(False)", "Unfold", show=False),
        Binding("z", "hide", "Hide tree"),
        Binding("question_mark", "keys", "Keys", key_display="?"),
        Binding("q", "quit", "Quit"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[view.Row] = []
        self.shown_rows: list[view.Row] = []
        self.folded: set[str] = set()
        self.shown_target = ""
        self._show_timer: Any = None
        self._loading = False
        self._select_after = ""
        self._last_error = ""
        self._status: str | None = None
        self._note = ""
        self._note_timer: Any = None
        self._focus_after = ""  # a session made or started from here gets the keys as soon as it is in the tree
        self._opened = False  # the first reading of the tree decides where the keys go (view.start_choice)
        self._tmux_lock = threading.Lock()

    @property
    def client(self) -> Client:
        return self.app.client  # type: ignore[attr-defined, no-any-return]

    @property
    def panes(self) -> Layout:
        return self.app.panes  # type: ignore[attr-defined, no-any-return]

    def compose(self) -> ComposeResult:
        yield Static("No session yet: n starts one.", id="tree-empty")
        yield DataTable(id="tree", cursor_type="row", show_header=False, zebra_stripes=False)
        yield Static("", id="tree-detail")
        yield Static("Enter: type · n new · ? keys", id="tree-hint")

    @property
    def table(self) -> DataTable:
        return self.query_one("#tree", DataTable)

    def on_mount(self) -> None:
        self.table.add_column("row", key="row")
        self.set_interval(self.app.refresh_s, self.reload)  # type: ignore[attr-defined]
        self.reload()

    def on_screen_resume(self) -> None:
        self.call_later(self.layout_call, self.panes.tree_wide, False)
        self.reload()

    # ------------------------------------------------------------------ reading
    def reload(self) -> None:
        if not self._loading:
            self._loading = True
            self.read()

    @work(thread=True, group="read")
    def read(self) -> None:
        try:
            tree = self.client.tree()
        except EngineError as e:
            self._loading = False
            self.app.call_from_thread(self.failed, e)
            return
        self._loading = False
        self.app.call_from_thread(self.show, tree)

    def failed(self, e: Exception) -> None:
        if str(e) != self._last_error:
            self._last_error = str(e)
            self.notify(str(e), severity="error", timeout=8)

    def show(self, tree: dict[str, Any]) -> None:
        self._last_error = ""
        self.folded = {str(g.get("name")) for g in tree.get("groups", []) if g.get("name") and g.get("folded")}
        self.rows = view.tree_rows(tree)
        if not self._opened:
            self._opened = True
            first = view.start_choice(self.rows, str(kept(self.app.home).get("shown", "")))  # type: ignore[attr-defined]
            if first is not None:
                self._select_after = self._focus_after = "s:" + str(first["id"])
        self.show_rows()

    def room(self) -> int:
        return max(10, self.size.width - 2)

    def line(self, r: view.Row) -> Text:
        if r.session is None:
            waiting = view.waiting_count([x for x in self.rows if x.group == r.group])
            return Text(view.tree_line(r, self.room(), r.group in self.folded, waiting), style="bold")
        state = view.session_state(r.session)
        colour = self.app.get_css_variables().get(STATE_COLOURS.get(state, ""), "")
        style = colour if colour.startswith("#") else ("dim" if state in ("idle", "exited", "missing") else "")
        return Text(view.tree_line(r, self.room()), style=style)

    def show_rows(self) -> None:
        rows = view.visible_rows(self.rows, self.folded)
        t = self.table
        keys = [r.key for r in rows]
        self.query_one("#tree-empty").set_class(not rows, "shown")
        selected = self._select_after or self.current_key()
        if keys == [r.value for r in t.rows]:
            for r in rows:
                t.update_cell(r.key, "row", self.line(r))
        else:
            was = t.cursor_row
            t.clear()
            for r in rows:
                t.add_row(self.line(r), key=r.key)
            if selected in keys:
                t.move_cursor(row=keys.index(selected), animate=False)
                if selected == self._select_after:
                    self._select_after = ""
            elif keys:
                t.move_cursor(row=min(max(was, 0), len(keys) - 1), animate=False)
        self.shown_rows = rows
        if self._focus_after and self._focus_after == self.current_key():
            self._focus_after = ""
            s = self.selected_session()
            if s is not None:
                self.into(s)
        self.after_move(at_once=not self.shown_target)

    def current_key(self) -> str:
        t = self.table
        if not t.row_count:
            return ""
        try:
            return str(t.coordinate_to_cell_key(t.cursor_coordinate).row_key.value or "")
        except Exception:
            return ""

    def current_row(self) -> view.Row | None:
        key = self.current_key()
        return next((r for r in self.rows if r.key == key), None)

    def selected_session(self) -> dict[str, Any] | None:
        r = self.current_row()
        return r.session if r else None

    # ------------------------------------------------------------------ the right pane follows the cursor
    def on_data_table_row_highlighted(self, _event: DataTable.RowHighlighted) -> None:
        self.after_move()

    def after_move(self, at_once: bool = False) -> None:
        s = self.selected_session()
        self.query_one("#tree-detail", Static).update(self.detail(s))
        status = self._note or view.status_text(s, view.waiting_count(self.rows))
        if status != self._status:
            self._status = status
            self.layout_call(self.panes.set_status, status)
        if self._show_timer is not None:
            self._show_timer.stop()
        if s is not None and f"am_{s['id']}" != self.shown_target:
            if at_once:
                self.show_session()
            else:
                self._show_timer = self.set_timer(SHOW_DELAY_S, self.show_session)

    def show_session(self) -> None:
        s = self.selected_session()
        if s is None:
            return
        self.shown_target = f"am_{s['id']}"
        self.layout_call(self.panes.show, self.shown_target, str(s.get("name", "")))
        self.remember(str(s["id"]))

    def into(self, s: dict[str, Any]) -> None:
        """Shows `s` on the right and gives it the keys, saying so: what the person types next reaches it."""
        self.shown_target = f"am_{s['id']}"
        self.layout_call(self.show_and_focus, self.shown_target, str(s.get("name", "")))
        self.remember(str(s["id"]))
        self.note(view.typing_note(str(s.get("name", ""))))

    def show_and_focus(self, tmux_name: str, label: str) -> None:
        self.panes.show(tmux_name, label)
        self.panes.focus_session()

    def note(self, text: str) -> None:
        """Says `text` on the status line for a few seconds, in place of the usual words."""
        self._note = text
        if self._note_timer is not None:
            self._note_timer.stop()
        self._note_timer = self.set_timer(NOTE_S, self.end_note)
        self.after_move(at_once=True)

    def end_note(self) -> None:
        self._note = ""
        self.after_move(at_once=True)

    def remember(self, sid: str) -> None:
        if sid != getattr(self, "_remembered", ""):
            self._remembered = sid
            keep(self.app.home, shown=sid)  # type: ignore[attr-defined]

    def detail(self, s: dict[str, Any] | None) -> str:
        if s is None:
            r = self.current_row()
            if r is not None:
                return f"Group « {r.group} »: Enter or ← → folds it."
            return ""
        state = view.session_state(s)
        tool = view.TOOL_LABELS.get(str(s.get("tool")), str(s.get("tool")))
        level = str(s.get("level") or "") if s.get("tool") != "shell" else ""
        words = view.state_mark(state, s) + (f" · {s['message']}" if state == "exited" and s.get("message") else "")
        return "\n".join(
            [
                words,
                f"{tool}" + (f" · level {level}" if level else ""),
                view.shortened(view.folder(str(s.get("cwd", ""))), self.room()),
            ]
        )

    @work(thread=True, group="tmux")
    def layout_call(self, fn: Callable[..., Any], *args: Any) -> None:
        try:
            with self._tmux_lock:  # one tmux step at a time: a zoom read then changed by two threads would undo itself
                fn(*args)
        except Exception as e:  # tmux said no: said once, the tree keeps going
            self.app.call_from_thread(self.failed, e)

    # ------------------------------------------------------------------ a letter that is not a command
    def on_key(self, event: events.Key) -> None:
        """Letters are the tree's commands. Any other key typed here is said to land in the tree, with the way to the
        session: typing that seems to go nowhere is how the panel of 0.2.1 lost its owner's words."""
        if not event.is_printable or event.key in self.command_keys():
            return
        s = self.selected_session()
        where = f"Enter: type in « {view.cut(str(s.get('name', '')), 24)} »" if s else "n: start a session"
        self.notify(f"That key went to the tree, where letters are commands. {where} · ? the keys.", timeout=6)

    def command_keys(self) -> set[str]:
        keys = {"space", "escape", "tab"}
        for b in self.BINDINGS:
            if isinstance(b, Binding):
                keys.update(k.strip() for k in b.key.split(","))
        return keys

    # ------------------------------------------------------------------ actions
    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        s = self.selected_session()
        if action in ("links", "rename", "move", "resume", "fork", "wrap_up", "stop", "restart", "archive", "remove"):
            if s is None:
                return False
            agent = s.get("tool") not in ("", None, "shell")
            running = s.get("state") == "running"
            if action in ("fork", "wrap_up") and not agent:
                return False
            if action in ("stop", "wrap_up") and not running:
                return False
        return True

    def dialog(self, screen: ModalScreen[Any], done: Callable[[Any], None] | None = None) -> None:
        """A dialog over the whole window (the tree pane widens while it is open; it narrows again at its end)."""
        self.layout_call(self.panes.tree_wide, True)
        self.app.push_screen(screen, done)

    def act(self, fn: Callable[[], Any], done: Callable[[Any], None] | None = None, doing: str = "") -> None:
        self._act(fn, done, doing)

    @work(thread=True, group="action")
    def _act(self, fn: Callable[[], Any], done: Callable[[Any], None] | None, doing: str) -> None:
        try:
            out = fn()
        except EngineError as e:
            said = "the engine did not answer in time: try again in a moment" if e.kind == "timeout" else str(e)
            self.app.call_from_thread(self.notify, (f"{doing}: " if doing else "") + said, severity="error", timeout=10)
        else:
            if done is not None:
                self.app.call_from_thread(done, out)
        self.app.call_from_thread(self.reload)

    def ask_then(self, question: str, fn: Callable[[], Any], doing: str, done: Callable[[Any], None] | None = None) -> None:
        self.dialog(Confirm(question), lambda yes: self.act(fn, done, doing) if yes else None)

    def action_enter(self) -> None:
        r = self.current_row()
        if r is None:
            return
        if r.session is None:
            self.action_fold(r.group not in self.folded)
            return
        self.show_session()
        self.layout_call(self.panes.focus_session)

    def action_fold(self, folded: bool) -> None:
        r = self.current_row()
        if r is None or not r.group:
            return
        group = r.group
        (self.folded.add if folded else self.folded.discard)(group)
        self._select_after = "g:" + group if folded else ""
        self.show_rows()
        self.act(lambda: self.client.fold(group, folded), doing="fold")

    def action_hide(self) -> None:
        self.layout_call(self.panes.hide_tree)

    def action_new(self) -> None:
        r = self.current_row()
        groups = [x.group for x in self.rows if x.session is None]
        parents = [(x.session["id"], f"{x.session['name']} · {x.session['id']}") for x in self.rows if x.session]
        app: Any = self.app

        def made(fields: dict[str, Any] | None) -> None:
            if fields:
                self.act(lambda: self.client.create(**fields), self.created, "start")

        self.dialog(NewSession(app.here, app.tools, groups, parents, group=r.group if r else ""), made)

    def created(self, s: dict[str, Any]) -> None:
        """A session made here (n, f): the cursor goes to it and it gets the keys, said on the status line."""
        self._select_after = self._focus_after = "s:" + str(s.get("id", ""))
        self.notify(f"« {s.get('name')} » started: what you type now reaches it. Ctrl+Space: back to the tree.")

    def action_links(self) -> None:
        s = self.selected_session()
        if s is None:
            return
        self.read_links(s)

    @work(thread=True, group="links")
    def read_links(self, s: dict[str, Any]) -> None:
        try:
            found = self.panes.links(f"am_{s['id']}")
        except Exception as e:
            self.app.call_from_thread(self.failed, e)
            return
        if not found:
            self.app.call_from_thread(self.notify, f"No link on « {s['name']} »'s screen.")
            return
        app: Any = self.app
        self.app.call_from_thread(self.dialog, Links(self.panes, app.home, str(s["name"]), found))

    def action_rename(self) -> None:
        s = self.selected_session()
        if s:
            self.dialog(AskText(f"Rename « {s['name']} »", str(s["name"])),
                        lambda name: self.act(lambda: self.client.rename(s["id"], name), doing="rename") if name else None)  # fmt: skip

    def action_move(self) -> None:
        s = self.selected_session()
        if not s:
            return
        groups = [x.group for x in self.rows if x.session is None]
        options = [("\x00none", "(no group)")] + [(g, g) for g in groups] + [("\x00new", "A new group…")]

        def to(group: str) -> None:
            self.act(lambda: self.client.move(s["id"], group), doing="move")

        def chosen(choice: str | None) -> None:
            if choice == "\x00new":
                self.dialog(AskText("A new group, for « " + str(s["name"]) + " »"), lambda g: to(g) if g else None)
            elif choice is not None:
                to("" if choice == "\x00none" else choice)

        self.dialog(Choose(f"Move « {s['name']} » to", options), chosen)

    def action_resume(self) -> None:
        s = self.selected_session()
        if s:
            self.read_conversations(s)

    @work(thread=True, group="action")
    def read_conversations(self, s: dict[str, Any]) -> None:
        try:
            convs = self.client.conversations(s["id"]) if s.get("tool") != "shell" else []
        except EngineError as e:
            self.app.call_from_thread(self.failed, e)
            return
        self.app.call_from_thread(self.choose_conversation, s, convs)

    def choose_conversation(self, s: dict[str, Any], convs: list[dict[str, Any]]) -> None:
        def go(conv: str) -> None:
            self.act(lambda: self.client.resume(s["id"], conv), lambda _o: self.renew(s, "resumed"), "resume")

        if len(convs) <= 1:
            what = (
                "its conversation"
                if convs
                else ("a fresh start (a shell has no conversation)" if s.get("tool") == "shell" else "its latest conversation")
            )
            self.ask_then(f"Resume « {s['name']} » on {what}? Its program starts again. y: resume · n: no",
                          lambda: self.client.resume(s["id"]), "resume", lambda _o: self.renew(s, "resumed"))  # fmt: skip
            return
        options = [
            (
                str(c.get("conversation")),
                f"{str(c.get('conversation'))[:8]} · {view.cut(str(c.get('title') or c.get('first') or ''), 48)}",
            )
            for c in convs
        ]
        self.dialog(Choose(f"Resume « {s['name']} » on which conversation? (the latest first)", options),
                    lambda c: go(c) if c else None)  # fmt: skip

    def action_fork(self) -> None:
        s = self.selected_session()
        if s:
            self.dialog(AskText(f"Fork « {s['name']} »: the copy's name", f"{s['name']} (fork)"[:60],
                                "A new session goes on from a copy of its conversation · Enter: fork · Escape: cancel"),
                        lambda name: self.act(lambda: self.client.fork(s["id"], name), self.created, "fork") if name else None)  # fmt: skip

    def action_wrap_up(self) -> None:
        s = self.selected_session()
        if s:
            self.ask_then(f"Wrap up « {s['name']} »? It writes its summary, then it is archived (kept in its history). y: wrap up · n: no",
                          lambda: self.client.wrap_up(s["id"]), "wrap up", lambda _o: self.notify("It is writing its summary."))  # fmt: skip

    def action_stop(self) -> None:
        s = self.selected_session()
        if s:
            self.ask_then(f"Stop « {s['name']} »? Its program ends; the record stays, r starts it again. y: stop · n: no",
                          lambda: self.client.stop(s["id"]), "stop")  # fmt: skip

    def action_restart(self) -> None:
        s = self.selected_session()
        if not s:
            return
        fn, done = (lambda: self.client.restart(s["id"])), (lambda _o: self.renew(s, "started again"))
        if s.get("state") == "running":  # a fresh start ends the program at work: asked first
            self.ask_then(view.restart_question(s), fn, "restart", done)
        else:
            self.act(fn, done, "restart")

    def renew(self, s: dict[str, Any], how: str) -> None:
        """Restarted or resumed: shown again (its tmux session may be a new one) and given the keys."""
        self.notify(f"« {s['name']} » {how}: what you type now reaches it. Ctrl+Space: back to the tree.")
        if self.selected_session() is not None and self.selected_session()["id"] == s["id"]:  # type: ignore[index]
            self.into(s)
        else:
            self._select_after = self._focus_after = "s:" + str(s["id"])

    def action_archive(self) -> None:
        s = self.selected_session()
        if s:
            self.ask_then(f"Archive « {s['name']} »? Its program ends, it leaves the tree; its record and conversations stay. y: archive · n: no",
                          lambda: self.client.archive(s["id"]), "archive")  # fmt: skip

    def action_remove(self) -> None:
        s = self.selected_session()
        if s:
            self.ask_then(f"Remove « {s['name']} » and forget it? Its program ends and its record is deleted; this cannot be undone. y: remove · n: no",
                          lambda: self.client.remove(s["id"]), "remove")  # fmt: skip

    def action_keys(self) -> None:
        keys = [(FOCUS_WORDS, "between the tree and the session (also a click)"),
                ("Enter", "type in the session: everything typed reaches it"),
                ("↑ ↓", "choose a session: it shows on the right at once"), ("← →", "fold or unfold a group")]  # fmt: skip
        for b in self.BINDINGS:
            if isinstance(b, Binding) and b.show and b.action not in ("keys", "enter"):
                keys.append((b.key_display or b.key, b.description))
        keys.append(("Ctrl+T", "light or dark"))
        keys.append(("Ctrl+B", "in the session: tmux's prefix (Ctrl+B Ctrl+B sends it to the program)"))
        self.dialog(Keys("Panel", keys))

    def action_quit(self) -> None:
        self.app.exit()


class Tree(App):
    TITLE = "manAIger"
    CSS = CSS + TREE_CSS
    ENABLE_COMMAND_PALETTE = False
    BINDINGS = [Binding("ctrl+t", "theme", "Theme", show=False)]

    def __init__(
        self, client: Client, layout: Layout, home: str = "", here: str = "", refresh_s: float = 1.0, said: str = ""
    ) -> None:
        super().__init__()
        self.client, self.panes, self.home, self.here, self.refresh_s, self.said = client, layout, home, here, refresh_s, said
        self.tools: dict[str, dict[str, Any]] = view.tool_info(dict(view.TOOL_LABELS))

    def on_mount(self) -> None:
        self.theme = kept_theme(self.home)
        self.push_screen(TreeScreen())
        self.read_tools()
        if self.said:
            self.notify(self.said[:1].upper() + self.said[1:] + ".", timeout=10)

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
