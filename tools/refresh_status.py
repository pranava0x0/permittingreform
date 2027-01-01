"""What changed on the floor since the last refresh: one deterministic read of every source.

  python3 tools/refresh_status.py            # report; exit 10 if anything touches the bill, 0 if not, 2 on fetch failure
  python3 tools/refresh_status.py --write    # also record the newest roll calls seen in data/research/floor_state.json
  python3 tools/refresh_status.py --json     # the report as JSON

Reads, in order (all answer scripts; REFRESH.md has the history of each route):
  Senate roll calls  senate.gov roll-call XML, numbers after floor_state.senate_last (a page with
                     no <vote_result> is "not posted yet", not a vote)
  House roll calls   clerk.house.gov roll XML, numbers after floor_state.house_last
                     Numbers restart each January 3. Each chamber is read from the session its last
                     number belongs to (floor_state.senate_year, house_year) through today's.
  Congressional Record  govinfo CREC mods.xml for each day from floor_state.checked to today;
                     granule titles naming the bill (BILL_TITLES)
  House floor        docs.house.gov/floor week page for this week and next; lines naming H.R. 2347
  Senate floor log   dailypress.senate.gov home page with a cache-busting query; lines naming the
                     bill that are not in floor_state.floor_log_seen count as new

It reports; it never edits site data. A person records votes with tools/roll_call.py and
writes the overview, timeline and votes rows from the primary pages it lists.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "data/research/floor_state.json"
UA = {"User-Agent": "Mozilla/5.0 (permitting-tracker refresh probe)"}
BILL = re.compile(r"H\.?\s?R\.?\s?2347|\bS\.?\s?5653\b|permitting|affordability and jobs|BAAJA", re.I)
BILL_TITLES = re.compile(r"2347|PERMITTING|AFFORDABILITY AND JOBS|SURVIVOR JUSTICE TAX PREVENTION", re.I)
SENATE_XML = "https://www.senate.gov/legislative/LIS/roll_call_votes/vote{congress}{session}/vote_{congress}_{session}_{n:05d}.xml"
HOUSE_XML = "https://clerk.house.gov/evs/{year}/roll{n:03d}.xml"
# For a roll not taken yet the XML address answers 500 (seen 2027-01-01), the same as a fault. This page says which.
HOUSE_VOTE_PAGE = "https://clerk.house.gov/Votes/{year}{n:03d}"
NO_HOUSE_VOTE = "Roll Call Vote not found."
CREC_MODS = "https://www.govinfo.gov/metadata/pkg/CREC-{d}/mods.xml"
# The week's XML, not Default.aspx?date=: that page ignores the date and serves the current
# legislative week (on 2026-11-28 it showed Nov. 16 for both weeks, so the Nov. 30 listing of
# H.R. 2347 under "pursuant to a rule" went unseen).
HOUSE_FLOOR = "https://docs.house.gov/floor/Download.aspx?file=/billsthisweek/{d}/{d}.xml"
DAILYPRESS = "https://www.dailypress.senate.gov/?nc={t}"
# The House floor log for one day. A bill passed by voice vote has no roll call and, once passed,
# no line on the schedule: on 2026-12-09 the House passed S. 5848 that way and only this log showed it.
HOUSE_LOG = "https://clerk.house.gov/floor/{d}.xml"
# Bills to look for on the House schedule: the law's vehicle and S. 5848, the Senate-passed
# technical changes to it (on 2026-12-07 the week's list gained S. 5848 and a match on
# H.R. 2347 alone reported "0 items").
FLOOR_BILLS = re.compile(r"H\.\s?R\.\s?2347\b|\bS\.\s?5848\b")


def fetch(url: str, timeout: int = 30) -> tuple[int, str]:
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return 0, f"{type(e).__name__}: {e}"


def unpublished(status: int) -> bool:
    """A roll number with no vote yet: 404, or the Senate's 200 'Roll Call Vote
    Unavailable' page. Anything else (429, 5xx, a network error) is a failed check."""
    return status in (200, 404)


def session_year(day: dt.date) -> int:
    """The year of the session sitting on a day. A session runs to noon on January 3."""
    return day.year if (day.month, day.day) >= (1, 3) else day.year - 1


def senate_url(year: int, n: int) -> str:
    """119th Congress: 2025 is session 1, 2026 is session 2."""
    return SENATE_XML.format(congress=(year - 1789) // 2 + 1, session=2 - year % 2, n=n)


def sessions(read: Callable[[int, list[str], int], list[dict]], year: int, last: int, today: dt.date,
             errors: list[str]) -> list[dict]:
    """Rolls after `last` in `year`, then every roll of each later session through today's."""
    return [row for y in range(year, session_year(today) + 1) for row in read(last if y == year else 0, errors, y)]


def newest(year: int, last: int, rows: list[dict]) -> tuple[int, int]:
    """The last roll read, as (year, number). It stays in the old session until the new one has a vote."""
    return max([(year, last)] + [(r["year"], r["number"]) for r in rows])


def tag(xml: str, name: str) -> str:
    m = re.search(rf"<{name}[^>]*>(.*?)</{name}>", xml, re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(1))).strip() if m else ""


def senate(after: int, errors: list[str], year: int) -> list[dict]:
    out = []
    n = after + 1
    misses = 0
    while misses < 2 and n < after + 60:
        url = senate_url(year, n)
        status, xml = fetch(url)
        if status != 200 or "<vote_result>" not in xml:
            if not unpublished(status):
                errors.append(f"{url}: HTTP {status} {xml[:80]}".strip())
                break  # stop here so --write cannot advance past a roll that was never read
            misses += 1
            n += 1
            continue
        misses = 0
        doc = " ".join(tag(xml, t) for t in ("document_name", "document_title", "amendment_number", "vote_question_text"))
        out.append({"year": year, "number": n, "date": tag(xml, "vote_date"), "question": tag(xml, "vote_question_text"),
                    "result": tag(xml, "vote_result"), "count": f'{tag(xml, "yeas")}-{tag(xml, "nays")}',
                    "bill": bool(BILL.search(doc)), "url": url})
        n += 1
    return out


def house(after: int, errors: list[str], year: int) -> list[dict]:
    out = []
    n = after + 1
    misses = 0
    while misses < 2 and n < after + 120:
        url = HOUSE_XML.format(year=year, n=n)
        status, xml = fetch(url)
        if status != 200 or "<vote-result>" not in xml:
            if not unpublished(status) and NO_HOUSE_VOTE not in fetch(HOUSE_VOTE_PAGE.format(year=year, n=n))[1]:
                errors.append(f"{url}: HTTP {status} {xml[:80]}".strip())
                break  # stop here so --write cannot advance past a roll that was never read
            misses += 1
            n += 1
            continue
        misses = 0
        legis = tag(xml, "legis-num")
        totals = xml[xml.find("<totals-by-vote>"):] if "<totals-by-vote>" in xml else ""
        q = tag(xml, "vote-question")
        desc = tag(xml, "vote-desc")
        out.append({"year": year, "number": n, "date": tag(xml, "action-date"), "legis": legis, "question": q, "desc": desc,
                    "result": tag(xml, "vote-result"),
                    # The first yea-total in the file is the first party's; the chamber's total sits under totals-by-vote.
                    "count": f'{tag(totals, "yea-total")}-{tag(totals, "nay-total")}',
                    "bill": bool(re.search(r"H R 2347", legis) or BILL.search(desc)), "url": url})
        n += 1
    return out


def record(since: dt.date, today: dt.date, errors: list[str]) -> list[dict]:
    out = []
    d = since
    while d <= today:
        status, xml = fetch(CREC_MODS.format(d=d.isoformat()), timeout=60)
        if status == 200 and xml:
            for m in re.finditer(r"<relatedItem[^>]*ID=\"id-(CREC-[^\"]+)\"[^>]*>(.*?)</relatedItem>", xml, re.S):
                title = tag(m.group(2), "title")
                if BILL_TITLES.search(title):
                    gid = m.group(1)
                    out.append({"date": d.isoformat(), "granule": gid, "title": title,
                                "url": f"https://www.govinfo.gov/content/pkg/CREC-{d.isoformat()}/html/{gid}.htm"})
        elif status not in (404, 200):
            errors.append(f"Record {d}: HTTP {status}")
        d += dt.timedelta(days=1)
    return out


def house_floor(today: dt.date, errors: list[str]) -> list[dict]:
    """Each H.R. 2347 or S. 5848 item on this week's and next week's House schedule, with its category
    ("under suspension of the rules" or "pursuant to a rule"). A week not posted yet is the
    site's 200 "File Not Found" page, which is no listing and not an error."""
    out = []
    monday = today - dt.timedelta(days=today.weekday())
    for wk in (monday, monday + dt.timedelta(days=7)):
        url = HOUSE_FLOOR.format(d=wk.strftime("%Y%m%d"))
        status, page = fetch(url)
        if status == 200 and "<floorschedule" not in page and "File Not Found" in page:
            out.append({"week_of": wk.isoformat(), "url": url, "posted": False, "mentions": []})
            continue
        week = re.search(r'<floorschedule[^>]*\bweek-date="([\d-]+)"', page)
        if status != 200 or not week:
            errors.append(f"House floor {wk}: HTTP {status}, no floor schedule XML")
            continue
        if week.group(1) != wk.isoformat():
            errors.append(f"House floor {wk}: the XML is for the week of {week.group(1)}")
            continue
        hits = []
        for cat in re.finditer(r'<category type="([^"]*)"[^>]*>(.*?)</category>', page, re.S):
            for item in re.finditer(r"<floor-item\b([^>]*)>(.*?)</floor-item>", cat.group(2), re.S):
                legis = tag(item.group(2), "legis-num")
                if FLOOR_BILLS.search(legis) and not re.search(r'remove-date="[^"]+"', item.group(1)):
                    hits.append(f"{cat.group(1)}: {legis}, {tag(item.group(2), 'floor-text')}")
        out.append({"week_of": wk.isoformat(), "url": url, "posted": True, "mentions": hits})
    return out


def house_log(since: dt.date, today: dt.date, errors: list[str]) -> list[str]:
    """Each House floor action on H.R. 2347 or S. 5848 from the last check through today, as
    "<date> <time> <bill> <action>". A day the House did not meet answers 404, which is no log."""
    out, d = [], since
    while d <= today:
        url = HOUSE_LOG.format(d=d.strftime("%Y%m%d"))
        status, page = fetch(url)
        if status == 200 and "<floor_actions" in page:
            for act in re.findall(r"<floor_action\b.*?</floor_action>", page, re.S):
                item, text = tag(act, "action_item"), tag(act, "action_description")
                if FLOOR_BILLS.search(item) or FLOOR_BILLS.search(text):
                    out.append(f"{d.isoformat()} {tag(act, 'action_time')} {item} {text}".replace("  ", " ")[:400])
        elif status != 404:
            errors.append(f"House floor log {d}: HTTP {status}, no floor actions XML")
        d += dt.timedelta(days=1)
    return sorted(set(out))


def floor_log(errors: list[str]) -> dict:
    url = DAILYPRESS.format(t=int(time.time()))
    status, page = fetch(url)
    if status != 200:
        errors.append(f"Senate floor log: HTTP {status}")
        return {"url": url, "lines": []}
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page))
    # One entry per timestamp ("2:25 p.m. Senator Lankford spoke on permitting reform."), so an
    # entry reads the same on every run and floor_log_seen can tell new ones from old.
    entries = re.split(r"(?=\b\d{1,2}:\d{2} [ap]\.m\. )", text)
    lines = sorted({e.strip()[:400] for e in entries if re.match(r"\d{1,2}:\d{2} [ap]\.m\. ", e) and BILL.search(e)})
    convene = re.search(r"(?:convene|adjourned until)[^<]{0,120}?(?:a\.m\.|p\.m\.|noon)", text, re.I)
    return {"url": url, "lines": lines, "next": convene.group(0) if convene else ""}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--today", help="YYYY-MM-DD, for tests")
    a = ap.parse_args()
    state = json.loads(STATE.read_text()) if STATE.exists() else {"senate_last": 270, "house_last": 327, "checked": "2026-11-19"}
    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    # A state file with no year was written when only 2026 was read.
    senate_year, house_year = state.get("senate_year", 2026), state.get("house_year", 2026)
    errors: list[str] = []
    rep = {
        "state": state,
        "senate": sessions(senate, senate_year, state["senate_last"], today, errors),
        "house": sessions(house, house_year, state["house_last"], today, errors),
        "record": record(dt.date.fromisoformat(state["checked"]), today, errors),
        "house_floor": house_floor(today, errors),
        "house_log": house_log(dt.date.fromisoformat(state["checked"]), today, errors),
        "senate_floor": floor_log(errors),
        "errors": errors,
    }
    seen_log = set(state.get("floor_log_seen", []))
    rep["senate_floor"]["new"] = [x for x in rep["senate_floor"]["lines"] if x not in seen_log]
    seen_house = set(state.get("house_log_seen", []))
    rep["house_log_new"] = [x for x in rep["house_log"] if x not in seen_house]
    touches = (any(r["bill"] for r in rep["senate"] + rep["house"]) or rep["record"]
               or any(w["mentions"] for w in rep["house_floor"]) or rep["senate_floor"]["new"] or rep["house_log_new"])
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    else:
        print(f"since: Senate {senate_year} roll {state['senate_last']}, House {house_year} roll {state['house_last']}, Record {state['checked']}")
        for r in rep["senate"]:
            print(f"  Senate {r['year']} roll {r['number']} {r['date']}: {r['question']} | {r['result']} {r['count']}{'  << BILL' if r['bill'] else ''}")
        for r in rep["house"]:
            print(f"  House {r['year']} roll {r['number']} {r['date']}: {r['legis']} {r['question']} | {r['result']} {r['count']}{'  << BILL' if r['bill'] else ''}")
        for g in rep["record"]:
            print(f"  Record {g['date']} {g['granule']}: {g['title']}")
        for w in rep["house_floor"]:
            print(f"  House floor week of {w['week_of']}: " + (f"{len(w['mentions'])} item(s) on H.R. 2347 or S. 5848" if w["posted"] else "not posted yet") + f" {w['url']}")
            for m in w["mentions"]:
                print(f"    ... {m}")
        print(f"  House floor log: {len(rep['house_log'])} action(s) on H.R. 2347 or S. 5848, {len(rep['house_log_new'])} new since the last --write")
        for x in rep["house_log_new"]:
            print(f"    ... {x}")
        sf = rep["senate_floor"]
        print(f"  Senate floor log: {len(sf['lines'])} line(s) on the bill, {len(sf['new'])} new since the last --write; {sf.get('next', '')}")
        for x in sf["new"]:
            print(f"    ... {x}")
        for e in errors:
            print(f"  FETCH ERROR: {e}")
        print("touches the bill: " + ("yes" if touches else "no"))
    if a.write and not errors:
        senate_year, senate_last = newest(senate_year, state["senate_last"], rep["senate"])
        house_year, house_last = newest(house_year, state["house_last"], rep["house"])
        new = {"senate_year": senate_year, "senate_last": senate_last,
               "house_year": house_year, "house_last": house_last,
               "checked": today.isoformat(),
               "floor_log_seen": sorted(set(state.get("floor_log_seen", [])) | set(rep["senate_floor"]["lines"])),
               "house_log_seen": sorted(set(state.get("house_log_seen", [])) | set(rep["house_log"]))}
        STATE.write_text(json.dumps(new, indent=1) + "\n")
    if errors:
        return 2
    return 10 if touches else 0


if __name__ == "__main__":
    sys.exit(main())
