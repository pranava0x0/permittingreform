"""The blocked-site reading step: link picking, refusal detection, and a full run on made-up pages."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import blocked_reads as B  # noqa: E402


class Picking(unittest.TestCase):
    def test_only_headline_links_on_the_same_site_count(self):
        got = B.article_links("example.org", "https://www.example.org/news/", [
            ("/news/a-story?utm=1#top", "A story with a headline"), ("/about", "About us"),
            ("https://other.org/x", "Another site has a story"), ("/news/", "Back to all the news")])
        self.assertEqual(got, {"https://www.example.org/news/a-story": "A story with a headline"})

    def test_a_human_check_is_refused_and_an_article_is_not(self):
        self.assertTrue(B.refused("Just a moment... " + "x " * 200))
        self.assertTrue(B.refused("short"))
        self.assertFalse(B.refused("The gate said access denied. " + "word " * 1200))

    def test_the_law_is_found_by_its_names_and_not_by_a_code_section(self):
        for text in ("BAAJA passed", "S. 5848", "H.R. 2347", "the new permitting law"):
            self.assertTrue(B.LAW.search(text), text)
        for text in ("33 U.S.C. 2347c", "a permitting office", "band baaja"[:4]):
            self.assertFalse(B.LAW.search(text), text)


class Run(unittest.TestCase):
    def run_main(self, pages, out, *argv):
        def fake(urls, browser):
            return {u: pages.get(u, {"why": "HTTP 403"}) for u in urls}
        said = io.StringIO()
        with mock.patch.object(B, "OUT", out), mock.patch.object(B, "fetch_all", fake), \
                mock.patch.object(B, "LISTINGS", {"a.org": ["https://a.org/"], "b.org": ["https://b.org/"]}), \
                mock.patch.object(B, "WATCHED", {}), mock.patch.object(B, "held_urls", set), \
                mock.patch.object(sys, "argv", ["blocked_reads", "--no-browser", *argv]), redirect_stdout(said), redirect_stderr(said):
            code = B.main()
        return code, json.loads((out / "report.json").read_text()), said.getvalue()

    def test_a_refused_site_is_named_and_an_opened_article_is_not_opened_twice(self):
        pages = {"https://a.org/": {"text": "x", "links": [("/one", "Story one is about BAAJA"), ("/two", "Story two is something else")], "how": "plain fetch"},
                 "https://a.org/one": {"text": "BAAJA and more BAAJA", "links": [], "how": "plain fetch"},
                 "https://a.org/two": {"text": "nothing here", "links": [], "how": "plain fetch"}}
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            code, report, said = self.run_main(pages, out)
            self.assertEqual(code, 1)
            self.assertIn("NOT READ b.org: HTTP 403", said)
            self.assertEqual([h["url"] for h in report["hits"]], ["https://a.org/one"])
            code, report, _ = self.run_main(pages, out)
            self.assertEqual((report["sites"]["a.org"]["new"], report["hits"]), (0, []))

    def test_nothing_read_is_its_own_exit_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self.run_main({}, Path(tmp))[0], 2)


if __name__ == "__main__":
    unittest.main()
