"""House roll calls checked against the Clerk's XML, statements after a vote, and the agency map's spans."""
import copy
import unittest.mock
import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import agencies  # noqa: E402
import build  # noqa: E402
import house_roll_call  # noqa: E402

_ACTION_ROWS: list = []


def action_rows() -> list[dict]:
    """One built row per action, before the workbook combines the rows DOE does not appear in."""
    if not _ACTION_ROWS:
        _ACTION_ROWS.extend(build.agency_rows(agencies.build([])))
    return _ACTION_ROWS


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

    def build_made_up(self, errors, doc):
        # The committed statuses name real action ids, which a made-up map does not have.
        with unittest.mock.patch.object(agencies, "IMPLEMENTATION", Path("/nonexistent/implementation.json")):
            return agencies.build(errors, doc=doc, registry=self.REG, passed={"9001": self.SEC})

    def run_build(self, action):
        errors = []
        doc = {"sections": [{"section": "9001", "actions": [action]}]}
        out = self.build_made_up(errors, doc)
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

    def test_state_date_is_checked_against_the_print(self):
        def run(**kw):
            d = {"what": "States act.", "date": "2027-12-31", "span": "180 days after the date of enactment",
                 "page": 1, "lines": "2-2"}
            d.update(kw)
            errors = []
            doc = {"sections": [{"section": "9001", "actions": [self.action()], "state_dates": [d]}]}
            self.build_made_up(errors, doc)
            return errors
        self.assertEqual(run(), [])
        self.assertTrue(any("not page 1, lines 1-1" in e for e in run(lines="1-1")), run(lines="1-1"))
        self.assertTrue(any("0 times" in e for e in run(span="365 days after")), run(span="365 days after"))
        self.assertTrue(any("needs what and date" in e for e in run(what="")), run(what=""))

    def test_a_dated_deadline_needs_a_short_title(self):
        dated = {"deadline": "180 days after the date of enactment of this Act"}
        errors, _ = self.run_build(self.action(**dated))
        self.assertTrue(any("needs a short title" in e for e in errors), errors)
        errors, _ = self.run_build(self.action(title="Issue the rule", **dated))
        self.assertEqual(errors, [])
        for bad in ("Issue the rule.", "", "one two three four five six seven eight"):
            errors, _ = self.run_build(self.action(title=bad, **dated))
            self.assertTrue(any("1 to 7 words" in e for e in errors), (bad, errors))

    def test_a_state_date_gets_a_calendar_day(self):
        def on(date):
            errors = []
            d = {"what": "States act.", "date": date, "span": "180 days after the date of enactment", "page": 1, "lines": "2-2"}
            doc = {"sections": [{"section": "9001", "actions": [self.action()], "state_dates": [d]}]}
            self.build_made_up(errors, doc)
            return d.get("on"), errors
        self.assertEqual(on("2027-12-31"), ("2027-12-31", []))
        self.assertEqual(on("18 months after enactment (June 3, 2028)"), ("2028-06-03", []))
        got, errors = on("18 months after enactment")
        self.assertIsNone(got)
        self.assertTrue(any("in parentheses" in e for e in errors), errors)

    def test_state_dates_in_the_data(self):
        # The State Support Center guide (2026-12-11) tables two dates the law sets for States.
        doc = json.loads((ROOT / "data/agencies.json").read_text(encoding="utf-8"))
        got = {s["section"]: [d["date"] for d in s.get("state_dates", [])] for s in doc["sections"]}
        self.assertEqual(got["1202"], ["2027-12-31"])
        self.assertTrue(got["2108"][0].startswith("18 months after enactment"))

    def test_static_exports_carry_every_action(self):
        # Codex, PR #38: the shared duties (all_agencies, 92 leads) were missing from agencies.html and llms-full.txt.
        doc = json.loads((ROOT / "data/agencies.json").read_text(encoding="utf-8"))
        ids = {a["id"] for s in doc["sections"] for a in s["actions"]}
        full = (ROOT / "site/llms-full.txt").read_text(encoding="utf-8")
        self.assertEqual(sorted(i for i in ids if f"({i})" not in full), [])
        self.assertIn('id="agency-all_agencies"', (ROOT / "site/implementation.html").read_text(encoding="utf-8"))

    def test_csv_matches_the_doe_workbook_columns(self):
        import csv
        sys.path.insert(0, str(ROOT / "tools"))
        import billtext
        doc = json.loads((ROOT / "data/agencies.json").read_text(encoding="utf-8"))
        csv_rows = list(csv.DictReader((ROOT / "site/data/implementation.csv").open(encoding="utf-8")))
        self.assertEqual(list(csv_rows[0]), list(build.AGENCY_CSV_FIELDS))
        rows = action_rows()
        acts = [a for s in doc["sections"] for a in s["actions"]]
        self.assertEqual(len(rows), len(acts))
        self.assertEqual([h for h, _, _ in build.AGENCY_XLSX_COLUMNS.values()], [
            "Bill section", "Action Summary", "Statute Description", "Agency (Statute)", "Required Statute Output",
            "Deadline", "Days after enactment", "DOE Role", "Likely DOE lead", "Potential supporting",
            "OP Team Workstream", "OP Contribution", "OP Priority", "Potential lab partner"])
        recs = json.loads((ROOT / "data/recommendations.json").read_text(encoding="utf-8"))["actions"]
        roles = set()
        for r, (sec, a) in zip(rows, [(s["section"], a) for s in doc["sections"] for a in s["actions"]]):
            self.assertTrue(r["bill_section"].startswith(f"§{sec}"), a["id"])
            self.assertEqual(r["action_summary"], a["action"])
            if a.get("lead"):
                # The Statute Description is the passed text itself and holds the lead clause.
                bare = lambda t: re.sub(r"[“”]", "", t)
                span = re.sub(r"[;,.]?(?: and| or)?$", "", bare(billtext.norm(a["lead"][0]["span"])))
                # A row shown as the law after an amending instruction holds the clause in the instruction.
                text = bare((r["passed_text_instruction"] or r["statute_description"]).replace("\n", " "))
                self.assertTrue(span in text or build.HEADING_RE.sub("", span) in text, a["id"])
                self.assertTrue(r["agency_statute"], a["id"])
            rec = recs[a["id"]]
            self.assertEqual(bool(r["doe_role"]), bool(rec.get("doe")), a["id"])
            self.assertEqual(bool(r["likely_doe_lead"]), bool(rec.get("doe")), a["id"])
            self.assertEqual(bool(r["deadline"]), r["days_after_enactment"] != "", a["id"])
            roles.add(r["doe_role"])
            if any(n["agency"] == "doe" for n in a.get("lead", [])):
                self.assertEqual(r["doe_role"], "DOE lead", a["id"])
            for f in ("op_team_workstream", "op_contribution", "op_priority", "potential_lab_partner"):
                self.assertEqual(r[f], "")
        self.assertEqual(roles, {"", "DOE lead", "Technical support", "Compliance/Implementation"})
        by = {r["bill_section"]: r for r in rows}
        # The rows the DOE workbook already carries, read the same way.
        self.assertEqual({k: str(by["§2103 FPA §224(a)"][k]) for k in ("agency_statute", "required_statute_output", "deadline", "days_after_enactment", "doe_role", "likely_doe_lead")},
                         {"agency_statute": "DOE", "required_statute_output": "Study / Report", "deadline": "Dec 3, 2027",
                          "days_after_enactment": "365", "doe_role": "DOE lead", "likely_doe_lead": "OE"})
        self.assertEqual((by["§2103 FPA §225(c)"]["deadline"], by["§2103 FPA §225(c)"]["days_after_enactment"]), ("Jun 1, 2027", 180))
        self.assertEqual(by["§2104 FPA §226(c)(3)(A)"]["required_statute_output"], "Study / Report")

    def test_bill_section_cites_the_act_it_writes(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import billtext
        lines = [[1, 1, "Part II of the Federal Power Act (16 U.S.C. 824 et seq.) is amended by adding at the end the following:"],
                 [1, 2, "“SEC. 224. TRANSMISSION STUDY."], [1, 3, "“(a) IN GENERAL.—The Secretary shall study."],
                 [1, 4, "“(b) REPORT.—"], [1, 5, "“(1) IN GENERAL.—The Secretary shall report."]]
        self.assertEqual(billtext.cite(lines, "2103", 2), "§2103 FPA §224(a)")
        self.assertEqual(billtext.cite(lines, "2103", 4), "§2103 FPA §224(b)(1)")
        own = [[1, 1, "(a) IN GENERAL.—The Secretary shall—"], [1, 2, "(1) issue a rule; and"]]
        self.assertEqual(billtext.cite(own, "2117", 1), "§2117(a)(1)")
        usc = [[1, 1, "(1) STATE PROGRAMS.—Section 302302 of title 54, United States Code, is amended by adding at the end the following:"],
               [1, 2, "“(3) DISAPPROVAL.—The Secretary shall notify the State."]]
        self.assertEqual(billtext.cite(usc, "2301", 1), "§2301 54 U.S.C. §302302(3)")
        # A sentence that only refers to an act is the bill's own text, not part of that act (review of #54).
        ref = [[1, 1, "(a) IN GENERAL.—The Secretary shall—"], [1, 2, "(1) to carry out section 7 of the Endangered Species Act of 1973 (16 U.S.C. 1536); and"]]
        self.assertEqual(billtext.cite(ref, "1307", 1), "§1307(a)(1)")

    def test_no_row_cites_an_act_it_only_refers_to(self):
        rows = {r["id"]: r for r in action_rows()}
        for aid in ("1307-1", "1602-14", "2111-7", "2252-4"):
            cite = rows[aid]["bill_section"]
            self.assertNotIn(" ", cite, f"{aid}: {cite}")

    def test_statute_description_drops_the_bills_quotation_marks(self):
        import csv
        rows = list(csv.DictReader((ROOT / "site/data/implementation.csv").open(encoding="utf-8")))
        self.assertEqual([r["bill_section"] for r in rows if any(l.startswith("“") for l in r["statute_description"].split("\n"))], [])
        self.assertEqual(build.statute_line("“(a) IN GENERAL.—The Secretary shall study.”."), "(a) IN GENERAL.—The Secretary shall study.")
        # An amending instruction keeps the closing mark of the phrase it quotes.
        self.assertEqual(build.statute_line("(A) by striking “responsible official” and inserting “lead agency”;"),
                         "(A) by striking “responsible official” and inserting “lead agency”;")

    def test_website_table_reads_the_workbook_rows(self):
        import csv
        text = (ROOT / "site/data/agencies.js").read_text(encoding="utf-8")
        payload = json.loads(text[text.index("{"):text.rindex("}") + 1])
        rows = list(csv.DictReader((ROOT / "site/data/implementation.csv").open(encoding="utf-8")))
        ids = [a["id"] for s in payload["sections"] for a in s["actions"]]
        self.assertEqual(sorted(i for w in payload["workbook"] for i in w["ids"]), sorted(ids))
        self.assertEqual(len(payload["workbook"]), len(rows))
        for w, r in zip(payload["workbook"], rows):
            for f in build.WEB_WORKBOOK_FIELDS:
                self.assertEqual(str(w[f]), r[f], f"{w['ids'][0]} {f}")
        app = (ROOT / "site/app.js").read_text(encoding="utf-8")
        # The download links change with the rows, so a cached file can't stand in for a newer one.
        csv_text = (ROOT / "site/data/implementation.csv").read_text(encoding="utf-8")
        self.assertEqual(payload["downloads_version"], hashlib.sha256(csv_text.encode("utf-8")).hexdigest()[:10])
        self.assertIn('"data/implementation.xlsx" + v', app)
        self.assertNotIn('"data/implementation.xlsx",', app)
        for header in ("Bill section", "Action Summary", "Statute Description", "Lead agency"):
            self.assertIn(f'"{header}"]', app)
        # The rest of the workbook's columns are for the downloads only.
        for header in ("Required Statute Output", "DOE Role", "Likely DOE lead", "OP Priority"):
            self.assertNotIn(f'"{header}"]', app)

    def test_rows_match_does_workbook(self):
        # Rows DOE's own statutory-requirements workbook carries (photos shared 2026-12-04): bill section, agency
        # and required output must read the same.
        by = {r["id"]: r for r in action_rows()}
        doe = {
            "1121-4": ("§1121 NEPA §209(c)(1)(B)", "Key permitting agencies", "Implementation"),
            "1121-5": ("§1121 NEPA §209(c)(2)", "Key permitting agencies", "Progress Report"),
            "1121-6": ("§1121 NEPA §209(d)(1)(A)", "CEQ", "Digital Tool"),
            "1121-7": ("§1121 NEPA §209(d)(2)(A)", "CEQ + Key permitting agencies", "Data System"),
            "1403-1": ("§1403(b)(1)", "Federal agencies", "Permit Decision"),
            "1601-1": ("§1601 CAA §319(b)(2)(B)(i)", "EPA", "Proposed Rule"),
            "1601-2": ("§1601 CAA §319(b)(2)(B)(ii)", "EPA", "Final Rule"),
            "2103-7": ("§2103 FPA §225(c)", "FERC", "Rule / Order"),
            "2103-9": ("§2103 FPA §225(f)(1)-(2)", "FERC", "Decision / Order"),
            "2103-10": ("§2103 FPA §225(g)(3)", "FERC", "Tariff / Rate"),
            "1103-1": ("§1103 NEPA §103(b)", "Federal agencies", "Implementation"),
            "2104-1": ("§2104 FPA §226(b)(1)", "FERC", "Rule / Order"),
        }
        for aid, want in doe.items():
            r = by[aid]
            self.assertEqual((r["bill_section"], r["agency_statute"], r["required_statute_output"]), want, aid)
        self.assertTrue(by["2103-9"]["statute_description"].startswith("The Commission shall—\n(1) review"))
        self.assertIn("\n(2) approve", by["2103-9"]["statute_description"])
        self.assertTrue(by["1121-5"]["statute_description"].startswith("Not less frequently than twice each year"))
        self.assertTrue(by["1102-2"]["statute_description"].startswith("The term ‘key permitting agency’ includes—\n(xiv)"))

    def test_cites_read_the_amended_law(self):
        # Review of #55: acts named by date, instructions that change words, sibling clauses, public laws.
        by = {r["id"]: r for r in action_rows()}
        for aid, cite in (("2212-1", "§2212 Act of February 5, 1948 §8(b)(3)(A)"), ("2212-7", "§2212 Act of August 9, 1955 §1(a)"),
                          ("1106-32", "§1106 NEPA §107(g)(2)"), ("2251-2", "§2251 OCSLA §8(p)(4)(I)"),
                          ("1501-1", "§1501 AEA §189a(1)(A)(ii)"), ("2101-9", "§2101 Public Law 117–169 §50151(b)"),
                          ("2252-5", "§2252 OCSLA §8(p)(3)(B)")):
            self.assertEqual(by[aid]["bill_section"], cite, aid)

    def test_workbook_combines_rows_doe_is_not_named_in(self):
        # Asked 2026-12-04: an action whose text names DOE keeps its own row; the rest combine within a bill
        # section by the agency that leads them, and every action lands in exactly one row.
        import csv
        a = agencies.build([])
        acts = {x["id"]: x for s in a["sections"] for x in s["actions"]}
        rows = build.workbook_rows(a)
        self.assertEqual(sorted(i for r in rows for i in r["ids"]), sorted(acts))
        self.assertLess(len(rows), len(acts) * 0.6)
        self.assertLessEqual(max(len(r["ids"]) for r in rows), build.COMBINE_MAX)
        for r in rows:
            if len(r["ids"]) > 1:
                self.assertFalse(any(build.names_doe(a, acts[i]) for i in r["ids"]), r["ids"])
                # Asked 2026-12-04: where DOE would consult, its substance differs action to action, so no
                # action with a DOE role is combined.
                self.assertEqual(r["doe_role"], "", r["ids"])
                self.assertEqual(r["likely_doe_lead"], "", r["ids"])
                self.assertEqual(len({i.split("-")[0] for i in r["ids"]}), 1, r["ids"])
                self.assertEqual(r["action_summary"].count("• "), len(r["ids"]))
                # Each passage says which cite it is.
                for part in r["statute_description"].split("\n\n"):
                    self.assertRegex(part, r"^§[^:]+: ", r["ids"])
        own = [r for r in rows if any(build.names_doe(a, acts[i]) for i in r["ids"]) or r["doe_role"]]
        self.assertTrue(own and all(len(r["ids"]) == 1 for r in own))
        csv_rows = list(csv.DictReader((ROOT / "site/data/implementation.csv").open(encoding="utf-8")))
        self.assertEqual([r["bill_section"] for r in csv_rows], [r["bill_section"] for r in rows])

    def test_cite_list_makes_ranges_of_consecutive_siblings(self):
        self.assertEqual(build.cite_list(["§2104 FPA §226(b)(3)", "§2104 FPA §226(b)(1)", "§2104 FPA §226(b)(2)", "§2104 FPA §226(c)"]),
                         "§2104 FPA §226(b)(1)-(3), §226(c)")
        self.assertEqual(build.cite_list(["§2103 FPA §225(f)(1)-(2)", "§2103 FPA §225(f)(3)", "§2103 FPA §225(g)(3)"]),
                         "§2103 FPA §225(f)(1)-(3), §225(g)(3)")
        self.assertEqual(build.cite_list(["§1106 NEPA §107(a)(1)(C)(ix)", "§1106 NEPA §107(a)(1)(C)(viii)", "§1106 NEPA §107(a)(1)(C)(vi)"]),
                         "§1106 NEPA §107(a)(1)(C)(vi), §107(a)(1)(C)(viii)-(ix)")
        self.assertEqual(build.cite_list(["§1106 NEPA §107(g)(1)(A)(ii)(II)", "§1106 NEPA §107(g)(1)(A)(ii)(I)"]),
                         "§1106 NEPA §107(g)(1)(A)(ii)(I)-(II)")
        self.assertEqual(build.cite_list(["§1402(c)(2)", "§1402(c)(1)", "§1402(d)"]), "§1402(c)(1)-(2), §1402(d)")

    def test_statute_description_reads_the_law_as_amended(self):
        # Asked 2026-12-04: an instruction that changes a law's words shows the law as it then reads.
        import asamended
        errors = []
        amended = asamended.build(errors)
        self.assertEqual(errors, [])
        rows = {r["id"]: r for r in action_rows()}
        self.assertEqual(rows["1203-1"]["statute_description"], "(1) To issue permits which—\n(B) are for fixed terms not exceeding 10 years; and")
        self.assertIn("a detailed statement by the lead agency on—", rows["1104-2"]["statute_description"])
        self.assertIn("within the 60-day period", rows["1302-1"]["statute_description"])
        self.assertIn("not exceed $2,000,000.", rows["1602-2"]["statute_description"])
        self.assertTrue(rows["2302-1"]["statute_description"].startswith("§ 303102. Funding"))
        for aid in amended:
            self.assertNotRegex(rows[aid]["statute_description"], r"\bby (?:striking|inserting)\b|\bis amended\b", aid)
        # No row still shows an instruction in place of the law.
        left = [r["id"] for r in action_rows() if re.search(r"\bby (?:striking|inserting) “", r["statute_description"])]
        self.assertEqual(left, [])

    def test_as_amended_gate_catches_a_changed_figure(self):
        import asamended
        self.assertEqual(asamended.inserted("shall not exceed $1,000,000.", "shall not exceed $3,000,000."), "$3,000,000")
        bill = asamended.norm("by striking “$1,000,000” and inserting “$2,000,000”")
        self.assertFalse(asamended.in_bill("$3,000,000", bill))
        self.assertTrue(asamended.in_bill("$2,000,000", bill))

    def test_statute_description_is_readable_on_its_own(self):
        # Review 2026-12-04: no leftover bill quotation marks, no list item without its lead-in where the text
        # has one, no passage that stops at a dash, and no row without text or an agency.
        import csv
        rows = list(csv.DictReader((ROOT / "site/data/implementation.csv").open(encoding="utf-8")))
        for r in rows:
            for line in r["statute_description"].split("\n"):
                self.assertFalse(line.count("”") > line.count("“") and re.search(r"”[.;,]?$", line), (r["bill_section"], line[-60:]))
            self.assertFalse(r["statute_description"].rstrip().endswith("—"), r["bill_section"])
            self.assertTrue(r["statute_description"] and r["agency_statute"], r["bill_section"])
            self.assertNotIn(r["required_statute_output"], ("Data / Form", "Other"))
        by = {r["id"]: r for r in action_rows()}
        self.assertTrue(by["1203-1"]["statute_description"].startswith("(1) To issue permits which—\n(B) are for fixed terms"))
        self.assertTrue(by["1105-2"]["statute_description"].startswith("An agency is not required to prepare an environmental document"))
        self.assertTrue(by["2101-2"]["statute_description"].startswith("(5) the electric transmission facilities—\n(B)"))
        self.assertIn("[The list that follows is in 16 U.S.C. 824p(b).]", by["2101-1"]["statute_description"])
        self.assertTrue(by["2212-7"]["statute_description"].startswith("(a) Authorized purposes; term; approval by Secretary\nAny restricted Indian lands"))
        self.assertEqual((by["1121-15"]["agency_statute"], by["1133-3"]["agency_statute"]), ("Appropriations", "Appropriations"))
        self.assertEqual(build.close_quotes(["(d) At the request … subsection (b).”."]), ["(d) At the request … subsection (b)."])
        self.assertEqual(build.close_quotes(["the term “lead agency” means"]), ["the term “lead agency” means"])

    def test_quote_search_matches_whole_words_only(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import billtext
        lines = [[1, 1, "(a) The Secretaryship shall end."], [1, 2, "(b) The Secretary shall study."]]
        self.assertEqual(billtext.enclosing_text(lines, "Secretary shall"), "(b) The Secretary shall study.")

    def test_statute_description_is_whole_paragraphs(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import billtext
        lines = [[1, 1, "(a) IN GENERAL.—The Secretary shall—"], [1, 2, "(1) issue a rule; and"], [1, 3, "(2) report to Congress."],
                 [1, 4, "(b) OTHER.—Nothing in this section applies."]]
        self.assertEqual(billtext.enclosing_text(lines, "The Secretary shall"),
                         "(a) IN GENERAL.—The Secretary shall—\n(1) issue a rule; and\n(2) report to Congress.")
        self.assertEqual(billtext.enclosing_text(lines, "issue a rule"), "(1) issue a rule; and")
        self.assertIsNone(billtext.enclosing_text(lines, "not in the text"))

    def test_xlsx_has_the_csv_rows(self):
        import csv, html, re, zipfile
        z = zipfile.ZipFile(ROOT / "site/data/implementation.xlsx")
        self.assertIn("Statutory Requirements", z.read("xl/workbook.xml").decode("utf-8"))
        sheet = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
        keys = re.findall(r'<c r="B\d+" s="\d+" t="inlineStr"><is><t xml:space="preserve">([^<]+)</t>', sheet)
        rows = list(csv.DictReader((ROOT / "site/data/implementation.csv").open(encoding="utf-8")))
        self.assertEqual([html.unescape(k) for k in keys], ["Action Summary"] + [r["action_summary"] for r in rows])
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
