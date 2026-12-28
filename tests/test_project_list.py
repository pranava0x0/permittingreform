"""The Projects page (tools/project_list.py): which status a project gets on the Dashboard's data date, how a state
lead agency is labelled, and that every row has the steps it opens to."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import project_list as pl  # noqa: E402
import pages  # noqa: E402

AS_OF = "2026-12-12"


def fixture(tmp: Path) -> Path:
    """Five projects: one stuck on an overdue step, one with a step ahead, one with nothing dated ahead, one paused,
    and one complete (not open, so not listed)."""
    def put(name: str, records: list) -> None:
        (tmp / name).write_text(json.dumps({"_about": {}, "records": records}), encoding="utf-8")

    def proj(n: int, status: str, lead: str = "Department of Energy") -> dict:
        return {"id": f"dashboard:{n}", "title": f"Project  {n}", "current_status": status, "lead_agency": lead, "lead_bureau": "",
                "state": "NV", "sector": "Mining", "sponsor": "", "url": f"https://example.gov/{n}", "category": "Other"}

    put("projects.json", [proj(1, "In Progress"), proj(2, "In Progress", "California"), proj(3, "In Progress"),
                          proj(4, "Paused"), proj(5, "Complete")])
    put("processes.json", [{"id": f"dashboard:p{n}", "parent_project_id": f"dashboard:{n}", "status": "In Progress",
                            "type_label": "Environmental Assessment (EA)", "lead_agency": "X"} for n in range(1, 6)]
        + [{"id": "dashboard:p3c", "parent_project_id": "dashboard:3", "status": "Complete", "type_label": "Section 106 Review", "lead_agency": "X"}])
    put("events.json", [
        {"id": "e1", "parent_process_id": "dashboard:p1", "project_id": "dashboard:1", "type": "final_ea", "target": "2026-11-01"},
        {"id": "e2", "parent_process_id": "dashboard:p2", "project_id": "dashboard:2", "type": "final_ea", "target": "2027-03-01"},
        # an "actual" date after the data date is not done yet: it is the next step
        {"id": "e2b", "parent_process_id": "dashboard:p2", "project_id": "dashboard:2", "type": "draft_ea", "datetime": "2026-12-20", "target": "2026-12-20"},
        {"id": "e3", "parent_process_id": "dashboard:p3", "project_id": "dashboard:3", "type": "draft_ea", "datetime": "2025-01-01"},
        # a flagged baseline (year 0025) is dropped; the unflagged target stays
        {"id": "e1b", "parent_process_id": "dashboard:p1", "project_id": "dashboard:1", "type": "draft_ea", "baseline": "0025-10-01",
         "target": "2027-10-27", "flags": {"baseline": ["implausible_date"]}},
        # every date flagged: no step at all
        {"id": "e1c", "parent_process_id": "dashboard:p1", "project_id": "dashboard:1", "type": "scoping", "datetime": "0204-05-15",
         "target": "0204-05-15", "flags": {"datetime": ["implausible_date"], "target": ["implausible_date"]}},
        # a step the closed review never dated as done: not an overdue step, and not "no date"
        {"id": "e3c", "parent_process_id": "dashboard:p3c", "project_id": "dashboard:3", "type": "step", "name": "Consultation concludes", "target": "2026-01-01"},
        {"id": "e4", "parent_process_id": "dashboard:p4", "project_id": "dashboard:4", "type": "final_ea", "target": "2026-11-01"},
    ])
    put("clocks.json", [{"project_id": "dashboard:1", "process_id": "dashboard:p1", "review": "ea", "days_used": 400, "status": "running",
                         "start": {"date": "2025-11-01"}, "law": {"basis": "law_2023", "limit": "1 year", "limit_days": 365,
                                                                  "result": "overdue", "due": "2026-11-01"}},
                        {"project_id": "dashboard:3", "process_id": "dashboard:p3", "review": "ea", "days_used": 10, "status": "complete",
                         "start": {"date": "2020-01-01"}, "law": {"basis": None}}])
    put("excluded.json", [
        {"id": "undated:1", "project_id": "dashboard:2", "parent_process_id": "dashboard:p2", "name": "Unknown step", "reason": "no_dates", "not_applicable": False},
        {"id": "undated:2", "project_id": "dashboard:2", "parent_process_id": "dashboard:p2", "name": "Unused template", "reason": "no_dates", "not_applicable": True},
        {"id": "undated:3", "project_id": "dashboard:2", "parent_process_id": None, "name": "No action", "reason": "no_action", "not_applicable": True},
    ])
    (tmp / "summary.json").write_text(json.dumps({"as_of": {"dashboard": AS_OF}}), encoding="utf-8")
    return tmp


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.projects, self.summary = pl.load(fixture(Path(self.tmp.name)))
        self.by = {p["n"]: p for p in self.projects}

    def tearDown(self):
        self.tmp.cleanup()

    def test_only_open_projects_are_listed(self):
        self.assertEqual(sorted(self.by), ["1", "2", "3", "4"])

    def test_status_on_the_data_date(self):
        self.assertEqual({n: p["status"] for n, p in self.by.items()}, {"1": "late", "2": "ok", "3": "none", "4": "paused"})

    def test_a_future_actual_date_is_the_next_step_not_a_done_one(self):
        nxt = self.by["2"]["next"]
        self.assertEqual((nxt["name"], nxt["st"]), ("Draft environmental assessment", "s"))

    def test_a_state_lead_is_labelled_as_a_state(self):
        html = pl.body(self.projects, self.summary)
        self.assertIn("Nevada · led by California", html)
        self.assertIn('<optgroup label="A state leads"><option value="California">', html)
        self.assertIn("Nevada · DOE", html)

    def test_only_a_clock_under_a_law_shows(self):
        data = pl.payload(self.projects, self.summary)["projects"]
        self.assertEqual(data["1"]["c"][:5], ["ea", "1 year", 365, 400, "overdue"])
        self.assertNotIn("c", data["3"])
        self.assertIn('data-clock="overdue"', pl.body(self.projects, self.summary))

    def test_a_step_a_closed_review_never_dated_is_not_recorded(self):
        st = {s["name"]: s["st"] for s in self.by["3"]["steps"]}
        self.assertEqual(st["Consultation concludes"], "r")

    def test_a_flagged_date_is_not_used(self):
        st = {s["name"]: s for s in self.by["1"]["steps"]}
        self.assertNotIn("Scoping", st)
        self.assertIsNone(st["Draft environmental assessment"]["base"])
        self.assertEqual(st["Draft environmental assessment"]["now"].isoformat(), "2027-10-27")

    def test_undated_evidence_never_changes_chronology_or_status(self):
        rec = pl.payload(self.projects, self.summary)["projects"]["2"]
        self.assertEqual({x[1] for x in rec["u"]}, {"Date unknown", "Not applicable", "No parent action reported"})
        self.assertEqual({x[2] for x in rec["u"]}, {"undated:1", "undated:2", "undated:3"})
        self.assertEqual(self.by["2"]["status"], "ok")
        self.assertFalse(any(s[0] == "Unknown step" for rv in rec["r"] for s in rv[2]))
        html = pl.body(self.projects, self.summary)
        self.assertIn("1 dates unknown or unusable; 1 not applicable; 1 without an action ID", html)
        # Flagged dates remain evidence even though they cannot form a dated step.
        self.assertEqual(pl.payload(self.projects, self.summary)["projects"]["1"]["u"][0][1], "Date unusable")

    def test_not_applicable_dates_stay_out_of_scored_steps(self):
        path = Path(self.tmp.name) / "events.json"
        data = json.loads(path.read_text())
        row = next(x for x in data["records"] if x["id"] == "e2")
        row["not_applicable"] = True
        path.write_text(json.dumps(data))
        projects, summary = pl.load(Path(self.tmp.name))
        project = next(x for x in projects if x["n"] == "2")
        self.assertFalse(any(s["name"] == pl.step_name(row) for s in project["steps"]))
        record = pl.payload(projects, summary)["projects"]["2"]
        evidence = next(x for x in record["u"] if x[2] == "e2")
        self.assertEqual(evidence[1], "Not applicable (dates also reported)")
        self.assertEqual(evidence[4]["target"], row["target"])

    def test_titles_lose_doubled_spaces(self):
        self.assertEqual(self.by["1"]["title"], "Project 1")


class RealData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.projects, cls.summary = pl.load()
        cls.html = pl.body(cls.projects, cls.summary)
        cls.data = pl.payload(cls.projects, cls.summary)

    def test_every_open_project_is_listed(self):
        self.assertEqual(len(self.projects), self.summary["projects open"])
        self.assertEqual(self.html.count('<li class="prow"'), self.summary["projects open"])

    def test_status_chips_add_up(self):
        counts = {k: int(v) for k, v in re.findall(r'data-status="(\w*)"[^>]*><b>(\d+)</b>', self.html)}
        self.assertGreater(len(counts), 2)
        self.assertEqual(counts[""], sum(v for k, v in counts.items() if k))

    def test_every_row_opens_to_its_own_record(self):
        rows = set(re.findall(r'data-pid="(\d+)"', self.html))
        self.assertEqual(rows, set(self.data["projects"]))

    def test_step_states_are_known(self):
        seen = {s[3] for r in self.data["projects"].values() for rv in r["r"] for s in rv[2]}
        self.assertLessEqual(seen, set(pl.STEP_STATES))

    def test_every_lead_has_a_short_name_or_is_a_state(self):
        raw = {p["lead"] for p in self.projects if p["lead_short"] == p["lead"] and not p["state_led"]}
        self.assertEqual(raw, set(), "add these to FEDERAL in tools/project_list.py")

    def test_projects_is_in_the_nav(self):
        self.assertIn((pages.PROJECTS_PAGE, "Projects"), pages.NAV)
        self.assertIn("Projects", pages.ICONS)


if __name__ == "__main__":
    unittest.main()
