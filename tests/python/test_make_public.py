"""tools/make_public.py: the public tree is the tracked files minus the private-only ones, and it is checked."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_public  # noqa: E402
import make_public  # noqa: E402

HAS_INDEX = os.path.isfile(os.path.join(ROOT, ".git", "index"))


@unittest.skipUnless(HAS_INDEX, "a git checkout is needed")
class MakePublicTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="manager-public-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_the_index_reader_agrees_with_git(self):
        if not shutil.which("git"):
            self.skipTest("git is needed to compare")
        out = subprocess.run(["git", "-C", ROOT, "ls-files", "-z"], capture_output=True, text=True, check=True).stdout
        self.assertEqual(check_public.tracked(ROOT), [p for p in out.split("\0") if p])

    def test_it_writes_the_tracked_files_minus_the_private_ones(self):
        dest = os.path.join(self.tmp, "public")
        lines = []
        self.assertEqual(make_public.make(dest, out=lines.append), 0, lines)
        written = check_public.files(dest)
        self.assertEqual(sorted(written), sorted(make_public.public_files()))
        for private in check_public.PRIVATE_ONLY:
            self.assertNotIn(private, written)
        self.assertIn("README.md", written)
        self.assertFalse(os.path.exists(os.path.join(dest, ".git")))
        self.assertIn("nothing found", lines[-1])

    def test_it_refuses_a_folder_that_is_not_empty_and_writes_nothing(self):
        with open(os.path.join(self.tmp, "keep.txt"), "w") as f:
            f.write("mine")
        lines = []
        self.assertEqual(make_public.make(self.tmp, out=lines.append), 2)
        self.assertEqual(os.listdir(self.tmp), ["keep.txt"])
        self.assertIn("not an empty folder", lines[0])

    def test_it_refuses_a_folder_inside_the_repository(self):
        self.assertEqual(make_public.make(os.path.join(ROOT, "build-public"), out=lambda _: None), 2)
        self.assertFalse(os.path.exists(os.path.join(ROOT, "build-public")))

    def test_the_check_runs_on_the_tree_and_finds_a_leak(self):
        dest = os.path.join(self.tmp, "public")
        make_public.make(dest, out=lambda _: None)
        with open(os.path.join(dest, "notes.md"), "w") as f:
            f.write("see /home/" + "someone/work\n")
        self.assertEqual(check_public.check(dest, out=lambda _: None), 1)


if __name__ == "__main__":
    unittest.main()
