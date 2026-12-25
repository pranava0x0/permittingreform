"""Project sources (tools/sources/), clocks (tools/project_clock.py) and the files they write."""
import hashlib
import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import govfetch  # noqa: E402
import project_clock as C  # noqa: E402
import projects as P  # noqa: E402
from sources import dashboard as D  # noqa: E402
from sources import fr_notices as F  # noqa: E402
from sources.common import Fetcher, SourceError  # noqa: E402

FIX = ROOT / "tests/fixtures/projects"


def body(name: str) -> bytes:
    return (FIX / name).read_bytes()


class Server:
    """A fake opener: url -> (status, content type, bytes). Counts calls."""

    def __init__(self, routes: dict, default=None):
        self.routes = routes
        self.default = default
        self.calls = []

    def __call__(self, url):
        self.calls.append(url)
        if url in self.routes:
            return self.routes[url]
        if self.default:
            return self.default(url)
        return 404, "text/plain", b"not found"


def fetcher(tmp: str, server: Server, **kw) -> Fetcher:
    return Fetcher(kw.pop("name", "test"), snapshot_root=Path(tmp), opener=server,
                   limiter=govfetch.HostRateLimiter(min_interval=0, jitter=0), sleep=lambda s: None, **kw)


def dashboard_server(rows: list, page_size: int) -> Server:
    routes = {D.count_url(): (200, "application/json", json.dumps([{"n": str(len(rows))}]).encode())}
    for off in range(0, len(rows) + 1, page_size):
        routes[D.page_url(off)] = (200, "application/json", json.dumps(rows[off:off + page_size]).encode())
    return Server(routes)


class DashboardFetch(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads(body("dashboard_good.json"))
        self.patch = patch.object(D, "PAGE_SIZE", 3)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_known_good_pages_and_normalizes(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = D.fetch(fetcher(tmp, dashboard_server(self.rows, 3), name="dashboard"))
        self.assertEqual(len(raw["rows"]), len(self.rows))
        norm = D.normalize(raw)
        self.assertEqual([p["id"] for p in norm["projects"]], ["dashboard:101", "dashboard:102"])
        self.assertEqual(norm["as_of"], "2026-12-12")
        p101 = norm["projects"][0]
        self.assertEqual(p101["source_ids"]["fr_document"], ["2024-00123"])
        self.assertEqual(p101["estimated_cost"], 1250000.0)
        types = {p["id"]: p["type"] for p in norm["processes"]}
        self.assertEqual(types, {"dashboard:9001": "eis", "dashboard:9002": "authorization", "dashboard:9003": "ea"})
        ids = {e["id"] for e in norm["events"]}
        self.assertNotIn("dashboard:90013", ids)  # not applicable and undated: dropped
        typo = next(e for e in norm["events"] if e["id"] == "dashboard:90033")
        self.assertEqual(typo["flags"], {"datetime": ["implausible_date"]})
        decision = next(e for e in norm["events"] if e["id"] == "dashboard:90021")
        self.assertEqual(decision["type"], "decision")

    def test_warm_cache_downloads_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            server = dashboard_server(self.rows, 3)
            f1 = fetcher(tmp, server, name="dashboard")
            D.fetch(f1)
            f1.save()
            first = len(server.calls)
            f2 = fetcher(tmp, server, name="dashboard")
            D.fetch(f2)
            self.assertEqual(len(server.calls), first)
            self.assertEqual(f2.downloaded, 0)
            self.assertEqual(f2.from_cache, first)

    def test_known_bad_error_object_with_http_200_is_caught_and_not_cached(self):
        server = Server({}, default=lambda url: (200, "application/json", body("dashboard_bad.json")))
        with tempfile.TemporaryDirectory() as tmp:
            f = fetcher(tmp, server, name="dashboard")
            with self.assertRaisesRegex(SourceError, "error object"):
                D.fetch(f)
            self.assertNotIn(D.count_url(), f.fetched)
            f.save()
            self.assertFalse(f.snapshot.has(D.count_url()))

    def test_empty_source_fails_loudly(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(SourceError, "examined 0"):
            D.fetch(fetcher(tmp, dashboard_server([], 3), name="dashboard"))

    def test_short_fetch_against_the_count_fails(self):
        server = dashboard_server(self.rows, 3)
        server.routes[D.count_url()] = (200, "application/json", b'[{"n": "99"}]')
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(SourceError, "counts 99"):
            D.fetch(fetcher(tmp, server, name="dashboard"))

    def test_http_400_is_not_retried(self):
        server = Server({}, default=lambda url: (400, "application/json", body("dashboard_bad.json")))
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(SourceError, "HTTP 400"):
            D.fetch(fetcher(tmp, server, name="dashboard"))
        self.assertEqual(len(server.calls), 1)

    def test_offline_mode_refuses_to_download(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(SourceError, "not in the snapshot"):
            D.fetch(fetcher(tmp, dashboard_server(self.rows, 3), name="dashboard", offline=True))

    def test_reference_ids(self):
        ids = D.extract_ids("FR Doc. 2011-11657", "MVN-2012-02806", "2020-DOI-BLM-353-560", "Region 9")
        self.assertEqual(ids["fr_document"], ["2011-11657"])
        self.assertEqual(ids["corps_file"], ["MVN-2012-02806"])
        self.assertEqual(D.extract_ids("Region 10"), {})


def fr_server(search_body: bytes, weekly_body: bytes) -> Server:
    weekly = "https://www.federalregister.gov/documents/full_text/text/2026/12/11/2026-25223.txt"

    def route(url):
        if url == weekly:
            return 200, "text/html", weekly_body
        if url.startswith(F.API):
            if "Environmental+Impact+Statements%3B" in url:
                return 200, "application/json", search_body
            return 200, "application/json", json.dumps({"count": 0, "total_pages": 0, "results": []}).encode() \
                if "record+of+decision" not in url else search_body
        return 404, "text/plain", b""
    return Server({}, default=route)


class FederalRegister(unittest.TestCase):
    def test_known_good_classifies_and_parses_weekly_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = F.fetch(fetcher(tmp, fr_server(body("fr_search_good.json"), body("fr_weekly_good.txt")), name="fr_notices"))
        norm = F.normalize(raw)
        kinds = {n["document_number"]: n["document_type"] for n in norm["notices"]}
        self.assertEqual(kinds, {"2024-00123": "notice_of_intent", "2026-25223": "epa_weekly_eis_list",
                                 "2026-24734": "record_of_decision"})
        self.assertEqual(norm["stats"]["classified unclassified"], 1)  # "Sunshine Act Meetings": a phrase hit, not a notice
        filings = {p["eis_number"]: p for p in norm["processes"]}
        self.assertEqual(sorted(filings), ["20260144", "20260152", "20260153", "20260154"])
        self.assertEqual(filings["20260153"]["title"], "Ballard Link Extension, Seattle, King County")
        self.assertEqual(filings["20260153"]["status"], "final")
        self.assertEqual(filings["20260154"]["type"], "seis")
        self.assertIsNone(filings["20260154"]["comment_end"])
        amended = filings["20260144"]
        self.assertEqual(amended["comment_end"], "2027-02-02")
        self.assertTrue(amended["first_seen_in_amendment"])
        self.assertIn("Extending the Comment Period", amended["amendments"][0]["revision"])
        self.assertEqual(norm["unparsed"], [])

    def test_known_bad_api_error_with_http_200_is_caught(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(SourceError, "API error"):
            F.fetch(fetcher(tmp, fr_server(body("fr_search_bad.json"), b""), name="fr_notices"))

    def test_known_bad_weekly_text_is_caught_and_not_cached(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = fetcher(tmp, fr_server(body("fr_search_good.json"), body("fr_weekly_bad.txt")), name="fr_notices")
            with self.assertRaisesRegex(SourceError, "not a Federal Register document"):
                F.fetch(f)
            bad = "https://www.federalregister.gov/documents/full_text/text/2026/12/11/2026-25223.txt"
            self.assertNotIn(bad, f.fetched)
            f.save()
            self.assertFalse(f.snapshot.has(bad))

    def test_empty_source_fails_loudly(self):
        empty = json.dumps({"count": 0, "total_pages": 0, "results": []}).encode()
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(SourceError, "examined 0"):
            F.fetch(fetcher(tmp, Server({}, default=lambda u: (200, "application/json", empty)), name="fr_notices"))

    def test_a_document_repeated_across_pages_does_not_hide_a_missing_one(self):
        # order=oldest ties on publication date, so a page boundary can repeat one document and skip another;
        # the row count still equals `count`. The check counts distinct documents.
        doc = lambda n: {"document_number": n, "title": "Sunshine Act Meetings", "type": "Notice",
                         "publication_date": "2026-01-01", "agencies": []}
        pages = {1: [doc("A"), doc("B")], 2: [doc("B")]}

        def route(url):
            if "Environmental+Impact+Statements%3B" in url:
                page = int(url.rsplit("page=", 1)[1])
                return 200, "application/json", json.dumps({"count": 3, "total_pages": 2, "results": pages[page]}).encode()
            return 200, "application/json", json.dumps({"count": 0, "total_pages": 0, "results": []}).encode()
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(SourceError, "2 distinct documents"):
            F.fetch(fetcher(tmp, Server({}, default=route), name="fr_notices"))

    def test_period_end_dates_as_the_weekly_text_wraps_them(self):
        # Seen in committed notices: 20230077 "08/09/ 2023", 20230133 "11/ 06/2023", 20230139 "12/7/2023".
        cases = {"08/09/ 2023": "2023-08-09", "11/ 06/2023": "2023-11-06", "12/7/2023": "2023-12-07",
                 "1/4/2027": "2027-01-04", "01/04/2027": "2027-01-04"}
        for raw, want in cases.items():
            e = F.parse_entry(f"Draft, USFWS, AK, Rat Eradication, Comment Period Ends: {raw}, Contact: Example 000-000-0000.")
            self.assertIsNotNone(e, raw)
            self.assertEqual(e["comment_end"], want, raw)
            self.assertEqual(e["title"], "Rat Eradication", raw)

    def test_joint_lead_agencies_come_before_the_state(self):
        # Notice 2024-21552 lists two leads: the state was read as "FTA" and the title began "WA,".
        e = F.parse_entry("Draft Supplement, FHWA, FTA, WA, Interstate Bridge Replacement Program, "
                          "Comment Period Ends: 11/12/2024, Contact: Example 000-000-0000.")
        self.assertEqual((e["lead_agency"], e["joint_agencies"], e["state"], e["title"]),
                         ("FHWA", ["FTA"], "WA", "Interstate Bridge Replacement Program"))
        e = F.parse_entry("Final, USAF, USCG, USN, GU, Mariana Islands Training and Testing, Contact: X.")
        self.assertEqual((e["lead_agency"], e["joint_agencies"], e["state"]), ("USAF", ["USCG", "USN"], "GU"))
        e = F.parse_entry("Draft, USFWS, AK, Rat Eradication, Contact: X.")
        self.assertEqual((e["lead_agency"], e["state"], "joint_agencies" in e), ("USFWS", "AK", False))

    def test_amended_heading_with_a_colon_starts_the_amended_section(self):
        # Notice 2024-01591 heads the section "Amended Notice:"; its amendment to 20230179 was read as a new filing.
        weekly = ("<pre>EIS No. 20240001, Draft, BLM, NV, A, Comment Period Ends: 02/20/2024, Contact: X. "
                  "Amended Notice: EIS No. 20230179, Draft, USFS, CA, B, Comment Period Ends: 02/23/2024, Contact: Y. "
                  "Revision to FR Notice Published 12/22/2023; Extending the Comment Period. Dated: 1/1/2024.</pre>")
        out = F.parse_weekly(weekly)
        self.assertEqual([e["eis_number"] for e in out["filed"]], ["20240001"])
        self.assertEqual([(e["eis_number"], e["comment_end"]) for e in out["amended"]], [("20230179", "2024-02-23")])

    def test_period_end_date_that_does_not_read_is_counted_not_nulled(self):
        # The date words must never ride along in a title with comment_end null; the entry is reported as unparsed.
        for raw in ("13/40/2023", "January 4, 2027"):
            chunk = f"Draft, USFWS, AK, Rat Eradication, Comment Period Ends: {raw}, Contact: Example 000-000-0000."
            self.assertIsNone(F.parse_entry(chunk), raw)
        weekly = "<pre>[FR Doc No: 1] EIS No. 20260001, Draft, USFWS, AK, A, Comment Period Ends: 13/40/2023, Contact: X. [FR Doc. 1]</pre>"
        self.assertEqual(len(F.parse_weekly(weekly)["unparsed"]), 1)

    def test_classify_by_title_not_phrase(self):
        cases = {
            "Notice of Intent To Prepare a Supplemental Environmental Impact Statement for X": "notice_of_intent",
            "Withdrawal of Notice of Intent To Prepare an Environmental Impact Statement for X": "notice_withdrawn",
            "Notice of Availability of the Draft Environmental Impact Statement for X": "noa_draft_eis",
            "Final Environmental Impact Statement for X; Notice of Availability": "noa_final_eis",
            "Notice of Availability of the Record of Decision for the Final EIS for X": "record_of_decision",
            "Final Environmental Impact Statement and Record of Decision for X": "final_eis_and_rod",
            "Agency Information Collection Activities": "unclassified",
        }
        for title, want in cases.items():
            self.assertEqual(F.classify({"title": title, "agencies": []}), want, title)


class Clocks(unittest.TestCase):
    def ev(self, t, actual=None, target=None, baseline=None, flags=None):
        e = {"type": t, "datetime": actual, "target": target, "baseline": baseline}
        if flags:
            e["flags"] = flags
        return e

    def proc(self, kind="eis", status="In Progress"):
        return {"id": "dashboard:1", "parent_project_id": "dashboard:9", "type": kind, "status": status}

    def test_eis_started_before_2023_has_no_statutory_clock(self):
        c = C.review_clock(self.proc(), [self.ev("notice_of_intent", "2020-01-01"), self.ev("final_eis", target="2026-01-01")], "2026-12-12")
        self.assertIsNone(c["law"]["basis"])
        self.assertEqual(c["agency_target"]["result"], "past_target")
        self.assertEqual(c["agency_target"]["days_past_target"], 345)

    def test_eis_started_after_fra_uses_2023_limit(self):
        c = C.review_clock(self.proc(), [self.ev("notice_of_intent", "2024-01-15"), self.ev("final_eis", "2025-12-01")], "2026-12-12")
        self.assertEqual((c["law"]["basis"], c["law"]["due"], c["law"]["result"]), ("law_2023", "2026-01-15", "met"))
        self.assertIsNone(c["rod"]["basis"])  # EIS published before enactment: no ROD limit

    def test_overdue_and_missed(self):
        open_c = C.review_clock(self.proc(), [self.ev("notice_of_intent", "2023-07-01")], "2026-12-12")
        self.assertEqual(open_c["law"]["result"], "overdue")
        late = C.review_clock(self.proc(status="Complete"), [self.ev("notice_of_intent", "2023-07-01"), self.ev("final_eis", "2025-08-01")], "2026-12-12")
        self.assertEqual(late["law"]["result"], "missed")

    def test_ea_after_enactment_uses_2026_limit(self):
        c = C.review_clock(self.proc("ea"), [self.ev("ea_determination", "2026-12-05")], "2026-12-12")
        self.assertEqual((c["law"]["basis"], c["law"]["due"], c["law"]["result"], c["days_used"]), ("law_2026", "2027-12-05", "running", 7))

    def test_rod_clock_binds_only_from_enactment(self):
        c = C.review_clock(self.proc(), [self.ev("notice_of_intent", "2026-12-04"), self.ev("final_eis", "2026-12-04")], "2027-03-01")
        self.assertEqual((c["rod"]["basis"], c["rod"]["due"], c["rod"]["result"]), ("law_2026", "2027-01-18", "overdue"))

    def test_filing_without_rod_is_never_called_overdue(self):
        c = C.filing_clock({"id": "eis:1", "parent_project_id": None, "type": "eis", "status": "final", "notice_date": "2026-12-11"}, "2027-06-01")
        self.assertEqual(c["rod"]["result"], "no_rod_found")
        self.assertIsNone(C.filing_clock({"id": "eis:2", "parent_project_id": None, "type": "eis", "status": "draft", "notice_date": "2026-12-11"}, "2027-06-01"))

    def test_flagged_dates_are_not_used(self):
        c = C.review_clock(self.proc("ea"), [self.ev("ea_determination", "0204-05-15", flags={"datetime": ["implausible_date"]})], "2026-12-12")
        self.assertIsNone(c["start"])
        self.assertEqual(c["law"]["reason"], "no start date")

    def test_a_flag_on_one_date_field_keeps_the_others(self):
        # Vincent Thomas Bridge Deck Replacement (dashboard:1091316881): baseline 0022-09-27 is a typo, the actual
        # and target 2022-09-27 are good. The start must come from the actual; the baseline alone is dropped.
        bad_base = self.ev("ea_determination", "2022-09-27", target="2022-09-27", baseline="0022-09-27",
                           flags={"baseline": ["implausible_date"]})
        c = C.review_clock(self.proc("ea"), [bad_base], "2026-12-12")
        self.assertEqual(c["start"], {"date": "2022-09-27", "event": "ea_determination"})
        end = self.ev("final_ea", target="2023-09-27", baseline="0023-09-27", flags={"baseline": ["implausible_date"]})
        c = C.review_clock(self.proc("ea"), [bad_base, end], "2026-12-12")
        self.assertEqual(c["agency_target"]["target"], "2023-09-27")
        self.assertIsNone(c["agency_target"]["baseline"])

    def test_normalizer_flags_only_the_bad_field(self):
        row = {"project_id": "1", "action_id": "2", "unique_id": "3", "milestone_type": "milestone_env_ass_draft_pub",
               "last_data_fetched": "2026-12-12T00:00:00.000", "action_milestone_completion_actual": "2022-09-27T00:00:00.000",
               "action_milestone_completion_target": "2022-09-27T00:00:00.000", "action_milestone_baseline_target": "0022-09-27T00:00:00.000"}
        ev = D.normalize({"rows": [row]})["events"][0]
        self.assertEqual(ev["flags"], {"baseline": ["implausible_date"]})

    def test_a_pause_conflict_is_counted_once(self):
        # pick() counts a conflict each time it runs; the pause start was picked twice per project, so one project
        # with two different pause starts showed "conflicting project_pause_start: 2" in summary.json.
        rows = [{"project_id": "1", "action_id": "2", "unique_id": str(i), "milestone_type": "milestone_env_ass_draft_pub",
                 "last_data_fetched": "2026-12-12T00:00:00.000", "action_milestone_completion_target": "2025-01-01T00:00:00.000",
                 "project_pause_start": start} for i, start in enumerate(("2024-01-01T00:00:00.000", "2024-02-01T00:00:00.000"))]
        stats = D.normalize({"rows": rows})["stats"]
        self.assertEqual(stats["conflicting project_pause_start"], 1)

    def test_cancelled_review_is_not_scored(self):
        c = C.review_clock(self.proc(status="Cancelled"), [self.ev("notice_of_intent", "2024-01-01")], "2026-12-12")
        self.assertEqual((c["status"], c["law"]["result"], c["days_used"]), ("ended", "ended", None))

    def test_complete_without_an_end_date_is_not_measured_to_today(self):
        # A finished review with no dated final step: when it ended is unknown, so no day count grows with as_of.
        evs = [self.ev("notice_of_intent", "2023-07-01"), self.ev("final_eis", target="2025-01-01")]
        c = C.review_clock(self.proc(status="Complete"), evs, "2026-12-12")
        self.assertEqual((c["status"], c["law"]["result"], c["days_used"]), ("complete", "no_end_date", None))
        self.assertEqual(c["agency_target"]["result"], "no_end_date")
        self.assertIsNone(c["agency_target"]["days_past_target"])

    def test_agency_target_comes_from_the_step_that_ended_the_review(self):
        # Upper Barataria Basin (dashboard:81026): the final EIS has a target (2021-06-04) but no actual date, so the
        # review ends at its record of decision, 2023-05-08. It was scored against the final EIS's target and shown
        # 703 days late; the ROD's own target is 2023-05-08 and its baseline 2021-10-08.
        evs = [self.ev("notice_of_intent", "2019-04-02", "2019-04-02", "2019-04-02"),
               self.ev("final_eis", target="2021-06-04", baseline="2021-06-04"),
               self.ev("record_of_decision", "2023-05-08", "2023-05-08", "2021-10-08")]
        c = C.review_clock(self.proc(status="Complete"), evs, "2026-12-12")
        self.assertEqual(c["end"], {"date": "2023-05-08", "event": "record_of_decision"})
        self.assertEqual(c["agency_target"], {"target": "2023-05-08", "baseline": "2021-10-08",
                                              "days_past_target": 0, "result": "on_target"})
        # The other way round: a dated final EIS with no target of its own is not scored against the ROD's target.
        evs = [self.ev("notice_of_intent", "2019-04-02"), self.ev("final_eis", "2022-01-01"),
               self.ev("record_of_decision", target="2023-05-08", baseline="2021-10-08")]
        c = C.review_clock(self.proc(status="Complete"), evs, "2026-12-12")
        self.assertEqual(c["agency_target"], {"target": None, "baseline": None})
        # An open review is still compared with the first step that would end it.
        c = C.review_clock(self.proc(), [self.ev("notice_of_intent", "2019-04-02"), self.ev("final_eis", target="2027-01-01"),
                                         self.ev("record_of_decision", target="2027-03-01")], "2026-12-12")
        self.assertEqual((c["agency_target"]["target"], c["agency_target"]["result"]), ("2027-01-01", "running"))

    def test_end_before_start_falls_back_to_the_next_completion_step(self):
        # Ogden/Weber State University Transit (dashboard:79736): its final EA is dated before the 2018-06-08
        # determination, a data error, but its FONSI on 2019-02-22 is a valid end. The clock used to drop the end.
        evs = [self.ev("ea_determination", "2018-06-08"), self.ev("final_ea", "2018-01-01"),
               self.ev("final_ea_fonsi", "2019-02-22")]
        c = C.review_clock(self.proc("ea", status="Complete"), evs, "2026-12-12")
        self.assertEqual(c["end"], {"date": "2019-02-22", "event": "final_ea_fonsi"})
        self.assertEqual(c["days_used"], 259)
        # With no valid completion step left, the review has no end.
        c = C.review_clock(self.proc("ea", status="Complete"), evs[:2], "2026-12-12")
        self.assertEqual((c["end"], c["law"]["result"] if c["law"].get("result") else None), (None, None))
        self.assertEqual(c["status"], "complete")

    def test_rod_before_final_statement_is_not_credited(self):
        # An earlier decision may belong to a prior review. It cannot finish the clock
        # for this final statement; prefer a later usable decision when one exists.
        events = [self.ev("notice_of_intent", "2026-12-04"),
                  self.ev("final_eis", "2027-01-01"),
                  self.ev("record_of_decision", "2026-12-20")]
        for kind in ("eis", "seis"):
            c = C.review_clock(self.proc(kind), events, "2027-03-01")
            self.assertIsNone(c["rod"]["rod"])
            self.assertEqual(c["rod"]["result"], "overdue")
            self.assertGreater(c["rod"]["days_used"], 0)
            later = events + [self.ev("record_of_decision", "2027-01-20")]
            c = C.review_clock(self.proc(kind), later, "2027-03-01")
            self.assertEqual(c["rod"]["rod"], "2027-01-20")
            self.assertEqual(c["rod"]["result"], "met")
            self.assertEqual(c["rod"]["days_used"], 19)

    def test_cancelled_review_has_no_running_decision_clock(self):
        for status in ("Cancelled", "Class of Action Changed"):
            events = [self.ev("notice_of_intent", "2026-12-04"),
                      self.ev("final_eis", "2027-01-01"),
                      self.ev("record_of_decision", "2026-12-28")]
            c = C.review_clock(self.proc(status=status), events, "2027-03-01")
            self.assertEqual(c["rod"]["result"], "ended")
            self.assertIsNone(c["rod"]["days_used"])
            events.append(self.ev("record_of_decision", "2027-01-20"))
            c = C.review_clock(self.proc(status=status), events, "2027-03-01")
            self.assertEqual(c["rod"]["result"], "met")
            self.assertEqual(c["rod"]["days_used"], 19)

    def test_source_not_applicable_dates_do_not_start_or_finish_clocks(self):
        start = self.ev("notice_of_intent", "2026-12-04")
        end = self.ev("final_eis", "2027-01-01")
        end["not_applicable"] = True
        c = C.review_clock(self.proc(), [start, end], "2027-03-01")
        self.assertIsNone(c["end"])
        self.assertEqual(c["status"], "open")
        start["not_applicable"] = True
        c = C.review_clock(self.proc(), [start, end], "2027-03-01")
        self.assertIsNone(c["start"])
        self.assertIsNone(c["law"]["basis"])

    def test_leap_day(self):
        self.assertEqual(C.add_years("2024-02-29", 1), "2025-02-28")

    def test_authorizations_get_no_clock(self):
        self.assertIsNone(C.review_clock(self.proc("authorization"), [], "2026-12-12"))


class RawSnapshot(unittest.TestCase):
    """AGENTS.md, "Ingesting a source's structured API", step 3: the raw responses are committed next to the
    parsed output, and re-parsing them offline gives back the committed files byte for byte."""

    def test_every_dashboard_row_has_dated_or_excluded_evidence(self):
        from sources.common import Snapshot
        snapshot = Snapshot(ROOT / "data/projects/raw/dashboard")
        rows = []
        for url, meta in snapshot.manifest().items():
            raw = snapshot.get(url)  # verifies the stored SHA-256
            self.assertEqual(len(raw), meta["byte_size"])
            payload = json.loads(raw)
            if isinstance(payload, list) and payload and "unique_id" in payload[0]:
                rows.extend(payload)
        events = {x["id"]: x for x in json.loads((ROOT / "data/projects/events.json").read_text())["records"] if x["id"].startswith("dashboard:")}
        excluded = {x["id"]: x for x in json.loads((ROOT / "data/projects/excluded.json").read_text())["records"]}
        self.assertEqual(len(rows), len(events) + len(excluded))
        self.assertFalse(events.keys() & excluded.keys())
        self.assertEqual({"dashboard:" + r["unique_id"] for r in rows}, events.keys() | excluded.keys())
        projects = {x["id"] for x in json.loads((ROOT / "data/projects/projects.json").read_text())["records"]}
        self.assertEqual(projects, {"dashboard:" + r["project_id"] for r in rows})
        fields = {"datetime": "action_milestone_completion_actual", "target": "action_milestone_completion_target", "baseline": "action_milestone_baseline_target"}
        for r in rows:
            key = "dashboard:" + r["unique_id"]
            record = events.get(key) or excluded[key]
            self.assertEqual(record["project_id"], "dashboard:" + r["project_id"])
            self.assertEqual(record["parent_process_id"], "dashboard:" + r["action_id"] if r.get("action_id") else None)
            if key in events:
                self.assertEqual(record.get("not_applicable", False), r.get("action_milestone_na") is True)
                for field, source in fields.items():
                    self.assertEqual(record.get(field), D.day(r.get(source)))
            else:
                self.assertEqual(record["reason"], "no_action" if not r.get("action_id") else "no_dates")
                self.assertEqual(record["not_applicable"], r.get("action_milestone_na") is True)
                self.assertEqual(record["raw_dates"], {k: r.get(k) for k in fields.values()})

    def test_committed_snapshot_rebuilds_the_committed_files(self):
        committed = sorted((ROOT / "data/projects").glob("*.json"))
        self.assertTrue(committed, "data/projects/ holds no output")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            summary, fetchers = P.build(out, offline=True, status=P.Status(Path(tmp) / "status.json"))
            self.assertEqual(sorted(p.name for p in out.glob("*.json")), [p.name for p in committed])
            for path in committed:
                self.assertEqual((out / path.name).read_bytes(), path.read_bytes(), f"{path.name} differs from a re-parse")
        for f in fetchers:
            self.assertEqual(f.downloaded, 0, f.source)
            self.assertGreater(f.from_cache, 0, f.source)
            # Exactly the responses the outputs were built from: none missing (the rebuild would fail) and none extra.
            self.assertEqual(set(f.snapshot.manifest()), f.used, f.source)
            self.assertEqual(sorted(p.name for p in f.snapshot.dir.glob("*.gz")),
                             sorted(f.snapshot.name_for(u) for u in f.used), f.source)

    def test_a_fetch_replaces_the_snapshot_and_drops_what_it_no_longer_reads(self):
        rows = json.loads(body("dashboard_good.json"))
        with tempfile.TemporaryDirectory() as tmp, patch.object(D, "PAGE_SIZE", 3):
            first = fetcher(tmp, dashboard_server(rows, 3), name="dashboard")
            D.fetch(first)
            self.assertFalse(first.snapshot.index_path.exists())  # nothing is written before save()
            first.save()
            pages_before = set(first.snapshot.manifest())
            again = fetcher(tmp, dashboard_server(rows[:2], 3), name="dashboard", refresh=True)
            raw = D.fetch(again)
            again.save()
            self.assertEqual(len(raw["rows"]), 2)
            self.assertLess(set(again.snapshot.manifest()), pages_before)  # the second page is gone
            self.assertEqual(len(list(again.snapshot.dir.glob("*.gz"))), len(again.snapshot.manifest()))
            reread = fetcher(tmp, Server({}), name="dashboard", offline=True)
            self.assertEqual(D.fetch(reread)["rows"], rows[:2])
            self.assertEqual(reread.fetched_at(D.count_url()), again.fetched_at(D.count_url()))

    def test_a_body_that_does_not_match_its_sha256_is_refused(self):
        rows = json.loads(body("dashboard_good.json"))
        with tempfile.TemporaryDirectory() as tmp, patch.object(D, "PAGE_SIZE", 3):
            f = fetcher(tmp, dashboard_server(rows, 3), name="dashboard")
            D.fetch(f)
            f.save()
            (f.snapshot.dir / f.snapshot.name_for(D.count_url())).write_bytes(gzip.compress(b'[{"n": "99"}]'))
            with self.assertRaisesRegex(SourceError, "does not match its recorded sha256"):
                D.fetch(fetcher(tmp, Server({}), name="dashboard", offline=True))


class PathDefaults(unittest.TestCase):
    def test_no_module_path_is_bound_as_a_default_argument(self):
        # A default bound at import cannot be redirected: with projects.OUT patched to a temp dir, write_all() still
        # wrote to data/projects/. Paths resolve inside the function instead (CLAUDE.md, Python standards).
        import inspect
        import pages
        from sources import common
        found = []
        for mod in (P, C, D, F, common, pages):
            for name, obj in vars(mod).items():
                fns = [obj] if inspect.isfunction(obj) else [m for m in vars(obj).values() if inspect.isfunction(m)] if inspect.isclass(obj) else []
                for fn in fns:
                    if fn.__module__ != mod.__name__:
                        continue
                    for prm in inspect.signature(fn).parameters.values():
                        if isinstance(prm.default, Path):
                            found.append(f"{mod.__name__}.{fn.__qualname__}({prm.name}={prm.default})")
        self.assertEqual(found, [])

    def test_write_all_follows_a_patched_out(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(P, "OUT", Path(tmp)):
            P.write_all({k: [] for k in P.ABOUT}, {"as_of": {}})
            self.assertTrue((Path(tmp) / "clocks.json").is_file())

class Crosswalk(unittest.TestCase):
    def test_title_match_is_proposed_and_review_status_survives(self):
        projects = [{"id": "dashboard:1", "title": "Ballard Link Extension", "state": "WA"},
                    {"id": "dashboard:2", "title": "Ballard Link Extension", "state": "OR"}]
        processes = [{"id": "dashboard:10", "parent_project_id": "dashboard:1", "type": "eis", "source": "dashboard"},
                     {"id": "dashboard:20", "parent_project_id": "dashboard:2", "type": "eis", "source": "dashboard"},
                     {"id": "eis:20260153", "title": "Ballard Link Extension", "state": "WA", "source": "fr_notices", "type": "eis"}]
        got = P.propose_matches(projects, processes, [], [])
        self.assertEqual([(c["project_id"], c["record_id"], c["status"]) for c in got], [("dashboard:1", "eis:20260153", "proposed")])
        got[0]["status"] = "rejected"
        again = P.propose_matches(projects, processes, [], got)
        self.assertEqual(again[0]["status"], "rejected")


class Output(unittest.TestCase):
    def test_records_round_trip_one_per_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.json"
            P.write_records(path, {"what": "test"}, [{"b": 1, "a": "é"}, {"a": 2}])
            self.assertEqual(P.read_records(path), [{"a": "é", "b": 1}, {"a": 2}])
            self.assertEqual(len(path.read_text(encoding="utf-8").splitlines()), 5)


class CommittedFiles(unittest.TestCase):
    """data/projects/ as committed: every reference resolves and the summary counts match."""

    @classmethod
    def setUpClass(cls):
        if not (ROOT / "data/projects/summary.json").exists():
            raise unittest.SkipTest("data/projects not built")
        cls.data = {k: P.read_records(ROOT / f"data/projects/{k}.json")
                    for k in ("projects", "processes", "events", "notices", "clocks", "crosswalk")}
        cls.summary = json.loads((ROOT / "data/projects/summary.json").read_text(encoding="utf-8"))

    def test_counts_match_summary(self):
        for k in ("projects", "processes", "events", "notices"):
            self.assertEqual(len(self.data[k]), self.summary[k], k)

    def test_open_projects_have_one_definition(self):
        # The pages read "projects open" from summary.json; it counts projects, not reviews.
        open_ = [p for p in self.data["projects"] if p["current_status"] in P.OPEN_STATUSES]
        self.assertEqual(self.summary["projects open"], len(open_))
        self.assertEqual(sum(self.summary["projects open by status"].values()), len(open_))
        self.assertNotEqual(self.summary["projects open"], self.summary.get("reviews open"))

    def test_references_resolve(self):
        projects = {p["id"] for p in self.data["projects"]}
        processes = {p["id"]: p for p in self.data["processes"]}
        self.assertEqual(len(projects), len(self.data["projects"]))
        for pr in processes.values():
            self.assertTrue(pr["parent_project_id"] is None or pr["parent_project_id"] in projects, pr["id"])
        for e in self.data["events"]:
            self.assertIn(e["parent_process_id"], processes, e["id"])
            self.assertEqual(e["project_id"], processes[e["parent_process_id"]]["parent_project_id"], e["id"])
        for c in self.data["clocks"]:
            self.assertIn(c["process_id"], processes)
        for x in self.data["crosswalk"]:
            self.assertIn(x["project_id"], projects)
            self.assertIn(x["status"], ("proposed", "confirmed", "rejected"))

    def test_clock_basis_matches_start_date(self):
        for c in self.data["clocks"]:
            law = c["law"]
            if law["basis"] == "law_2026":
                self.assertGreaterEqual(c["start"]["date"], C.ENACTED)
            elif law["basis"] == "law_2023":
                self.assertTrue(C.FRA_2023 <= c["start"]["date"] < C.ENACTED)
            rod = c.get("rod")
            if rod and rod["basis"]:
                self.assertGreaterEqual(rod["from"], C.ENACTED)

    def test_no_statutory_result_from_flagged_dates(self):
        flagged = {e["parent_process_id"] for e in self.data["events"] if e.get("flags")}
        for c in self.data["clocks"]:
            if c["process_id"] in flagged and c.get("start"):
                self.assertGreaterEqual(c["start"]["date"], D.EARLIEST_PLAUSIBLE)


if __name__ == "__main__":
    unittest.main()
