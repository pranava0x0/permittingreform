"""House roll calls checked against the Clerk's XML, statements after a vote, and the agency map's spans."""
import copy
import unittest.mock
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import agencies  # noqa: E402
import build  # noqa: E402
import house_roll_call  # noqa: E402

VOTES = json.loads((ROOT / "data/votes.json").read_text(encoding="utf-8"))
HOUSE = json.loads((ROOT / "data/house.json").read_text(encoding="utf-8"))


def house_votes(votes=None, house=None):
    errors = []
    h = copy.deepcopy(house or HOUSE)
    build.load_house_votes(copy.deepcopy(votes or VOTES), h, errors)
    return errors, h


class HouseRolls(unittest.TestCase):
    def test_committed_rolls_match_the_clerk(self):
        errors, _ = house_votes()
        self.assertEqual(errors, [])

    def test_a_changed_vote_fails(self):
        v = copy.deepcopy(VOTES)
        rc = [r for r in v["house_roll_calls"] if r["number"] == 332][0]
        m = [m for m in rc["members"] if m[4] == "Yea"][0]
        m[4] = "Nay"
        errors, _ = house_votes(v)
        self.assertTrue(any(m[0] in e for e in errors), errors)
        self.assertTrue(any("add up to" in e for e in errors), errors)

    def test_passage_tally_is_the_clerks(self):
        raw = house_roll_call.read(house_roll_call.RAW / "roll332.xml")
        self.assertEqual((raw["yeas"], raw["nays"], raw["not_voting"]), (249, 176, 8))

    def test_after_vote_row_must_match_the_roll_call(self):
        rc = [r for r in VOTES["house_roll_calls"] if r["number"] == 332][0]
        yea = [m for m in rc["members"] if m[4] == "Yea"][0]
        h = copy.deepcopy(HOUSE)
        h["after_vote"] = [{"id": yea[0], "roll": 332, "vote": "Nay", "kind": "release", "basis": "stated",
                            "date": "2026-12-01", "quote": "x", "url": "https://example.house.gov/", "outlet": "Office"}]
        errors, _ = house_votes(house=h)
        self.assertTrue(any("roll 332 shows 'Yea'" in e for e in errors), errors)
        h["after_vote"][0]["id"] = "Z999999"
        errors, _ = house_votes(house=h)
        self.assertTrue(any("not a member" in e for e in errors), errors)


class AgencyMap(unittest.TestCase):
    SEC = {"number": "9001", "heading": "Test", "lines": [[1, 1, "The Secretary of Energy shall issue a rule not later than"], [1, 2, "180 days after the date of enactment of this Act. The Secretary of Energy shall consult."]]}
    REG = {"doe": {"name": "Department of Energy", "short": "DOE", "kind": "department"},
           "epa": {"name": "EPA", "short": "EPA", "kind": "independent"},
           "states": {"name": "States", "short": "States", "kind": "other"}}

    def run_build(self, action):
        errors = []
        doc = {"sections": [{"section": "9001", "actions": [action]}]}
        out = agencies.build(errors, doc=doc, registry=self.REG, passed={"9001": self.SEC})
        return errors, out

    def action(self, **kw):
        a = {"id": "9001-1", "action": "Issue a rule.", "kind": "rule",
             "lead": [{"agency": "doe", "span": "shall issue a rule not later than"}],
             "equities": [{"agency": "epa", "why": "It runs a related program."}]}
        a.update(kw)
        return a

    def test_a_good_action_passes_and_is_indexed(self):
        errors, out = self.run_build(self.action())
        self.assertEqual(errors, [])
        self.assertEqual(out["index"]["doe"]["lead"], ["9001-1"])
        self.assertEqual(out["index"]["epa"]["equity"], ["9001-1"])

    def test_span_not_in_text_fails(self):
        errors, _ = self.run_build(self.action(lead=[{"agency": "doe", "span": "shall issue an order"}]))
        self.assertTrue(any("0 times" in e for e in errors), errors)

    def test_span_found_twice_fails(self):
        errors, _ = self.run_build(self.action(lead=[{"agency": "doe", "span": "The Secretary of Energy shall"}]))
        self.assertTrue(any("2 times" in e for e in errors), errors)

    def test_a_named_agency_is_not_also_an_equity(self):
        errors, _ = self.run_build(self.action(equities=[{"agency": "doe", "why": "x"}]))
        self.assertTrue(any("not an unnamed equity" in e for e in errors), errors)

    def test_non_federal_actor_cannot_lead(self):
        errors, _ = self.run_build(self.action(lead=[{"agency": "states", "span": "shall issue a rule not later than"}]))
        self.assertTrue(any("cannot lead" in e for e in errors), errors)

    def test_static_exports_carry_every_action(self):
        # Codex, PR #38: the shared duties (all_agencies, 92 leads) were missing from agencies.html and llms-full.txt.
        doc = json.loads((ROOT / "data/agencies.json").read_text(encoding="utf-8"))
        ids = {a["id"] for s in doc["sections"] for a in s["actions"]}
        full = (ROOT / "site/llms-full.txt").read_text(encoding="utf-8")
        self.assertEqual(sorted(i for i in ids if f"({i})" not in full), [])
        self.assertIn('id="agency-all_agencies"', (ROOT / "site/implementation.html").read_text(encoding="utf-8"))

    def test_csv_is_one_row_per_provision_with_its_clause_and_agencies(self):
        import csv
        doc = json.loads((ROOT / "data/agencies.json").read_text(encoding="utf-8"))
        rows = list(csv.DictReader((ROOT / "site/data/implementation.csv").open(encoding="utf-8")))
        acts = {a["id"]: a for s in doc["sections"] for a in s["actions"]}
        self.assertEqual([r["provision_id"] for r in rows], list(acts))
        self.assertNotIn("status", rows[0])
        self.assertNotIn("basis", rows[0])
        for r in rows:
            a = acts[r["provision_id"]]
            if a.get("lead"):
                self.assertEqual(r["clause"], a["lead"][0]["span"])
                self.assertTrue(r["lead_agency"], r["provision_id"])
                self.assertTrue(r["passed_text_page"], r["provision_id"])
        self.assertNotIn("likely_office", rows[0])
        recs = json.loads((ROOT / "data/recommendations.json").read_text(encoding="utf-8"))["actions"]
        for r in rows:
            rec = recs[r["provision_id"]]
            self.assertTrue(r["recommended_supporting_agencies"], r["provision_id"])
            self.assertEqual(r["doe_recommended_lead_office"], rec.get("doe", {}).get("lead", ""))
            if not rec.get("doe"):
                self.assertEqual(r["doe_recommended_supporting_offices"], "")

    def test_xlsx_has_the_csv_rows(self):
        import csv, re, zipfile
        path = ROOT / "site/data/implementation.xlsx"
        sheet = zipfile.ZipFile(path).read("xl/worksheets/sheet1.xml").decode("utf-8")
        ids = re.findall(r'<c r="C\d+" s="\d+" t="inlineStr"><is><t xml:space="preserve">([^<]+)</t>', sheet)
        rows = list(csv.DictReader((ROOT / "site/data/implementation.csv").open(encoding="utf-8")))
        self.assertEqual(ids, ["ID"] + [r["provision_id"] for r in rows])
        self.assertIn('state="frozen"', sheet)
        self.assertIn("<autoFilter", sheet)

    def test_recommendations_keep_sibling_bureaus(self):
        # FWS leads 1302-1; BLM is another Interior bureau with its own work, not FWS under another name.
        recs = json.loads((ROOT / "data/recommendations.json").read_text(encoding="utf-8"))["actions"]
        self.assertIn("blm", [x["agency"] for x in recs["1302-1"]["supporting"]])
        self.assertTrue({"blm", "fws"} <= {x["agency"] for x in recs["2101-1"]["supporting"]})

    def test_recommendations_are_clean(self):
        import recommend
        errors = []
        recommend.check(errors)
        self.assertEqual(errors, [])

    def test_committed_map_is_clean(self):
        errors = []
        agencies.build(errors)
        self.assertEqual(errors, [])




class Exports(unittest.TestCase):
    def test_reported_rows_keep_their_attribution(self):
        # Codex, PR #38: an outlet's sentence must not read as the member's own words in the static exports.
        house = json.loads((ROOT / "data/house.json").read_text(encoding="utf-8"))
        full = (ROOT / "site/llms-full.txt").read_text(encoding="utf-8")
        page = (ROOT / "site/votes.html").read_text(encoding="utf-8")
        for a in house["after_vote"]:
            if a["basis"] == "reported":
                self.assertIn(f"as reported by {a['speaker']}", full)
                self.assertIn("as reported by", page)


class PassedText(unittest.TestCase):
    def test_every_difference_from_the_substitute_has_a_note(self):
        # The text both chambers passed differs from the November 7 substitute; each section that differs
        # (beyond dash spacing) must have a written change, or the site would describe a text that did not pass.
        import diff_passed
        noted = {c["section"] for c in json.loads((ROOT / "data/bill/passed_changes.json").read_text(encoding="utf-8"))["changes"]}
        self.assertEqual({c["section"] for c in diff_passed.changes()} - noted, set())

    def test_claims_and_agencies_read_the_passed_print(self):
        import claims
        self.assertEqual(claims.PASSED.name, "passed_sections.json")
        self.assertEqual(agencies.SECTIONS.name, "passed_sections.json")


class Tracker(unittest.TestCase):
    def test_clock_reads_each_kind_of_deadline(self):
        self.assertEqual(agencies.clock("not later than 180 days after the date of enactment of this Act"), {"type": "enactment", "n": 180, "unit": "day"})
        self.assertEqual(agencies.clock("Not later than 1 year after the date of the enactment of this Act"), {"type": "enactment", "n": 1, "unit": "year"})
        self.assertEqual(agencies.clock("not later than December 1, 2028"), {"type": "date", "date": "2028-12-01"})
        self.assertEqual(agencies.clock("not later than April 15 of each year"), {"type": "recurring"})
        self.assertEqual(agencies.clock("not later than 60 days after the date on which the project sponsor submits the application"), {"type": "review"})
        self.assertIsNone(agencies.clock(None))
        # Codex, PR #38: a sunset is not a due date, and a duty counted from a proposed rule is one-time, not per review.
        self.assertEqual(agencies.clock("During the period beginning on the date of enactment and ending on September 30, 2033")["type"], "sunset")
        self.assertEqual(agencies.clock("Not later than 1 year after the date on which the notice of proposed rulemaking is issued")["type"], "after_event")
        self.assertEqual(agencies.clock("Not later than 270 days after identifying standard procedures and guidelines under subsection (a)")["type"], "after_event")
        self.assertEqual(agencies.clock("Not later than 7 days after the date on which a Federal agency administratively creates a categorical exclusion")["type"], "review")

    def test_due_dates_count_from_enactment(self):
        self.assertEqual(agencies.due_date("2026-12-15", {"n": 180, "unit": "day"}), "2027-06-13")
        self.assertEqual(agencies.due_date("2027-01-31", {"n": 1, "unit": "month"}), "2027-02-28")
        self.assertEqual(agencies.due_date("2026-12-15", {"n": 2, "unit": "year"}), "2028-12-15")

    def test_status_needs_a_source_and_a_real_action(self):
        errors = []
        doc = {"sections": [{"section": "9001", "actions": [AgencyMap.action(AgencyMap)]}]}
        with unittest.mock.patch.object(agencies, "load", side_effect=lambda p: {"enacted": None, "status": {"9001-1": {"status": "done", "date": "2027-01-01", "quote": "x"}, "9001-9": {"status": "maybe"}}} if p == agencies.IMPLEMENTATION else json.loads(Path(p).read_text())):
            agencies.build(errors, doc=doc, registry=AgencyMap.REG, passed={"9001": AgencyMap.SEC})
        self.assertTrue(any("9001-1: a status needs a source" in e for e in errors), errors)
        self.assertTrue(any("9001-9: no such action" in e for e in errors), errors)

    def test_committed_build_marks_tracked_actions(self):
        errors = []
        doc = agencies.build(errors)
        acts = [a for s in doc["sections"] for a in s["actions"]]
        self.assertEqual(errors, [])
        self.assertTrue(all(a["tracked"] for a in acts if a.get("clock", {}).get("type") == "enactment"))
        self.assertGreater(sum(a["tracked"] for a in acts), 100)


if __name__ == "__main__":
    unittest.main()
