"""The parts of the two panes that need no Textual (Loop 003): links found on a screen, the rows of the narrow tree,
the panel session's commands. No tmux server is started here."""

import os
import re
import unittest
from unittest import mock

from manager.panel import layout, pane, view
from manager.tmux import Tmux


class FindLinksTest(unittest.TestCase):
    def test_a_link_joined_by_tmux_is_found_whole(self):
        url = "https://claude.ai/oauth/authorize?code=true&client_id=" + "a" * 120 + "&state=xyz"
        text = f"Browser didn't open? Use the url below to sign in:\n\n{url}\n\nPaste code here if prompted >\n"
        self.assertEqual(layout.find_links(text, 80), [url])

    def test_a_link_a_program_cut_at_the_right_edge_is_followed(self):
        url = "https://example.com/" + "b" * 130
        width = 60
        rows = [url[i : i + width] for i in range(0, len(url), width)]  # the program's own wrap, one row per line
        text = "Open this:\n" + "\n".join(rows) + "\n> \n"
        self.assertEqual(layout.find_links(text, width), [url])

    def test_a_short_link_is_not_followed_onto_the_next_line(self):
        text = "see https://example.com/a.\nnext-line-words\n"
        self.assertEqual(layout.find_links(text, 80), ["https://example.com/a"])

    def test_only_http_and_https_the_newest_first_each_once(self):
        text = "ftp://x.example/a file:///etc/passwd\nhttps://one.example/x (https://two.example/y)\nhttps://one.example/x\n"
        self.assertEqual(layout.find_links(text, 0), ["https://one.example/x", "https://two.example/y"])

    def test_open_refuses_what_is_not_a_plain_web_link(self):
        with (
            mock.patch.object(layout, "opener", return_value=["/bin/true"]),
            mock.patch.object(layout.subprocess, "Popen") as run,
        ):
            self.assertFalse(layout.open_link("file:///etc/passwd"))
            self.assertFalse(layout.open_link("https://a.example/\x1b]52;c;x"))
            self.assertTrue(layout.open_link("https://a.example/ok"))
            self.assertEqual(run.call_count, 1)
        with mock.patch.object(layout, "opener", return_value=None):
            self.assertFalse(layout.open_link("https://a.example/ok"))


class PanelSessionTest(unittest.TestCase):
    def test_the_panel_session_is_never_an_engine_session_and_names_the_socket(self):
        t = Tmux("manager-some-socket", binary="/usr/bin/tmux")
        with self.assertRaises(ValueError):
            layout.Layout(t, "am_1234")
        lay = layout.Layout(t, "panel-42")
        argv = lay.attach_argv()
        self.assertEqual(argv[:3], ["/usr/bin/tmux", "-L", "manager-some-socket"])
        self.assertIn("destroy-unattached", argv)
        self.assertIn("=panel-42", argv)

    def test_the_engine_record_names_its_tmux_server(self):
        import tempfile

        from manager import engine

        home = tempfile.mkdtemp(prefix="mgr-lay-")
        self.addCleanup(lambda: __import__("shutil").rmtree(home, True))
        engine.write_record(home, 1, "i", "v", "manager-from-record", "/tmp/x")
        t = layout.engine_tmux(home, "manager-from-settings")
        self.assertEqual((t.socket, t.env.get("TMUX_TMPDIR")), ("manager-from-record", "/tmp/x"))
        os.remove(engine.record_path(home))
        self.assertEqual(layout.engine_tmux(home, "manager-from-settings").socket, "manager-from-settings")

    def test_every_tmux_command_line_of_the_panel_is_built_in_one_place(self):
        """No module of the panel calls tmux but through Tmux.run or layout.tmux_argv (both name the socket)."""
        here = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "manager", "panel")
        for name in os.listdir(here):
            if name.endswith(".py"):
                with open(os.path.join(here, name), encoding="utf-8") as f:
                    text = f.read()
                found = re.findall(r"\[\s*[\"']tmux[\"']", text)  # a command list that starts with a bare tmux
                self.assertEqual(found, [], name)


class TreeRowsTest(unittest.TestCase):
    tree = {
        "groups": [
            {"name": "", "sessions": [{"id": "a", "name": "Shell", "tool": "shell", "state": "running", "activity": "idle"}]},
            {"name": "Backend", "folded": True, "sessions": [
                {"id": "b", "name": "Agent", "tool": "claude", "state": "running", "activity": "approval", "level": "ask"},
                {"id": "c", "name": "Child", "tool": "codex", "state": "exited", "parent": "b", "level": "full", "exit_status": 3},
            ]},
        ]
    }  # fmt: skip

    def test_lines_marks_and_folding(self):
        rows = view.tree_rows(self.tree)
        self.assertEqual(view.waiting_count(rows), 1)
        self.assertEqual([r.key for r in view.visible_rows(rows, {"Backend"})], ["s:a", "g:Backend"])
        self.assertEqual(len(view.visible_rows(rows, set())), 4)
        lines = {r.key: view.tree_line(r, 28, r.group == "Backend" and r.session is None, 1) for r in rows}
        self.assertEqual(lines["s:a"], "○ ❯ Shell")
        self.assertEqual(lines["g:Backend"], "▸ Backend 2 · 1⚑")
        self.assertEqual(lines["s:b"], "  ◆ ✻ Agent ?")
        self.assertEqual(lines["s:c"], "  └ ✕ ◎ Child !")
        for line in lines.values():
            self.assertLessEqual(len(line), 28)
        long = view.Row("s:x", 0, "", {"name": "n" * 80, "tool": "shell", "state": "running"})
        self.assertEqual(len(view.tree_line(long, 20)), 20)

    def test_the_status_line(self):
        s = self.tree["groups"][1]["sessions"][1]
        self.assertEqual(view.status_text(s, 2), "« Child » ✕ ended 3 · 2 waiting for you")
        self.assertEqual(view.status_text(None, 0), "")


class PaneWordsTest(unittest.TestCase):
    def test_what_the_session_pane_says_while_it_waits(self):
        self.assertIn("No session shown", "\n".join(pane.waiting_words("", False)))
        self.assertIn("« Alpha » has stopped", "\n".join(pane.waiting_words("Alpha", True)))
        detached = "\n".join(pane.waiting_words("Alpha", False))
        self.assertIn("Enter: show it again", detached)
        self.assertIn(layout.FOCUS_WORDS, detached)


if __name__ == "__main__":
    unittest.main()
