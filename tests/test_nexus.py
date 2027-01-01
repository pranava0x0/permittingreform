"""The federal project list (tools/nexus.py) and its page (tools/federal_projects.py): what joins two records and what
must not, which side of signing a project falls on, what is left out for privacy, and that the committed list is what
the committed responses give."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import federal_projects as fp  # noqa: E402
import nexus as nx  # noqa: E402
from sources import nexus_fetch as nf  # noqa: E402
from sources.common import SourceError  # noqa: E402


def rec(source: str, rid: str, title: str, states: tuple = ("NV",), first: str = "2020-01-01", keys: tuple = (), **more) -> dict:
    return nx.rec(source, rid, title, "BLM", states, "EIS notice", first, first, None, nx.URL_START[source] + rid, keys) | more


def notice(title: str, dockets: tuple = (), agency: str = "Federal Energy Regulatory Commission", day: str = "2026-06-01", number: str = "2026-1") -> dict:
    return {"title": title, "docket_ids": list(dockets), "agency_names": ["Energy Department", agency], "publication_date": day, "document_number": number}


class Joining(unittest.TestCase):
    def groups(self, *recs: dict, by_hand: tuple = ()) -> int:
        return len(nx.join_records(list(recs), by_hand))

    def test_same_title_and_state_join(self):
        self.assertEqual(self.groups(rec("epa_eis", "1", "Gold Bar Mine Project, Final EIS"), rec("federal_register", "2", "Proposed Gold Bar Mine")), 1)

    def test_other_state_long_gap_or_other_number_do_not_join(self):
        a = rec("epa_eis", "1", "Gold Bar Mine Unit 1")
        self.assertEqual(self.groups(a, rec("federal_register", "2", "Gold Bar Mine Unit 1", ("UT",))), 2)
        self.assertEqual(self.groups(a, rec("federal_register", "2", "Gold Bar Mine Unit 1", first="1996-01-01")), 2)
        self.assertEqual(self.groups(a, rec("federal_register", "2", "Gold Bar Mine Unit 2")), 2)

    def test_one_offices_repeated_name_does_not_join(self):
        self.assertEqual(self.groups(rec("blm", "1", "Well Pad Expansion North"), rec("blm", "2", "Well Pad Expansion North")), 2)

    def test_docket_joins_notices_with_different_titles(self):
        rows = [notice("X, LLC; Notice of Intent To Prepare an Environmental Assessment", ("Project No. 15249-002",), number="a"),
                notice("Environmental Impact Statement for the Lewis Ridge Pumped Storage Project", ("Project No. 15249-002",), number="b"),
                notice("X, LLC; Notice of Availability of Environmental Assessment", ("Project No. 15249-003",), number="c")]
        recs, _ = nx.from_fr({"rows": rows})
        self.assertEqual(self.groups(*recs), 2)

    def test_a_reactors_lifelong_docket_is_no_key(self):
        row = notice("Plant; Environmental Assessment", ("Docket No. 50-331", "NRC-2026-1719"), "Nuclear Regulatory Commission")
        self.assertEqual(nx.docket_keys(row), {"docket:NRC-2026-1719"})

    def test_a_title_that_names_only_a_place_or_a_stage_does_not_join(self):
        for title in ("Environmental Impact Statement: Los Angeles County, California", "Notice of Scoping Meeting and Soliciting Scoping Comments"):
            self.assertFalse(nx.names_work(title), title)
        for title in ("Environmental Impact Statement: I-5 Corridor, Los Angeles County, California", "Gold Bar Mine"):
            self.assertTrue(nx.names_work(title), title)

    def test_by_hand(self):
        a, b = rec("epa_eis", "1", "Verde Dam"), rec("federal_register", "2", "Another name")
        self.assertEqual(self.groups(a, b, by_hand=({"records": ["epa_eis:1", "federal_register:2"]},)), 1)
        with self.assertRaises(ValueError):
            self.groups(a, b, by_hand=({"records": ["epa_eis:1", "federal_register:9"]},))


class Phase(unittest.TestCase):
    def test_sides_of_signing(self):
        for args, want in ((("2026-12-03", "2026-12-03", None), "after"), (("2026-12-02", "2026-12-03", None), "across"), (("2020", "2020", "open"), "across"),
                           (("2020-01-01", "2026-12-02", None), "before"), (("2026", "2026", "closed"), "before"), ((None, None, "open"), "undated")):
            self.assertEqual(nx.phase(*args), want, args)

    def blm(self, number: str, start: str) -> dict:
        raw = {"decisions": [], "left_out": {"upkeep": 0, "person": 0}, "facts": {"p": {"Start Date": start}},
               "rows": [{"projectid": "p", "nepanumber": number, "projectname": "Road", "program": "Lands", "type": "EA", "nepastatus": "In Progress"}]}
        return nx.from_blm(raw, "2026-12-28")[0][0]

    def test_a_blm_number_given_out_before_signing_wins_over_a_later_start(self):
        self.assertEqual(self.blm("DOI-BLM-UT-0000-2026-0008-EA", "12/21/2026")["first"], "2026")
        self.assertEqual(self.blm("DOI-BLM-UT-0000-2027-0008-EA", "12/21/2026")["first"], "2026-12-21")


class Privacy(unittest.TestCase):
    def test_a_company_stays_and_a_person_goes(self):
        self.assertTrue(nf.fr_public(notice("Alabama Power Company; Notice of Availability of Environmental Assessment")))
        self.assertFalse(nf.fr_public(notice("Notice of Availability of Environmental Assessment; Robin and Pat Sample")))
        self.assertFalse(nf.fr_public(notice("Pat Q. Sample, Jr.; Notice of Availability of Environmental Assessment", agency="Interior Department")))
        self.assertTrue(nf.fr_public(notice("Joseph M. Farley Nuclear Plant; Environmental Assessment", agency="Nuclear Regulatory Commission")))
        self.assertFalse(nf.fr_public(notice("Jordan Q. Sample; Notice of Availability of Environmental Assessment")))

    def test_a_right_of_way_holder_goes_and_a_place_stays(self):
        for title in ("Pat Sample Access Road ROW", "Pat and Robin Sample ROW"):
            self.assertTrue(nf.person_named(title), title)
        for title in ("Pat Sample Placer Mining Plan of Operations on Gold Creek", "Pat Sample Crude Oil Pipeline", "Pat Sample", "PAT SAMPLE FEDERAL", "N-1 - Robin and Pat Sample"):
            self.assertTrue(nf.person_named(title), title)
        for title in ("St. George Field Office Plan", "James Ranch Unit 7", "Bill Barrett Corporation Proposes to Drill", "John Day Basin Plan", "Virginia Beach Transit"):
            self.assertFalse(nf.person_named(title), title)
        for title in ("Dixie Power Overhead Powerline Right-of-Way", "Front Street Right-of-Way Renewal", "Todd 36 Well Pad 3 Access Road"):
            self.assertFalse(nf.person_named(title), title)

    def test_a_corps_row_named_for_a_person_goes(self):
        row = {"applicant": "Lee Agent-Harbor Services LLC", "projectName": "Pat Sample Parcel/Seawall"}
        self.assertIsNone(nf.corps_public(row))
        self.assertEqual(nf.corps_public(row | {"projectName": "City of Sample Seawall"}), {"projectName": "City of Sample Seawall"})

    def test_no_stored_title_names_a_person(self):
        """The stored responses and the list hold no title that today's rules would leave out."""
        raw = {n: nf.fetch(n, 2026, offline=True)[0] for n in ("blm", "corps", "federal_register")}
        self.assertGreater(sum(len(r["rows"]) for r in raw.values()), 40000)
        self.assertEqual([r["projectname"] for r in raw["blm"]["rows"] if nf.person_named(nf.clean(r["projectname"]))], [])
        self.assertEqual([r["projectName"] for r in raw["corps"]["rows"] if nf.person_named(r["projectName"]) and not nf.PUBLIC_NAME.search(r["projectName"])], [])
        self.assertEqual([r["title"] for r in raw["federal_register"]["rows"] if not nf.fr_public(r)], [])

    def test_a_staff_contact_is_taken_out(self):
        read = nf.without_contacts(lambda url: (200, None, b"Plan, SC Contact: Pat Q. Sample (555) 555-0100. Case 030-040-1310"))
        self.assertEqual(read("x")[2], b"Plan, SC . Case 030-040-1310")

    def test_what_the_register_leaves_out_is_counted(self):
        rows = [{"projectname": t, "program": p} for t, p in (("Pat Sample Access Road ROW", "Lands"), ("Big Sage Allotment", "Livestock Grazing"), ("Neptune Solar", "Renewable Energy"))]
        got = json.loads(nf.blm_reduce({"data": rows}))
        self.assertEqual((got["total"], got["left_out"], [r["projectname"] for r in got["data"]]), (3, {"upkeep": 1, "person": 1}, ["Neptune Solar"]))


class Committed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        recs, facts, _ = nx.collect()
        by_hand = json.loads((nx.OUT / "same_project.json").read_text(encoding="utf-8"))["groups"]
        cls.records, cls.projects = recs, nx.merge(recs, by_hand)
        cls.summary = nx.summarize(cls.projects, facts)

    def test_the_list_is_what_the_responses_give(self):
        self.assertTrue(nx.pack(self.projects) == (nx.OUT / "projects.csv").read_text(encoding="utf-8"), "projects.csv is out of date: run make nexus")
        self.assertEqual(self.summary, json.loads((nx.OUT / "summary.json").read_text(encoding="utf-8")))

    def test_no_record_is_lost_or_listed_twice(self):
        listed = [(r[0], r[1]) for p in self.projects for r in p["records"]]
        self.assertGreater(len(listed), 60000)
        self.assertEqual(sorted(listed), sorted((r["source"], r["id"]) for r in self.records))
        self.assertEqual(len({p["id"] for p in self.projects}), len(self.projects))

    def test_the_data_files_hold_every_project_and_its_links(self):
        names = {s["key"]: s["name"] for s in json.loads((nx.OUT / "coverage.json").read_text(encoding="utf-8"))["sources"]}
        files = fp.shards(self.projects, names)
        self.assertEqual(sum(len(files[k]) for k in files["index"]["files"]), len(self.projects))
        links = [(r[0], r[1], fp.record_url(r)) for p in self.projects for r in p["records"]]
        self.assertTrue(sorted(links) == sorted((r["source"], r["id"], r["url"]) for r in self.records), "a shortened address does not lead back to its record")


class Loading(unittest.TestCase):
    def test_an_empty_or_stale_list_stops_the_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "projects.csv").write_text(",".join(nx.COLUMNS) + "\n", encoding="utf-8")
            with self.assertRaises(SourceError):
                nx.read(root / "projects.csv")
            (root / "projects.csv").write_text(nx.pack(nx.merge([rec("epa_eis", "1", "Gold Bar Mine")])), encoding="utf-8")
            (root / "summary.json").write_text('{"projects": 2}', encoding="utf-8")
            with self.assertRaises(SystemExit):
                fp.load(root)


if __name__ == "__main__":
    unittest.main()
