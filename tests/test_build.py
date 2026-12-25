"""The build: no dangling references, and the committed site data matches its sources."""
import contextlib
import html
import io
import json
import os
import re
import shutil
import sys
import tempfile
from unittest.mock import patch
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import billtext  # noqa: E402
import build  # noqa: E402
import check_data  # noqa: E402
import check_quotes  # noqa: E402
import integrate_research as vocab  # noqa: E402

CORE, PARAS, ERRORS = build.build()


class Build(unittest.TestCase):
    def test_issued_permits_overview_uses_signed_law_and_explains_relief(self):
        card = next(h for h in CORE["overview"]["headlines"] if h["id"] == "certainty")
        self.assertIn("November 6, 2026", card["text"])
        self.assertNotIn("September 16, 2026", card["text"])
        self.assertIn("requires a showing of bad-faith interference", card["text"])
        self.assertIn("qualifying final federal court judgment", card["text"])
        signed = json.loads((ROOT / "data/bill/passed_sections.json").read_text())
        sec = next(s for s in signed["sections"] if s["number"] == "1401")
        citations = json.loads((ROOT / "data/bill/row_cites.json").read_text())
        for i, sentence in enumerate(card["ts"], 1):
            record = citations[f"hl.certainty.s{i}"]
            self.assertEqual(record["version"], "passed")
            self.assertIsNotNone(billtext.locate(sec["lines"], record["text"]))
            self.assertIn("BILLS-119hr2347enr", sentence["source_url"])
            self.assertNotIn("c", sentence)  # never a September draft page citation
        evidence = [citations[f"hl.certainty.s{i}"]["text"] for i in range(1, 5)]
        for quote, required in zip(evidence, [
            ("shall not take", "November 6, 2026", "holder"),
            ("has not met its burden", "reinstatement", "injunctive relief", "costs of litigation", "applicable delay"),
            ("on a showing", "bad faith", "25 percent", "50 percent", "development and construction costs", "not otherwise recovered"),
            ("No payment", "Federal court", "final judgment", "court-approved settlement", "consent decree", "public interest"),
        ]):
            normalized = billtext.norm(quote)
            for phrase in required:
                self.assertIn(billtext.norm(phrase), normalized)
        for path in ("tracker.html", "issues.html"):
            page = (ROOT / "site" / path).read_text()
            self.assertIn(html.escape(card["text"]) if path == "tracker.html" else html.escape(card["ts"][2]["t"]), page)
            self.assertIn("BILLS-119hr2347enr", page)

    def test_pdf_replacement_invalidates_the_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "bill.pdf").write_bytes(b"%PDF-unrelated")
            with patch.object(build, "SITE", Path(tmp)):
                _, _, errors = build.build()
            self.assertTrue(any("PDF differs" in e for e in errors))

    def test_main_writes_the_generated_pages_into_its_own_site_dir(self):
        # build.main once called pages.write without site=, so with SITE redirected the law page went to the
        # redirect and Home, Agencies and the agency pages still went to the real site/.
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "site"
            shutil.copytree(ROOT / "site", site)
            for rel in ("index.html", "agencies.html"):
                (site / rel).unlink()
            shutil.rmtree(site / "agencies")
            with patch.object(build, "SITE", site), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(build.main(), 0)
            self.assertTrue((site / "index.html").is_file())
            self.assertTrue((site / "agencies.html").is_file())
            self.assertTrue(any((site / "agencies").glob("*.html")))

    def test_changed_review_inputs_mark_saved_coverage_stale(self):
        with patch.object(billtext, "review_fingerprint", return_value="different-inputs"):
            core, _, _ = build.build()
        self.assertTrue(core["checks"]["inference"]["stale"])

    def test_the_build_reports_no_errors(self):
        self.assertEqual(ERRORS, [])

    def test_committed_site_data_is_in_sync_with_the_sources(self):
        self.assertEqual((ROOT / "site/data/core.js").read_text(encoding="utf-8"), build.dump_js("PR_DATA", build.browser_core(CORE)))
        self.assertEqual((ROOT / "site/data/takes.js").read_text(encoding="utf-8"), build.dump_js("PR_TAKES", CORE["takes"]))
        self.assertEqual((ROOT / "site/data/news.js").read_text(encoding="utf-8"), build.dump_js("PR_NEWS", build.browser_news_js(CORE)))
        self.assertEqual((ROOT / "site/data/media.js").read_text(encoding="utf-8"), build.dump_js("PR_MEDIA", CORE["media"]))

    def test_the_browser_bundles_split_the_research_set_without_losing_a_key(self):
        # news.js was 1.9 MB, 80% of it the media list that only Coverage and Positions read (2026-12-14).
        js = build.browser_news_js(CORE)
        self.assertNotIn("media", js)
        self.assertEqual({**js, "media": CORE["media"]}, build.browser_news(CORE))
        self.assertIn("media", build.LAZY_BUNDLES)
        self.assertEqual((ROOT / "site/data/bill.js").read_text(encoding="utf-8"), build.dump_js("PR_BILL", PARAS))
        self.assertEqual((ROOT / "site/llms.txt").read_text(encoding="utf-8"), build.llms_txt(CORE))

    def test_every_section_is_summarized_and_every_summary_has_a_section(self):
        bill = {s["number"] for s in billtext.load_sections()["sections"]}
        self.assertEqual({s["n"] for s in CORE["sections"]}, bill)
        self.assertEqual(set(PARAS), bill)

    def test_agent_exports_match_the_browser_data_and_all_sections(self):
        self.assertEqual(json.loads((ROOT / "site/data/core.json").read_text()), build.browser_core(CORE))
        self.assertEqual(json.loads((ROOT / "site/data/takes.json").read_text()), CORE["takes"])
        self.assertEqual(json.loads((ROOT / "site/data/news.json").read_text()), build.browser_news(CORE))
        self.assertEqual(json.loads((ROOT / "site/data/bill.json").read_text()), PARAS)
        self.assertEqual((ROOT / "site/llms-full.txt").read_text(), build.llms_full(CORE, PARAS))
        self.assertEqual((ROOT / "site/reading.html").read_text(), build.reading_html(CORE))
        self.assertEqual({p.stem for p in (ROOT / "site/sections").glob("*.md")}, set(PARAS))
        for sec in CORE["sections"]:
            text = (ROOT / f"site/sections/{sec['n']}.md").read_text()
            self.assertEqual(text, build.section_markdown(CORE, PARAS, sec))
            self.assertIn(f"sections/{sec['n']}.md", build.llms_txt(CORE))
            self.assertIn(f"sections/{sec['n']}.md", build.reading_html(CORE))
            for page, line, _, paragraph in PARAS[sec["n"]]:
                self.assertIn(paragraph, text)
                self.assertIn(f"p. {page}, line {line}", text)

    def test_static_reader_pages_are_discoverable_and_sourced(self):
        sitemap = (ROOT / "site/sitemap.xml").read_text()
        index = (ROOT / "site/tracker.html").read_text()
        for name in build.READER_PAGES:
            url = f"{build.SITE_URL}{name}.html"
            page = (ROOT / f"site/{name}.html").read_text()
            self.assertIn(f'href="{name}.html"', index)
            self.assertIn(f'<loc>{url}</loc>', sitemap)
            self.assertIn(url, build.llms_txt(CORE))
            self.assertIn(f'rel="canonical" href="{url}"', page)
            self.assertEqual(page, build.reader_html(CORE, name))
        for name, key in (("timeline", "timeline"), ("coverage", "media")):
            page = (ROOT / f"site/{name}.html").read_text()
            for row in CORE[key]:
                self.assertIn(html.escape(row["summary"]), page)
                for ref in row.get("sources", [row]):
                    self.assertIn(html.escape(ref["url"]), page)

    def test_static_pages_carry_search_and_share_metadata(self):
        # Each no-JavaScript page names itself for search engines, link previews and answer engines.
        for name in (*build.READER_PAGES, "amendments", "reading"):
            page = (ROOT / f"site/{name}.html").read_text()
            url = f"{build.SITE_URL}{name}.html"
            self.assertEqual(page.count("<title>"), 1, name)
            self.assertRegex(page, r'<meta name="description" content="[^"]{60,}">', name)
            self.assertIn(f'<meta property="og:url" content="{url}">', page)
            record = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S).group(1))
            self.assertEqual((record["@type"], record["url"], record["dateModified"]), ("WebPage", url, CORE["meta"]["as_of"]))
            self.assertEqual(record["about"]["legislationIdentifier"], "Public Law 119-155")

    def test_full_export_keeps_every_community_quote_citation(self):
        full = build.llms_full(CORE, PARAS)
        rows = CORE["communities"]["rows"]
        self.assertTrue(rows)
        for row in rows:
            self.assertIn(row["quote"], full)
            self.assertIn(build.pdf_citation(CORE["meta"]["site_url"], row["c"]), full, row["id"])

    def test_agent_exports_disclose_stale_and_incomplete_review(self):
        import copy
        core = copy.deepcopy(CORE)
        core["checks"]["inference"].update(stale=True, flagged=3, unchecked=9)
        for text in (build.llms_txt(core), build.reading_html(core), build.section_markdown(core, PARAS, core["sections"][0])):
            self.assertIn("stale: true", text)
            self.assertIn("3 flagged", text)
            self.assertIn("9 unchecked", text)
            # Each export says the law was signed and that it reads the September 30 draft.
            self.assertIn("signed into law", text.lower())
            self.assertIn("September 30", text)

    def test_next_step_until_is_never_printed_as_a_date(self):
        # `until` only hides a week-only notice; printing it would state an action date no source gives.
        import copy
        core = copy.deepcopy(CORE)
        source = {"label": "House schedule", "url": "https://docs.house.gov/floor/"}
        core["overview"]["next"] = {"until": "2099-01-09", "text": "The House may take it up this week.", "source": source}
        for text in (build.llms_txt(core), build.reader_html(core, "votes")):
            self.assertIn("The House may take it up this week.", text)
            self.assertNotIn("2099-01-09", text)
        core["overview"]["next"] = {"date": "2099-01-09", "text": "The House votes.", "source": source}
        for text in (build.llms_txt(core), build.reader_html(core, "votes")):
            self.assertIn("2099-01-09", text)

    def test_a_passed_next_step_leaves_every_output(self):
        # A rebuild on a later day must not ship a notice whose week or date has passed.
        import copy
        source = {"label": "House schedule", "url": "https://docs.house.gov/floor/"}
        raw = json.loads((ROOT / "data/overview.json").read_text(encoding="utf-8"))
        week = {**raw, "next": {"until": "2099-01-09", "as_of": "2099-01-05", "text": "The House may take it up this week.", "source": source}}
        self.assertIn("next", build.current_overview(week, [], "2099-01-09"))
        self.assertNotIn("next", build.current_overview(week, [], "2099-01-10"))
        dated = {**raw, "next": {"date": "2099-01-06", "as_of": "2099-01-05", "text": "The House votes.", "source": source}}
        self.assertIn("next", build.current_overview(dated, [], "2099-01-06"))
        self.assertNotIn("next", build.current_overview(dated, [], "2099-01-07"))
        core = copy.deepcopy(CORE)
        core["overview"] = build.current_overview(week, [], "2099-01-10")
        for text in (build.llms_txt(core), build.reader_html(core, "votes")):
            self.assertNotIn("The House may take it up this week.", text)

    def test_the_latest_step_is_the_newest_milestone(self):
        # Where the bill stands is read from the timeline on every build, never written by hand.
        src = lambda u: [{"title": "T", "publisher": "U.S. Senate (senate.gov)", "url": u, "date": "2099-01-01", "verified": True}]
        timeline = [
            {"id": "2099-01-02-a", "date": "2099-01-02", "title": "Senate votes", "milestone": True, "sources": src("https://a.example/")},
            {"id": "2099-01-03-b", "date": "2099-01-03", "title": "Senate passes it", "milestone": True, "sources": src("https://b.example/")},
            {"id": "2099-01-03-c", "date": "2099-01-03", "title": "Senate passes it, later that day", "milestone": True, "sources": src("https://c.example/")},
            {"id": "2099-01-05-d", "date": "2099-01-05", "title": "A statement", "milestone": False, "sources": src("https://d.example/")},
        ]
        latest = build.latest_step(timeline, "2099-01-04")
        self.assertEqual(latest["event"], "2099-01-03-c")
        self.assertEqual(latest["text"], "Senate passes it, later that day.")
        self.assertEqual(latest["source"], {"label": "U.S. Senate", "url": "https://c.example/"})
        self.assertEqual(build.latest_step(timeline, "2099-01-02")["event"], "2099-01-02-a")
        self.assertIsNone(build.latest_step(timeline, "2099-01-01"))
        newest = max((e for e in CORE["timeline"] if e.get("milestone")), key=lambda e: e["date"])
        self.assertEqual(CORE["overview"]["latest"]["date"], newest["date"])

    def test_a_newer_milestone_retires_next_and_flags_the_status(self):
        source = {"label": "House schedule", "url": "https://docs.house.gov/floor/"}
        raw = json.loads((ROOT / "data/overview.json").read_text(encoding="utf-8"))
        timeline = [{"id": "2099-01-03-x", "date": "2099-01-03", "title": "House votes", "milestone": True,
                     "sources": [{"title": "T", "publisher": "Clerk", "url": "https://x.example/"}]}]
        before = {**raw, "status": {**raw["status"], "as_of": "2099-01-01"},
                  "next": {"until": "2099-01-09", "as_of": "2099-01-01", "text": "The House may vote.", "source": source}}
        errors: list[str] = []
        out = build.current_overview(before, timeline, "2099-01-04", errors)
        self.assertNotIn("next", out)
        self.assertTrue(any(e.startswith("overview status") for e in errors), errors)
        after = {**before, "status": {**raw["status"], "as_of": "2099-01-03"}, "next": {**before["next"], "as_of": "2099-01-03"}}
        errors = []
        self.assertIn("next", build.current_overview(after, timeline, "2099-01-04", errors))
        self.assertEqual(errors, [])
        errors = []
        build.current_overview({**after, "latest": {"date": "2099-01-03"}}, timeline, "2099-01-04", errors)
        self.assertTrue(any(e.startswith("overview latest") for e in errors), errors)
        errors = []
        long_title = [{**timeline[0], "title": "x" * (build.LATEST_TITLE_MAX + 1)}]
        build.current_overview(after, long_title, "2099-01-04", errors)
        self.assertTrue(any("characters" in e for e in errors), errors)

    def test_every_roll_call_has_a_timeline_event(self):
        self.assertEqual(build.roll_calls_without_events(CORE["votes"], CORE["timeline"]), [])
        last = CORE["votes"]["roll_calls"][-1]
        rest = [e for e in CORE["timeline"] if all(s["url"] != last["url"] for s in e.get("sources", []))]
        self.assertEqual(len(build.roll_calls_without_events(CORE["votes"], rest)), 1)

    def test_the_house_counts_add_up(self):
        h = CORE["house"]
        self.assertEqual(sum(g[3] for g in h["summary"]), len(h["members"]))
        self.assertEqual(sum(h["seats"].values()), h["voting"])
        for party, seats in h["seats"].items():
            on_record = sum(g[4].get(party, 0) for g in h["summary"])
            self.assertEqual(on_record, sum(1 for m in h["members"] if m["party"] == party))
            self.assertLessEqual(on_record, seats)

    def test_a_committed_build_is_dated_to_the_data(self):
        # ci rebuilds and diffs against the committed site, so only the deploy may date a build to the day it runs.
        if not os.environ.get("SITE_TODAY"):
            self.assertEqual(build.BUILD_DAY, build.DATA_AS_OF)

    def test_every_quote_cite_falls_inside_its_section(self):
        checked = 0
        for s in CORE["sections"]:
            for q in s["quotes"]:
                p1, l1, p2, l2 = q["c"]
                self.assertTrue(s["p1"] <= p1 <= p2 <= s["p2"], (s["n"], q["c"]))
                checked += 1
        self.assertGreaterEqual(checked, len(CORE["sections"]))

    def test_a_missing_quote_fails_the_build(self):
        analysis = json.loads((ROOT / "data/bill/analysis.json").read_text(encoding="utf-8"))
        original = build.load

        def sabotaged(path):
            data = original(path)
            if path.name == "analysis.json":
                data["sections"]["1101"]["quotes"][0]["text"] += " and other words the bill does not say"
            return data

        self.assertTrue(analysis["sections"]["1101"]["quotes"])
        build.load = sabotaged
        try:
            _, _, errors = build.build()
        finally:
            build.load = original
        self.assertTrue(any("section 1101: quote not found" in e for e in errors), errors)

    def test_bill_quote_checker_agrees_with_the_build(self):
        total, bad = check_quotes.bill_quotes()
        self.assertEqual(bad, [])
        communities = sum(1 for r in (CORE.get("communities") or {"rows": []})["rows"] if r.get("quote"))
        datacenters = sum(1 for r in (CORE.get("datacenters") or {"rows": []})["rows"] if r.get("quote"))
        self.assertEqual(total, CORE["meta"]["quotes"] + len(CORE["overview"]["clocks"]) + len(CORE["overview"]["money"]) + communities + datacenters)

    def test_saved_bill_quote_totals_cover_current_inputs(self):
        total, bad = check_quotes.bill_quotes()
        self.assertEqual(bad, [])
        saved = json.loads((ROOT / "data/checks/quotes.json").read_text())
        summary = json.loads((ROOT / "data/checks.json").read_text())["quotes"]
        self.assertEqual(saved["bill"], {"total": total, "verified": total})
        self.assertEqual(summary["bill_total"], total)
        self.assertEqual(summary["bill_verified"], total)

    def test_every_communities_quote_carries_a_computed_cite(self):
        rows = (CORE.get("communities") or {"rows": []})["rows"]
        self.assertTrue(rows, "data/communities.json produced no rows")
        for r in rows:
            if r.get("quote"):
                self.assertIn("c", r, f"communities {r['id']}: quote has no cite")

    def test_every_communities_part_has_rows(self):
        c = CORE["communities"]
        self.assertEqual({r["page"] for r in c["rows"]}, {pg["id"] for pg in c["pages"]})

    def test_a_communities_row_outside_any_part_fails_the_build(self):
        original = build.load

        def sabotaged(path):
            data = original(path)
            if path.name == "communities.json":
                data["rows"][0]["page"] = "no-such-part"
            return data

        build.load = sabotaged
        try:
            _, _, errors = build.build()
        finally:
            build.load = original
        self.assertTrue(any("unknown page 'no-such-part'" in e for e in errors), errors)

    def test_every_datacenters_quote_carries_a_computed_cite(self):
        rows = (CORE.get("datacenters") or {"rows": []})["rows"]
        self.assertTrue(rows, "data/datacenters.json produced no rows")
        for r in rows:
            if r.get("quote"):
                self.assertIn("c", r, f"datacenters {r['id']}: quote has no cite")

    def test_the_pdf_the_cites_point_to_is_present(self):
        pdf = ROOT / "site" / CORE["meta"]["pdf"]
        self.assertTrue(pdf.exists())
        self.assertEqual(pdf.read_bytes()[:5], b"%PDF-")


class Data(unittest.TestCase):
    def test_the_data_validator_passes(self):
        errs, counts = check_data.check(CORE)
        self.assertEqual(errs, [])
        self.assertGreater(counts["prose strings"], 500)

    def test_the_data_validator_catches_a_dash_and_a_bad_reference(self):
        broken = json.loads(json.dumps(CORE))
        broken["sections"][0]["plain"] = "A summary — with a dash."
        broken["media"][0]["type"] = "telegram"
        errs, _ = check_data.check(broken)
        self.assertTrue(any("em or en dash" in e for e in errs))
        self.assertTrue(any("unknown type 'telegram'" in e for e in errs))

    def test_every_vocabulary_value_has_a_label_in_the_interface(self):
        js = (ROOT / "site/app.js").read_text(encoding="utf-8")
        sectors = js[js.index("const SECTORS = {"):js.index("};", js.index("const SECTORS = {"))]
        for key in vocab.SECTORS:
            self.assertIn(f"{key}:", sectors, key)
        types = js[js.index("const MEDIA_TYPES = ["):js.index("];", js.index("const MEDIA_TYPES = ["))]
        for key in vocab.MEDIA_TYPES:
            self.assertIn(f'"{key}"', types, key)
        stances = js[js.index("const STANCE = {"):js.index("};", js.index("const STANCE = {"))]
        for key in vocab.STANCES:
            self.assertIn(f"{key}:", stances, key)
        css = (ROOT / "site/styles.css").read_text(encoding="utf-8")
        for key in vocab.STANCES:
            self.assertIn(f".stance-{key}", css, key)

    def test_a_letter_without_an_ask_fails_and_a_whole_one_passes(self):
        good = json.loads(json.dumps(CORE))
        base = sum(1 for m in good["media"] if m.get("letter"))
        picks = [m for m in good["media"] if not m.get("letter")][:2]
        picks[0]["letter"] = {"to": "Senate leaders", "signer_count": 222, "signers_sample": ["Group A", "Group B"], "ask": "Oppose the bill."}
        picks[1]["letter"] = {"to": "Senate leaders", "signer_count": 100, "at_least": True, "ask": "Pass the bill this year."}
        errs, counts = check_data.check(good)
        self.assertEqual(errs, [])
        self.assertEqual(counts["letters"], base + 2)
        bad = json.loads(json.dumps(good))
        row = next(m for m in bad["media"] if m["id"] == picks[0]["id"])
        del row["letter"]["ask"]
        errs, _ = check_data.check(bad)
        self.assertTrue(any(e.startswith(f"media {row['id']}: a letter needs 'ask'") for e in errs), errs)

    def test_a_letter_with_a_bad_count_or_sample_fails(self):
        for field, value in (("signer_count", 0), ("signer_count", "222"), ("signer_count", True), ("signers_sample", "Group A"), ("signers_sample", [""]), ("signed", 3), ("at_least", "yes")):
            broken = json.loads(json.dumps(CORE))
            broken["media"][0]["letter"] = {"to": "Senate leaders", "ask": "Oppose the bill.", field: value}
            errs, _ = check_data.check(broken)
            self.assertTrue(any("letter" in e or "signer" in e for e in errs), (field, value))

    def test_a_letter_ask_goes_through_the_prose_checks(self):
        broken = json.loads(json.dumps(CORE))
        broken["media"][0]["letter"] = {"to": "Senate leaders", "ask": "Pass this landmark bill now!"}
        errs, _ = check_data.check(broken)
        self.assertTrue(any("letter ask: register word" in e for e in errs), errs)
        self.assertTrue(any("letter ask: exclamation mark" in e for e in errs), errs)

    def test_every_topic_in_use_is_registered(self):
        used = {t for s in CORE["sections"] for t in s["topics"]}
        used |= {t for e in CORE["timeline"] for t in e.get("topics", [])}
        used |= {t for it in CORE["media"] for t in it.get("topics", [])}
        self.assertLessEqual(used, set(CORE["topics"]))


class Positions(unittest.TestCase):
    def test_every_issue_references_known_topics_headlines_and_sections(self):
        issues = CORE["positions"]["issues"]
        self.assertGreaterEqual(len(issues), 5)
        headlines = {h["id"]: h for h in CORE["overview"]["headlines"]}
        nums = {s["n"] for s in CORE["sections"]}
        self.assertEqual(len({i["id"] for i in issues}), len(issues))
        for i in issues:
            self.assertTrue(i["topics"] and set(i["topics"]) <= set(CORE["topics"]), i["id"])
            sections = headlines[i["headline"]]["sections"] if i.get("headline") else i["sections"]
            self.assertTrue(sections and set(sections) <= nums, i["id"])
        self.assertEqual(check_data.check_positions(CORE), [])

    def test_every_dispute_passage_is_cited_and_every_reading_resolves(self):
        disputes = [(i, d) for i in CORE["positions"]["issues"] for d in i.get("disputes", [])]
        self.assertTrue(disputes)
        takes = {t["id"]: t for t in CORE["takes"]["takes"]}
        for issue, d in disputes:
            self.assertTrue(d["passages"] or d.get("note"), d["id"])
            for p in d["passages"]:
                self.assertIn("c", p, (d["id"], p["text"][:40]))
            for side, ids in d["readings"].items():
                for tid in ids:
                    self.assertIn(tid, takes)
                    self.assertIn(takes[tid]["stance"], ("supports",) if side == "for" else ("opposes", "concerns"), tid)

    def test_a_bad_dispute_fails_the_build(self):
        original = build.load

        def sabotaged(path):
            data = original(path)
            if path.name == "positions.json":
                d = next(d for i in data["issues"] for d in i.get("disputes", []) if d["passages"] and d["readings"].get("for"))
                d["passages"][0]["text"] += " and other words the bill does not say"
                d["readings"]["against"].append(d["readings"]["for"][0])
                d["readings"]["for"].append("no-such-take")
            return data

        build.load = sabotaged
        try:
            _, _, errors = build.build()
        finally:
            build.load = original
        for needle in ("passage not found in section", "which does not belong under 'against'", "no take 'no-such-take'"):
            self.assertTrue(any(needle in e for e in errors), (needle, errors))

    def test_a_dispute_reading_without_a_bill_passage_fails_the_build(self):
        original = build.load

        def sabotaged(path):
            data = original(path)
            if path.name == "takes.json":
                d = next(t for t in data["takes"] if t["id"] == "2026-10-16-tribal-claim-fact-1")
                d.pop("passage")
            return data

        build.load = sabotaged
        try:
            _, _, errors = build.build()
        finally:
            build.load = original
        self.assertTrue(any("2026-10-16-tribal-claim-fact-1 reads a specific clause but has no bill passage" in e for e in errors), errors)

    def test_a_bad_issue_reference_fails_the_data_check(self):
        broken = json.loads(json.dumps(CORE))
        issues = broken["positions"]["issues"]
        issues[0]["topics"].append("astrology")
        issues[1]["headline"] = "no-such-headline"
        issues[2]["sections"] = ["9999"]
        issues[3]["id"] = issues[4]["id"]
        no_head = next(i for i in issues if not i.get("headline"))
        del no_head["sections"]
        errs, _ = check_data.check(broken)
        for needle in ("unknown topic 'astrology'", "no Overview headline 'no-such-headline'", "section 9999 does not exist",
                       "duplicate id", "needs a headline or a list of sections", "takes the headline's sections"):
            self.assertTrue(any(needle in e for e in errs), (needle, errs))

    def test_core_carries_the_positions_summary_the_overview_reads(self):
        core_js = json.loads((ROOT / "site/data/core.json").read_text(encoding="utf-8"))
        summary = core_js["recent"]["positions"]
        self.assertEqual(set(summary), {"supports", "opposes", "mixed", "letters"})
        for k in ("supports", "opposes", "mixed"):
            self.assertEqual(summary[k], sum(1 for p in CORE["people"] if p["stance"] == k), k)
        released = CORE["meta"]["released"]
        self.assertEqual(summary["letters"], sum(1 for it in CORE["media"] if it.get("letter") and it["date"] >= released))
        # The April 2026 western-groups letter predates the text and must not count.
        self.assertLess(summary["letters"], sum(1 for it in CORE["media"] if it.get("letter")))
        self.assertIn("issues", core_js["positions"])
        self.assertNotIn("_about", core_js["positions"])

    def test_roll_call_members_add_up_to_the_printed_tally(self):
        calls = CORE["votes"]["roll_calls"]
        self.assertTrue(calls)
        for rc in calls:
            cast = [m[3] for m in rc["members"]]
            self.assertEqual(len(rc["members"]), 100, rc["number"])
            self.assertEqual((cast.count("Yea"), cast.count("Nay"), cast.count("Not Voting")), (rc["yeas"], rc["nays"], rc["not_voting"]))
            self.assertEqual([sum(p[i] for p in rc["parties"]) for i in (1, 2, 3)], [rc["yeas"], rc["nays"], rc["not_voting"]])
            self.assertIn(f"({rc['yeas']}-{rc['nays']}", rc["quote"])

    def test_a_roll_call_that_does_not_add_up_fails_the_build(self):
        votes = json.loads((ROOT / "data/votes.json").read_text(encoding="utf-8"))
        votes["roll_calls"][0]["members"][0][3] = "Nay" if votes["roll_calls"][0]["members"][0][3] == "Yea" else "Yea"
        votes["roll_calls"][1]["members"][1][3] = "Present"
        errors: list[str] = []
        with patch.object(build, "load", return_value=votes):
            build.load_votes(CORE["people"], errors)
        self.assertTrue(any("members add up to" in e for e in errors), errors)
        self.assertTrue(any("unknown vote value" in e for e in errors), errors)

    def test_every_held_senator_links_to_one_roll_call_name(self):
        people = {p["id"]: p for p in CORE["people"]}
        senators = {p["id"] for p in CORE["people"] if p.get("inside_government") and p["sector"] == "congress" and p["affiliation"].startswith("U.S. Senate")}
        self.assertGreaterEqual(len(senators), 20)
        for rc in CORE["votes"]["roll_calls"]:
            linked = [m[4] for m in rc["members"] if len(m) > 4]
            self.assertEqual(len(linked), len(set(linked)))
            self.assertEqual(set(linked), senators)
            for m in rc["members"]:
                if len(m) > 4:
                    self.assertEqual(people[m[4]].get("party", m[1]), m[1], m)
        # A senator held under a name the roll call does not carry is an error, not a silent gap.
        ghost = dict(next(p for p in CORE["people"] if p["id"] in senators), id="ghost", name="Pat Nobody")
        errors: list[str] = []
        build.load_votes(CORE["people"] + [ghost], errors)
        self.assertTrue(any("Pat Nobody" in e for e in errors), errors)

    def test_two_senators_with_one_surname_are_told_apart_by_full_name(self):
        # Rick Scott and Tim Scott are both Republicans; a surname match alone would give one
        # tracked senator both rows.
        template = next(p for p in CORE["people"] if p.get("inside_government") and p["affiliation"].startswith("U.S. Senate"))
        scott = dict(template, id="tim-scott", name="Tim Scott", party="R")
        errors: list[str] = []
        votes = build.load_votes(CORE["people"] + [scott], errors)
        self.assertEqual([e for e in errors if "Scott" in e or "two names" in e], [])
        for rc in votes["roll_calls"]:
            self.assertEqual([m[0] for m in rc["members"] if m[4:] == ["tim-scott"]], ["Tim Scott"])

    def test_every_vote_is_checked_against_the_committed_senate_xml(self):
        doc = json.loads((ROOT / "data/votes.json").read_text(encoding="utf-8"))
        errors: list[str] = []
        build.load_votes(CORE["people"], errors, doc=json.loads(json.dumps(doc)))
        self.assertEqual(errors, [])
        # Swapping one Yea with one Nay leaves the tally intact; only the Senate file can catch it.
        swapped = json.loads(json.dumps(doc))
        members = swapped["roll_calls"][0]["members"]
        yea = next(m for m in members if m[3] == "Yea")
        nay = next(m for m in members if m[3] == "Nay")
        yea[3], nay[3] = "Nay", "Yea"
        errors = []
        build.load_votes(CORE["people"], errors, doc=swapped)
        self.assertEqual(len(errors), 2, errors)
        for m in (yea, nay):
            self.assertTrue(any(m[0] in e and "in the Senate file" in e for e in errors), (m[0], errors))
        # A wrong party, a dropped senator and a changed result are caught the same way.
        for change, needle in ((lambda rc: rc["members"][0].__setitem__(1, "I"), "in the Senate file"),
                               (lambda rc: rc["members"].pop(), "missing here"),
                               (lambda rc: rc.__setitem__("result", "Rejected"), "result is 'Rejected'")):
            broken = json.loads(json.dumps(doc))
            change(broken["roll_calls"][1])
            errors = []
            build.load_votes(CORE["people"], errors, doc=broken)
            self.assertTrue(any(needle in e for e in errors), (needle, errors))

    def test_a_roll_call_without_its_committed_xml_fails_the_build(self):
        doc = json.loads((ROOT / "data/votes.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp, patch.object(build.roll_call, "RAW", Path(tmp)):
            errors: list[str] = []
            build.load_votes(CORE["people"], errors, doc=doc)
        self.assertEqual(sum("is not committed under data/votes/" in e for e in errors), len(doc["roll_calls"]))

    def test_every_estimate_names_its_publisher_scenario_and_source_sentence(self):
        est = CORE["estimates"]
        self.assertTrue(est["estimates"])
        for e in est["estimates"]:
            for key in ("figure", "text", "scenario", "covers", "quote", "url", "date"):
                self.assertTrue(e[key].strip(), (e["id"], key))
            self.assertIn(e["publisher"], est["publishers"])
            self.assertIn(e["metric"], {m["id"] for m in est["metrics"]})
        for key, pub in est["publishers"].items():
            self.assertIn(pub["sector"], vocab.SECTORS, key)
            self.assertIn(pub["stance"], (None, "supports", "opposes", "mixed"), key)
        self.assertEqual(check_data.check_votes_estimates(CORE), [])

    def test_broken_votes_and_estimates_are_reported(self):
        broken = json.loads(json.dumps({k: CORE[k] for k in ("meta", "votes", "estimates")}))
        broken["votes"]["roll_calls"][0]["date"] = "2099-01-01"
        broken["votes"]["roll_calls"][1]["quote"] = "Agreed to"
        broken["estimates"]["estimates"][0]["url"] = "http://example.org/a"
        broken["estimates"]["estimates"][1]["quote"] = "Too short."
        broken["estimates"]["estimates"][2]["text"] += " It adds 999 gigawatts."
        next(iter(broken["estimates"]["publishers"].values()))["stance"] = "reporting"
        errs = check_data.check_votes_estimates(broken)
        for needle in ("after the data date", "does not carry the tally", "url must be https", "too short", "is not a position on the bill",
                       "the quote does not carry 999"):
            self.assertTrue(any(needle in e for e in errs), (needle, errs))

    def test_votes_and_estimates_reach_every_edition(self):
        news = json.loads((ROOT / "site/data/news.json").read_text(encoding="utf-8"))
        core_js = json.loads((ROOT / "site/data/core.json").read_text(encoding="utf-8"))
        self.assertEqual(news["votes"], CORE["votes"])
        self.assertEqual(news["estimates"], CORE["estimates"])
        self.assertNotIn("votes", core_js)
        self.assertEqual([v["number"] for v in core_js["recent"]["votes"]], [rc["number"] for rc in CORE["votes"]["roll_calls"]])
        self.assertEqual(core_js["recent"]["estimates"]["count"], len(CORE["estimates"]["estimates"]))
        full = (ROOT / "site/llms-full.txt").read_text(encoding="utf-8")
        issues = (ROOT / "site/issues.html").read_text(encoding="utf-8")
        votes = (ROOT / "site/votes.html").read_text(encoding="utf-8")
        index = (ROOT / "site/tracker.html").read_text(encoding="utf-8")
        for rc in CORE["votes"]["roll_calls"]:
            self.assertIn(f"### Vote {rc['number']}, {rc['date']}", full)
            self.assertIn(f'id="vote-{rc["number"]}"', votes)
            self.assertIn(f'votes.html#vote-{rc["number"]}', index)
            for m in rc["members"]:
                self.assertIn(html.escape(f"{m[0]} ({m[1]}-{m[2]})"), votes)
        for e in CORE["estimates"]["estimates"]:
            self.assertIn(e["quote"], full)
            self.assertIn(html.escape(e["quote"]), issues)
            self.assertIn(html.escape(e["url"]), issues)
        checked = {r["where"] for r in check_quotes.web_quotes(CORE)}
        self.assertTrue({f"estimates.{e['id']}" for e in CORE["estimates"]["estimates"]} <= checked)
        self.assertTrue({f"votes.{rc['number']}" for rc in CORE["votes"]["roll_calls"]} <= checked)
        fields = {w for w, _ in check_data.prose_fields(CORE)}
        self.assertTrue({f"estimates {e['id']} text" for e in CORE["estimates"]["estimates"]} <= fields)

    def test_the_letters_count_follows_letter_presence(self):
        core = json.loads(json.dumps(CORE))
        before = build.browser_core(core)["recent"]["positions"]["letters"]
        target = next(it for it in core["media"] if not it.get("letter"))
        target["letter"] = {"to": "Senate leaders", "ask": "Oppose the bill."}
        self.assertEqual(build.browser_core(core)["recent"]["positions"]["letters"], before + 1)


class House(unittest.TestCase):
    """What House members have said about the vote: one quoted row per member, counted against the Clerk's list."""

    def source(self):
        return json.loads((ROOT / "data/house.json").read_text(encoding="utf-8"))

    def errors_for(self, change):
        doc, errors = self.source(), []
        change(doc)
        build.load_house(errors, doc=doc)
        return errors

    def test_the_count_is_the_rows_and_the_rest_of_the_house(self):
        h = CORE["house"]
        roster = json.loads((ROOT / "data/house/roster.json").read_text(encoding="utf-8"))
        voting = [r for r in roster["members"] if r[5]]
        self.assertEqual(h["voting"], len(voting))
        self.assertEqual(sum(t[1] for t in h["tally"]), len(h["members"]))
        self.assertEqual(h["silent"], len(voting) - len(h["members"]))
        self.assertEqual([t[0] for t in h["tally"]], [k for k, _, _ in build.HOUSE_SAYS])
        for key, total, by_party in h["tally"]:
            self.assertEqual(total, sum(by_party.values()))
            self.assertEqual(total, sum(1 for m in h["members"] if m["says"] == key))
        self.assertEqual(sum(h["seats"].values()), len(voting))

    def test_the_roster_is_what_the_saved_clerk_xml_parses_to(self):
        import house_roster
        self.assertTrue(house_roster.RAW.exists(), "data/house/MemberData.xml is the evidence for the roster; run tools/house_roster.py")
        parsed = house_roster.read(house_roster.RAW.read_bytes())
        self.assertEqual(house_roster.render(parsed), house_roster.ROSTER.read_text(encoding="utf-8"))
        self.assertEqual(sum(1 for r in parsed["members"] if r[5]), CORE["house"]["voting"])

    def test_name_party_and_district_come_from_the_clerks_list(self):
        roster = {r[0]: r for r in json.loads((ROOT / "data/house/roster.json").read_text(encoding="utf-8"))["members"]}
        for m in self.source()["members"]:
            self.assertFalse({"name", "party", "state", "district"} & set(m), m["id"])
        for m in CORE["house"]["members"]:
            self.assertEqual([m["name"], m["party"], m["state"], m["district"]], roster[m["id"]][1:5])

    def test_a_row_the_page_could_not_stand_behind_fails_the_build(self):
        roster = json.loads((ROOT / "data/house/roster.json").read_text(encoding="utf-8"))
        delegate = next(r[0] for r in roster["members"] if not r[5])

        def twice(doc): doc["members"].append(dict(doc["members"][0]))
        def stranger(doc): doc["members"][0]["id"] = "Z999999"
        def non_voting(doc): doc["members"][0]["id"] = delegate
        def guess(doc): doc["members"][0]["says"] = "leans yes"
        def hearsay(doc): doc["members"][0].update(basis="reported"); doc["members"][0].pop("speaker", None)
        def unquoted(doc): doc["members"][0]["quote"] = " "
        for change, needle in ((twice, "listed twice"), (stranger, "not on the Clerk's member list"), (non_voting, "does not vote on passage"),
                               (guess, "unknown says"), (hearsay, "names the outlet"), (unquoted, "missing quote")):
            errs = self.errors_for(change)
            self.assertTrue(any(needle in e for e in errs), (needle, errs))
        self.assertEqual(self.errors_for(lambda doc: None), [])

    def test_the_data_check_reads_every_row(self):
        self.assertEqual(check_data.check_house(CORE), [])
        broken = json.loads(json.dumps({k: CORE[k] for k in ("meta", "house")}))
        broken["house"]["members"][0]["date"] = "2099-01-01"
        broken["house"]["members"][1]["url"] = "http://example.com/x"
        broken["house"]["members"][2]["quote"] = "No."
        stated = [m for m in broken["house"]["members"] if m["basis"] == "stated"]
        stated[-1]["url"], stated[-1]["quote"] = stated[-2]["url"], stated[-2]["quote"]
        errs = check_data.check_house(broken)
        for needle in ("after the data date", "url must be https", "too short", "rest on one sentence"):
            self.assertTrue(any(needle in e for e in errs), (needle, errs))

    def test_house_rows_reach_every_edition_and_every_gate(self):
        h = CORE["house"]
        news = json.loads((ROOT / "site/data/news.json").read_text(encoding="utf-8"))
        core_js = json.loads((ROOT / "site/data/core.json").read_text(encoding="utf-8"))
        self.assertEqual(news["house"], h)
        self.assertNotIn("house", core_js)
        self.assertEqual(sum(n for _, n in core_js["recent"]["house"]["tally"]), len(h["members"]))
        votes = (ROOT / "site/votes.html").read_text(encoding="utf-8")
        full = (ROOT / "site/llms-full.txt").read_text(encoding="utf-8")
        self.assertIn("votes.html#house", (ROOT / "site/llms.txt").read_text(encoding="utf-8"))
        self.assertIn('href="votes.html#house"', (ROOT / "site/tracker.html").read_text(encoding="utf-8"))
        checked = {r["where"]: r for r in check_quotes.web_quotes(CORE)}
        linked = set(__import__("check_links").collect(CORE)) if hasattr(__import__("check_links"), "collect") else None
        for m in h["members"]:
            self.assertIn(f'id="house-{m["id"]}"', votes)
            self.assertIn(html.escape(m["quote"]), votes)
            self.assertIn(m["quote"], full)
            self.assertEqual(checked[f"house.{m['id']}"]["text"], m["quote"])
            if m.get("condition"):
                self.assertIn(f"house.{m['id']}.condition", checked)
        for a in h["rules"]["amendments"]:
            self.assertEqual(checked[f"house.rules.{a['n']}"]["url"], h["rules"]["url"])
            self.assertIn(html.escape(a["summary"]), votes)
        for g in h["groups"]:
            self.assertIn(f"house.group.{g['id']}", checked)
            self.assertIn(html.escape(g["quote"]), votes)
        for c in h["counts"]:
            self.assertIn(f"house.count.{c['id']}", checked)
            self.assertIn(html.escape(c["url"]), votes)
        fields = {w for w, _ in check_data.prose_fields(CORE)}
        self.assertIn("house note", fields)
        self.assertTrue({f"house count {c['id']} text" for c in h["counts"]} <= fields)

    def test_the_page_takes_its_labels_from_the_build(self):
        js = (ROOT / "site/app.js").read_text(encoding="utf-8")
        for _, label, heading in build.HOUSE_SAYS:
            self.assertNotIn(f'"{heading}"', js)
            self.assertNotIn(f'"{label}"', js.split("function houseBlock")[1].split("function renderVotes")[0])
        self.assertEqual(CORE["house"]["says"], [list(r) for r in build.HOUSE_SAYS])


class Speed(unittest.TestCase):
    def test_every_blocker_has_evidence_cited_passages_and_known_readings(self):
        blockers = CORE["speed"]["blockers"]
        self.assertTrue(blockers)
        takes = {t["id"] for t in CORE["takes"]["takes"]}
        for b in blockers:
            self.assertTrue(b["evidence"], b["id"])
            for p in b.get("passages", []):
                self.assertIn(p["section"], b["sections"], b["id"])
                self.assertIn("c", p, (b["id"], p["text"][:40]))
            self.assertLessEqual(set(b.get("readings", [])), takes, b["id"])

    def test_a_bad_blocker_fails_the_build(self):
        original = build.load

        def sabotaged(path):
            data = original(path)
            if path.name == "speed.json":
                with_passages = [b for b in data["blockers"] if len(b.get("passages", [])) >= 2]
                b = with_passages[0]
                b["passages"][0]["text"] += " and other words the bill does not say"
                b["passages"][1]["section"] = next(n for n in ("1101", "1102", "1103") if n not in b["sections"])
                b["readings"].append("no-such-take")
                data["blockers"][-1]["evidence"] = []
                del data["blockers"][-2]["evidence"]  # a missing key is reported, not a KeyError
            return data

        build.load = sabotaged
        try:
            _, _, errors = build.build()
        finally:
            build.load = original
        for needle in ("passage not found in section", "which the row does not name", "no take 'no-such-take'", "no research evidence"):
            self.assertTrue(any(needle in e and e.startswith("speed ") for e in errors), (needle, errors))
        self.assertEqual(sum("no research evidence" in e for e in errors), 2, errors)

    def test_a_blocker_missing_fields_fails_the_data_check(self):
        broken = json.loads(json.dumps(CORE))
        bs = broken["speed"]["blockers"]
        bs[1]["id"] = bs[0]["id"]
        bs[2]["evidence"][0]["url"] = "http://example.org"
        bs[3]["evidence"][0]["date"] = "October 2025"
        bs[4]["headline"] = ""
        errs, _ = check_data.check(broken)
        for needle in ("duplicate id", "url must be https", "date must be YYYY", "missing headline"):
            self.assertTrue(any(needle in e and e.startswith("speed ") for e in errs), (needle, errs))

    def test_the_agent_export_carries_every_blocker_and_its_sources(self):
        full = build.llms_full(CORE, PARAS)
        self.assertIn("## Research on project delays", full)
        for b in CORE["speed"]["blockers"]:
            self.assertIn(f"### {b['title']}", full)
            for ev in b["evidence"]:
                self.assertIn(ev["url"], full)


if __name__ == "__main__":
    unittest.main()


def build_with(edit):
    """Run the build with one source file altered in memory: edit(path_name, data) -> data."""
    original = build.load

    def sabotaged(path):
        return edit(path.name, original(path))

    with patch.object(build, "load", sabotaged):
        return build.build()


class ClaimCites(unittest.TestCase):
    """Every claim about what the bill does carries a passage from the bill text."""

    def test_every_claim_about_the_bill_carries_a_passage(self):
        self.assertEqual(CORE["checks"]["cites"]["gaps"], [])

    def test_summary_sentences_keep_every_word_of_the_summary(self):
        for sec in CORE["sections"]:
            rebuilt = "\n\n".join(" ".join(t["t"] for t in para) for para in sec["ps"])
            self.assertEqual(" ".join(rebuilt.split()), " ".join(sec["plain"].split()), sec["n"])

    def test_every_cite_falls_inside_the_cited_section(self):
        by_num = {s["n"]: s for s in CORE["sections"]}
        def inside(n, c):
            s = by_num[n]
            return s["p1"] <= c[0] and c[2] <= s["p2"]
        for sec in CORE["sections"]:
            for t in [t for para in sec["ps"] for t in para] + sec["points"]:
                if "c" in t:
                    self.assertTrue(inside(sec["n"], t["c"]), (sec["n"], t["t"][:50]))
        for rc in build.row_claims(CORE["overview"], CORE["compare"], CORE["communities"], CORE["datacenters"]):
            for t in rc["holder"].get("ts", []):
                if "c" in t:
                    self.assertIn(t["n"], rc["sections"])
                    self.assertTrue(inside(t["n"], t["c"]), rc["id"])

    def test_row_claims_cover_every_cell_that_describes_the_bill(self):
        ids = {rc["id"].rsplit(".s", 1)[0] for rc in build.row_claims(CORE["overview"], CORE["compare"], CORE["communities"], CORE["datacenters"])}
        for h in CORE["overview"]["headlines"]:
            self.assertIn(f"hl.{h['id']}", ids)
        for g in CORE["compare"]["groups"]:
            for r in g["rows"]:
                if r["senate"].get("sections"):
                    self.assertIn(f"cmp.{r['id']}.senate", ids)
        for r in CORE["compare"]["bills"]["rows"]:
            if (r.get("senate") or {}).get("sections"):
                self.assertIn(f"dcb.{r['id']}", ids)
        for i, _ in enumerate(CORE["compare"]["added"], 1):
            self.assertIn(f"add.{i}", ids)
        for r in CORE["communities"]["rows"]:
            self.assertIn(f"com.{r['id']}", ids)
        for r in CORE["datacenters"]["rows"]:
            self.assertIn(f"dc.{r['id']}", ids)

    def test_a_summary_sentence_without_a_passage_is_a_gap(self):
        first = billtext.sentences(json.loads((ROOT / "data/bill/analysis.json").read_text(encoding="utf-8"))["sections"]["1101"]["plain"])[0]

        def edit(name, data):
            if name == "point_cites.json":
                data.get("1101", {}).pop(first, None)
            return data

        core, _, errors = build_with(edit)
        self.assertEqual(errors, [])
        self.assertTrue(any(g.startswith("section 1101: no bill passage for summary sentence") for g in core["checks"]["cites"]["gaps"]))

    def test_a_flagged_claim_shows_no_cite_and_is_a_gap(self):
        first = billtext.sentences(json.loads((ROOT / "data/bill/analysis.json").read_text(encoding="utf-8"))["sections"]["1101"]["plain"])[0]

        def edit(name, data):
            if name == "inference.json":
                data["results"].append({"id": "1101.s1", "claim": first, "verdict": "partly", "evidence": "", "evidence_in_text": False, "note": "test"})
            return data

        core, _, _ = build_with(edit)
        sec = next(s for s in core["sections"] if s["n"] == "1101")
        self.assertNotIn("c", sec["ps"][0][0])
        self.assertTrue(any("semantic check flagged" in g for g in core["checks"]["cites"]["gaps"]))

    def test_a_row_passage_from_an_uncited_section_is_an_error(self):
        rc = build.row_claims(CORE["overview"], CORE["compare"], CORE["communities"], CORE["datacenters"])[0]
        other = next(s["n"] for s in CORE["sections"] if s["n"] not in rc["sections"])
        span = next(iter(json.loads((ROOT / "data/bill/point_cites.json").read_text(encoding="utf-8"))[other].values()))

        def edit(name, data):
            if name == "row_cites.json":
                data[rc["id"]] = {"claim": rc["t"], "section": other, "text": span}
            return data

        _, _, errors = build_with(edit)
        self.assertTrue(any(e.startswith(rc["id"]) for e in errors), errors)

    def test_the_build_refuses_to_write_while_gaps_remain(self):
        def edit(name, data):
            if name == "point_cites.json":
                return {}
            return data

        with patch.object(build, "load", lambda p, o=build.load: edit(p.name, o(p))), \
             patch.object(build, "SITE", Path(tempfile.mkdtemp())):
            self.assertEqual(build.main(), 1)


class Takes(unittest.TestCase):
    def test_every_take_names_real_sections_and_a_located_passage(self):
        nums = {s["n"] for s in CORE["sections"]}
        for t in CORE["takes"]["takes"]:
            self.assertTrue(set(t["sections"]) <= nums, t["id"])
            if "passage" in t:
                self.assertIn("c", t["passage"], t["id"])
                self.assertIn(t["passage"]["section"], t["sections"], t["id"])

    def test_every_take_quote_goes_through_the_web_quote_check(self):
        checked = {r["where"] for r in check_quotes.web_quotes(CORE)}
        for t in CORE["takes"]["takes"]:
            self.assertIn(f"takes.{t['id']}", checked)

    def test_a_passage_the_bill_does_not_contain_fails_the_build(self):
        def edit(name, data):
            if name == "takes.json":
                data["takes"][0]["passage"] = {"section": data["takes"][0]["sections"][0], "text": "words this bill never uses anywhere at all"}
            return data

        _, _, errors = build_with(edit)
        self.assertTrue(any("passage not found" in e for e in errors), errors)

    def test_an_unknown_side_or_stance_fails_the_build(self):
        def edit(name, data):
            if name == "takes.json":
                data["takes"][0]["side"] = "astrologers"
                data["takes"][1]["stance"] = "vibes"
            return data

        _, _, errors = build_with(edit)
        self.assertTrue(any("unknown side" in e for e in errors) and any("unknown stance" in e for e in errors), errors)


class AbsenceClaims(unittest.TestCase):
    def test_a_supported_absence_key_point_builds_and_exports(self):
        claim = "No export provisions."

        def edit(name, data):
            if name == "analysis.json":
                data["sections"]["1101"]["key_points"].append(claim)
            if name == "inference.json":
                n = len(data and json.loads((ROOT / "data/bill/analysis.json").read_text(encoding="utf-8"))["sections"]["1101"]["key_points"]) + 1
                data["results"].append({"id": f"1101.k{n}", "claim": claim, "verdict": "supported", "evidence": "", "evidence_in_text": True, "note": ""})
            return data

        core, paras, errors = build_with(edit)
        self.assertEqual(errors, [])
        sec = next(s for s in core["sections"] if s["n"] == "1101")
        point = next(p for p in sec["points"] if p["t"] == claim)
        self.assertTrue(point.get("absent"))
        self.assertNotIn(claim, " ".join(core["checks"]["cites"]["gaps"]))
        self.assertIn("No export provisions. (the text is silent on this", build.section_markdown(core, paras, sec))



class Topics(unittest.TestCase):
    """A research tag maps to a canonical topic or is dropped on purpose; an unmapped one stops integration."""

    def test_synonyms_map_and_unknown_tags_fail(self) -> None:
        known = json.loads((ROOT / "data/topics.json").read_text(encoding="utf-8"))
        self.assertEqual(vocab.topics(["tribes", "nhpa", "law-firm-alert"], known), ["tribal", "historic-preservation"])
        with self.assertRaises(SystemExit):
            vocab.topics(["not-a-topic"], known)

    def test_every_mapped_topic_is_canonical(self) -> None:
        known = json.loads((ROOT / "data/topics.json").read_text(encoding="utf-8"))
        for tag, topic in vocab.TOPIC_MAP.items():
            self.assertTrue(topic is None or topic in known, f"{tag} maps to {topic}, not in data/topics.json")
