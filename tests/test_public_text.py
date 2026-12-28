"""The repository is public: no tracked file may name a person's home folder or computer."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import check_public as cp  # noqa: E402


class PublicText(unittest.TestCase):
    def test_no_tracked_file_has_a_private_detail(self) -> None:
        self.assertEqual([f for n in cp.tracked() for f in cp.findings(n, (ROOT / n).read_bytes())], [])

    def test_each_file_pattern_fires(self) -> None:
        for bad in (b"see /Users/someone/x", b"-Users-someone-x", b"at /home/someone/x", b"on the Mac mini", b"a MacBook Air",
                    b"claude.ai/code/session_01x", b"branch jam/quiet-lamport-1a2b3c", b"AKIA" + b"A" * 16):
            self.assertEqual(len(cp.findings("f", bad)), 1, bad)
        self.assertEqual(cp.findings("f", b"/Users/<name>/ on macOS, William M. (Mac) Thornberry"), [])

    def test_commit_names_emails_and_messages(self) -> None:
        good = "pranava0x0\n1+pranava0x0@users.noreply.github.com\nGitHub\nnoreply@github.com\nFix a date"
        self.assertEqual(cp.commit_findings("abc", good), [])
        bad = "A Person\nperson@example.com\nGitHub\nnoreply@github.com\nFix /Users/someone/x"
        self.assertEqual(len(cp.commit_findings("abc", bad)), 3)
        self.assertEqual(len(cp.commit_findings("abc", good + "\n\nCo-Authored-By: An Agent <a@example.com>")), 1)
        self.assertEqual(len(cp.commit_findings("abc", good.replace("pranava0x0\n", "Claude\n", 1))), 1)


if __name__ == "__main__":
    unittest.main()
