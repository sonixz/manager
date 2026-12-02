"""A sessions.sqlite3 made by Agent Manager GD at bbd88a0 opens here.

The fixture is a SQL dump of a database built by the source's own code at bbd88a0 (engine/store.py, and the repos,
MCP catalog, machine requests and sandboxes modules, which add their tables to the same file), with three sessions,
a conversation, a summary, a review comment and a group. Only the session ids were fixed for the test.
"""

import os
import shutil
import sqlite3
import tempfile
import unittest

from manager.sessions import Sessions
from manager.store import Store
from manager.tmux import Tmux

FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "agmgd-bbd88a0-sessions.sql")


class StoreCompatTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="manager-compat-")
        self.path = os.path.join(self.tmp, "data", "sessions.sqlite3")
        os.makedirs(os.path.dirname(self.path))
        with open(FIXTURE, encoding="utf-8") as f, sqlite3.connect(self.path) as db:
            db.executescript(f.read())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_the_source_database_opens_with_its_records(self):
        store = Store(self.path)
        live = store.all()
        self.assertEqual(sorted(r["name"] for r in live), ["Helper", "Lead"])
        lead = store.get("aaaa1111")
        self.assertEqual(
            (lead["level"], lead["access"], lead["model"], lead["remote_control"]), ("edits", "contained", "opus", 1)
        )
        self.assertEqual(store.get("bbbb2222")["parent"], "aaaa1111")
        self.assertEqual([r["name"] for r in store.all(archived=True)], ["Old one"])
        self.assertEqual(store.conversations("aaaa1111")[0]["conversation"], "11111111-2222-3333-4444-555555555555")
        self.assertIn("A summary.", store.summaries(sid="aaaa1111")[0]["text"])
        self.assertEqual(store.comments("aaaa1111")[0]["text"], "Name it better")
        self.assertEqual([(g["name"], g["level"]) for g in store.groups()], [("Shop", "edits")])

    def test_the_engine_lists_them_and_adds_only_its_own_table(self):
        tmux = Tmux("manager-compat", tmpdir=self.tmp)  # no server is started: nothing runs, every session is missing
        sessions = Sessions(Store(self.path), tmux, self.tmp)
        listed = {d["id"]: d for d in sessions.list()}
        self.assertEqual(set(listed), {"aaaa1111", "bbbb2222"})
        self.assertEqual(listed["aaaa1111"]["state"], "missing")
        self.assertEqual(listed["aaaa1111"]["last_conversation"], "11111111-2222-3333-4444-555555555555")
        with sqlite3.connect(self.path) as db:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.assertIn("session_tokens", tables)
        self.assertIn("sandboxes", tables)  # the source's other tables stay, untouched


if __name__ == "__main__":
    unittest.main()
