"""`manager panel` before the panel opens, and what the panel shows as plain data. No interface library needed: these
run with or without the extra « panel »."""

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest

from manager import sessions
from manager.panel import view

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NO_TEXTUAL = "import sys; sys.modules['textual'] = None; "
FAKE_TEXTUAL = (
    "import importlib.machinery, sys, types; m = types.ModuleType('textual'); "
    "m.__spec__ = importlib.machinery.ModuleSpec('textual', None); sys.modules['textual'] = m; "
)
MAIN = "from manager.__main__ import main; sys.exit(main(['panel']))"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class PanelCommandTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="mgr-pc-", dir="/tmp")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.port = free_port()

    def run_code(self, code):
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": self.tmp,
            "LANG": "C.UTF-8",
            "PYTHONPATH": ROOT,
            "MANAGER_HOME": os.path.join(self.tmp, "data"),
            "MANAGER_PORT": str(self.port),
            "MANAGER_TMUX_SOCKET": "manager-pc-test",
        }
        return subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=30, cwd=self.tmp)

    def one_line(self, out, code, *words):
        self.assertEqual(out.returncode, code, out.stderr)
        lines = out.stderr.strip().splitlines()
        self.assertEqual(len(lines), 1, out.stderr)
        for w in words:
            self.assertIn(w, lines[0])

    def test_without_the_library_it_says_how_to_install_it(self):
        self.one_line(self.run_code(NO_TEXTUAL + MAIN), 6, "Textual", 'pip install "manager[panel]"')

    def test_without_an_engine_it_says_how_to_start_one(self):
        self.one_line(self.run_code(FAKE_TEXTUAL + MAIN), 7, "no engine has started", "python3 -m manager")
        os.makedirs(os.path.join(self.tmp, "data", "runtime"))
        with open(os.path.join(self.tmp, "data", "runtime", "api_token"), "w") as f:
            f.write("a-token-of-an-engine-that-is-not-running\n")
        out = self.run_code(FAKE_TEXTUAL + MAIN)
        self.one_line(out, 7, "no engine answers", f"127.0.0.1:{self.port}", "python3 -m manager")
        self.assertNotIn("a-token-of", out.stderr)

    def test_the_engine_and_the_plain_commands_import_no_interface_library(self):
        code = (
            "import sys\n"
            "import manager, manager.api, manager.sessions, manager.mcp_agents, manager.hook, manager.client\n"
            "import manager.__main__, manager.panel, manager.panel.view\n"
            "print(sorted(m for m in sys.modules if m.split('.')[0] in ('textual', 'rich')))"
        )
        out = self.run_code(code)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.strip(), "[]")


def s(sid, name, grp="", parent="", **more):
    return {"id": sid, "name": name, "grp": grp, "parent": parent, **more}


class ViewTest(unittest.TestCase):
    def test_the_tree_puts_children_under_their_parent_inside_each_group(self):
        tree = {
            "groups": [
                {"name": "", "sessions": [s("a", "Alone"), s("k", "Kid of b", parent="b")]},
                {
                    "name": "Backend",
                    "sessions": [
                        s("b", "Lead", "Backend"),
                        s("c", "Helper", "Backend", "b"),
                        s("d", "Helper's helper", "Backend", "c"),
                        s("e", "Other", "Backend"),
                    ],
                },
                {"name": "Empty", "sessions": []},
            ]
        }
        rows = view.tree_rows(tree)
        self.assertEqual(
            [(r.key, r.depth) for r in rows],
            [("s:a", 0), ("s:k", 0), ("g:Backend", 0), ("s:b", 1), ("s:c", 2), ("s:d", 3), ("s:e", 1), ("g:Empty", 0)],
        )
        self.assertEqual(view.name_cell(rows[2]), "▾ Backend (4)")
        self.assertEqual(view.name_cell(rows[4]), "    └ Helper")
        self.assertEqual(view.name_cell(rows[3]), "  Lead")

    def test_a_loop_of_parents_shows_each_session_once(self):
        rows = view.tree_rows({"groups": [{"name": "", "sessions": [s("a", "A", parent="b"), s("b", "B", parent="a")]}]})
        self.assertEqual(sorted(r.key for r in rows), ["s:a", "s:b"])

    def test_names_and_folders_fit_their_column(self):
        long = view.Row("s:x", 3, "G", s("x", "A name that is much longer than the column"))
        self.assertEqual(len(view.name_cell(long)), view.NAME_ROOM)
        self.assertTrue(view.name_cell(long).endswith("…"))
        self.assertEqual(view.shortened("/one/two/three/four", 10), "…hree/four")
        self.assertEqual(view.shortened("/short", 10), "/short")
        self.assertEqual(view.folder("/home/you/code/x", "/home/you"), "~/code/x")
        self.assertEqual(view.folder("/home/youth", "/home/you"), "/home/youth")

    def test_a_relative_folder_is_taken_from_where_the_panel_is(self):
        self.assertEqual(view.whole_path("api", "/srv/work"), "/srv/work/api")
        self.assertEqual(view.whole_path("../x", "/srv/work"), "/srv/x")
        self.assertEqual(view.whole_path("~/y", "/srv/work"), "~/y")
        self.assertEqual(view.whole_path("/abs", "/srv/work"), "/abs")
        self.assertEqual(view.whole_path("  ", "/srv/work"), "/srv/work")

    def test_the_panel_offers_what_the_engine_accepts(self):
        self.assertEqual([v for v, _ in view.LEVELS if v], sessions.OWNER_LEVELS)
        self.assertEqual([v for v, _ in view.ACCESS if v], sessions.ACCESS)
        self.assertEqual({k for k, _ in view.KEYS}, sessions.Sessions.KEYS)
        self.assertEqual(set(view.TOOL_LABELS), set(sessions.TOOLS))
        for state in ("working", "approval", "waiting", "done", "idle", "exited", "missing", "archived"):
            self.assertLessEqual(len(view.STATE_MARKS[state]), view.STATE_ROOM)

    def test_the_line_of_figures(self):
        host = {"memory": {"total": 16 << 30, "used": 5 << 30}, "cpu": 0.125, "sessions": [{}], "sessions_bytes": 300 << 20}
        usage = {"days": [{"day": "2026-12-01", "total": 5}, {"day": "2026-12-02", "total": 12345}]}
        self.assertEqual(
            view.host_line(host, usage, "2026-12-02"),
            "memory 5.0 GB of 16.0 GB · processor 12 % · sessions 300.0 MB · tokens today 12 345",
        )
        self.assertEqual(view.host_line({"memory": {}, "cpu": None}, None, "2026-12-02"), "")
        self.assertEqual(view.host_line(None, {"days": []}, "2026-12-02"), "tokens today 0")


if __name__ == "__main__":
    unittest.main()
