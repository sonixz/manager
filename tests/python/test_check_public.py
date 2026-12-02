"""tools/check_public.py: it finds what must not go public, and finds nothing in this repository's tracked files."""

import os
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_public  # noqa: E402


class CheckPublicTest(unittest.TestCase):
    def test_it_finds_paths_keys_words_and_quotes(self):
        # built in pieces, so that this file itself stays clean for the check
        for line in [
            "cd /home/" + "someone/code",
            "C:\\" + "Users\\someone\\x",
            "key: sk-ant-" + "a" * 30,
            "-----BEGIN OPENSSH " + "PRIVATE KEY-----",
            'password = "' + "b" * 24 + '"',
            "it is a seam" + "less engine",
            chr(171) + " on garde le contrôle " + chr(187),
        ]:
            self.assertTrue(check_public.scan_line(line), line)

    def test_placeholders_and_plain_text_pass(self):
        for line in ["/home/you/code/shop", "/mnt/c/code/project", "echo déjà « vu » — ok", "Claude Code and Codex"]:
            self.assertEqual(check_public.scan_line(line), [], line)

    @unittest.skipUnless(shutil.which("git") and os.path.isdir(os.path.join(ROOT, ".git")), "a git checkout is needed")
    def test_the_tracked_files_are_clean(self):
        out = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "check_public.py")], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout)


if __name__ == "__main__":
    unittest.main()
