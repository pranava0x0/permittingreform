"""The folds on a section page of the law (tools/section_details.py): existing law with struck and inserted words,
the summary written for the September 30 draft, and the text's path through Congress."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import asamended  # noqa: E402
import section_details as sd  # noqa: E402


def squash(t: str) -> str:
    return re.sub(r"\s+", " ", t).strip()


class Segments(unittest.TestCase):
    def test_an_edit_strikes_and_inserts_whole_words_and_keeps_shared_ones(self):
        segs = asamended.segments({"current": ["not less than every 4 years after approval"],
                                   "edits": [["not less than every 4 years", "not less than every 2 years"]]})
        self.assertEqual(segs, [("eq", "not less than every "), ("del", "4"), ("ins", "2"), ("eq", " years after approval")])

    def test_a_changed_digit_is_shown_as_the_whole_figure(self):
        segs = asamended.segments({"current": ["shall not exceed $1,000,000."], "edits": [["$1,000,000.", "$2,000,000."]]})
        self.assertIn(("del", "$1,000,000."), segs)
        self.assertIn(("ins", "$2,000,000."), segs)

    def test_words_inserted_with_nothing_struck(self):
        segs = asamended.segments({"current": ["of this title, or another provision"], "edits": [["of this title,", "of this title, an exclusion set by Congress,"]]})
        self.assertEqual("".join(t for k, t in segs if k != "ins"), "of this title, or another provision")
        self.assertEqual("".join(t for k, t in segs if k != "del"), "of this title, an exclusion set by Congress, or another provision")

    def test_an_edit_that_rewrites_an_earlier_edits_words_still_reads_back(self):
        e = {"current": ["a b c d"], "edits": [["b c", "x y"], ["x y d", "x z d"]]}
        segs = asamended.segments(e)
        self.assertEqual(squash("".join(t for k, t in segs if k != "ins")), "a b c d")
        self.assertEqual(squash("".join(t for k, t in segs if k != "del")), "a x z d")

    def test_text_the_bill_writes_whole_is_one_inserted_run(self):
        self.assertEqual(asamended.segments({"amended": ["(5) new item; or"]}), [("ins", "(5) new item; or")])


class RealData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.errors: list[str] = []
        cls.d = sd.load(cls.errors)
        cls.doc = json.loads((ROOT / "data/statute_as_amended.json").read_text(encoding="utf-8"))["actions"]
        cls.passed = {s["number"]: asamended.norm(" ".join(l[2] for l in s["lines"]))
                      for s in json.loads((ROOT / "data/bill/passed_sections.json").read_text(encoding="utf-8"))["sections"]}

    def test_it_loads_clean_and_covers_every_signed_section(self):
        self.assertEqual(self.errors, [])
        self.assertEqual(set(self.d), set(self.passed))

    def test_every_passage_in_the_file_is_on_its_sections_page(self):
        want = {k for k, v in self.doc.items() if "current" in v or "amended" in v}
        got = {p["id"] for x in self.d.values() for p in x["code"]}
        self.assertEqual(got, want)
        self.assertTrue(want)

    def test_each_redline_reads_back_to_the_law_before_and_after(self):
        for x in self.d.values():
            for p in x["code"]:
                entry = self.doc[p["id"]]
                if "current" not in entry:
                    continue
                after = "\n".join(entry["current"])
                for old, new in entry["edits"]:
                    after = after.replace(old, new)
                self.assertEqual(squash("".join(t for k, t in p["segments"] if k != "ins")), squash("\n".join(entry["current"])), p["id"])
                self.assertEqual(squash("".join(t for k, t in p["segments"] if k != "del")), squash(after), p["id"])

    def test_every_signed_section_has_a_summary_read_against_its_own_words(self):
        late = {c["section"] for c in json.loads((ROOT / "data/bill/passed_changes.json").read_text(encoding="utf-8"))["changes"]}
        signed = json.loads((ROOT / "data/bill/signed_summaries.json").read_text(encoding="utf-8"))["sections"]
        self.assertEqual(set(self.d), set(self.passed))
        for n, x in self.d.items():
            self.assertTrue(x["summary"]["plain"].strip(), n)
            same = x["congress"]["status"] in sd.SAME and n not in late
            # A draft summary stands only for words that never changed; every other section has one read against the signed text.
            if not same:
                self.assertIn(n, signed)
            if n in signed:
                self.assertEqual(x["summary"]["plain"], signed[n]["plain"], n)
                self.assertIn(signed[n]["basis"], ("written", "revised", "confirmed"), n)
                self.assertEqual(signed[n]["basis"] == "written", x["congress"]["status"] == "new", n)

    def test_a_signed_summary_that_quotes_words_the_section_lacks_is_an_error(self):
        path = ROOT / "data/bill/signed_summaries.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["sections"]["1134"]["quotes"] = [{"text": "words the section does not have", "why": "x"}]
        real = sd.json.loads
        def fake(text):
            out = real(text)
            return doc if isinstance(out, dict) and "read" in out else out
        sd.json.loads, errors = fake, []
        try:
            sd.load(errors)
        finally:
            sd.json.loads = real
        self.assertTrue(any("1134" in m and "quote" in m for m in errors), errors)

    def test_every_quote_shown_is_in_the_signed_section(self):
        for n, x in self.d.items():
            for q in x.get("summary", {}).get("quotes", []):
                self.assertIn(asamended.norm(q["text"]), self.passed[n], n)


class Render(unittest.TestCase):
    def test_struck_then_inserted_words_are_parted_by_a_space_and_escaped(self):
        self.assertEqual(sd.runs([("eq", "a <b> "), ("del", "x"), ("ins", "y"), ("eq", ".")]), "a &lt;b&gt; <del>x</del> <ins>y</ins>.")

    def test_a_section_with_no_passage_gets_no_code_fold(self):
        self.assertEqual(sd.code_fold([]), "")

    def test_unchanged_text_is_one_line_and_names_the_drafts_number(self):
        out = sd.congress_part({"status": "moved", "id": "2118", "draft": "2115", "struck": 0, "inserted": 0, "points": [], "late": []}, "tracker.html", "2118")
        self.assertNotIn("<details", out)
        self.assertIn("Sec. 2115 in the draft", out)

    def test_an_edited_section_links_to_the_word_by_word_view(self):
        out = sd.congress_part({"status": "edited", "id": "2101", "draft": "2101", "struck": 1, "inserted": 2, "points": ["Adds x."],
                                "late": [{"note": "Drops y.", "old": "a y", "new": "a"}]}, "tracker.html", "2101")
        self.assertIn('href="../tracker.html#/amendments/sec/2101"', out)
        self.assertIn("struck 1 word of", out)
        self.assertIn("<li>Adds x.</li>", out)
        self.assertIn("<del>a y</del> <ins>a</ins>", out)

    def test_a_late_change_to_otherwise_unchanged_text_is_a_fold(self):
        out = sd.congress_part({"status": "unchanged", "id": "2102", "draft": "2102", "struck": 0, "inserted": 0, "points": [],
                                "late": [{"note": "Fixes z.", "old": "a", "new": "b"}]}, "tracker.html", "2102")
        self.assertIn("<details", out)
        self.assertIn("edited before passage", out)

    def test_first_sentence_stops_at_the_first_full_stop_not_an_abbreviation(self):
        self.assertEqual(sd.first_sentence("Amends the U.S. Code. Then more."), "Amends the U.S. Code.")
        self.assertEqual(sd.first_sentence("One sentence only"), "One sentence only")


if __name__ == "__main__":
    unittest.main()
