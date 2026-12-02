"""House roll calls checked against the Clerk's XML, statements after a vote, and the agency map's spans."""
import copy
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
        self.assertIn('id="agency-all_agencies"', (ROOT / "site/agencies.html").read_text(encoding="utf-8"))

    def test_csv_has_every_action_and_every_named_role(self):
        import csv
        doc = json.loads((ROOT / "data/agencies.json").read_text(encoding="utf-8"))
        rows = list(csv.DictReader((ROOT / "site/data/agencies.csv").open(encoding="utf-8")))
        self.assertEqual({r["action_id"] for r in rows}, {a["id"] for s in doc["sections"] for a in s["actions"]})
        named = sum(len(a.get("lead", [])) + len(a.get("support", [])) for s in doc["sections"] for a in s["actions"])
        self.assertEqual(sum(1 for r in rows if r["role"] in ("lead", "support")), named)

    def test_committed_map_is_clean(self):
        errors = []
        agencies.build(errors)
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
