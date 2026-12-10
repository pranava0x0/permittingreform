"""tools/refresh_status.py: a failed roll-call fetch stops the scan, and new floor-log lines count."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import refresh_status as R  # noqa: E402

VOTE = "<vote_result>Passed</vote_result><vote_date>x</vote_date><vote_question_text>On Passage</vote_question_text><yeas>1</yeas><nays>0</nays>"


def fake(pages):
    def f(url, timeout=30):
        return pages.get(url, (404, ""))
    return f


class Rolls(unittest.TestCase):
    def test_server_error_is_reported_and_stops_the_scan(self):
        pages = {R.SENATE_XML.format(n=280): (503, ""), R.SENATE_XML.format(n=281): (200, VOTE)}
        errors = []
        with patch.object(R, "fetch", fake(pages)):
            out = R.senate(279, errors)
        self.assertEqual(out, [])
        self.assertTrue(errors and "503" in errors[0], errors)

    def test_unpublished_rolls_are_not_errors(self):
        pages = {R.SENATE_XML.format(n=280): (200, VOTE), R.SENATE_XML.format(n=281): (200, "Roll Call Vote Unavailable")}
        errors = []
        with patch.object(R, "fetch", fake(pages)):
            out = R.senate(279, errors)
        self.assertEqual([r["number"] for r in out], [280])
        self.assertEqual(errors, [])

    def test_house_network_error_is_reported(self):
        errors = []
        with patch.object(R, "fetch", fake({R.HOUSE_XML.format(n=328): (0, "URLError: timed out")})):
            R.house(327, errors)
        self.assertTrue(errors, errors)

    def test_house_count_is_the_chamber_total_not_the_first_party(self):
        # Roll 332 on December 1 printed "202-11", the Republican subtotal, for a 249-176 vote.
        xml = Path(__file__).resolve().parent.parent.joinpath("data/votes/house/roll332.xml").read_text()
        errors = []
        with patch.object(R, "fetch", fake({R.HOUSE_XML.format(n=332): (200, xml)})):
            out = R.house(331, errors)
        self.assertEqual(out[0]["count"], "249-176")
        self.assertTrue(out[0]["bill"])


class FloorLog(unittest.TestCase):
    def run_main(self, lines, seen, house_lines=(), house_seen=()):
        state = {"senate_last": 279, "house_last": 327, "checked": "2026-11-21", "floor_log_seen": seen,
                 "house_log_seen": list(house_seen)}
        tmp = Path(tempfile.mkdtemp()) / "floor_state.json"
        tmp.write_text(json.dumps(state))
        with patch.object(R, "senate", lambda a, e: []), patch.object(R, "house", lambda a, e: []), \
             patch.object(R, "record", lambda a, b, e: []), patch.object(R, "house_floor", lambda t, e: []), \
             patch.object(R, "floor_log", lambda e: {"url": "u", "lines": lines, "next": ""}), \
             patch.object(R, "house_log", lambda a, b, e: list(house_lines)), \
             patch.object(R, "fetch", self.no_network), \
             patch.object(R, "STATE", tmp), patch.object(sys, "argv", ["x", "--today", "2026-11-21"]), \
             patch("builtins.print"):
            return R.main()

    @staticmethod
    def no_network(url, timeout=30):
        # Every source main() reads is stubbed above; a source added without a stub fails here, not on the network.
        raise AssertionError(f"main() fetched {url} in a unit test")

    def test_new_house_log_action_touches_the_bill_and_a_seen_one_does_not(self):
        line = "2026-12-09 6:39:18 P.M. - S. 5848 On motion to suspend the rules and pass the bill Agreed to by voice vote."
        self.assertEqual(self.run_main([], [], house_lines=[line]), 10)
        self.assertEqual(self.run_main([], [], house_lines=[line], house_seen=[line]), 0)

    def test_new_floor_log_line_touches_the_bill(self):
        self.assertEqual(self.run_main(["H.R. 2347 passed"], []), 10)

    def test_seen_floor_log_line_does_not(self):
        self.assertEqual(self.run_main(["H.R. 2347 passed"], ["H.R. 2347 passed"]), 0)


WEEK = """<floorschedule congress-num="119" week-date="2026-11-30">
<category type="Items that may be considered under suspension of the rules" sort-order="1"><floor-items>
<floor-item id="1" remove-date=""><legis-num>H.R. 2332</legis-num><floor-text>SHARE Act</floor-text></floor-item>
<floor-item id="2" remove-date="2026-11-26T10:00:00"><legis-num>H.R. 2347</legis-num><floor-text>pulled</floor-text></floor-item>
</floor-items></category>
<category type="Items that may be considered pursuant to a rule" sort-order="2"><floor-items>
<floor-item id="3" remove-date=""><legis-num>Senate amendment to H.R. 2347</legis-num><floor-text>Bipartisan American Affordability and Jobs Act of 2026</floor-text></floor-item>
</floor-items></category></floorschedule>"""
NOT_FOUND = "<HTML><HEAD><title>File Not Found</title></HEAD></HTML>"


class HouseFloor(unittest.TestCase):
    def run_floor(self, this_week, next_week):
        pages = {R.HOUSE_FLOOR.format(d="20261130"): this_week, R.HOUSE_FLOOR.format(d="20261207"): next_week}
        errors = []
        with patch.object(R, "fetch", fake(pages)):
            out = R.house_floor(R.dt.date(2026, 11, 30), errors)
        return out, errors

    def test_listing_under_a_rule_is_found_and_a_removed_item_is_not(self):
        out, errors = self.run_floor((200, WEEK), (200, NOT_FOUND))
        self.assertEqual(errors, [])
        self.assertEqual(out[0]["mentions"], ["Items that may be considered pursuant to a rule: Senate amendment to H.R. 2347, "
                                              "Bipartisan American Affordability and Jobs Act of 2026"])
        self.assertEqual((out[1]["posted"], out[1]["mentions"]), (False, []))

    def test_the_technical_changes_bill_is_found_under_suspension(self):
        # 2026-12-07: the week's list gained S. 5848 and a match on H.R. 2347 alone reported nothing.
        week = WEEK.replace('<legis-num>H.R. 2332</legis-num><floor-text>SHARE Act</floor-text>',
                            '<legis-num>S. 5848 </legis-num><floor-text>A bill to make technical changes</floor-text>')
        out, errors = self.run_floor((200, week), (200, NOT_FOUND))
        self.assertEqual(errors, [])
        self.assertIn("Items that may be considered under suspension of the rules: S. 5848, A bill to make technical changes",
                      out[0]["mentions"])

    def test_a_page_for_another_week_is_an_error(self):
        out, errors = self.run_floor((200, WEEK.replace("2026-11-30", "2026-11-16")), (200, NOT_FOUND))
        self.assertTrue(errors and "2026-11-16" in errors[0], errors)

    def test_a_page_that_is_not_the_schedule_is_an_error(self):
        out, errors = self.run_floor((200, "<html>Bills this week</html>"), (503, ""))
        self.assertEqual(len(errors), 2, errors)


HOUSE_DAY = """<legislative_activity><floor_actions>
<floor_action act-id="H37300"><action_time for-search="20261209T18:39:18">6:39:18 P.M. -</action_time>
<action_item>S. 5848</action_item><action_description> On motion to suspend the rules and pass the bill Agreed to by voice vote. </action_description></floor_action>
<floor_action act-id="H37300"><action_time for-search="20261209T17:02:00">5:02:00 P.M. -</action_time>
<action_item>S. 675</action_item><action_description> On motion to suspend the rules and pass the bill Agreed to by the Yeas and Nays. </action_description></floor_action>
</floor_actions></legislative_activity>"""


class HouseLog(unittest.TestCase):
    def run_log(self, pages):
        errors = []
        with patch.object(R, "fetch", fake(pages)):
            out = R.house_log(R.dt.date(2026, 12, 8), R.dt.date(2026, 12, 9), errors)
        return out, errors

    def test_a_voice_vote_on_the_bill_is_found_and_another_bill_is_not(self):
        # 2026-12-09: the House passed S. 5848 by voice vote; no roll call and no schedule line showed it.
        out, errors = self.run_log({R.HOUSE_LOG.format(d="20261209"): (200, HOUSE_DAY)})
        self.assertEqual(errors, [])  # December 8 answers 404 here: a day with no log is not an error
        self.assertEqual(out, ["2026-12-09 6:39:18 P.M. - S. 5848 On motion to suspend the rules and pass the bill Agreed to by voice vote."])

    def test_a_server_error_is_reported(self):
        out, errors = self.run_log({R.HOUSE_LOG.format(d="20261208"): (503, ""), R.HOUSE_LOG.format(d="20261209"): (200, HOUSE_DAY)})
        self.assertTrue(errors and "2026-12-08" in errors[0], errors)


if __name__ == "__main__":
    unittest.main()
