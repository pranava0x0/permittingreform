"""Home, as tools/pages.py writes it: what the hero leads with, when met and late counts show, and the
day counts site/shell.js works out again in the browser."""
import datetime as dt
from html import escape as html_escape
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import pages  # noqa: E402

D = dt.date


def deadline(i: int, due: D, status: str) -> dict:
    return {"id": f"9{i}-1", "section": f"9{i}", "title": f"Action {i}", "action": "x", "due": due, "leads": ["ceq"], "status": status}


def data(*rows: dict) -> dict:
    return {"deadlines": sorted(rows, key=lambda r: r["due"]), "registry": {"ceq": {"short": "CEQ", "name": "Council"}}}


PROJ = {"projects open": 1, "projects open by status": {}, "law clock results": {}, "as_of": {"dashboard": "2026-12-12"}}
NEWS = [{"id": "e1", "date": "2026-12-09", "title": "House passes S. 5848"}]


class Tally(unittest.TestCase):
    def test_nothing_is_graded_before_a_deadline_comes_due(self):
        rows = [deadline(1, D(2027, 1, 2), "soon"), deadline(2, D(2027, 6, 1), "idle")]
        self.assertEqual(pages.tally(rows, D(2026, 12, 18)), "2 deadlines in the law · 0 due yet")

    def test_met_is_counted_against_deadlines_already_due(self):
        rows = [deadline(1, D(2027, 1, 2), "ok"), deadline(2, D(2027, 2, 1), "late"), deadline(3, D(2027, 6, 1), "idle")]
        self.assertEqual(pages.tally(rows, D(2027, 3, 1)), "3 deadlines in the law · 1 of 2 due so far met")

    def test_a_deadline_met_early_counts_as_due(self):
        rows = [deadline(1, D(2027, 6, 1), "ok"), deadline(2, D(2027, 7, 1), "idle")]
        self.assertIn("1 of 1 due so far met", pages.tally(rows, D(2027, 3, 1)))


class Home(unittest.TestCase):
    def home(self, today: D, *rows: dict) -> str:
        return pages.home(data(*rows), PROJ, today, NEWS)

    def test_hero_leads_with_the_next_deadline_and_its_action(self):
        out = self.home(D(2026, 12, 18), deadline(1, D(2027, 1, 2), "soon"), deadline(2, D(2027, 2, 1), "idle"))
        hero = out[:out.index("</section>")]
        self.assertIn('<h1>Due <time datetime="2027-01-02">Jan 2, 2027</time>', hero)
        self.assertIn('data-rel="2027-01-02">in 15 days<', hero)
        self.assertIn('href="agencies.html#d-91-1">Action 1</a>', hero)
        self.assertNotIn("met", hero)

    def test_the_heros_deadline_is_not_repeated_below_it(self):
        out = self.home(D(2026, 12, 18), deadline(1, D(2027, 1, 2), "soon"), deadline(2, D(2027, 2, 1), "idle"))
        below = out[out.index("</section>"):]
        self.assertNotIn("Action 1", below)
        self.assertIn("Action 2", below)

    def test_a_row_shows_a_pill_only_when_the_status_says_more_than_the_date(self):
        reg = data()["registry"]
        row = lambda st: pages.deadline_row(deadline(1, D(2027, 2, 1), st), reg, D(2026, 12, 18))  # noqa: E731
        self.assertNotIn('class="st"', row("idle"))
        for st in ("soon", "late", "ok"):
            self.assertIn(f'<span class="st">{pages.STATUS_WORD[st]}</span>', row(st))

    def test_an_agencys_own_page_names_only_other_agencies(self):
        reg = {**data()["registry"], "doe": {"short": "DOE", "name": "Energy"}}
        d = deadline(1, D(2027, 2, 1), "idle")
        self.assertNotIn("CEQ", pages.deadline_row(d, reg, D(2026, 12, 18), "../", "ceq"))
        self.assertIn("CEQ, DOE", pages.deadline_row({**d, "leads": ["ceq", "doe"]}, reg, D(2026, 12, 18), "../", "ceq"))

    def test_several_deadlines_on_the_next_day_link_to_that_day(self):
        out = self.home(D(2026, 12, 18), deadline(1, D(2027, 6, 1), "idle"), deadline(2, D(2027, 6, 1), "idle"))
        self.assertIn('href="agencies.html#g-2027-06-01">2 deadlines</a>', out)

    def test_the_late_tile_shows_only_when_something_is_late(self):
        on_time = self.home(D(2026, 12, 18), deadline(1, D(2027, 1, 2), "soon"))
        self.assertNotIn("tile s-late\" href", on_time)
        late = self.home(D(2027, 1, 5), deadline(1, D(2027, 1, 2), "late"), deadline(2, D(2027, 2, 1), "soon"))
        self.assertIn('<a class="tile s-late" href="agencies.html"><b>1</b><span>late</span></a>', late)
        self.assertIn("0 of 1 due so far met", late)

    def test_a_met_deadline_is_skipped_as_the_next_one(self):
        out = self.home(D(2026, 12, 18), deadline(1, D(2027, 1, 2), "ok"), deadline(2, D(2027, 2, 1), "idle"))
        self.assertIn('<h1>Due <time datetime="2027-02-01">', out)

    def test_no_deadline_ahead_still_renders(self):
        out = self.home(D(2033, 1, 1), deadline(1, D(2027, 1, 2), "ok"))
        self.assertIn("No deadline ahead", out)

    def test_the_committed_home_leads_with_a_date(self):
        html = (ROOT / "site/index.html").read_text(encoding="utf-8")
        self.assertRegex(html, r'<section class="hero"><div class="hero-in"><h1>Due <time ')
        self.assertNotIn("deadlines met", html)
        self.assertNotIn('class="matrix"', html)


class Latest(unittest.TestCase):
    def test_newest_first_and_nothing_from_the_future(self):
        got = pages.latest(D(2026, 12, 5))
        dates = [x["date"] for x in got]
        self.assertEqual(dates, sorted(dates, reverse=True))
        self.assertLessEqual(len(got), pages.LATEST_ROWS)
        self.assertTrue(all(d <= "2026-12-05" for d in dates))
        events = json.loads(pages.TIMELINE.read_text(encoding="utf-8"))["events"]
        self.assertEqual(got[0]["date"], max(x["date"] for x in events if x["date"] <= "2026-12-05"))

    def test_rows_link_into_the_timeline(self):
        self.assertIn('href="tracker.html#/timeline/2026-12/e1">House passes S. 5848</a>', pages.latest_rows(NEWS))

    def test_no_event_yet_fails_loudly(self):
        with self.assertRaises(SystemExit):
            pages.latest(D(1990, 1, 1))


class BrowserDays(unittest.TestCase):
    def test_shell_js_words_a_span_the_way_the_build_does(self):
        # Two copies of one rule (pages.rel and relDays in site/shell.js): every day count from 3 years back to 9 ahead.
        ns = list(range(-1100, 3300))
        js = ("const {relDays} = require(process.argv[1]); "
              "process.stdout.write(JSON.stringify(JSON.parse(process.argv[2]).map(relDays)))")
        got = json.loads(subprocess.run(["node", "-e", js, str(ROOT / "site/shell.js"), json.dumps(ns)],
                                        check=True, capture_output=True, text=True, timeout=60).stdout)
        today = D(2026, 12, 18)
        want = [pages.rel(today + dt.timedelta(days=n), today) for n in ns]
        self.assertEqual(len(got), len(ns))
        self.assertEqual([g for g, w in zip(got, want) if g != w], [])

    def test_every_day_count_on_a_page_carries_its_date(self):
        for path in ["index.html", "agencies.html", *sorted(p.relative_to(ROOT / "site").as_posix() for p in (ROOT / "site/agencies").glob("*.html")), "law/1108.html"]:
            html = (ROOT / "site" / path).read_text(encoding="utf-8")
            self.assertGreater(html.count('class="rel" data-rel="'), 0, path)
            self.assertEqual(html.count('class="rel"'), html.count('class="rel" data-rel="'), path)


class Sections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.today = D(2026, 12, 18)
        cls.data = pages.load(cls.today)
        cls.extra = pages.section_extras()

    def page(self, n: str) -> str:
        i = next(k for k, s in enumerate(self.data["sections"]) if s["n"] == n)
        return pages.section_page(i, self.data, self.extra, self.today)

    def test_every_section_of_the_signed_text_has_a_committed_page(self):
        signed = {s["number"] for s in json.loads(pages.PASSED.read_text(encoding="utf-8"))["sections"]}
        on_disk = {p.stem for p in (ROOT / "site/law").glob("*.html")}
        self.assertEqual(on_disk, signed)
        self.assertGreater(len(signed), 80)

    def test_every_action_in_the_map_is_on_its_sections_page(self):
        import agencies
        errors: list[str] = []
        doc = agencies.build(errors)
        self.assertEqual(errors, [])
        seen = 0
        for s in doc["sections"]:
            html = (ROOT / "site/law" / f'{s["section"]}.html').read_text(encoding="utf-8")
            for a in s["actions"]:
                self.assertEqual(html.count(f'id="d-{a["id"]}"'), 1, a["id"])
                seen += 1
        self.assertEqual(seen, sum(len(s["actions"]) for s in doc["sections"]))
        self.assertGreater(seen, 300)

    def test_a_deadline_link_lands_on_a_row_that_exists(self):
        import re
        checked = 0
        for path in ["index.html", "agencies.html", *(f"agencies/{p.name}" for p in (ROOT / "site/agencies").glob("*.html"))]:
            html = (ROOT / "site" / path).read_text(encoding="utf-8")
            for n, anchor in re.findall(r'href="(?:\.\./)?law/(\w+)\.html#(d-[\w-]+)"', html):
                self.assertIn(f'id="{anchor}"', (ROOT / "site/law" / f"{n}.html").read_text(encoding="utf-8"), f"{path} -> {n}#{anchor}")
                checked += 1
            self.assertNotIn("#/implementation/", html, path)
        self.assertGreater(checked, 90)

    def test_a_section_only_in_the_signed_text_does_not_link_to_the_draft(self):
        self.assertNotIn("#/bill/sec/", self.page("1501"))
        self.assertIn("September 30 draft", self.page("1110"))
        self.assertIn('href="../passed.pdf#page=', self.page("1501"))

    def test_the_draft_link_follows_the_provision_not_the_number(self):
        """Draft 2243 (FERC personnel safety) is signed 2242; draft 2242 was dropped. Draft 2115 is signed 2118,
        and signed 2115 is new."""
        self.assertIn('#/bill/sec/2243"', self.page("2242"))
        self.assertNotIn("#/bill/sec/2242", self.page("2242"))
        self.assertIn('#/bill/sec/2115"', self.page("2118"))
        self.assertNotIn("#/bill/sec/", self.page("2115"))

    def test_the_draft_map_is_numbered_like_the_signed_text(self):
        """The map is read off the November 7 substitute; it is only right while that numbering is the law's."""
        diff = json.loads(pages.DIFF.read_text(encoding="utf-8"))["rows"]
        signed = {s["n"]: s["heading"] for s in self.data["sections"]}
        self.assertEqual({r["new"]["n"] for r in diff if r.get("new")}, set(signed))
        squash = lambda h: "".join(c for c in h.lower() if c.isalnum())
        for r in diff:
            if r.get("new"):
                self.assertEqual(squash(r["new"]["h"]), squash(signed[r["new"]["n"]]), r["new"]["n"])
        draft = {s["number"] for s in json.loads(pages.DRAFT.read_text(encoding="utf-8"))["sections"]}
        self.assertLessEqual(set(self.extra["draft"].values()), draft)

    def test_s5848_shows_on_the_sections_it_changes_and_no_others(self):
        changed = set(self.extra["s5848"])
        self.assertIn("1110", changed)
        for s in self.data["sections"]:
            self.assertEqual("S. 5848" in self.page(s["n"]), s["n"] in changed, s["n"])

    def test_a_section_that_orders_nothing_says_so(self):
        self.assertIn('class="empty"', self.page("1101"))

    def test_the_list_names_every_section_once(self):
        html = pages.section_index(self.data, self.today)
        for s in self.data["sections"]:
            self.assertEqual(html.count(f'href="law/{s["n"]}.html"'), 1, s["n"])

    def test_the_list_names_the_agencies_the_text_has_lead_each_section(self):
        import re
        doc = {x["section"]: x for x in json.loads((ROOT / "data/agencies.json").read_text(encoding="utf-8"))["sections"]}
        reg = self.data["registry"]
        html = pages.section_index(self.data, self.today)
        rows = dict(re.findall(r'href="law/(\d+)\.html">(.*?)</a>', html))
        for n, x in doc.items():
            named = {html_escape(reg[l["agency"]]["short"]) for a in x["actions"] for l in a["lead"]}
            tail = re.search(r'<span class="n">(.*?)</span>', rows[n])
            shown = set(tail[1].split(" · ")[0].split(", ")) if tail and named else set()
            self.assertEqual(shown, named, n)
        self.assertIn("FERC, Interior, DOE · 9 actions", rows["2101"])

    def test_a_section_page_carries_its_folds(self):
        code = self.page("1105")
        self.assertEqual(code.count('id="c-1105-'), 3)
        self.assertIn("<del>one of the agency&#x27;s categorical exclusions,</del> <ins>1 or a combination", code)
        self.assertIn("Summary and key text", code)
        self.assertIn('<p class="lede">Expands when an agency can skip an environmental document.</p>', code)
        edited = self.page("2101")
        # Edited after the draft: its summary is the one read against the signed text, which dropped the 345 kV rule.
        self.assertIn("Summary and key text", edited)
        self.assertIn("A lower-voltage line qualifies when it is needed to safely and reliably interconnect", edited)
        self.assertIn('class="lede"', self.page("1501"))
        self.assertIn("How the text changed in Congress", edited)
        self.assertNotIn("What it changes in the U.S. Code", self.page("1101"))

    def test_the_list_says_next_only_for_a_deadline_still_ahead(self):
        sec = lambda *ds: {"sections": [{"n": "9", "heading": "H", "title": "TITLE I X", "none": None, "dated": list(ds), "other": []}]}
        import re
        text = lambda d, day: re.sub(r"<[^>]+>", "", pages.section_index(d, day))
        a, b = deadline(1, D(2027, 1, 2), "late"), deadline(2, D(2027, 6, 1), "idle")
        self.assertIn("2 deadlines, next Jun 1, 2027", text(sec(a, b), D(2027, 1, 3)))
        self.assertIn("2 deadlines, next Jan 2, 2027", text(sec(dict(a, status="soon"), b), D(2026, 12, 18)))
        gone = text(sec(a, dict(b, status="ok")), D(2027, 1, 3))
        self.assertIn("2 deadlines", gone)
        self.assertNotIn("next", gone)

    def test_the_landing_page_opens_every_section_and_names_the_law(self):
        html = (ROOT / "site/law.html").read_text(encoding="utf-8")
        for s in self.data["sections"]:
            self.assertIn(f'href="law/{s["n"]}.html"', html, s["n"])
            self.assertIn('<a href="../law.html">The law</a>', self.page(s["n"]))
        self.assertIn("Public Law 119-155", html)
        self.assertIn('<script>/* Old addresses', html)
        self.assertNotIn('class="tabs"', html)

    def test_the_landing_page_lists_the_sections_s5848_changes(self):
        html = pages.law_page(self.data, self.extra, self.today)
        for n in self.extra["s5848"]:
            self.assertIn(f'<a href="law/{n}.html">{n}</a>', html)
        quiet = dict(self.extra, s5848={})
        self.assertNotIn("S. 5848", pages.law_page(self.data, quiet, self.today))

    def test_titles_sit_under_their_division_since_numbering_restarts(self):
        html = pages.section_index(self.data, self.today, self.extra["division"])
        self.assertEqual(html.count('class="div-h"'), 3)
        self.assertEqual(html.count("Title I: "), 2)
        self.assertNotIn(">1 sections<", html)
        self.assertNotIn('class="gd"></span>', html)


class History(unittest.TestCase):
    def test_milestones_from_the_bills_release_newest_first(self):
        rows = pages.history_events()
        dates = [x["date"] for x in rows]
        self.assertEqual(dates, sorted(dates, reverse=True))
        self.assertGreaterEqual(min(dates), pages.HISTORY_FROM)
        self.assertTrue(all(x["milestone"] for x in rows))
        self.assertIn("2026-12-03-signed-into-law", {x["id"] for x in rows})

    def test_rows_open_their_event_in_the_tracker(self):
        html = pages.history_page([{"id": "e1", "date": "2026-12-03", "title": "Signed"}])
        self.assertIn('href="tracker.html#/timeline/2026-12/e1">Signed</a>', html)

    def test_no_milestone_fails_loudly(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "t.json"
            f.write_text(json.dumps({"events": [{"id": "a", "date": "2026-01-01", "title": "t", "milestone": True}]}))
            with self.assertRaises(SystemExit):
                pages.history_events(f)

    def test_history_sits_under_more_on_every_generated_page(self):
        for rel in ("index.html", "agencies.html", "law.html", "history.html", "law/1106.html", "tracker.html"):
            html = (ROOT / "site" / rel).read_text(encoding="utf-8")
            menu = html[html.index('<details class="sh-more">'):]
            self.assertRegex(menu[:menu.index("</details>")], r'href="(\.\./)?history\.html">History</a>', rel)


if __name__ == "__main__":
    unittest.main()
