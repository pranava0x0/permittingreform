"""S. 5848's changes to the law: parsed from govinfo's text, each tied to a section of the passed text."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import s5848  # noqa: E402


class S5848Test(unittest.TestCase):
    def test_real_text_parses_clean(self) -> None:
        errors: list[str] = []
        doc = s5848.build(errors)
        self.assertEqual(errors, [])
        self.assertEqual([c["id"] for c in doc["changes"]], list("abcdefghijk") + ["l(1)", "l(2)"])
        by = s5848.by_section(doc)
        for n in ("1110", "1304", "1202", "1401", "1402", "1403", "2101", "2107", "2114", "2117", "2301", "2302"):
            self.assertIn(n, by, n)
        self.assertEqual(by["2107"], ["h", "i"])
        self.assertTrue(all(c["note"] and "``" not in c["text"] for c in doc["changes"]))

    def test_struck_phrase_missing_from_law_fails(self) -> None:
        raw = s5848.TEXT.read_text(encoding="utf-8").replace("striking ``$200,000,000''", "striking ``$250,000,000''")
        errors: list[str] = []
        with mock.patch.object(Path, "read_text", lambda self, **kw: raw if self == s5848.TEXT else Path.read_bytes(self).decode("utf-8")):
            s5848.build(errors)
        self.assertTrue(any("$250,000,000" in e and "2302" in e for e in errors), errors)

    def test_section_not_in_law_fails(self) -> None:
        raw = s5848.TEXT.read_text(encoding="utf-8").replace("Section \n2114(a) of", "Section \n2199(a) of")
        self.assertIn("2199(a)", raw)
        errors: list[str] = []
        with mock.patch.object(Path, "read_text", lambda self, **kw: raw if self == s5848.TEXT else Path.read_bytes(self).decode("utf-8")):
            s5848.build(errors)
        self.assertTrue(any("2199" in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main()
