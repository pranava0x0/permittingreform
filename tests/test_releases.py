"""Agency release collection (tools/sources/releases.py): parsing, matching, leads, response classes, registry."""
import datetime
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from sources import releases as R  # noqa: E402
from sources.common import SourceError  # noqa: E402

FIX = ROOT / "tests/fixtures/releases"


def fixture(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


class MatchTests(unittest.TestCase):
    GOOD = [
        ("Public Law 119-155", "Public Law 119-155"),
        ("under P.L. 119-155 today", "P.L. 119-155"),
        ("Pub. L. 119-155 section 3", "Pub. L. 119-155"),
        ("Pub. L. No. 119-155", "Pub. L. No. 119-155"),
        ("see H.R. 2347 for text", "H.R. 2347"),
        ("the S. 5848 follow-up", "S. 5848"),
        ("the Bipartisan American Affordability and Jobs Act of 2026", "Bipartisan American Affordability and Jobs Act"),
        ("the BAAJA timeline", "BAAJA"),
        ("BAAJA's deadlines", "BAAJA"),
    ]
    BAD = [
        "baaja", "BAAJAX", "XBAAJA", "Baaja", "permitting reform", "section 106 of the Act",
        "Public Law 119-15", "Public Law 119-1556", "Public Law 118-155",
        "H.R. 23470", "H.R. 2348", "S. 58480", "S. 5849", "Pub. L. 119-156", "", None,
    ]

    def test_each_pattern_matches_its_known_good_text(self):
        for text, phrase in self.GOOD:
            with self.subTest(text=text):
                self.assertEqual(R.match(text), phrase)

    def test_each_pattern_rejects_its_known_bad_text(self):
        for text in self.BAD:
            with self.subTest(text=text):
                self.assertIsNone(R.match(text))

    def test_every_pattern_has_a_good_case(self):
        hit = {R.match(text) for text, _ in self.GOOD}
        for pattern in R.PATTERNS:
            self.assertTrue(any(pattern.search(p) for p in hit), pattern.pattern)


class ParseTests(unittest.TestCase):
    def test_text_is_matched_as_a_reader_sees_it(self):
        """Feeds write the law's name with character references, odd dashes and invisible characters."""
        cases = [
            ("<p>Under Public&nbsp;Law 119-155.</p>", "Public Law 119-155"),
            ("Public Law 119&#8211;155", "Public Law 119\u2013155"),
            ("Public Law 119&ndash;155", "Public Law 119\u2013155"),
            ("Public Law 119\u2011155", "Public Law 119\u2011155"),
            ("Public Law 119&#x2014;155", "Public Law 119\u2014155"),
            ("&lt;p&gt;Pub.&amp;nbsp;L. 119-155&lt;/p&gt;", "Pub. L. 119-155"),
            ("H.R.&#160;2347", "H.R. 2347"),
            ("S.&nbsp;5848", "S. 5848"),
            ("Bipartisan American Afford\u00adability and Jobs&nbsp;Act", "Bipartisan American Affordability and Jobs Act"),
            ("BA\u200bAJA&rsquo;s deadlines", "BAAJA"),
            ("Jobs &amp; <b>BAAJA</b>", "BAAJA"),
        ]
        for raw, phrase in cases:
            with self.subTest(raw=raw):
                self.assertEqual(R.match(R._clean(raw)), phrase)
        for raw in ("Public Law 119&#8211;156", "H.R.&nbsp;23470", "AT&amp;T news"):
            with self.subTest(raw=raw):
                self.assertIsNone(R.match(R._clean(raw)))
        self.assertEqual(R._clean("AT&amp;T  <i>news</i>"), "AT&T news")

    def test_a_description_with_references_is_a_lead(self):
        rss = ('<rss version="2.0"><channel><item><title>Agency update</title><link>https://agency.example/a</link>'
               '<description><![CDATA[<p>Under Public&nbsp;Law 119&#8211;155.</p>]]></description></item></channel></rss>')
        row = {"id": "src", "agency": "Example Agency", "kind": "rss", "url": "https://agency.example/feed"}
        leads, examined, matched = R.collect_source(row, lambda url: (200, rss.encode()), "2026-12-18T00:00:00Z")
        self.assertEqual((examined, matched), (1, 1))

    def test_rss(self):
        items = R.parse_feed(fixture("rss.xml"))
        self.assertEqual(len(items), 3)
        self.assertEqual(items[0]["title"], "Agency issues guidance under Public Law 119-155")
        self.assertEqual(items[0]["url"], "https://agency.example/news/guidance")
        self.assertEqual(items[0]["published"], "2026-12-15")
        self.assertEqual(items[0]["description"], "New guidance for project sponsors.")
        self.assertEqual(items[1]["published"], "2026-12-10")  # dc:date
        self.assertEqual(R.match(items[1]["title"] + " " + items[1]["description"]), "BAAJA")
        self.assertIsNone(R.match(items[2]["title"] + " " + items[2]["description"]))

    def test_atom(self):
        items = R.parse_feed(fixture("atom.xml"))
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["url"], "https://agency.example/atom/1")  # alternate link, not self
        self.assertEqual(items[0]["published"], "2026-12-16")
        self.assertEqual(items[1]["url"], "https://agency.example/atom/2")
        self.assertEqual(items[1]["published"], "2026-12-12")  # falls back to updated
        self.assertEqual(items[1]["description"], "Nothing here.")

    LAW = "Under Public Law 119-155."

    def one(self, xml, base=None) -> dict:
        items = R.parse_feed(xml, base)
        self.assertEqual(len(items), 1)
        return items[0]

    def test_feed_variants_that_name_the_law(self):
        """One entry, generic title, the law named where each variant puts it."""
        atom = "<feed xmlns={q}http://www.w3.org/2005/Atom{q}><entry><title>Update</title><link href='https://a.example/1'/>{inner}</entry></feed>"
        xhtml = "<div xmlns='http://www.w3.org/1999/xhtml'><p>Under <b>Public Law</b> 119-155.</p></div>"
        rss = ("<rss version='2.0' xmlns:content='http://purl.org/rss/1.0/modules/content/' xmlns:atom='http://www.w3.org/2005/Atom' "
               "xmlns:dc='http://purl.org/dc/elements/1.1/'><channel><item>{inner}</item></channel></rss>")
        head = "<title>Update</title><link>https://a.example/1</link>"
        cases = {
            "atom summary, xhtml": atom.format(q='"', inner=f"<summary type='xhtml'>{xhtml}</summary>"),
            "atom content, xhtml": atom.format(q='"', inner=f"<summary>News.</summary><content type='xhtml'>{xhtml}</content>"),
            "atom namespace in single quotes": atom.format(q="'", inner=f"<summary>{self.LAW}</summary>"),
            "atom with a prefix": "<a:feed xmlns:a='http://www.w3.org/2005/Atom'><a:entry><a:title>Update</a:title>"
                                  f"<a:link href='https://a.example/1'/><a:summary>{self.LAW}</a:summary></a:entry></a:feed>",
            "atom title, html": atom.format(q='"', inner="").replace(
                "<title>Update</title>", "<title type='html'>Under &lt;b&gt;Public Law&lt;/b&gt; 119-155</title>"),
            "rss description": rss.format(inner=f"{head}<description>{self.LAW}</description>"),
            "rss description with markup in it": rss.format(inner=f"{head}<description><p>Under <b>Public Law</b> 119-155.</p></description>"),
            "rss content:encoded only": rss.format(inner=f"{head}<content:encoded><![CDATA[<p>{self.LAW}</p>]]></content:encoded>"),
            "rss with an undeclared entity": rss.format(inner=f"{head}<description>Under Public&nbsp;Law 119&ndash;155.</description>"),
            "rss 1.0": "<rdf:RDF xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#' xmlns='http://purl.org/rss/1.0/'>"
                       f"<channel><title>c</title></channel><item>{head}<description>{self.LAW}</description></item></rdf:RDF>",
            "leading blank line": "\n\n" + rss.format(inner=f"{head}<description>{self.LAW}</description>"),
        }
        for name, xml in cases.items():
            for form in (xml, xml.encode("utf-8")):
                with self.subTest(name=name, form=type(form).__name__):
                    item = self.one(form)
                    self.assertTrue(R.phrase_for(item, None), item)
                    self.assertEqual(item["url"], "https://a.example/1")

    def test_a_declared_encoding_is_honoured(self):
        xml = ("<?xml version='1.0' encoding='ISO-8859-1'?><rss version='2.0'><channel><item><title>Café notice</title>"
               "<link>https://a.example/1</link></item></channel></rss>")
        self.assertEqual(self.one(xml.encode("latin-1"))["title"], "Café notice")
        self.assertEqual(self.one(xml)["title"], "Café notice")
        self.assertEqual(self.one(xml.replace("ISO-8859-1", "utf-16").encode("utf-16"))["title"], "Café notice")

    def test_an_items_link_is_its_own_and_absolute(self):
        rss = ("<rss version='2.0' xmlns:atom='http://www.w3.org/2005/Atom'><channel><atom:link href='https://a.example/feed' rel='self'/>"
               "<item><title>t</title>{inner}</item></channel></rss>")
        base = "https://a.example/news/feed.xml"
        cases = [
            ("<atom:link rel='self' href='https://a.example/self'/><link>https://a.example/1</link>", "https://a.example/1"),
            ("<link>/press/1</link>", "https://a.example/press/1"),
            ("<link> https://a.example/1 </link>", "https://a.example/1"),
            ("<guid>https://a.example/g</guid>", "https://a.example/g"),
            ("<guid isPermaLink='false'>https://a.example/g</guid>", "https://a.example/g"),
            ("<guid isPermaLink='false'>tag:a.example,2026:1</guid>", ""),
            ("<link></link><atom:link href='/press/2'/>", "https://a.example/press/2"),
            ("<link>javascript:void(0)</link>", ""),
        ]
        for inner, want in cases:
            with self.subTest(inner=inner):
                self.assertEqual(self.one(rss.format(inner=inner), base)["url"], want)
        atom = "<feed xmlns='http://www.w3.org/2005/Atom'><entry><title>t</title>{inner}</entry></feed>"
        for inner, want in [("<link rel='self' href='/self'/><link rel='alternate' href='/1'/>", "https://a.example/1"),
                            ("<link rel='related' href='/r'/>", "https://a.example/r"),
                            ("<link rel='self' href='/self'/><id>https://a.example/id</id>", "https://a.example/id"),
                            ("<link rel='self' href='/self'/><id>urn:uuid:1</id>", "")]:
            with self.subTest(inner=inner):
                self.assertEqual(self.one(atom.format(inner=inner), base)["url"], want)

    def test_a_namespaced_title_or_date_does_not_stand_in_for_the_items_own(self):
        rss = ("<rss version='2.0' xmlns:media='http://search.yahoo.com/mrss/' xmlns:dc='http://purl.org/dc/elements/1.1/'><channel><item>"
               "<media:title>Photo: BAAJA signing</media:title><title>Weekly update</title><link>https://a.example/1</link>"
               "<media:description>BAAJA</media:description><description>News.</description><dc:date>2026-12-10T00:00:00Z</dc:date>"
               "</item></channel></rss>")
        item = self.one(rss)
        self.assertEqual((item["title"], item["description"], item["published"]), ("Weekly update", "News.", "2026-12-10"))

    def test_an_item_that_names_the_law_but_has_no_link_is_an_error(self):
        rss = "<rss version='2.0'><channel><item><title>Guidance under Public Law 119-155</title></item></channel></rss>"
        row = {"id": "src", "agency": "Example Agency", "kind": "rss", "url": "https://agency.example/feed"}
        with self.assertRaises(SourceError):
            R.collect_source(row, lambda url: (200, rss.encode()), "2026-12-18T00:00:00Z")

    def test_non_feed_xml_and_html_raise(self):
        with self.assertRaises(SourceError):
            R.parse_feed("<html><body>hello</body></html>")
        with self.assertRaises(SourceError):
            R.parse_feed("<!DOCTYPE html><html><p>unclosed")

    def test_federal_register(self):
        items = R.parse_fr(json.loads(fixture("fr.json")))
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["agency"], "Council on Environmental Quality")
        self.assertEqual(items[0]["published"], "2026-12-15")
        self.assertEqual(items[1]["description"], "")
        self.assertEqual(items[1]["agency"], "")
        self.assertEqual(R.match(items[0]["title"] + " " + items[0]["description"]), "Public Law 119-155")
        self.assertIsNone(R.match(items[1]["title"] + " " + items[1]["description"]))

    def test_federal_register_empty_result_is_valid(self):
        self.assertEqual(R.parse_fr(json.loads(fixture("fr_empty.json"))), [])

    def test_federal_register_error_payloads_raise(self):
        for payload in ({"errors": {"base": ["bad"]}}, {"message": "nope"}, [], {"results": []}):
            with self.subTest(payload=payload), self.assertRaises(SourceError):
                R.parse_fr(payload)


class ClassifyTests(unittest.TestCase):
    def test_good_responses(self):
        self.assertEqual(R.classify("rss", 200, fixture("rss.xml").encode()), ("ok", 3))
        self.assertEqual(R.classify("rss", 200, fixture("atom.xml").encode()), ("ok", 2))
        self.assertEqual(R.classify("api", 200, fixture("fr.json").encode()), ("ok", 2))
        self.assertEqual(R.classify("api", 200, fixture("fr_empty.json").encode()), ("ok", 0))

    def test_http_200_with_zero_parseable_items_is_a_failure(self):
        result, items = R.classify("rss", 200, fixture("empty_feed.xml").encode())
        self.assertEqual((result, items), ("no_items", 0))
        self.assertNotEqual(result, "ok")

    def test_http_200_html_that_is_not_a_feed_is_a_failure(self):
        page = ("<!DOCTYPE html><html><body>" + "<p>An ordinary news page with links.</p>" * 40 + "</body></html>").encode()
        self.assertEqual(R.classify("rss", 200, page), ("parse_error", None))

    def test_wall_page_is_a_wall(self):
        self.assertEqual(R.classify("rss", 200, fixture("wall.html").encode()), ("wall", None))
        self.assertEqual(R.classify("rss", 202, b""), ("wall", None))

    def test_json_without_the_expected_keys_is_a_failure(self):
        self.assertNotEqual(R.classify("api", 200, b'{"hello": "world"}')[0], "ok")
        self.assertNotEqual(R.classify("api", 200, b"not json at all")[0], "ok")

    def test_http_and_network_errors(self):
        self.assertEqual(R.classify("rss", 403, b"denied"), ("http_error", None))
        self.assertEqual(R.classify("rss", 404, b""), ("http_error", None))
        self.assertEqual(R.classify("rss", None, b""), ("network_error", None))


class LeadTests(unittest.TestCase):
    ROW = {"id": "src", "agency": "Example Agency"}

    def lead(self, url: str, title: str = "t") -> dict:
        item = {"title": title, "url": url, "published": "2026-12-15"}
        return R.make_lead(self.ROW, item, "BAAJA", "2026-12-18T00:00:00Z")

    def test_lead_has_the_documented_fields(self):
        self.assertEqual(sorted(self.lead("https://x.example/1")),
                         sorted(["id", "source", "agency", "url", "title", "published", "fetched", "matched"]))

    def test_merge_drops_known_urls_and_repeats(self):
        existing = [self.lead("https://x.example/1")]
        new = [self.lead("https://x.example/1", "again"), self.lead("https://x.example/2"), self.lead("https://x.example/2", "dup")]
        added, merged = R.merge_leads(existing, new)
        self.assertEqual([lead["url"] for lead in added], ["https://x.example/2"])
        self.assertEqual(len(merged), 2)

    def test_second_run_on_the_same_input_adds_nothing(self):
        new = [self.lead("https://x.example/1"), self.lead("https://x.example/2")]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "releases" / "leads.jsonl"
            for expected in (2, 0):
                added, _ = R.merge_leads(R.read_leads(path), new)
                self.assertEqual(len(added), expected)
                R.append_leads(path, added)
            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual([json.loads(line)["url"] for line in lines], ["https://x.example/1", "https://x.example/2"])


class CollectTests(unittest.TestCase):
    def test_rss_source_keeps_only_items_that_name_the_law(self):
        row = {"id": "src", "agency": "Example Agency", "kind": "rss", "url": "https://agency.example/feed"}
        leads, examined, matched = R.collect_source(
            row, lambda url: (200, fixture("rss.xml").encode()), "2026-12-18T00:00:00Z")
        self.assertEqual((examined, matched), (3, 2))
        self.assertEqual({lead["matched"] for lead in leads}, {"Public Law 119-155", "BAAJA"})

    def test_the_law_named_only_in_the_full_content_is_a_lead(self):
        """A feed can carry a generic summary and name the law in content:encoded (RSS) or content (Atom)."""
        rss = ('<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>'
               '<item><title>Agency update</title><link>https://agency.example/a</link><description>Weekly news.</description>'
               '<content:encoded><![CDATA[<p>Issued under Public Law 119-155.</p>]]></content:encoded></item>'
               '<item><title>Other</title><link>https://agency.example/b</link><description>Nothing.</description>'
               '<content:encoded><![CDATA[<p>Still nothing.</p>]]></content:encoded></item></channel></rss>')
        atom = ('<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Agency update</title>'
                '<link href="https://agency.example/c"/><summary>Weekly news.</summary>'
                '<content type="xhtml"><div xmlns="http://www.w3.org/1999/xhtml"><p>Under <b>H.R. 2347</b>.</p></div></content>'
                '</entry></feed>')
        for xml, n, phrase in ((rss, 2, "Public Law 119-155"), (atom, 1, "H.R. 2347")):
            row = {"id": "src", "agency": "Example Agency", "kind": "rss", "url": "https://agency.example/feed"}
            leads, examined, matched = R.collect_source(row, lambda url: (200, xml.encode()), "2026-12-18T00:00:00Z")
            self.assertEqual((examined, matched), (n, 1))
            self.assertEqual(leads[0]["matched"], phrase)
            self.assertNotIn("body", leads[0])

    def run_collect(self, tmp: str, rows: list, get) -> tuple:
        import contextlib, io
        path, raw = Path(tmp) / "leads.jsonl", Path(tmp) / "raw"
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = R.cmd_collect(get, path=path, raw=raw, rows=rows)
        return code, path, raw

    def replay(self, path: Path, raw: Path, rows: list) -> list:
        return R.replay(R.read_leads(path), R.Snapshot(raw), rows)

    def test_leads_replay_offline_from_the_stored_responses(self):
        """A feed lead, a Federal Register lead named in its abstract and one found only by the
        API's full-text search all come out of the committed bytes again, fetch time included."""
        rows = [{"id": "feed", "agency": "Example Agency", "kind": "rss", "url": "https://agency.example/feed"},
                {"id": "fr", "agency": "Federal Register", "kind": "api", "url": R.FR_API}]

        def get(url):
            return 200, (fixture("rss.xml") if url == rows[0]["url"] else fixture("fr.json")).encode()

        with tempfile.TemporaryDirectory() as tmp:
            code, path, raw = self.run_collect(tmp, rows, get)
            leads = R.read_leads(path)
            self.assertEqual(code, 0)
            self.assertEqual({lead["source"] for lead in leads}, {"feed", "fr"})
            self.assertTrue(any(lead["matched"].startswith("full text: ") for lead in leads))
            self.assertTrue(all(lead["response"].endswith(" @ " + lead["fetched"]) for lead in leads))
            self.assertEqual(self.replay(path, raw, rows), [])
            stored = len(list(raw.glob("*.gz")))
            self.assertEqual(stored, len({lead["response"] for lead in leads}))
            # A second run finds nothing new and leaves the stored responses alone.
            self.run_collect(tmp, rows, get)
            self.assertEqual(len(list(raw.glob("*.gz"))), stored)
            self.assertEqual(self.replay(path, raw, rows), [])

    def test_replay_fails_on_a_lead_its_response_does_not_give(self):
        rows = [{"id": "feed", "agency": "Example Agency", "kind": "rss", "url": "https://agency.example/feed"}]
        with tempfile.TemporaryDirectory() as tmp:
            _, path, raw = self.run_collect(tmp, rows, lambda url: (200, fixture("rss.xml").encode()))
            leads = R.read_leads(path)
            for change in ({"title": "Edited"}, {"matched": "S. 5848"}, {"url": "https://agency.example/other"},
                           {"response": "https://agency.example/feed @ 2020-01-01T00:00:00Z"}, {"source": "gone"}):
                with self.subTest(change=change):
                    self.assertEqual(len(R.replay([dict(leads[0], **change)] + leads[1:], R.Snapshot(raw), rows)), 1)
            lead = dict(leads[0])
            del lead["response"]
            self.assertEqual(len(R.replay([lead], R.Snapshot(raw), rows)), 1)
            # A stored body that was altered is refused, not parsed.
            import gzip
            name = R.Snapshot.name_for(leads[0]["response"])
            (raw / name).write_bytes(gzip.compress(b"<rss><channel/></rss>"))
            with self.assertRaises(SourceError):
                self.replay(path, raw, rows)

    def test_the_committed_leads_replay(self):
        self.assertEqual(R.replay(R.read_leads(R.leads_path()), R.Snapshot(R.raw_dir()), R.load_registry()), [])

    def test_a_failing_source_raises_instead_of_reporting_zero(self):
        row = {"id": "src", "agency": "Example Agency", "kind": "rss", "url": "https://agency.example/feed"}
        for response in ((200, fixture("empty_feed.xml").encode()), (200, fixture("wall.html").encode()), (403, b"")):
            with self.subTest(status=response[0]), self.assertRaises(SourceError):
                R.collect_source(row, lambda url, r=response: r, "2026-12-18T00:00:00Z")

    def test_federal_register_pages_and_counts_recent_documents(self):
        row = {"id": "fr", "agency": "Federal Register", "kind": "api", "url": R.FR_API}
        page = json.loads(fixture("fr.json"))
        calls = []

        def get(url):
            calls.append(url)
            return 200, json.dumps(page).encode()

        leads, examined, matched = R.collect_source(row, get, "2026-12-18T00:00:00Z", today=datetime.date(2026, 12, 18))
        self.assertEqual(len(calls), len(R.FR_TERMS) + 1)  # one page per phrase plus the recent scan
        self.assertEqual(examined, 2)  # the same two documents on every page count once
        # The first document names the law in its abstract. The second does not, but the API matched a
        # quoted phrase in its body, so it is kept with a "full text" marker.
        self.assertEqual(matched, 2)
        by_url = {lead["url"].rsplit("/", 1)[-1]: lead for lead in leads}
        self.assertEqual(by_url["example-one"]["matched"], "Public Law 119-155")
        self.assertEqual(by_url["example-one"]["agency"], "Council on Environmental Quality")
        self.assertTrue(by_url["example-two"]["matched"].startswith("full text: "))

    def test_federal_register_follows_total_pages(self):
        first = dict(json.loads(fixture("fr.json")), total_pages=2)
        second = {"count": 2, "total_pages": 2, "results": [{
            "title": "Page two", "abstract": "", "publication_date": "2026-12-01",
            "html_url": "https://www.federalregister.gov/documents/2026/12/01/2026-90003/p2", "agencies": []}]}

        def get(url):
            return 200, json.dumps(second if "page=2" in url else first).encode()

        items = R.fr_items(get, "BAAJA", R.FR_SINCE)
        self.assertEqual(len(items), 3)


class RegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = R.load_registry()

    def test_registry_is_not_empty_and_ids_are_unique(self):
        self.assertTrue(self.rows)
        ids = [row["id"] for row in self.rows]
        self.assertEqual(len(ids), len(set(ids)))

    def test_every_row_has_the_required_keys_and_a_valid_kind(self):
        for row in self.rows:
            with self.subTest(row=row.get("id")):
                for key in ("id", "agency", "kind", "url", "probe"):
                    self.assertIn(key, row)
                self.assertIn(row["kind"], R.KINDS)
                self.assertTrue(row["url"].startswith("https://"))
                for key in ("date", "status", "result", "items"):
                    self.assertIn(key, row["probe"])

    def test_probe_dates_are_valid_iso_dates(self):
        for row in self.rows:
            with self.subTest(row=row["id"]):
                day = datetime.date.fromisoformat(row["probe"]["date"])
                self.assertLessEqual(day, datetime.date.today())

    def test_a_row_recorded_ok_has_items_or_is_the_api(self):
        for row in self.rows:
            if row["probe"]["result"] == "ok":
                with self.subTest(row=row["id"]):
                    self.assertIn(row["kind"], ("rss", "api"))
                    if row["kind"] == "rss":
                        self.assertGreater(row["probe"]["items"], 0)

    def test_every_scriptable_row_is_probed_by_the_command(self):
        # probe_row must produce the same keys the registry stores.
        row = next(r for r in self.rows if r["kind"] == "rss")
        probe = R.probe_row(row, lambda url: (200, fixture("rss.xml").encode()), today="2026-12-18")
        self.assertEqual(set(probe), set(row["probe"]))


class TriageTests(unittest.TestCase):
    """A lead reaches the site data only after a person marks it read."""

    LEAD = {"id": R.lead_id("https://www.doe.gov/articles/baaja-guidance"), "source": "doe", "agency": "DOE",
            "url": "https://www.doe.gov/articles/baaja-guidance", "title": "BAAJA guidance",
            "published": "2027-01-05", "fetched": "2027-01-06T00:00:00Z", "matched": "BAAJA"}

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.leads = self.dir / "leads.jsonl"
        self.triage = self.dir / "triage.json"
        self.data = self.dir / "data"
        self.data.mkdir()
        R.append_leads(self.leads, [self.LEAD])

    def site(self, *urls):
        (self.data / "timeline.json").write_text(json.dumps({"events": [{"source": {"url": u}} for u in urls]}))

    def gate(self) -> int:
        return R.cmd_gate(self.leads, self.triage, self.data)

    def test_norm_url_ignores_scheme_www_case_slash_and_fragment(self):
        self.assertEqual(R.norm_url("http://WWW.doe.gov/articles/x/#top"), R.norm_url("https://doe.gov/articles/x"))
        self.assertNotEqual(R.norm_url("https://doe.gov/a?id=1"), R.norm_url("https://doe.gov/a?id=2"))

    def test_site_urls_finds_urls_under_any_key(self):
        (self.data / "a.json").write_text(json.dumps({"x": [{"media_url": "https://a.gov/1"}], "y": "not a url"}))
        self.assertEqual(R.site_urls(self.data), {"a.gov/1"})

    def test_an_unread_lead_on_the_site_fails_the_gate(self):
        self.site("http://doe.gov/articles/baaja-guidance/")
        self.assertEqual(self.gate(), 1)

    def test_a_dismissed_lead_on_the_site_fails_the_gate(self):
        self.site(self.LEAD["url"])
        R.cmd_mark(self.LEAD["id"], "dismissed", "a hiring notice", self.leads, self.triage)
        self.assertEqual(self.gate(), 1)

    def test_a_read_lead_on_the_site_passes(self):
        self.site(self.LEAD["url"])
        self.assertEqual(R.cmd_mark(self.LEAD["id"], "read", "DOE names its lead for section 1201", self.leads,
                                    self.triage, today="2027-01-06"), 0)
        self.assertEqual(self.gate(), 0)
        self.assertEqual(R.read_triage(self.triage)[self.LEAD["id"]],
                         {"state": "read", "date": "2027-01-06", "note": "DOE names its lead for section 1201"})

    def test_an_unread_lead_off_the_site_passes_and_is_pending(self):
        self.site("https://congress.gov/bill/119th-congress/house-bill/2347")
        self.assertEqual(self.gate(), 0)
        self.assertEqual(R.unread(R.read_leads(self.leads), R.read_triage(self.triage)), [self.LEAD])

    def test_mark_refuses_an_unknown_lead_and_an_empty_note(self):
        self.assertEqual(R.cmd_mark("000000000000", "read", "note", self.leads, self.triage), 1)
        self.assertEqual(R.cmd_mark(self.LEAD["id"], "read", "  ", self.leads, self.triage), 1)
        self.assertFalse(self.triage.exists())

    def test_gate_reports_bad_marks(self):
        self.site("https://congress.gov/x")
        R.write_triage({"ffffffffffff": {"state": "maybe", "note": ""}}, self.triage)
        problems = R.gate(R.read_leads(self.leads), R.read_triage(self.triage), R.site_urls(self.data))
        self.assertEqual(len(problems), 3, problems)

    def test_no_site_urls_is_an_error_not_a_pass(self):
        self.assertEqual(self.gate(), 2)

    def test_the_committed_data_passes_the_gate(self):
        self.assertEqual(R.cmd_gate(), 0)


if __name__ == "__main__":
    unittest.main()
